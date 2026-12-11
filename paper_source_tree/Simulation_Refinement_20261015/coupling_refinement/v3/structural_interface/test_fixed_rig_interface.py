"""Geometry/load-interface and mock protocol tests; no native solver launched."""

from copy import deepcopy
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

from fixed_rig_interface import (V4, SIDES, FixedWingConfig, FixedRigInterface,
                                  FixedStructuralInterval, material_geometry,
                                  ReferenceMembraneAdapter, wing_point_to_body,
                                  reduced_mesh_jacobian, transfer_reduced_loads)
from modern_kinematics import (rig_points_in_world as donor_rig_points_in_world,
                               moving_material_transform as donor_material_transform,
                               moving_hinge_motion as donor_hinge_motion)


def config():
    p = V4 / "03_cases/configs/bdf2_time_320_12cycles_bounded.json"
    return FixedWingConfig.from_dict(json.loads(p.read_text(encoding="utf-8-sig")))


def states(interface, step=0, z_left=0., z_right=0.):
    count = interface.node_count
    reference = np.zeros((count, 3))
    reference[:, 1] = np.linspace(0., interface.case.semi_span_m, count)
    value = {}
    for side, amplitude in (("left", z_left), ("right", z_right)):
        positions = reference.copy()
        positions[:, 2] += amplitude * np.linspace(0., 1., count)**2
        value[side] = {"step": step, "timestampS": step * interface.dt / 4,
                       "referenceNodesAM": reference.tolist(), "nodesAM": positions.tolist(),
                       "structuralGuard": {"nativeStepReturned": True, "finiteArraysPassed": True,
                                           "nativeFailureMarkerObserved": False,
                                           "nativeConvergenceEstablished": False}}
    return value


def synthetic_raw(interface, native, timestamp):
    frame = interface.frame_at(timestamp, native)
    raw = {"timestampS": timestamp, "unwrappedPhaseRad": interface.phase_rate * timestamp,
           "meshesWorldM": {"left": frame.left_world_m.tolist(), "right": frame.right_world_m.tolist()}, "wings": {}}
    cg = np.asarray(frame.cg_world_m)
    for side in SIDES:
        mesh = np.asarray(raw["meshesWorldM"][side])
        panels = []
        sign = 1 if side == "left" else -1
        for s in range(interface.cfg.span_panels):
            for c in range(interface.cfg.chord_panels):
                centre = np.mean([mesh[s, c], mesh[s+1, c], mesh[s+1, c+1], mesh[s, c+1]], axis=0)
                force = np.array([sign*1e-4*(1+s/20), -2e-5*(1+c/8), 3e-5*(1+s/20-c/16)])
                moment = np.cross(centre-cg, force) + np.array([sign*1e-8, -2e-8, 3e-8])
                panels.append({"spanIndex": s, "chordIndex": c,
                               "forceWorldN": force.tolist(), "momentAboutCgWorldNm": moment.tolist()})
        wrench = np.sum([np.r_[p["forceWorldN"], p["momentAboutCgWorldNm"]] for p in panels], axis=0)
        raw["wings"][side] = {"panels": panels, "forceWorldN": wrench[:3].tolist(), "momentAboutCgWorldNm": wrench[3:].tolist()}
    return raw


