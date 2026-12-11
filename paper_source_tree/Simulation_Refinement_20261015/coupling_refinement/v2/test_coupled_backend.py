"""Manufactured orchestration tests only: no native engine or Docker execution."""

from copy import deepcopy
import gzip
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import coupled_backend as backend


def fake_states(step, dt):
    reference = np.zeros((21, 3))
    reference[:, 1] = np.linspace(0., .07, 21)
    result = {}
    for side in backend.SIDES:
        result[side] = {"step": step, "timestampS": step*dt/4,
            "referenceNodesAM": reference.tolist(), "nodesAM": reference.tolist(),
            "velocityAMps": np.zeros((21, 3)).tolist(), "accelerationAMps2": np.zeros((21, 3)).tolist(),
            "rotationCRV": np.zeros((10, 3, 3)).tolist(), "rotationRate": np.zeros((10, 3, 3)).tolist(),
            "rotationAcceleration": np.zeros((10, 3, 3)).tolist(),
            "q": np.zeros(130).tolist(), "dqdt": np.zeros(130).tolist(), "dqddt": np.zeros(130).tolist(),
            "frameVelocityA": np.zeros(6).tolist(), "frameAccelerationA": np.zeros(6).tolist(),
            "frameQuaternion": [1., 0., 0., 0.], "framePosition": np.zeros(6).tolist(),
            "appliedNodalWrenchA": np.zeros((21, 6)).tolist(), "stiffnessDiagonal": [1., 2., 3., 4., 5., 6.],
            "massPerLengthKgM": .02,
            "structuralGuard": {"nativeStepReturned": True, "finiteArraysPassed": True,
                                "nativeFailureMarkerObserved": False, "nativeConvergenceEstablished": False}}
    return result


class FakeProcess:
    pid = 7654321
    def __init__(self): self.exit = None
    def poll(self): return self.exit


class FakeSession:
    instances = []
    def __init__(self, evidence_directory):
        self.name = "v5-coupling-guard-manufactured"
        self.process = FakeProcess()
        self.failed = False
        self.commands = []
        self.instances.append(self)
    def __enter__(self): return self
    def __exit__(self, *args): self.process.exit = 0
    def request(self, payload):
        self.commands.append(deepcopy(payload))
        command = payload["command"]
        if command == "initialize":
            self.dt = payload["left"]["dtS"]*4
            self.current = fake_states(0, self.dt)
        elif command == "checkpoint": self.saved = deepcopy(self.current)
        elif command == "restore": self.current = deepcopy(self.saved)
        elif command == "advance":
            for side in backend.SIDES:
                state = self.current[side]
                state["step"] += 1
                state["timestampS"] = state["step"]*self.dt/4
                state["appliedNodalWrenchA"] = deepcopy(payload[side]["loadsA"])
                state["frameVelocityA"] = deepcopy(payload[side]["frameVelocityA"])
                state["frameAccelerationA"] = deepcopy(payload[side]["frameAccelerationA"])
        else: raise ValueError(command)
        return deepcopy(self.current)


class FakeInterface:
    def __init__(self, cfg, resolved):
        self.cfg, self.resolved = cfg, resolved
        self.dt, self.phase_rate = resolved["resolved_native_dt_s"], 2*np.pi*cfg.frequency_hz
        self.reference_chord_m, self.node_count = .02, 21
    def initialize_request(self, count):
        return {"command": "initialize", **{s: {"dtS": self.dt/4, "numSteps": count*4} for s in backend.SIDES}}
    def validate_states(self, states, timestamp, expected_step=None):
        for side in backend.SIDES:
            if abs(states[side]["timestampS"]-timestamp) > 1e-10: raise ValueError("manufactured clock mismatch")
            if expected_step is not None and states[side]["step"] != expected_step: raise ValueError("manufactured step mismatch")
    def moving_frame(self, side, phase, timestamp):
        return {"frameVelocityA": [0., 0., 0., phase, 0., 0.], "frameAccelerationA": [0., 0., 9.80665, timestamp, 0., 0.]}
    def frame_at(self, timestamp, states):
        self.validate_states(states, timestamp)
        mesh = np.zeros((2, 2, 3))
        return SimpleNamespace(timestamp_s=timestamp, phase_rad=timestamp*self.phase_rate,
                               left_world_m=mesh, right_world_m=mesh.copy(), cg_world_m=(0., 0., .2))
    def loads_from_raw(self, raw, states, timestamp):
        self.validate_states(states, timestamp)
        loads = {s: np.zeros((21, 6)) for s in backend.SIDES}
        for side in backend.SIDES: loads[side][1:, 2] = raw["wings"][side]["forceWorldN"][2]/20
        return loads, {"manufacturedOnly": True}


