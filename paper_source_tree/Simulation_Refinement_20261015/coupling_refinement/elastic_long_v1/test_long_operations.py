"""New host admission/ownership tests only; no native solver is initialized."""
from copy import deepcopy
import gzip
import io
from contextlib import redirect_stdout
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run_long as driver


def gate_documents(path):
    case = path/"c_manufactured"
    receipt = {"stage": "gate", "nativeLaunched": True, "output": str(path),
               "cases": [{"result": {"output": str(case), "status": "completed"}}]}
    metrics = {"acceptedPhysicalIntervals": 1920, "acceptedRecordedFrames": 1921,
        "acceptedRecordedNativeQuarterRows": 7681, "completeRequestedExecutedHorizon": True,
        "completeFullResearchHorizon": True, "successfulFourQuarterReplayProbeIndices": [0, 320],
        "successfulElasticRateReplayEndpoints": [1, 2, 1280, 1281],
        "aerodynamicTransactionDiagnostics": {"state": "accepted", "acceptedStep": 1920,
            "acceptedPointCaptureCount": 1921, "acceptedGammaShiftCount": 1921,
            "elasticVelocityAdapter": {"acceptedMotionCommitCount": 1921}}}
    manifest = {"resolvedConfig": {"steps_per_cycle": 640, "cycle_count": 3, "num_intervals": 1920, "num_frames": 1921},
        "metrics": metrics, "requestedFullResearchIntervals": 1920, "requestedExecutedIntervals": 1920,
        "explicitLimitedPrefix": False, "fourQuarterCheckpointReplayIndicesRequested": [0, 320],
        "elasticRateReplayEndpointsRequested": [1, 2, 1280, 1281],
        "numericalCouplingPolicySha256": driver.frozen.POLICY_SHA256}
    return receipt, manifest


