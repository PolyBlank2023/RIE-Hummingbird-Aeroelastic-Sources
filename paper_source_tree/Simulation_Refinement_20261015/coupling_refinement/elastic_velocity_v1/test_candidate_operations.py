"""Engine-free admission, telemetry and host control-flow tests."""
from __future__ import annotations

import csv
from copy import deepcopy
import gzip
import importlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import run_candidate as driver


def states(step, dt):
    result = {}
    for sign, side in ((-1, "left"), (1, "right")):
        nodes = np.array([[0., 0., 0.], [0., 1., sign*step*1e-8]])
        result[side] = {"step": step, "timestampS": step*dt,
            "nodesAM": nodes, "referenceNodesAM": np.array([[0., 0., 0.], [0., 1., 0.]]),
            "velocityAMps": np.array([[0., 0., 0.], [0., 0., sign*(step+1)*1e-5]]),
            "accelerationAMps2": np.array([[0., 0., 0.], [0., 0., sign*(step+1)*.2]])}
    return result


class HostOperationTests(unittest.TestCase):
    def test_nonfinite_host_wall_guard_rejected(self):
        for value in ("0", "-1", "nan", "inf"):
            with self.assertRaises(Exception):
                driver.positive_seconds(value)

    def test_actual_exit_and_closed_ownership_required(self):
        with tempfile.TemporaryDirectory(dir=driver.ROOT) as folder:
            path = Path(folder)
            receipt = dict(schema=driver.SCHEMA, status="completed", actualDriverExitCode=0,
                           ownershipReleased=True, endedUtc="closed", sourceBindings={})
            driver.write(path/"execution_receipt.json", receipt)
            driver.write(path/"actual_retained_tool_terminal.json", {"exit_code": 0, "session_id": 7})
            with self.assertRaises(ValueError):
                driver.closed_campaign(path, driver.SCHEMA)
            driver.write(path/"actual_retained_tool_terminal.json", {"exit_code": 0})
            driver.closed_campaign(path, driver.SCHEMA)
            receipt["ownershipReleased"] = False
            driver.write(path/"execution_receipt.json", receipt)
            with self.assertRaises(ValueError):
                driver.closed_campaign(path, driver.SCHEMA)

    def test_gate_requires_explicit_review_and_never_launches_on_missing_flag(self):
        with self.assertRaises(SystemExit):
            driver.main(["--stage", "gate", "--closed-family-campaign", "D:/missing",
                         "--closed-component-campaign", "D:/missing", "--wall-budget-s", "1"])

    def test_source_change_is_detected(self):
        with tempfile.TemporaryDirectory(dir=driver.ROOT) as folder:
            path = Path(folder)/"bound.py"
            path.write_text("accepted", encoding="utf-8")
            bindings = {str(path): driver.binding(path)}
            path.write_text("changed", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                driver.verify_bindings(bindings)

    def test_review_binds_closed_prefix_and_both_elastic_rate_replays(self):
        runs = driver.ROOT/"runs"
        runs.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runs) as folder:
            path = Path(folder)
            receipt_path = path/"execution_receipt.json"
            receipt_path.write_text("{}", encoding="utf-8")
            review_path = path/"root_review.json"
            review = {"schema": "elastic-velocity-prefix-review-v1", "scientificReviewCompleted": True,
                      "admitFreshThreeCycleGate": True, "prefixCampaign": str(path),
                      "prefixExecutionReceiptSha256": driver.sha(receipt_path)}
            driver.write(review_path, review)
            receipt = {"stage": "prefix", "cases": [{"result": {"output": str(path/"case")}}]}
            case = {"resolvedConfig": {"steps_per_cycle": 640, "cycle_count": 3},
                    "numericalCouplingPolicySha256": driver.POLICY_SHA256,
                    "metrics": {"requestedFullResearchIntervals": 1920, "acceptedPhysicalIntervals": 32,
                        "acceptedRecordedFrames": 33, "acceptedRecordedNativeQuarterRows": 129,
                        "completeRequestedExecutedHorizon": True,
                        "successfulFourQuarterReplayProbeIndices": [0], "successfulElasticRateReplayEndpoints": [1, 2]}}
            with patch.object(driver, "closed_campaign", return_value=(receipt, {})), \
                 patch.object(driver, "closed_case", return_value=(case, {})):
                driver.prefix_prerequisite(path, review_path)
                case["metrics"]["successfulElasticRateReplayEndpoints"] = [1]
                with self.assertRaises(ValueError):
                    driver.prefix_prerequisite(path, review_path)
                case["metrics"]["successfulElasticRateReplayEndpoints"] = [1, 2]
                review["prefixExecutionReceiptSha256"] = "wrong"
                driver.write(review_path, review)
                with self.assertRaises(ValueError):
                    driver.prefix_prerequisite(path, review_path)

    def test_actual_filesystem_paths_and_gzip_creation(self):
        backend = driver.load_backend()
        with tempfile.TemporaryDirectory(prefix="path_", dir=driver.ROOT) as folder:
            path = Path(folder)/"p_0123456789abcdef"/"c_0123456789abcdef"
            longest = backend.validate_generated_output_paths(path)
            self.assertLessEqual(longest, 240)
            for relative in backend.GENERATED_OUTPUT_RELATIVE_PATHS:
                target = path/relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.name.endswith(".gz"):
                    with gzip.open(target, "wt", encoding="utf-8") as stream:
                        stream.write("{}\n")
                else:
                    target.write_text("{}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                backend.validate_generated_output_paths(path/("x"*160))

    def test_mock_backend_records_only_final_accepted_native_quarters(self):
        backend = driver.load_backend()
        dt = .04/640
        counts = {"aero_accept": 0}

        class Frame:
            def __init__(self, t):
                self.timestamp_s = t
            def motion_evidence(self):
                return {"manufacturedTest": True, "timestampS": self.timestamp_s,
                        "elastic_mesh_world_m": {s: [[[0., 0., self.timestamp_s]]] for s in backend.SIDES}}

        class Interface:
            def __init__(self, cfg, resolved):
                self.dt = dt
                self.reference_chord_m = .02
            def validate_states(self, value, t, step):
                for side in backend.SIDES:
                    assert value[side]["step"] == step
                    assert value[side]["timestampS"] == t
            def initialize_request(self, count):
                return {"command": "initialize"}
            def frame_at(self, t, native):
                return Frame(t)
            def loads_from_raw(self, raw, native, t):
                return {s: np.zeros(2) for s in backend.SIDES}, {"manufacturedTest": True}

        class Session:
            def __init__(self, path):
                self.name = "v5-coupling-guard-manufactured"
                self.process = SimpleNamespace(pid=1, poll=lambda: 0)
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, request):
                return states(0, dt/4)

        def raw(step):
            return {"step": step, "timestampS": (4*step)*(dt/4), "unwrappedPhaseRad": step*.01,
                    "forceWorldN": [1., -2., 3.], "momentAboutCgWorldNm": [-4., 5., -6.],
                    "wings": {s: {"forceWorldN": [1., -2., 3.], "momentAboutCgWorldNm": [-4., 5., -6.]}
                              for s in backend.SIDES},
                    "endpointTransaction": {"accepted": True}, "numericalDiagnostics": {"relativeLinearResidual": 1e-15}}

        class Aero:
            def __init__(self, **kwargs):
                self.current = raw(0)
                self.state = "accepted"
            def initialize(self, frame):
                return deepcopy(self.current)
            def accept(self):
                counts["aero_accept"] += 1
                return deepcopy(self.current)
            def diagnostics(self):
                return {"manufacturedTest": True}
            def pending_replay_proof(self, frame):
                return {"passed": True, "manufacturedTest": True}

        def interval(interface, session, t, accepted, Q):
            return SimpleNamespace(timestamp=t, native_step=accepted["left"]["step"], last_trial=None)

        def solve(interval, aero, interface, accepted, Q, on_trial):
            start = interval.native_step
            quarter = [{"nativeStates": states(start+j, dt/4)} for j in range(1, 5)]
            frame = Frame((start+4)*(dt/4))
            final = {"frame": frame, "structuralSubsteps": quarter, "completed": True}
            interval.last_trial = final
            # A discarded structural trial exists but is never written to the accepted-quarter CSV.
            on_trial({"stage": "trial_start", "iteration": 1})
            on_trial({"stage": "structural_trial_returned", "iteration": 2})
            aero.current = raw(start//4+1)
            return {"nativeStates": quarter[-1]["nativeStates"], "Qnew": Q, "raw": deepcopy(aero.current),
                    "finalTrial": final, "iterations": 2, "diagnostics": {"converged": True}}

        with tempfile.TemporaryDirectory(dir=driver.ROOT) as folder:
            output = Path(folder)/"case"
            with patch.multiple(backend, ElasticRigInterface=Interface, GuardedSharpySession=Session,
                    ElasticTransactionalAero=Aero, FixedStructuralInterval=interval, solve_interval=solve,
                    four_quarter_replay_proof=lambda *args: {"completed": True},
                    _owned_container_absence=lambda name: {"confirmedAbsent": True}, source_bindings=lambda path: {}):
                result = backend.run(output, steps_per_cycle=640, cycles=3, interval_limit=32, wall_budget_s=60)
            self.assertEqual(result["status"], "completed", result.get("failure"))
            self.assertEqual(counts["aero_accept"], 32)
            with (output/"accepted_quarters.csv").open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 129)
            self.assertEqual([int(row["native_step"]) for row in rows], list(range(129)))
            for index, row in enumerate(rows):
                self.assertEqual(float(row["time_s"]), index*(dt/4))
                self.assertEqual(float(row["left_tip_z_m"]), -index*1e-8)
                self.assertEqual(float(row["right_tip_velocity_z_mps"]), (index+1)*1e-5)
            with (output/"history.csv").open(newline="") as stream:
                history = list(csv.reader(stream))
            self.assertEqual(len(history), 34)
            self.assertEqual(len(history[0]), 33)
            with gzip.open(output/"raw_outputs/all_trial_evidence.jsonl.gz", "rt") as stream:
                trials = [json.loads(line) for line in stream]
            motion = [x for x in trials if x["stage"] == "structural_trial_returned"]
            self.assertEqual(len(motion), 32)
            self.assertTrue(all(x["elasticMotionInput"]["manufacturedTest"] for x in motion))


if __name__ == "__main__":
    unittest.main()
