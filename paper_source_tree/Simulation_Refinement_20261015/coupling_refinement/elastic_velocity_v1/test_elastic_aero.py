"""Engine-free tests using AST-loaded exact frozen Panel/point/stencil methods.

No native UVLM solve, SHARPy process or Docker action occurs. Native point
initialization, Panel geometry and the returned-value recorders are executed
against small manufactured geometry; the force solve is an explicit fake.
"""
from __future__ import annotations

import ast
from contextlib import nullcontext
import copy
import importlib.util
import json
from pathlib import Path
import sys
from types import MappingProxyType, MethodType, SimpleNamespace
from typing import cast
import unittest

import numpy as np

import elastic_aero as candidate
from elastic_aero import (ElasticTransactionalAero, FROZEN_DONOR, POINT_ATTRIBUTES,
                          TransactionError, immutable_array, point_sets_from_elastic)


NATIVE = FROZEN_DONOR / "experiments/ptera_mujoco/upstream/pterasoftware"
BASE_TEST = candidate.FROZEN_TRANSACTION.with_name("test_transactional_aero.py")
sys.path.insert(0, str(BASE_TEST.parent))
_spec = importlib.util.spec_from_file_location("_elastic_frozen_transaction_test_fixtures", BASE_TEST)
fixtures = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = fixtures
_spec.loader.exec_module(fixtures)


def ast_nodes(path, names, *, class_name=None):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    nodes = tree.body if class_name is None else next(
        node.body for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    selected = [n for n in nodes if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
    if len(selected) != len(names):
        raise AssertionError("Missing frozen source nodes: " + str(names))
    ns = {"np": np, "cast": cast, "_EXPERIMENTAL_TEMPORAL_BRANCH_ID": "exact-source-test",
          "_EXPERIMENTAL_BASE_SOURCE_SHA256": "exact-source-test"}
    code = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)]
                     + selected, type_ignores=[])
    exec(compile(ast.fix_missing_locations(code), str(path), "exec"), ns)
    return ns


Panel = ast_nodes(NATIVE / "_panel.py", {"Panel"})["Panel"]
METHODS = {"_initialize_panel_vortices_at", "_calculate_current_movement_velocities",
           "_record_bdf2_movement_return", "_record_bdf2_gamma_return", "_bdf2_diagnostic_step",
           "_bdf2_gamma_difference", "_capture_bdf2_current_points", "experimental_temporal_diagnostics"}
frozen_methods = ast_nodes(NATIVE / "unsteady_ring_vortex_lattice_method.py", METHODS,
                           class_name="UnsteadyRingVortexLatticeMethodSolver")
native_update = ast_nodes(NATIVE / "_functions.py", {"update_ring_vortex_solvers_panel_attributes"})[
    "update_ring_vortex_solvers_panel_attributes"]


def frame(step, *, scale=1., rate_scale=1., zero=False, shape=(3, 4, 3)):
    s, c = np.meshgrid(np.linspace(0., .07, shape[0]), np.linspace(0., .02, shape[1]), indexing="ij")
    base_right = np.stack((c, s+.015, .2 + .001*np.sin(step*.2) + .02*s), axis=-1)
    base_left = base_right * np.array((1., -1., 1.))
    pattern = np.stack((.1+s/.07, .3+c/.02, (s/.07)**2 + c/.02), axis=-1)
    elastic = {side: (np.zeros(shape) if zero else scale*(step+1)**2*1.e-5*pattern*(i+1))
               for i, side in enumerate(candidate.SIDES)}
    rate = {side: (np.zeros(shape) if zero else rate_scale*(step+2)*.02*pattern*(i+1))
            for i, side in enumerate(candidate.SIDES)}
    return SimpleNamespace(timestamp_s=step*.001, phase_rad=step*.1,
        cg_world_m=(0., 0., .2), left_world_m=base_left+elastic["left"],
        right_world_m=base_right+elastic["right"],
        elastic_mesh_world_m=MappingProxyType(elastic), elastic_rate_world_mps=MappingProxyType(rate))


