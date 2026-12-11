"""Source-level/fake-engine transaction tests. These do NOT run native kernels.

The real frozen lazy-history guard is AST-loaded without importing Ptera; the
fake kernel below checks ordering, state ownership and failure behavior only.
Native identity, A/B/A, wake-wrap and component proofs remain separate gates.
"""
import ast
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

from transactional_aero import (BOUND_NAMES, FROZEN_DONOR, PendingAdjacentHistory,
                                TransactionalAero, TransactionError, WAKE_NAMES)


def frozen_lazy_guard():
    source = (FROZEN_DONOR / "experiments/ptera_mujoco/native_bounded_transport_runtime_20261003.py").read_text(encoding="utf-8")
    names = {"HistoricalNativeRead", "_integer", "LazyNativeArrayHistory"}
    selected = [node for node in ast.parse(source).body
                if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in names]
    namespace = {"np": np, "WINDOW_STEPS": 3}
    exec(compile(ast.fix_missing_locations(ast.Module(body=selected, type_ignores=[])),
                 "<exact-frozen-lazy-history-guard>", "exec"), namespace)
    return namespace["LazyNativeArrayHistory"], namespace["HistoricalNativeRead"]


LazyHistory, HistoricalNativeRead = frozen_lazy_guard()


@dataclass(frozen=True)
class Frame:
    timestamp_s: float
    phase_rad: float
    left_world_m: object
    right_world_m: object
    cg_world_m: tuple = (0., 0., 0.)


def frame(step, deform=0.):
    right = np.array([[[0., 0., 0.], [0.1, 0., 0.]],
                      [[0., 0.2, 0.], [0.1, 0.2, deform+step*.001]]])
    left = right.copy()
    left[:, :, 1] *= -1
    return Frame(step*.001, step*.1, left, right)


def fake_problem(frame, op, chords):
    wings = []
    for side in ("left", "right"):
        mesh = getattr(frame, side+"_world_m")
        panel = SimpleNamespace(Frpp_GP1_CgP1=mesh[1, 0].copy(),
                                Flpp_GP1_CgP1=mesh[0, 0].copy(),
                                Blpp_GP1_CgP1=mesh[0, 1].copy(),
                                Brpp_GP1_CgP1=mesh[1, 1].copy(),
                                Cpp_GP1_CgP1=mesh.mean(axis=(0, 1)), fake_load=None)
        wings.append(SimpleNamespace(name=side, panels=np.array([[panel]], dtype=object),
                                      standard_mean_chord=chords[side],
                                      gridWrvp_GP1_CgP1=np.empty((0, 2, 3))))
    return SimpleNamespace(airplanes=(SimpleNamespace(wings=tuple(wings)),), operating_point=op)


class FakeProblem:
    def __init__(self, initial, dt, steps, wake_rows):
        self.items = None
        self.dt, self.steps, self.wake_rows = dt, steps, wake_rows