class LongOperationTests(unittest.TestCase):
    def test_requested_memory_commit_storage_admission(self):
        admitted = dict(availablePhysicalGiB=8., commitHeadroomGiB=6., DfreeGiB=50.)
        self.assertEqual(driver.resource_admission(admitted), admitted)
        for key in admitted:
            snapshot = dict(admitted)
            snapshot[key] -= .001
            with self.assertRaises(RuntimeError):
                driver.resource_admission(snapshot)
        with self.assertRaises(RuntimeError):
            driver.resource_admission({**admitted, "commitHeadroomGiB": float("nan")})

    def test_fresh_full_id_and_short_output_labels(self):
        first, second = driver.fresh_paths(), driver.fresh_paths()
        self.assertNotEqual(first[0], second[0])
        self.assertNotEqual(first[1], second[1])
        for identity, case_identity, campaign, child in (first, second):
            self.assertEqual(len(identity.rsplit("_", 1)[1]), 32)
            self.assertEqual(len(case_identity.rsplit("_", 1)[1]), 32)
            self.assertEqual(campaign.parent, driver.ORIGINAL_ROOT/"runs")
            self.assertEqual(len(campaign.name), 18)
            self.assertEqual(child.parent, campaign)
            self.assertEqual(len(child.name), 18)

    def test_gate_count_probe_and_bound_scientific_review_required(self):
        with tempfile.TemporaryDirectory(dir=driver.ROOT) as folder:
            original = Path(folder)/"original"
            gate = original/"runs/g_manufactured"
            gate.mkdir(parents=True)
            receipt_path = gate/"execution_receipt.json"
            receipt_path.write_text("manufactured-closed-receipt", encoding="utf-8")
            review_path = Path(folder)/"root_review.json"
            review = {"schema": "elastic-velocity-three-cycle-review-v1", "scientificReviewCompleted": True,
                "admitFreshTwelveCycleDiagnostic": True, "gateCampaign": str(gate),
                "gateExecutionReceiptSha256": driver.frozen.sha(receipt_path)}
            driver.write(review_path, review)
            receipt, manifest = gate_documents(gate)
            with patch.object(driver, "ORIGINAL_ROOT", original), \
                 patch.object(driver.frozen, "closed_campaign", return_value=(receipt, {})), \
                 patch.object(driver.frozen, "closed_case", return_value=(manifest, {})):
                driver.gate_prerequisites(gate, review_path)
                manifest["metrics"]["acceptedRecordedNativeQuarterRows"] = 7680
                with self.assertRaises(ValueError):
                    driver.gate_prerequisites(gate, review_path)
                manifest["metrics"]["acceptedRecordedNativeQuarterRows"] = 7681
                manifest["metrics"]["successfulElasticRateReplayEndpoints"] = [1, 2, 1280]
                with self.assertRaises(ValueError):
                    driver.gate_prerequisites(gate, review_path)
                manifest["metrics"]["successfulElasticRateReplayEndpoints"] = [1, 2, 1280, 1281]
                review["gateExecutionReceiptSha256"] = "stale-or-other-gate"
                driver.write(review_path, review)
                with self.assertRaises(ValueError):
                    driver.gate_prerequisites(gate, review_path)

    def test_no_dryplan_or_backend_load_before_gate_review(self):
        with patch.object(driver, "gate_prerequisites", side_effect=ValueError("gate still active")), \
             patch.object(driver.frozen, "load_backend") as native:
            with self.assertRaisesRegex(ValueError, "gate still active"):
                driver.main(["--gate-campaign", "D:/not-closed", "--gate-review", "D:/not-reviewed"])
            native.assert_not_called()

    def test_host_paths_allow_real_gzip_without_changing_original_runtime(self):
        backend = driver.frozen.load_backend()
        _, _, _, destination = driver.fresh_paths()
        self.assertLessEqual(backend.validate_generated_output_paths(destination), 240)
        with tempfile.TemporaryDirectory(dir=driver.ROOT) as folder:
            target = Path(folder)/"l_0123456789abcdef/c_0123456789abcdef/raw_outputs/accepted_frames.jsonl.gz"
            target.parent.mkdir(parents=True)
            with gzip.open(target, "wt", encoding="utf-8") as stream:
                stream.write("{}\n")
            with gzip.open(target, "rt", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "{}\n")

    def _manufactured_launch(self, change_source=False, unexpected_raise=False, unsafe_closure=False):
        with tempfile.TemporaryDirectory(dir=driver.ROOT) as folder:
            root = Path(folder)
            original = root/"original"
            (original/"runs").mkdir(parents=True)
            bound = root/"bound.txt"
            bound.write_text("accepted", encoding="utf-8")
            bindings = {str(bound): driver.frozen.binding(bound)}
            ready = root/"source_readiness.json"
            driver.write(ready, {"readyForConditionalRootLongReview": True, "sourceBindings": bindings})
            calls = []
            def run(output, **kwargs):
                calls.append(kwargs)
                output.mkdir()
                driver.write(output/"worker_ownership.json", {"nativeClosed": True,
                    "containerName": "v5-coupling-guard-manufactured-long"})
                if change_source:
                    bound.write_text("modified-after-admission", encoding="utf-8")
                if unexpected_raise:
                    raise RuntimeError("manufactured unexpected backend error")
                return {"status": "completed", "output": str(output)}
            backend = SimpleNamespace(validate_generated_output_paths=lambda p: 193, run=run)
            output = io.StringIO()
            with patch.multiple(driver, ROOT=root, ORIGINAL_ROOT=original, LOCKS=(root/"owned.lock",), FOREIGN_LOCKS=()), \
                 patch.object(driver, "gate_prerequisites", return_value=({"manufacturedTest": True}, {})), \
                 patch.object(driver, "source_bindings", return_value=bindings), \
                 patch.object(driver, "fresh_environment", return_value={"manufacturedTest": True}), \
                 patch.object(driver.frozen, "load_backend", return_value=backend), \
                 patch.object(driver.frozen, "resources", return_value=dict(availablePhysicalGiB=8.,commitHeadroomGiB=6.,DfreeGiB=50.)), \
                 patch.object(driver.frozen, "absent", return_value={"confirmedAbsent": not unsafe_closure}), redirect_stdout(output):
                code = driver.main(["--gate-campaign", str(root/"gate"), "--gate-review", str(root/"review"), "--launch"])
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["steps_per_cycle"], 640)
            self.assertEqual(calls[0]["cycles"], 12)
            self.assertIsNone(calls[0]["interval_limit"])
            self.assertEqual(calls[0]["wall_budget_s"], 86400.)
            campaigns = list((original/"runs").glob("l_*"))
            self.assertEqual(len(campaigns), 1)
            receipt = driver.frozen.load(campaigns[0]/"execution_receipt.json")
            self.assertEqual(len(receipt["cases"]), 0 if unexpected_raise else 1)
            self.assertEqual(receipt["ownershipReleased"], not unsafe_closure)
            self.assertEqual((root/"owned.lock").exists(), unsafe_closure)
            if change_source:
                self.assertTrue((campaigns[0]/"source_change_failure.json").is_file())
            return code, receipt

    def test_one_fresh_full_horizon_call_without_automatic_next_case(self):
        code, receipt = self._manufactured_launch()
        self.assertEqual(code, 0)
        self.assertEqual(receipt["stage"], "long")
        self.assertEqual(receipt["requestedExecutedIntervals"], 7680)
        self.assertEqual(receipt["requestedAcceptedQuarterRows"], 30721)
        self.assertFalse(receipt["automaticFollowingStage"])

    def test_wrapper_source_change_preserves_failed_receipt_and_stops(self):
        code, receipt = self._manufactured_launch(change_source=True)
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertIn("Source changed", receipt["failure"]["message"])

    def test_unexpected_backend_raise_still_checks_source_and_preserves_both_failures(self):
        code, receipt = self._manufactured_launch(change_source=True, unexpected_raise=True)
        self.assertEqual(code, 1)
        self.assertEqual(receipt["failure"]["type"], "SourceChangedDuringExecution")
        self.assertIn("manufactured unexpected backend error", receipt["failure"]["priorFailure"]["message"])
        self.assertTrue(receipt["ownershipReleased"])

    def test_unconfirmed_closure_fails_command_and_retains_only_fresh_owned_lock(self):
        code, receipt = self._manufactured_launch(unsafe_closure=True)
        self.assertEqual(code, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["failure"]["type"], "NativeOwnershipClosureUnconfirmed")
        self.assertFalse(receipt["ownershipReleased"])
        self.assertEqual(len(receipt["retainedOwnershipLocks"]), 1)


if __name__ == "__main__":
    unittest.main()