class FakeAero:
    instances = []
    change_on_commit = False
    def __init__(self, **kwargs):
        self.options = kwargs
        self.include_wake = kwargs["include_wake"]
        self.state = "new"
        self.accepted_step = -1
        self.explicit_accept_count = 0
        self.begin_count = 0
        self.trial_wake_flags = []
        self.instances.append(self)
    def _raw(self, frame, accepted):
        step = int(round(frame.timestamp_s/self.options["dt_s"]))
        wings = {"left": {"forceWorldN": [.001, -.002, .003], "momentAboutCgWorldNm": [-.0001, .0002, -.0003]},
                 "right": {"forceWorldN": [-.004, .005, -.006], "momentAboutCgWorldNm": [.0004, -.0005, .0006]}}
        return {"step": step, "timestampS": frame.timestamp_s, "unwrappedPhaseRad": frame.phase_rad,
            "forceWorldN": np.sum([v["forceWorldN"] for v in wings.values()], axis=0).tolist(),
            "momentAboutCgWorldNm": np.sum([v["momentAboutCgWorldNm"] for v in wings.values()], axis=0).tolist(),
            "wings": wings, "endpointTransaction": {"accepted": accepted},
            "numericalDiagnostics": {"relativeLinearResidual": 1e-16},
            "wakeGeometryExported": self.include_wake, "MANUFACTURED_ONLY_NO_NATIVE_RESULT": True}
    def initialize(self, frame):
        self.state, self.accepted_step = "accepted", 0
        return self._raw(frame, True)
    def begin_endpoint(self, frame):
        if self.state != "accepted": raise ValueError("wrong manufactured transaction state")
        self.begin_count += 1
        self.state = "pending"
    def evaluate_trial(self, frame):
        self.frame = frame
        self.trial_wake_flags.append(self.include_wake)
        self.last_trial = self._raw(frame, False)
        return self.last_trial
    def accept(self):
        if self.state != "pending": raise ValueError("duplicate or missing accept")
        self.explicit_accept_count += 1
        self.accepted_step += 1
        self.state = "accepted"
        raw = self._raw(self.frame, True)
        if self.change_on_commit: raw["wings"]["left"]["forceWorldN"][0] += 1e-5
        return raw
    def abort(self): self.state = "aborted"
    def diagnostics(self):
        return {"state": self.state, "acceptedStep": self.accepted_step, "MANUFACTURED_ONLY": True}


def fake_controller(interval, aero, interface, states, loads, on_trial=None):
    a = interval.trial(loads)
    aero.begin_endpoint(a["frame"])
    raw = aero.evaluate_trial(a["frame"])
    mapped, proof = interface.loads_from_raw(raw, a["nativeStates"], a["frame"].timestamp_s)
    if on_trial: on_trial({"stage": "manufactured_trial", "structuralTrial": a, "rawNativeAerodynamics": raw})
    return {"finalTrial": a, "nativeStates": a["nativeStates"], "Qnew": mapped, "raw": raw,
            "transferProof": proof, "iterations": 1, "diagnostics": {"converged": True, "MANUFACTURED_ONLY": True}}