class MockSession:
    """Manufactured protocol only, intentionally not a structural simulation."""
    def __init__(self, interface, start):
        self.interface, self.current = interface, deepcopy(start)
        self.saved = None
        self.commands = []
        self.failed = False
        self.fail_on_advance = None
        self.advance_count = 0

    def request(self, payload):
        self.commands.append(deepcopy(payload))
        command = payload["command"]
        if command == "checkpoint":
            self.saved = deepcopy(self.current)
        elif command == "restore":
            self.current = deepcopy(self.saved)
        elif command == "advance":
            self.advance_count += 1
            if self.fail_on_advance == self.advance_count:
                self.failed = True
                raise RuntimeError("manufactured native guard failure")
            for side in SIDES:
                state = self.current[side]
                state["step"] += 1
                state["timestampS"] = state["step"] * self.interface.dt / 4
                # Deliberately simple reproducible mock state, not a beam solve.
                nodes = np.asarray(state["nodesAM"])
                nodes[:, 2] += np.asarray(payload[side]["loadsA"])[:, 2] * 1e-6
                state["nodesAM"] = nodes.tolist()
        else:
            raise ValueError(command)
        return deepcopy(self.current)


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.interface = FixedRigInterface(config())

    def test_initialization_preserves_original_beam_and_motion(self):
        interface = self.interface
        req = interface.initialize_request(17)
        for side in SIDES:
            self.assertEqual(req[side]["numSteps"], 68)
            self.assertEqual(req[side]["dtS"], interface.dt/4)
            self.assertEqual(req[side]["thicknessM"], .001)
            oracle = donor_hinge_motion(interface.case, side, 0., interface.phase_rate, 0., interface.rig_at(0.),
                interface.cg, interface.cfg.rig_mount_height_m, interface.cfg.gravity_mps2)
            np.testing.assert_array_equal(req[side]["initialFrameMotion"]["frameVelocityA"], oracle["frameVelocityA"])
            np.testing.assert_array_equal(req[side]["initialFrameMotion"]["frameAccelerationA"], oracle["frameAccelerationA"])

    def test_zero_native_feedback_matches_frozen_geometry_path(self):
        interface = self.interface
        for step in (0, 4, 320):
            native = states(interface, step)
            timestamp = native["left"]["timestampS"]
            frame = interface.frame_at(timestamp, native)
            phase = interface.phase_rate * timestamp
            for side in SIDES:
                shape = ReferenceMembraneAdapter(21, 9).solve(interface.case, side, interface.root_at(side, phase), phase, None,
                    beam_delta_z_m=tuple(np.zeros(interface.node_count)), membrane_flexibility=interface.cfg.membrane_flexibility)
                points = [[wing_point_to_body(side, p, interface.case.wing_gap_m, interface.cfg.rig_mount_height_m, interface.case.root_upper_m)
                           for p in row] for row in shape.mesh.points]
                expected = donor_rig_points_in_world(points, interface.rig_at(timestamp), interface.cg)
                np.testing.assert_array_equal(getattr(frame, side+"_world_m"), expected)

    def test_actual_feedback_is_independent_and_keeps_leading_edge(self):
        interface = self.interface
        zero = interface.frame_at(0., states(interface))
        changed = interface.frame_at(0., states(interface, z_left=.0002))
        self.assertGreater(np.max(np.abs(changed.left_world_m-zero.left_world_m)), 0.)
        np.testing.assert_array_equal(changed.right_world_m, zero.right_world_m)
        np.testing.assert_array_equal(changed.left_world_m[:, 0], zero.left_world_m[:, 0])
        np.testing.assert_array_equal(changed.left_world_m[0], zero.left_world_m[0])

    def test_material_coordinate_jacobian_matches_actual_geometry(self):
        interface = self.interface
        native = states(interface, 64, .0002, -.0001)
        t = native["left"]["timestampS"]
        phase = interface.phase_rate * t
        base = interface.frame_at(t, native)
        for side in SIDES:
            perturbed = deepcopy(native)
            perturbed[side]["nodesAM"][10][2] += 1e-8
            frame = interface.frame_at(t, perturbed)
            observed = (getattr(frame, side+"_world_m")-getattr(base, side+"_world_m"))/1e-8
            jac = reduced_mesh_jacobian(interface.case, side, interface.root_at(side, phase), phase, 21, 9,
                interface.node_count, interface.cfg.membrane_flexibility, interface.cfg.rig_mount_height_m)
            # The fixture is identity-oriented; this compares world and body
            # arrays at the same explicit span/chord material indices.
            np.testing.assert_allclose(observed, jac[..., 10], atol=3e-9, rtol=3e-8)

    def test_signed_panel_load_map_and_reactions_match_exact_donor(self):
        interface = self.interface
        native = states(interface, 64, .0002, -.0001)
        t = native["left"]["timestampS"]
        raw = synthetic_raw(interface, native, t)
        untouched = deepcopy(raw)
        loads, proof = interface.loads_from_raw(raw, native, t)
        for side in SIDES:
            phase = raw["unwrappedPhaseRad"]
            jac = reduced_mesh_jacobian(interface.case, side, interface.root_at(side, phase), phase, 21, 9,
                interface.node_count, interface.cfg.membrane_flexibility, interface.cfg.rig_mount_height_m)
            transform = donor_material_transform(interface.case, side, phase, interface.rig_at(t), interface.cg, interface.cfg.rig_mount_height_m)
            expected, old_proof = transfer_reduced_loads(raw["wings"][side]["panels"], raw["meshesWorldM"][side], jac,
                np.asarray(native[side]["nodesAM"]), transform, np.asarray(interface.cfg.position_world_m))
            np.testing.assert_array_equal(loads[side], expected)
            for key in old_proof:
                self.assertEqual(proof[side][key], old_proof[key])
            np.testing.assert_allclose(np.asarray(proof[side]["representedSignedWrenchWorldAboutCg"])
                + np.asarray(proof[side]["prescribedConstraintSignedWrenchWorldAboutCg"]),
                proof[side]["rawSignedPanelSumWrenchWorldAboutCg"], atol=1e-18, rtol=1e-15)
            self.assertTrue(np.any(np.asarray(proof[side]["rawSignedWingWrenchWorldAboutCg"]) < 0))
        self.assertEqual(raw, untouched)

    def test_reject_clock_phase_and_topology_mismatch(self):
        interface = self.interface
        native = states(interface)
        native["right"]["timestampS"] = interface.dt/4
        with self.assertRaises(ValueError):
            interface.frame_at(0., native)
        with self.assertRaises(ValueError):
            interface.moving_frame("right", 0., interface.dt)
        bad = states(interface)
        bad["right"]["nodesAM"] = [[0., 0., 0.]]
        with self.assertRaises(ValueError):
            interface.frame_at(0., bad)

    def test_exact_jacobian_cache_ignores_beam_delta_and_discards_old_phase(self):
        interface = FixedRigInterface(config())
        first = states(interface, 64, .0002, -.0001)
        second = states(interface, 64, -.0003, .0004)
        timestamp = first["left"]["timestampS"]
        phase = interface.phase_rate * timestamp
        import fixed_rig_interface as module
        with patch.object(module, "reduced_mesh_jacobian", wraps=reduced_mesh_jacobian) as compute:
            interface.loads_from_raw(synthetic_raw(interface, first, timestamp), first, timestamp)
            left = interface.jacobian_at("left", phase)
            right = interface.jacobian_at("right", phase)
            interface.loads_from_raw(synthetic_raw(interface, second, timestamp), second, timestamp)
            self.assertEqual(compute.call_count, 2)
            self.assertIs(left, interface.jacobian_at("left", phase))
            self.assertIs(right, interface.jacobian_at("right", phase))
            self.assertFalse(left.flags.writeable)
            np.testing.assert_array_equal(left, reduced_mesh_jacobian(interface.case, "left", interface.root_at("left", phase), phase,
                21, 9, interface.node_count, interface.cfg.membrane_flexibility, interface.cfg.rig_mount_height_m))
            next_phase = phase + interface.phase_rate * interface.dt
            changed = interface.jacobian_at("left", next_phase)
            self.assertEqual(compute.call_count, 3)
            self.assertEqual(len(interface._jacobians), 1)
            self.assertIsNot(left, changed)

    def test_step10_mixed_clock_reproduces_exact_map_false_positive(self):
        interface = FixedRigInterface(config())
        index = 9  # accepted start 9 -> endpoint 10
        old_endpoint = index * interface.dt + interface.dt
        canonical_endpoint = (4*index + 4) * (interface.dt / 4)
        self.assertNotEqual(old_endpoint, canonical_endpoint)
        native = states(interface, (index+1)*4, .0002, -.0001)
        # One identical raw geometry/wrench record, mapped first at its actual
        # old addition clock then at a nearby product clock. No aero solve,
        # structural solve, native load edit or noise is involved.
        raw_old = synthetic_raw(interface, native, old_endpoint)
        q_actual, _ = interface.loads_from_raw(raw_old, native, old_endpoint)
        q_mixed, _ = interface.loads_from_raw(deepcopy(raw_old), native, canonical_endpoint)
        self.assertTrue(any(not np.array_equal(q_actual[s], q_mixed[s]) for s in SIDES))
        # New construction/record/map share one product clock, preserving the
        # existing exact postcommit equality assertion without loosening it.
        raw = synthetic_raw(interface, native, canonical_endpoint)
        before, _ = interface.loads_from_raw(raw, native, raw["timestampS"])
        after, _ = interface.loads_from_raw(deepcopy(raw), native, raw["timestampS"])
        for side in SIDES:
            np.testing.assert_array_equal(before[side], after[side])