class FakeSolver:
    """Distinct signed per-wing output with mutable trial-only state."""
    def __init__(self, problem, callback, stride, **kwargs):
        self.unsteady_problem = problem
        self.num_steps = problem.steps
        self._max_wake_rows = problem.wake_rows
        self.num_panels = 2
        self._current_step = 0
        self.initialized_steps = set()
        self._bounded_native_arrays = {}
        for name in (*BOUND_NAMES, *WAKE_NAMES):
            def factory(step, name=name):
                n = 2 if name in BOUND_NAMES else 2*min(step, self._max_wake_rows)
                return np.zeros((n, 3) if "Stack" in name else (n,))
            history = LazyHistory(self, name, factory)
            setattr(self, name, history)
            self._bounded_native_arrays[name] = history
        self.current_airplanes = ()
        self.current_operating_point = problem.items[0].operating_point
        self._currentVInf_GP1__E = self.current_operating_point.vInf_GP1__E
        self._current_bound_vortex_strengths = np.ones(2)
        self._last_bound_vortex_strengths = np.zeros(2)
        self._second_last_bound_vortex_strengths = np.zeros(2)
        self._bdf2_point_history = {}
        self._bdf2_last_capture_step = -1
        self._bdf2_derivative_uses = {"step": -1, "movement": {}, "gamma": None}
        self._bdf2_native_force_parts = None
        self.bound_core_checks = {}
        self.last_wake_convection = None
        self.fail = False
        self.mutate_accepted = False
        self.authoritative_steps_seen = []

    def _initialize_panel_vortices_at(self, step):
        panels = [w.panels[0, 0] for w in self.unsteady_problem.items[step].airplanes[0].wings]
        for c in ("Br", "Fr", "Fl", "Bl"):
            getattr(self, "_listStack"+c+"brvp_GP1_CgP1")[step][:] = [getattr(p, c+"pp_GP1_CgP1") for p in panels]

    def _populate_next_airplanes_wake(self):
        n = self._current_step
        old = self.current_airplanes[0].wings
        new = self.unsteady_problem.items[n+1].airplanes[0].wings
        for old_wing, new_wing in zip(old, new):
            p = new_wing.panels[0, 0]
            front = np.array([p.Blpp_GP1_CgP1, p.Brpp_GP1_CgP1])[None]
            translated = ((front if n == 0 else old_wing.gridWrvp_GP1_CgP1)
                          + np.array([0., 0., -.002]))
            new_wing.gridWrvp_GP1_CgP1 = np.concatenate((front, translated))[:self._max_wake_rows+1]
        rows = min(n+1, self._max_wake_rows)
        self._list_wake_vortex_strengths[n+1][:] = np.repeat(self._current_bound_vortex_strengths, rows)
        self._list_wake_r_c0s[n+1][:] = .003
        for c in ("Br", "Fr", "Fl", "Bl"):
            getattr(self, "listStack"+c+"wrvp_GP1_CgP1")[n+1][:] = np.concatenate(
                [w.gridWrvp_GP1_CgP1[:-1].mean(axis=1) for w in new])
        self.last_wake_convection = {"sourceNativeStep": n, "outerIntervalCompleted": True}

    def _evaluate_step_aerodynamics(self):
        self.authoritative_steps_seen.append(self._current_step)
        if self.fail:
            raise RuntimeError("Synthetic native failure")
        step = self._current_step
        if self.mutate_accepted:
            self._last_bound_vortex_strengths[0] += 1
        if self._bdf2_native_force_parts is not None:
            raise RuntimeError("Diagnostic capture buffer was not cleared")
        self._current_wake_vortex_strengths = self._list_wake_vortex_strengths[step]
        self._current_wake_r_c0s = np.repeat(self._list_wake_r_c0s[step][:, None], 4, axis=1)
        self._current_wake_vortex_ages = np.tile(np.arange(1, min(step, self._max_wake_rows)+1)*.001, 2)
        for c in ("Br", "Fr", "Fl", "Bl"):
            getattr(self, "listStack"+c+"wrvp_GP1_CgP1")[step]
        self._current_bound_r_c0s = np.full((2, 4), .003)
        points = np.array([w.panels[0, 0].Cpp_GP1_CgP1 for w in self.current_airplanes[0].wings])
        self._current_bound_vortex_strengths = points[:, 2] + .2*self._last_bound_vortex_strengths
        self._bdf2_derivative_uses = {"step": step,
            "movement": {k: {"values": points.copy(), "stencil": "fake"}
                         for k in ("collocation", "right", "front", "left", "back")},
            "gamma": {"numerator": self._current_bound_vortex_strengths.copy(), "stencil": "fake"}}
        self._bdf2_native_force_parts = {"step": step, "actualFakeGamma": self._current_bound_vortex_strengths.tolist()}
        self.numerical_diagnostics = {"linearSolveCompleted": True, "relativeLinearResidual": 0.}
        self.bound_core_checks = {"fake": True}

    def _capture_bdf2_current_points(self):
        if self._current_step != self._bdf2_last_capture_step+1:
            raise RuntimeError("Repeated/skipped point capture")
        self._bdf2_point_history = {i: p for i, p in self._bdf2_point_history.items() if i >= self._current_step-1}
        self._bdf2_point_history[self._current_step] = {k: v["values"].copy()
            for k, v in self._bdf2_derivative_uses["movement"].items()}
        self._bdf2_last_capture_step = self._current_step

    def experimental_native_force_diagnostics(self):
        return dict(self._bdf2_native_force_parts)

    def experimental_temporal_diagnostics(self):
        if self._bdf2_last_capture_step != self._current_step:
            raise RuntimeError("Temporal snapshot before accepted point capture")
        return {"step": self._current_step, "pointCacheLastCaptureStep": self._bdf2_last_capture_step}

    def storage_diagnostics(self):
        return {"arrayHistories": {k: h.diagnostics() for k, h in self._bounded_native_arrays.items()}}