class BackendTests(unittest.TestCase):
    def setUp(self):
        FakeSession.instances.clear()
        FakeAero.instances.clear()
        FakeAero.change_on_commit = False
        self.temp = tempfile.TemporaryDirectory(prefix="manufactured_backend_test_", dir=backend.HERE)
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / "output"
        self.patches = [patch.object(backend, "FixedRigInterface", FakeInterface),
            patch.object(backend, "GuardedSharpySession", FakeSession), patch.object(backend, "TransactionalAero", FakeAero),
            patch.object(backend, "solve_interval", fake_controller),
            patch.object(backend, "_owned_container_absence", lambda name: {"confirmedAbsent": True, "MANUFACTURED_ONLY": True})]
        for value in self.patches:
            value.start()
            self.addCleanup(value.stop)

    def test_prefix_commits_once_preserves_all_signed_loads_and_proof(self):
        result = backend.run(self.output, interval_limit=1)
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["explicitLimitedPrefix"])
        self.assertFalse(result["completeFullResearchHorizon"])
        self.assertEqual((result["acceptedPhysicalIntervals"], result["acceptedRecordedFrames"]), (1, 2))
        self.assertEqual(FakeAero.instances[0].explicit_accept_count, 1)
        proof = json.loads((self.output/"four_quarter_checkpoint_replay_000000.json").read_text())
        self.assertTrue(proof["completed"])
        self.assertEqual(len(proof["quarterComparisons"]), 4)
        self.assertEqual(proof["netAcceptedPhysicalIntervals"], 0)
        with gzip.open(self.output/"raw_outputs/accepted_frames.jsonl.gz", "rt") as stream:
            frames = [json.loads(line) for line in stream]
        self.assertEqual(frames[1]["wings"]["right"]["forceWorldN"], [-.004, .005, -.006])
        self.assertFalse(frames[1]["nativeConvergenceEstablished"])
        owner = json.loads((self.output/"worker_ownership.json").read_text())
        self.assertTrue(owner["nativeClosed"])
        self.assertEqual(owner["actualDockerClientExitCode"], 0)

    def test_trial_exports_no_wake_and_accept_exports_only_every_twenty(self):
        result = backend.run(self.output, interval_limit=20)
        self.assertEqual(result["status"], "completed")
        self.assertTrue(all(flag is False for flag in FakeAero.instances[0].trial_wake_flags))
        with gzip.open(self.output/"raw_outputs/accepted_frames.jsonl.gz", "rt") as stream:
            frames = [json.loads(line) for line in stream]
        self.assertEqual([f["step"] for f in frames if f["wakeGeometryExported"]], [20])
        self.assertEqual(FakeAero.instances[0].options["max_wake_rows"], 640)

    def test_controller_failure_closes_and_does_not_accept(self):
        def failure(interval, aero, interface, states, loads, on_trial=None):
            interval.trial(loads)
            if on_trial: on_trial({"stage": "manufactured_before_failure", "last": interval.last_trial})
            error = RuntimeError("manufactured coupling exhaustion")
            error.evidence = {"manufactured": True}
            raise error
        with patch.object(backend, "solve_interval", failure):
            result = backend.run(self.output, interval_limit=1)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["acceptedPhysicalIntervals"], 0)
        self.assertEqual(FakeAero.instances[0].explicit_accept_count, 0)
        self.assertEqual(FakeAero.instances[0].state, "aborted")
        self.assertEqual(FakeSession.instances[0].process.poll(), 0)
        self.assertTrue((self.output/"failure.json").exists())

    def test_changed_native_force_at_commit_is_failure_with_distinct_counts(self):
        FakeAero.change_on_commit = True
        result = backend.run(self.output, interval_limit=1)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["acceptedPhysicalIntervals"], 1)
        self.assertEqual(result["acceptedRecordedFrames"], 1)
        self.assertIn("changed the native signed endpoint load", result["failure"]["message"])

    def test_repeat_proof_at_index_320_does_not_advance_accepted_clock(self):
        cfg = backend.FixedWingConfig.from_dict(json.loads((backend.V4/"03_cases/configs/bdf2_time_320_12cycles_bounded.json").read_text()))
        iface = FakeInterface(cfg, cfg.resolved())
        session = FakeSession(self.output)
        start = fake_states(1280, iface.dt)
        session.current = deepcopy(start)
        session.dt = iface.dt
        loads = {s: np.zeros((21, 6)) for s in backend.SIDES}
        interval = backend.FixedStructuralInterval(iface, session, 320*iface.dt, start, loads)
        proof = backend.four_quarter_replay_proof(interval, loads)
        self.assertTrue(proof["completed"])
        self.assertEqual(session.current["left"]["step"], 1280)
        self.assertEqual(len([c for c in session.commands if c["command"] == "advance"]), 8)

    def test_replay_comparison_detects_acceleration_only_difference(self):
        a, b = fake_states(0, .000125), fake_states(0, .000125)
        b["right"]["accelerationAMps2"][20][2] = 1e-15
        result = backend.compare_native_arrays(a, b)
        self.assertFalse(result["allReturnedNumericalArraysAndClocksExactlyEqual"])
        self.assertFalse(result["perWing"]["right"]["arrays"]["accelerationAMps2"]["exactlyEqual"])

    def test_invalid_prefix_rejected_before_output_or_native(self):
        with self.assertRaises(ValueError): backend.run(self.output, interval_limit=0)
        self.assertFalse(self.output.exists())
        self.assertEqual(FakeSession.instances, [])

    def test_import_does_not_import_sharpy_or_launch_engine(self):
        import sys
        self.assertNotIn("sharpy", sys.modules)
        self.assertEqual(FakeSession.instances, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