def problem(frame, op, chords):
    wings = []
    # Same explicit raw reflection and left index reversal as the frozen bridge;
    # actual frozen Panel geometry handles all interpolated point definitions.
    for side in candidate.SIDES:
        raw = np.asarray(getattr(frame, side+"_world_m")) @ np.diag((-1., 1., 1.))
        if side == "left":
            raw = raw[::-1]
        panels = np.empty((raw.shape[1]-1, raw.shape[0]-1), dtype=object)
        for c in range(panels.shape[0]):
            for s in range(panels.shape[1]):
                p = Panel(raw[s+1, c].copy(), raw[s, c].copy(),
                          raw[s, c+1].copy(), raw[s+1, c+1].copy(), c == 0, c == panels.shape[0]-1)
                for corner in ("Fr", "Fl", "Bl", "Br"):
                    setattr(p, corner+"pp_GP1_CgP1", getattr(p, corner+"pp_G_Cg").copy())
                p.is_left_edge, p.is_right_edge = s == 0, s == panels.shape[1]-1
                panels[c, s] = p
        wings.append(SimpleNamespace(name=side, panels=panels, num_spanwise_panels=panels.shape[1],
            num_chordwise_panels=panels.shape[0], standard_mean_chord=chords[side],
            gridWrvp_GP1_CgP1=np.empty((0, raw.shape[0], 3))))
    return SimpleNamespace(airplanes=(SimpleNamespace(wings=tuple(wings)),), operating_point=op)


def allocate_points(owner):
    n = owner.num_panels
    for attr in POINT_ATTRIBUTES.values():
        setattr(owner, attr, np.zeros((n, 3)))
    for prefix in ("Br", "Fr", "Fl", "Bl"):
        setattr(owner, "stack"+prefix+"brvp_GP1_CgP1", np.zeros((n, 3)))
    for prefix in ("R", "F", "L", "B"):
        setattr(owner, "stack"+prefix+"brv_GP1", np.zeros((n, 3)))
    owner.panels = np.empty(n, dtype=object)
    owner.stackUnitNormals_GP1 = np.zeros((n, 3))
    owner.panel_areas = np.zeros(n)
    owner.stackSeedPoints_GP1_CgP1 = np.empty((0, 3))
    for edge in ("trailing", "leading", "right", "left"):
        setattr(owner, "panel_is_"+edge+"_edge", np.zeros(n, dtype=bool))


def populate_points(owner, step):
    allocate_points(owner)
    for i, p in enumerate(p for w in owner._get_steady_problem_at(step).airplanes[0].wings
                          for p in w.panels.flat):
        corners = [getattr(owner, "_listStack"+c+"brvp_GP1_CgP1")[step][i]
                   for c in ("Fr", "Fl", "Bl", "Br")]
        native_update(owner, i, p, *corners)


def actual_source_points(frames, *, ambient=(0., 0., 0.)):
    op = SimpleNamespace(vInf_GP1__E=np.array(ambient))
    probs = [problem(f, op, {"left": .02, "right": .02}) for f in frames]
    n = sum(w.panels.size for w in probs[0].airplanes[0].wings)
    owner = SimpleNamespace(delta_time=.001, num_panels=n,
        _get_steady_problem_at=lambda k: probs[k], _operating_point_at=lambda k: op)
    for c in ("Fr", "Fl", "Bl", "Br"):
        setattr(owner, "_listStack"+c+"brvp_GP1_CgP1", [np.zeros((n, 3)) for _ in frames])
    init = MethodType(frozen_methods["_initialize_panel_vortices_at"], owner)
    result = []
    for step in range(len(frames)):
        init(step)
        populate_points(owner, step)
        result.append({name: getattr(owner, attr).copy() for name, attr in POINT_ATTRIBUTES.items()})
    return result


