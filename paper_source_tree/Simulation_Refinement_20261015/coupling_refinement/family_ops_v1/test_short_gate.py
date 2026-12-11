"""Manufactured prerequisite/guard tests only; no native job or old state resume."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run_family as ops
import run_short_gate as gate
from test_family_operations import manufactured_prerequisites, save


def closed_worker():
    return {"createdByThisFreshBackend": True, "nativeClosed": True,
            "actualDockerClientExitCode": 0, "ownedContainerFinalCheck": {"confirmedAbsent": True}}


def timeout_fixture(root):
    v1, v3, component, proof, _ = manufactured_prerequisites(root)
    receipt = ops.load(proof/"execution_receipt.json")
    receipt.update(status="failed", actualDriverExitCode=1,
                   failure={"type": "RuntimeError", "message":
                       "Native gate failed: coupled320_three_cycles; preserved failure must be diagnosed before another controller/method change"})
    receipt["cases"][-1]["result"]["status"] = "failed"
    save(proof/"execution_receipt.json", receipt)
    save(proof/"actual_retained_tool_terminal.json", {"exit_code": 1})
    path = proof/"coupled320_prefix7/run_manifest.json"
    manifest = ops.load(path); manifest["workerOwnership"] = closed_worker(); save(path, manifest)
    path = proof/"coupled320_three_cycles/run_manifest.json"
    state = {"step": 3732, "structuralGuard": {"nativeStepReturned": True,
             "finiteArraysPassed": True, "nativeFailureMarkerObserved": False}}
    failure = {"type": "TimeoutError", "message": gate.TIMEOUT_MESSAGE,
               "attachedFailureEvidence": None,
               "lastControllerResult": {"diagnostics": {"converged": True}, "iterations": 4,
                 "finalTrial": {"completed": True}, "raw": {"step": 933},
                 "nativeStates": {s: deepcopy(state) for s in ("left", "right")}}}
    manifest = {"status": "failed", "endedUtc": "closed", "sourceBindings": {}, "failure": failure,
       "metrics": {"acceptedPhysicalIntervals": 933, "acceptedRecordedFrames": 934,
                   "requestedExecutedIntervals": 960, "maximumAcceptedEndpointCouplingIterations": 4},
       "resolvedConfig": {"steps_per_cycle": 320, "cycle_count": 3, "wall_budget_s": 3600.},
       "workerOwnership": closed_worker()}
    save(path, manifest)
    return v1, v3, component, proof, path


class TimeoutGateTests(unittest.TestCase):
    def test_exact_timeout_and_native_closure_allow_only_fresh_operational_gate(self):
        with tempfile.TemporaryDirectory(prefix="manufactured_timeout_", dir=ops.ROOT) as directory:
            v1, v3, component, proof, _ = timeout_fixture(Path(directory))
            with patch.object(ops, "V1", v1), patch.object(ops, "NUMERICAL_RUNTIME", v3), \
                    patch.object(ops, "load_backend", side_effect=AssertionError("No native admission in prerequisite test")):
                info, bindings = gate.timeout_prerequisites(component, proof)
            self.assertTrue(info["originalV3ProofRemainsFailed"])
            self.assertFalse(info["priorPhysicalStateResumed"])
            self.assertFalse(info["additional641FrameProofScheduled"])
            self.assertGreater(len(bindings), 8)
            self.assertEqual(ops.load(proof/"actual_retained_tool_terminal.json")["exit_code"], 1)

    def test_native_failure_or_unconverged_endpoint_cannot_use_timeout_exception(self):
        edits = (("wrong_failure", lambda m: m["failure"].update(type="RuntimeError")),
                 ("wrong_message", lambda m: m["failure"].update(message="SHARPy did not converge")),
                 ("unconverged", lambda m: m["failure"]["lastControllerResult"]["diagnostics"].update(converged=False)),
                 ("native_failure_marker", lambda m: m["failure"]["lastControllerResult"]["nativeStates"]["right"]["structuralGuard"].update(nativeFailureMarkerObserved=True)),
                 ("worker_open", lambda m: m["workerOwnership"].update(nativeClosed=False)))
        for name, edit in edits:
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="manufactured_timeout_", dir=ops.ROOT) as directory:
                v1, v3, component, proof, path = timeout_fixture(Path(directory))
                manifest = ops.load(path); edit(manifest); save(path, manifest)
                with patch.object(ops, "V1", v1), patch.object(ops, "NUMERICAL_RUNTIME", v3):
                    with self.assertRaises(ValueError):
                        gate.timeout_prerequisites(component, proof)

    def test_incorrect_actual_terminal_exit_or_incomplete_prefix_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="manufactured_timeout_", dir=ops.ROOT) as directory:
            v1, v3, component, proof, _ = timeout_fixture(Path(directory))
            save(proof/"actual_retained_tool_terminal.json", {"exit_code": 0})
            with patch.object(ops, "V1", v1), patch.object(ops, "NUMERICAL_RUNTIME", v3):
                with self.assertRaisesRegex(ValueError, "exit-1"):
                    gate.timeout_prerequisites(component, proof)

    def test_family_requires_separate_actual_closed_successful_960_interval_gate(self):
        with tempfile.TemporaryDirectory(prefix="manufactured_shortgate_", dir=ops.ROOT) as directory:
            root = Path(directory)
            campaign, component, proof = root/"runs/newgate", root/"component", root/"v3proof"
            case = campaign/"fresh_case"
            receipt = {"schema": gate.SCHEMA, "status": "completed", "actualDriverExitCode": 0,
                "ownershipReleased": True, "endedUtc": "closed", "sourceBindings": {},
                "operationalWallBudgetS": 7200., "componentPrerequisite": str(component),
                "proofPrerequisite": str(proof), "priorPhysicalStateResumed": False,
                "cases": [{"label": "coupled320_three_cycles_fresh_7200s",
                           "result": {"status": "completed", "output": str(case)}}]}
            save(campaign/"execution_receipt.json", receipt)
            save(campaign/"actual_retained_tool_terminal.json", {"exit_code": 0})
            manifest = {"status": "completed", "endedUtc": "closed", "failure": None,
                "metrics": {"acceptedPhysicalIntervals": 960, "acceptedRecordedFrames": 961,
                            "completeRequestedExecutedHorizon": True},
                "resolvedConfig": {"steps_per_cycle": 320, "cycle_count": 3, "wall_budget_s": 3600.},
                "effectiveOperationalWallBudgetS": 7200., "operationalWallBudgetOverrideS": 7200.,
                "numericalCouplingPolicySha256": ops.POLICY_SHA256, "workerOwnership": closed_worker()}
            save(case/"run_manifest.json", manifest)
            with patch.object(ops, "ROOT", root):
                info, _ = gate.completed_short_gate(campaign, component, proof)
                self.assertEqual(info["acceptedPhysicalIntervals"], 960)
                manifest["metrics"]["acceptedPhysicalIntervals"] = 933
                save(case/"run_manifest.json", manifest)
                with self.assertRaises(ValueError):
                    gate.completed_short_gate(campaign, component, proof)


if __name__ == "__main__":
    unittest.main(verbosity=2)