def fake_snapshot(solver, frame, step, include_wake):
    return {"step": step, "timestampS": frame.timestamp_s,
            "wakeGeometryExported": include_wake,
            "gamma": solver._current_bound_vortex_strengths.tolist(),
            "wake": {w.name: w.gridWrvp_GP1_CgP1.tolist() for w in solver.current_airplanes[0].wings}}


def bindings(_):
    return SimpleNamespace(
        facade=SimpleNamespace(BoundedExternalProblem=FakeProblem, BoundedNativeSolver=FakeSolver),
        retained=SimpleNamespace(ModernExternalPteraStreamingSession=lambda **kw: SimpleNamespace(
            op=SimpleNamespace(vInf_GP1__E=np.zeros(3)))),
        build_problem=fake_problem, snapshot=fake_snapshot,
        solve_loop_thread_limits=lambda n: nullcontext(), source_binding={"fakeEngineOnly": True})


def adapter():
    return TransactionalAero(reference_chord_m={"left": .1, "right": .1},
                             wake_marker_velocity_world_mps=(0., 0., -2.), dt_s=.001,
                             num_steps=10, max_wake_rows=2, _bindings_factory=bindings)


class PendingHistoryTests(unittest.TestCase):
    def test_one_pending_replace_and_no_historical_recreation(self):
        h = PendingAdjacentHistory("zero", 10)
        h.commit(0)
        for i in range(1, 6):
            self.assertEqual(h.begin(str(i)), i)
            h.replace_pending(i, "trial")
            with self.assertRaises(TransactionError):
                h.replace_pending(i-1, "rewrite")
            h.commit(i)
        self.assertEqual(h.accepted_count, 6)
        self.assertEqual(h.maximum_retained, 3)
        with self.assertRaises(TransactionError):
            h[0]
        with self.assertRaises(TransactionError):
            list(h)
        with self.assertRaises(TypeError):
            h[True]