class GeometryTests(unittest.TestCase):
    def test_all_five_mapped_contributions_match_actual_frozen_geometry(self):
        frames = [frame(i) for i in range(5)]
        bases = []
        for f in frames:
            g = copy.copy(f)
            for side in candidate.SIDES:
                setattr(g, side+"_world_m", getattr(f, side+"_world_m")-f.elastic_mesh_world_m[side])
            bases.append(g)
        deformed = actual_source_points(frames, ambient=(.31, -.27, .44))
        prescribed = actual_source_points(bases, ambient=(.31, -.27, .44))
        for i in range(5):
            mapped = point_sets_from_elastic(frames[i].elastic_mesh_world_m,
                None if i == 0 else frames[i-1].elastic_mesh_world_m)
            self.assertEqual(mapped["collocation"].shape, (12, 3))
            for name in POINT_ATTRIBUTES:
                np.testing.assert_allclose(deformed[i][name]-prescribed[i][name], mapped[name],
                                           rtol=0., atol=8.e-17, err_msg=f"{i}/{name}")

    def test_rate_mapping_is_derivative_of_exact_frozen_te_and_all_points(self):
        current, previous = frame(2), frame(1)
        mapped_rate = point_sets_from_elastic(current.elastic_rate_world_mps, previous.elastic_rate_world_mps)
        eps = 1.e-6
        def moved(sign):
            frames = []
            for original in (previous, current):
                f = copy.copy(original)
                for side in candidate.SIDES:
                    setattr(f, side+"_world_m", getattr(original, side+"_world_m")
                            + sign*eps*original.elastic_rate_world_mps[side])
                frames.append(f)
            return actual_source_points(frames)[-1]
        plus, minus = moved(1.), moved(-1.)
        for name in POINT_ATTRIBUTES:
            np.testing.assert_allclose((plus[name]-minus[name])/(2.*eps), mapped_rate[name],
                                       rtol=0., atol=4.e-11, err_msg=name)
        # TE back-rate explicitly includes previous state; not just current.
        wrong = point_sets_from_elastic(current.elastic_rate_world_mps)
        self.assertGreater(np.max(np.abs(mapped_rate["back"]-wrong["back"])), 1.e-4)

    def test_mapping_refuses_missing_wing_and_invalid_shapes(self):
        f = frame(0)
        with self.assertRaises(TransactionError):
            point_sets_from_elastic({"right": f.elastic_mesh_world_m["right"]})
        with self.assertRaises(TransactionError):
            point_sets_from_elastic({s: np.zeros((1, 2, 3)) for s in candidate.SIDES})


class MovementFakeSolver(fixtures.FakeSolver):
    """No native solve. Actual frozen movement/cache/point methods execute."""
    for _name in METHODS:
        locals()[_name] = frozen_methods[_name]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.delta_time = self.unsteady_problem.dt
        self.original_returns = {}
        self.bad_native_failure = False

    def _get_steady_problem_at(self, step):
        return self.unsteady_problem.items[step]

    def _operating_point_at(self, step):
        return self.unsteady_problem.items[step].operating_point

    def _record_bdf2_movement_return(self, current, result, stencil):
        if "replace-elastic" not in stencil:
            names = [key for key, attr in POINT_ATTRIBUTES.items() if getattr(self, attr) is current]
            self.original_returns[names[0]] = result
        return frozen_methods["_record_bdf2_movement_return"](self, current, result, stencil)

    def _evaluate_step_aerodynamics(self):
        super()._evaluate_step_aerodynamics()
        if self.bad_native_failure:
            raise RuntimeError("Synthetic post-point failure")
        step = self._current_step
        populate_points(self, step)
        self._bdf2_derivative_uses = {"step": -1, "movement": {}, "gamma": None}
        velocities = {}
        for name, attr in POINT_ATTRIBUTES.items():
            current = getattr(self, attr)
            previous = np.zeros_like(current) if step == 0 else self._bdf2_point_history[step-1][name]
            older = None if step < 2 else self._bdf2_point_history[step-2][name]
            velocities[name] = self._calculate_current_movement_velocities(current, previous, older)
        self._current_bound_vortex_strengths = (self.stackCpp_GP1_CgP1[:, 2]
            + .01*sum((i+1)*v.sum(axis=1) for i, v in enumerate(velocities.values()))
            + .2*self._last_bound_vortex_strengths)
        numerator = self._bdf2_gamma_difference()
        self._bdf2_native_force_parts = {"step": step, "actualFakeGamma": self._current_bound_vortex_strengths.tolist(),
                                        "actualFakeGammaNumerator": numerator.tolist()}