class IntervalProtocolTests(unittest.TestCase):
    def setUp(self):
        self.interface = FixedRigInterface(config())
        self.start = states(self.interface)
        self.session = MockSession(self.interface, self.start)
        self.q0 = {s: np.zeros((self.interface.node_count, 6)) for s in SIDES}
        self.q1 = {s: np.zeros_like(self.q0[s]) for s in SIDES}
        self.q1["left"][1:, 2] = 1.
        self.q1["right"][1:, 2] = -2.

    def test_four_real_protocol_steps_interpolate_endpoint_and_preserve_states(self):
        interval = FixedStructuralInterval(self.interface, self.session, 0., self.start, self.q0)
        result = interval.trial(self.q1)
        self.assertTrue(result["completed"])
        self.assertEqual(len(result["structuralSubsteps"]), 4)
        self.assertEqual([c["command"] for c in self.session.commands], ["checkpoint", "restore"]+["advance"]*4)
        for j, quarter in enumerate(result["structuralSubsteps"], 1):
            for side in SIDES:
                np.testing.assert_array_equal(quarter["request"][side]["loadsA"], self.q1[side]*j/4)
                self.assertEqual(quarter["nativeStates"][side]["step"], j)
        self.assertFalse(result["nativeConvergenceEstablished"])

    def test_repeat_trial_restores_and_is_deterministic_without_clock_growth(self):
        interval = FixedStructuralInterval(self.interface, self.session, 0., self.start, self.q0)
        a, b = interval.trial(self.q1), interval.trial(self.q1)
        self.assertEqual(a["nativeStates"], b["nativeStates"])
        self.assertEqual(b["nativeStates"]["left"]["step"], 4)
        self.assertEqual(sum(c["command"] == "checkpoint" for c in self.session.commands), 1)

    def test_failed_trial_preserves_completed_quarters_and_never_restores_after_failure(self):
        interval = FixedStructuralInterval(self.interface, self.session, 0., self.start, self.q0)
        self.session.fail_on_advance = 3
        with self.assertRaises(RuntimeError):
            interval.trial(self.q1)
        self.assertEqual([q["completed"] for q in interval.last_trial["structuralSubsteps"]], [True, True, False])
        before = len(self.session.commands)
        with self.assertRaises(RuntimeError):
            interval.trial(self.q1)
        self.assertEqual(len(self.session.commands), before)

    def test_stale_checkpoint_geometry_rejected(self):
        interval = FixedStructuralInterval(self.interface, self.session, 0., self.start, self.q0)
        self.session.saved["right"]["nodesAM"][10][2] = 1e-5
        with self.assertRaises(ValueError):
            interval.trial(self.q1)
        self.assertTrue(self.session.failed)

    def test_quarter_failure_guard_cannot_be_ignored(self):
        interval = FixedStructuralInterval(self.interface, self.session, 0., self.start, self.q0)
        self.session.saved["right"]["structuralGuard"]["nativeFailureMarkerObserved"] = True
        with self.assertRaises(ValueError):
            interval.trial(self.q1)
        self.assertEqual(len(interval.last_trial["structuralSubsteps"]), 1)

    def test_multistep_quarter_and_endpoint_clocks_match_native_product_exactly(self):
        for index in (0, 1, 2, 9, 10, 11, 319, 320, 639):
            native_step = index*4
            start = states(self.interface, native_step)
            session = MockSession(self.interface, start)
            interval = FixedStructuralInterval(self.interface, session,
                native_step*(self.interface.dt/4), start, self.q0)
            result = interval.trial(self.q1)
            expected_end = (native_step+4)*(self.interface.dt/4)
            self.assertEqual(result["intervalEndS"], expected_end)
            self.assertEqual(result["frame"].timestamp_s, expected_end)
            self.assertEqual(result["frame"].phase_rad, self.interface.phase_rate*expected_end)
            for j, quarter in enumerate(result["structuralSubsteps"], 1):
                expected = (native_step+j)*(self.interface.dt/4)
                self.assertEqual(quarter["timestampS"], expected)
                for side in SIDES:
                    self.assertEqual(quarter["nativeStates"][side]["timestampS"], expected)
                    self.assertEqual(quarter["request"][side]["phaseRad"], self.interface.phase_rate*expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