class TransactionTests(unittest.TestCase):
    def test_a_b_a_same_clock_and_single_accept_after_wake_wrap(self):
        a = adapter()
        a.initialize(frame(0))
        for step in range(1, 7):
            a.begin_endpoint(frame(step))
            before = a._accepted_sources()
            result_a1 = a.evaluate_trial(frame(step))
            result_b = a.evaluate_trial(frame(step, .05))
            result_a2 = a.evaluate_trial(frame(step))
            self.assertNotEqual(result_a1["gamma"], result_b["gamma"])
            for key in ("gamma", "wake", "actualNativeForceAssemblyParts", "trialTemporalDiagnostics"):
                self.assertEqual(result_a1[key], result_a2[key])
            self.assertEqual(before, a._accepted_sources())
            self.assertEqual(a.capture_count, step)
            self.assertEqual(a.gamma_shift_count, step)
            self.assertEqual(a.accepted_step, step-1)
            self.assertEqual(a.solver._bdf2_last_capture_step, step-1)
            accepted = a.accept()
            self.assertTrue(accepted["endpointTransaction"]["accepted"])
            self.assertEqual(a.capture_count, step+1)
            self.assertEqual(a.gamma_shift_count, step+1)
            self.assertEqual(a.accepted_step, step)
            self.assertEqual(a.solver.authoritative_steps_seen[-3:], [step]*3)
        self.assertLessEqual(a.problem.items.maximum_retained, 3)
        self.assertTrue(all(h.maximum_retained <= 3 for h in a.solver._bounded_native_arrays.values()))

    def test_no_accept_without_evaluation_and_no_duplicate_accept(self):
        a = adapter()
        a.initialize(frame(0))
        a.begin_endpoint(frame(1))
        with self.assertRaises(TransactionError):
            a.accept()
        a.evaluate_trial(frame(1))
        a.accept()
        with self.assertRaises(TransactionError):
            a.accept()
        self.assertEqual(a.capture_count, 2)

    def test_native_failure_is_terminal_without_acceptance(self):
        a = adapter()
        a.initialize(frame(0))
        a.begin_endpoint(frame(1))
        a.solver.fail = True
        with self.assertRaisesRegex(RuntimeError, "Synthetic native failure"):
            a.evaluate_trial(frame(1))
        self.assertEqual(a.state, "aborted")
        self.assertEqual(a.accepted_step, 0)
        self.assertEqual(a.capture_count, 1)
        with self.assertRaises(TransactionError):
            a.evaluate_trial(frame(1))

    def test_mutated_accepted_gamma_rejected_without_capture(self):
        a = adapter()
        a.initialize(frame(0))
        a.begin_endpoint(frame(1))
        a.solver.mutate_accepted = True
        with self.assertRaisesRegex(TransactionError, "mutated an accepted"):
            a.evaluate_trial(frame(1))
        self.assertEqual(a.state, "aborted")
        self.assertEqual(a.capture_count, 1)

    def test_topology_or_clock_change_aborts_without_publishing(self):
        a = adapter()
        a.initialize(frame(0))
        a.begin_endpoint(frame(1))
        with self.assertRaisesRegex(TransactionError, "timestamp"):
            a.evaluate_trial(frame(2))
        self.assertEqual(a.state, "aborted")
        self.assertEqual(a.problem.items.accepted_count, 1)

    def test_real_frozen_lazy_guard_still_rejects_clock_rewind(self):
        a = adapter()
        a.initialize(frame(0))
        a.begin_endpoint(frame(1))
        a.evaluate_trial(frame(1))
        a.solver._current_step = 0  # deliberate illegal external mutation
        history = a.solver._bounded_native_arrays[BOUND_NAMES[0]]
        with self.assertRaisesRegex(HistoricalNativeRead, "rewound"):
            history[0]

    def test_accepted_wake_export_does_not_solve_or_advance_again(self):
        a = adapter()
        a.include_wake = False
        a.initialize(frame(0))
        a.begin_endpoint(frame(1))
        trial = a.evaluate_trial(frame(1))
        calls = len(a.solver.authoritative_steps_seen)
        accepted = a.accept(include_wake=True)
        self.assertFalse(trial["wakeGeometryExported"])
        self.assertTrue(accepted["wakeGeometryExported"])
        self.assertEqual(len(a.solver.authoritative_steps_seen), calls)
        self.assertEqual(a.solver._current_step, 1)

    def test_source_adapter_has_no_native_numerical_override(self):
        tree = ast.parse(Path(__file__).with_name("transactional_aero.py").read_text())
        classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
        methods = {n.name for c in classes for n in c.body if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("_evaluate_step_aerodynamics", methods)
        self.assertNotIn("_calculate_loads", methods)
        self.assertNotIn("_calculate_current_movement_velocities", methods)
        self.assertNotIn("_populate_next_airplanes_wake", methods)
        self.assertFalse(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                             and n.func.attr == "run" for n in ast.walk(tree)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