def snapshot(solver, frame, step, include_wake):
    gamma = solver._current_bound_vortex_strengths
    wings = {}
    for i, side in enumerate(candidate.SIDES):
        g = gamma[i]
        wings[side] = {"forceWorldN": [g, -2.*g, 3.*g], "momentAboutCgWorldNm": [-4.*g, 5.*g, -6.*g],
            "boundCirculationM2ps": [g],
            "wake": solver.current_airplanes[0].wings[i].gridWrvp_GP1_CgP1.tolist()}
    return {"step": step, "timestampS": frame.timestamp_s, "wings": wings,
        "forceWorldN": np.sum([w["forceWorldN"] for w in wings.values()], axis=0).tolist(),
        "momentAboutCgWorldNm": np.sum([w["momentAboutCgWorldNm"] for w in wings.values()], axis=0).tolist()}


def bindings(_):
    return SimpleNamespace(
        facade=SimpleNamespace(BoundedExternalProblem=fixtures.FakeProblem, BoundedNativeSolver=MovementFakeSolver),
        retained=SimpleNamespace(ModernExternalPteraStreamingSession=lambda **kw: SimpleNamespace(
            op=SimpleNamespace(vInf_GP1__E=np.zeros(3)))), build_problem=problem, snapshot=snapshot,
        solve_loop_thread_limits=lambda n: nullcontext(), source_binding={"fakeForceEngineOnly": True})


def adapter(cls=ElasticTransactionalAero):
    return cls(reference_chord_m={"left": .1, "right": .1}, wake_marker_velocity_world_mps=(0., 0., -2.),
               dt_s=.001, num_steps=12, max_wake_rows=2, _bindings_factory=bindings)


def tiny_frame(step, **kwargs):
    return frame(step, shape=(2, 2, 3), **kwargs)


class TransactionAndVelocityTests(unittest.TestCase):
    def test_exact_zero_histories_match_frozen_outputs_bitwise_and_return_object(self):
        a, original = adapter(), adapter(candidate.TransactionalAero)
        for i in range(7):
            f = tiny_frame(i, zero=True)
            if i == 0:
                new_raw, old_raw = a.initialize(f), original.initialize(f)
            else:
                a.begin_endpoint(f); original.begin_endpoint(f)
                new_trial, old_trial = a.evaluate_trial(f), original.evaluate_trial(f)
                self.assertEqual(a._replay_payload(new_trial), a._replay_payload(old_trial))
                new_raw, old_raw = a.accept(), original.accept()
            for key in ("wings", "forceWorldN", "momentAboutCgWorldNm", "actualNativeForceAssemblyParts"):
                self.assertEqual(new_raw[key], old_raw[key])
            for name, detail in new_raw["elasticVelocityEvidence"]["actualPerPointReturn"].items():
                self.assertTrue(detail["returnedOriginalArrayObject"])
                self.assertEqual(detail["originalReturnSha256"], detail["actualReturnSha256"])
                self.assertFalse(detail["changed"])

    def test_starter_bdf2_actual_native_negative_sign_and_all_five_points(self):
        a = adapter()
        a.initialize(tiny_frame(0))
        for i in range(1, 6):
            f = tiny_frame(i)
            a.begin_endpoint(f)
            raw = a.evaluate_trial(f)
            motion = a._elastic_pending
            for name in POINT_ATTRIBUTES:
                previous = a._elastic_accepted[i-1].points[name]
                derivative = ((motion.points[name]-previous)/a.dt if i == 1 else
                    (3.*motion.points[name]-4.*previous+a._elastic_accepted[i-2].points[name])/(2.*a.dt))
                expected = a.solver.original_returns[name] + derivative - motion.point_rates[name]
                actual = np.asarray(raw["trialTemporalDiagnostics"]["actualMovementReturnValuesPteraMps"][name])
                np.testing.assert_array_equal(actual, expected)
                self.assertTrue(raw["elasticVelocityEvidence"]["actualPerPointReturn"][name]["changed"])
            gamma_expected = (a.solver._current_bound_vortex_strengths-a.solver._last_bound_vortex_strengths
                if i == 1 else (3.*a.solver._current_bound_vortex_strengths
                    -4.*a.solver._last_bound_vortex_strengths+a.solver._second_last_bound_vortex_strengths)/2.)
            np.testing.assert_array_equal(raw["trialTemporalDiagnostics"]["actualGammaDerivativeNumeratorM2ps"], gamma_expected)
            a.accept()

    def test_nonzero_cold_start_remains_original_zero(self):
        a = adapter()
        raw = a.initialize(tiny_frame(0, rate_scale=1.e3))
        for name, values in raw["experimentalTemporalDiagnostics"]["actualMovementReturnValuesPteraMps"].items():
            np.testing.assert_array_equal(values, np.zeros((2, 3)))
            self.assertFalse(raw["elasticVelocityEvidence"]["actualPerPointReturn"][name]["changed"])

    def test_rate_only_A_B_A_same_geometry_source_immutable_and_commit_once(self):
        a = adapter()
        a.initialize(tiny_frame(0))
        original_class_movement = MovementFakeSolver._calculate_current_movement_velocities
        for i in range(1, 8):
            f = tiny_frame(i)
            a.begin_endpoint(f)
            a.evaluate_trial(f)
            before = a._accepted_sources()
            count = a.capture_count
            proof = a.pending_replay_proof(f)
            self.assertTrue(proof["passed"], proof)
            json.dumps(proof, allow_nan=False)
            self.assertEqual(before, a._accepted_sources())
            self.assertEqual(count, a.capture_count)
            self.assertEqual(a.gamma_shift_count, i)
            self.assertEqual(a._elastic_commit_count, i)
            self.assertIs(MovementFakeSolver._calculate_current_movement_velocities, original_class_movement)
            accepted = a.accept()
            self.assertEqual(a.capture_count, i+1)
            self.assertEqual(a._elastic_commit_count, i+1)
            self.assertEqual(a._elastic_pending, None)
            self.assertLessEqual(len(a._elastic_accepted), 4)
            # Actual geometry capture remains actual native coordinates, never e.
            for name, attr in POINT_ATTRIBUTES.items():
                np.testing.assert_array_equal(a.solver._bdf2_point_history[i][name], getattr(a.solver, attr))
            self.assertIn("baseNativeMovementVelocityStencil", accepted["experimentalTemporalDiagnostics"])
        self.assertEqual(a._elastic_maximum_retained, 4)

    def test_motion_is_detached_immutable_and_pending_failure_is_terminal(self):
        a = adapter()
        f0 = tiny_frame(0)
        a.initialize(f0)
        before = a._accepted_sources()
        f0.elastic_mesh_world_m["left"][:] += 123.
        self.assertEqual(before, a._accepted_sources())
        with self.assertRaises(ValueError):
            a._elastic_accepted[0].mesh["left"].flags.writeable = True
        with self.assertRaises(TypeError):
            a._elastic_accepted[0].mesh["left"] = np.zeros((2, 2, 3))
        f = tiny_frame(1)
        a.begin_endpoint(f)
        a.solver.bad_native_failure = True
        with self.assertRaisesRegex(RuntimeError, "Synthetic post-point failure"):
            a.evaluate_trial(f)
        self.assertEqual(a.state, "aborted")
        self.assertEqual(a._elastic_commit_count, 1)
        self.assertEqual(a.accepted_step, 0)
        self.assertEqual(a._elastic_pending.step, 1)

    def test_missing_rate_wrong_clock_and_duplicate_accept_fail(self):
        a = adapter()
        a.initialize(tiny_frame(0))
        with self.assertRaises(TransactionError):
            a.accept()
        f = tiny_frame(1)
        a.begin_endpoint(f)
        f.elastic_rate_world_mps = {"right": f.elastic_rate_world_mps["right"]}
        with self.assertRaises(TransactionError):
            a.evaluate_trial(f)
        self.assertEqual(a.state, "aborted")
        self.assertEqual(a._elastic_commit_count, 1)

    def test_no_global_native_method_patch_and_no_engine_import_on_module_import(self):
        tree = ast.parse(Path(candidate.__file__).read_text())
        self.assertFalse(any(isinstance(n, ast.Import) and any(a.name.startswith(("pterasoftware", "sharpy")) for a in n.names)
                             for n in ast.walk(tree)))
        self.assertFalse(any(isinstance(n, ast.ImportFrom) and (n.module or "").startswith(("pterasoftware", "sharpy"))
                             for n in ast.walk(tree)))
        self.assertFalse(any(name.startswith(("pterasoftware", "sharpy")) for name in sys.modules))
        self.assertEqual(candidate.validate_source_binding()["transactionSourceSha256"], candidate.FROZEN_TRANSACTION_SHA256)


if __name__ == "__main__":
    unittest.main(verbosity=2)
