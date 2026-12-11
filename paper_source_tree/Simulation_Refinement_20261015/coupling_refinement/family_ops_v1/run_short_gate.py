"""Fresh three-cycle host-wall retry only after the exact preserved V3 timeout.

No native launch at import. No V3 edits, state resume, new native kernels or
additional 641-frame proof. The root owns scientific inspection and one retained
--launch command, its actual exit observation and terminal receipt.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import json
from pathlib import Path
import os
import traceback
import uuid

import run_family as ops


SCHEMA = "host-operational-short-gate-after-exact-timeout-v1"
WALL_BUDGET_S = 7200.
TIMEOUT_MESSAGE = "Coupled experiment wall guard exceeded before new physical interval"


def _owned_worker_closed(manifest):
    worker = manifest.get("workerOwnership", {})
    if (worker.get("createdByThisFreshBackend") is not True
            or worker.get("nativeClosed") is not True
            or worker.get("actualDockerClientExitCode") != 0
            or worker.get("ownedContainerFinalCheck", {}).get("confirmedAbsent") is not True):
        raise ValueError("Preserved native worker closure is not confirmed.")


def timeout_prerequisites(component_path, proof_path):
    """Admit only the exact host-timeout case; never general native failures."""
    component_path, proof_path = Path(component_path).resolve(), Path(proof_path).resolve()
    if (not component_path.is_relative_to(ops.V1 / "runs")
            or not proof_path.is_relative_to(ops.NUMERICAL_RUNTIME / "runs")):
        raise ValueError("Require preserved v1 component and canonical V3 proof paths.")
    _, sources = ops._closed(component_path)
    for name, key, expected in (("aero_only_320", "completedNativeFrames", 3841),
                                 ("structure_full_drive_320", "acceptedNativeQuarterSteps", 15360)):
        manifest, bound = ops._child(component_path/name)
        if manifest.get(key) != expected:
            raise ValueError("Preserved full component horizon is incomplete.")
        sources.update(bound)
    receipt_path = proof_path/"execution_receipt.json"
    terminal_path = proof_path/"actual_retained_tool_terminal.json"
    receipt, terminal = ops.load(receipt_path), ops.load(terminal_path)
    if (receipt.get("schema") != "same-time-coupling-native-experiment-v3-canonical-clock"
            or receipt.get("stage") != "proof" or receipt.get("status") != "failed"
            or receipt.get("actualDriverExitCode") != 1 or receipt.get("ownershipReleased") is not True
            or not receipt.get("endedUtc") or terminal.get("exit_code") != 1
            or terminal.get("session_id") is not None):
        raise ValueError("Require actual ended V3 exit-1 timeout campaign and released ownership.")
    root_failure = receipt.get("failure", {})
    if (root_failure.get("type") != "RuntimeError" or root_failure.get("message") !=
            "Native gate failed: coupled320_three_cycles; preserved failure must be diagnosed before another controller/method change"):
        raise ValueError("V3 driver failed for another reason.")
    ops.verify_bindings(receipt["sourceBindings"])
    sources.update(receipt["sourceBindings"])
    sources.update({str(p): ops._binding(p) for p in (receipt_path, terminal_path)})
    cases = receipt.get("cases", [])
    if [c.get("label") for c in cases] != ["transaction_identity_641", "coupled320_prefix7", "coupled320_three_cycles"]:
        raise ValueError("V3 source/transaction/prefix gates are missing or reordered.")
    gates = {}
    for case in cases:
        path = Path(case["result"]["output"]).resolve()
        if not path.is_relative_to(proof_path):
            raise ValueError("V3 case escaped the preserved campaign.")
        label = case["label"]
        if label != "coupled320_three_cycles":
            manifest, bound = ops._child(path)
            if case["result"].get("status") != "completed":
                raise ValueError("A completed V3 native implementation gate was not preserved.")
            if label == "transaction_identity_641":
                if (manifest.get("exactAcceptedReferenceFrames") != 642
                        or manifest.get("nativeEquivalenceEstablishedForThisPrefix") is not True
                        or {x.get("endpoint") for x in manifest.get("repeatedTrialChecks", []) if x.get("passed")} != {1,2,3,640,641}):
                    raise ValueError("V3 native transaction identity/A-B-A/wake-wrap gates are incomplete.")
            else:
                metrics = manifest["metrics"]
                if (metrics.get("acceptedPhysicalIntervals") != 6 or metrics.get("acceptedRecordedFrames") != 7
                        or metrics.get("completeRequestedExecutedHorizon") is not True):
                    raise ValueError("V3 native short prefix is incomplete.")
                _owned_worker_closed(manifest)
        else:
            manifest_path = path/"run_manifest.json"
            manifest = ops.load(manifest_path)
            ops.verify_bindings(manifest["sourceBindings"])
            bound = {**manifest["sourceBindings"], str(manifest_path): ops._binding(manifest_path)}
            failure, metrics, cfg = manifest.get("failure", {}), manifest["metrics"], manifest["resolvedConfig"]
            if (case["result"].get("status") != "failed" or manifest.get("status") != "failed"
                    or failure.get("type") != "TimeoutError" or failure.get("message") != TIMEOUT_MESSAGE
                    or failure.get("attachedFailureEvidence") is not None):
                raise ValueError("Only the exact pure host wall guard timeout permits this operational retry.")
            if (metrics.get("acceptedPhysicalIntervals") != 933 or metrics.get("acceptedRecordedFrames") != 934
                    or metrics.get("requestedExecutedIntervals") != 960
                    or metrics.get("maximumAcceptedEndpointCouplingIterations") != 4
                    or cfg.get("steps_per_cycle") != 320 or cfg.get("cycle_count") != 3
                    or cfg.get("wall_budget_s") != 3600.):
                raise ValueError("Timeout evidence differs from the independently identified V3 gate.")
            last = failure.get("lastControllerResult", {})
            if (last.get("diagnostics", {}).get("converged") is not True or last.get("iterations") != 4
                    or last.get("finalTrial", {}).get("completed") is not True
                    or last.get("raw", {}).get("step") != 933):
                raise ValueError("The last returned endpoint was not a completed converged trial.")
            for side in ("left", "right"):
                state = last["nativeStates"][side]
                guard = state.get("structuralGuard", {})
                if (state.get("step") != 3732 or guard.get("nativeStepReturned") is not True
                        or guard.get("finiteArraysPassed") is not True or guard.get("nativeFailureMarkerObserved") is not False):
                    raise ValueError("Timeout followed an unqualified or failed native endpoint.")
            _owned_worker_closed(manifest)
        sources.update(bound)
        gates[label] = {"output": str(path), "manifestSha256": ops.sha(path/"run_manifest.json"),
                        "status": manifest["status"], "elapsedWallS": manifest.get("elapsedWallS")}
    return {"componentCampaign": str(component_path), "proofCampaign": str(proof_path),
            "proofCases": gates, "originalV3ProofRemainsFailed": True,
            "operationalRetryBasis": "Exact host TimeoutError only; native transaction/prefix completed, final returned endpoint converged and worker closed",
            "priorPhysicalStateResumed": False, "additional641FrameProofScheduled": False,
            "boundReceiptAndCaseManifests": sources}, sources


def completed_short_gate(short_gate_path, component_path, proof_path):
    path = Path(short_gate_path).resolve()
    if not path.is_relative_to(ops.ROOT/"runs"):
        raise ValueError("Replacement short gate must be a fresh independent operations run.")
    receipt, sources = ops._closed(path)
    if (receipt.get("schema") != SCHEMA or receipt.get("operationalWallBudgetS") != WALL_BUDGET_S
            or Path(receipt["componentPrerequisite"]).resolve() != Path(component_path).resolve()
            or Path(receipt["proofPrerequisite"]).resolve() != Path(proof_path).resolve()
            or receipt.get("priorPhysicalStateResumed") is not False):
        raise ValueError("Replacement gate has another source, budget or continuation scope.")
    cases = receipt.get("cases", [])
    if len(cases) != 1 or cases[0].get("label") != "coupled320_three_cycles_fresh_7200s":
        raise ValueError("Replacement gate must contain exactly one fresh three-cycle case.")
    case = cases[0]
    destination = Path(case["result"]["output"]).resolve()
    if not destination.is_relative_to(path) or case["result"].get("status") != "completed":
        raise ValueError("Replacement native gate did not complete within its fresh campaign.")
    manifest, bound = ops._child(destination)
    metrics, cfg = manifest["metrics"], manifest["resolvedConfig"]
    if (metrics.get("acceptedPhysicalIntervals") != 960 or metrics.get("acceptedRecordedFrames") != 961
            or metrics.get("completeRequestedExecutedHorizon") is not True
            or cfg.get("steps_per_cycle") != 320 or cfg.get("cycle_count") != 3
            or cfg.get("wall_budget_s") != 3600. or manifest.get("effectiveOperationalWallBudgetS") != WALL_BUDGET_S
            or manifest.get("operationalWallBudgetOverrideS") != WALL_BUDGET_S
            or manifest.get("numericalCouplingPolicySha256") != ops.POLICY_SHA256):
        raise ValueError("Replacement three-cycle native horizon/budget/policy evidence differs.")
    _owned_worker_closed(manifest)
    sources.update(bound)
    return {"campaign": str(path), "caseOutput": str(destination), "manifestSha256": ops.sha(destination/"run_manifest.json"),
            "operationalWallBudgetS": WALL_BUDGET_S, "acceptedPhysicalIntervals": 960,
            "originalV3TimeoutResultRewritten": False}, sources


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component-sequence", required=True, type=Path)
    parser.add_argument("--proof-campaign", required=True, type=Path)
    parser.add_argument("--wall-budget-s", type=ops.positive_seconds, default=WALL_BUDGET_S)
    parser.add_argument("--launch", action="store_true")
    args = parser.parse_args(argv)
    if args.wall_budget_s != WALL_BUDGET_S:
        raise ValueError("This separately declared short gate uses exactly a 7200-second operational limit.")
    existing = [str(p) for p in (*ops.LOCKS, *ops.READ_ONLY_FOREIGN_LOCKS) if p.exists()]
    plan = {"schema": SCHEMA, "nativeLaunched": False,
            "componentPrerequisite": str(args.component_sequence.resolve()),
            "proofPrerequisite": str(args.proof_campaign.resolve()), "operationalWallBudgetS": WALL_BUDGET_S,
            "originalConfigurationWallBudgetS": 3600., "stepsPerCycle": 320, "cycles": 3,
            "requestedPhysicalIntervals": 960, "priorPhysicalStateResumed": False,
            "additional641FrameProofScheduled": False, "existingOwnershipLocks": existing,
            "resourceSnapshot": ops.resources()}
    if not args.launch:
        print(json.dumps(plan, indent=2)); return 0
    prerequisite_info, prerequisite_sources = timeout_prerequisites(args.component_sequence, args.proof_campaign)
    bindings = ops.source_bindings(prerequisite_sources)
    if existing:
        raise RuntimeError("Native ownership exists; no overlap or resume of the stopped state.")
    plan.update(prerequisites=prerequisite_info, sourceBindings=bindings, resourceAdmission=ops.admit())
    run_uuid = uuid.uuid4().hex
    identity = "shortgateops1_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"_"+run_uuid
    output = ops.ROOT/"runs"/("s_"+run_uuid[:16])
    output.mkdir(parents=True, exist_ok=False)
    receipt = {**plan, "identity": identity, "output": str(output), "status": "admitting",
               "startedUtc": ops.utc(), "driverPid": os.getpid(), "cases": []}
    ops.write(output/"execution_receipt.json", receipt)
    owned, safe, code = [], True, 1
    try:
        owned = ops.acquire(identity, purpose="fresh three-cycle gate after exact preserved host-wall timeout")
        receipt.update(nativeLaunched=True, status="running"); ops.write(output/"execution_receipt.json", receipt)
        ops.verify_bindings(bindings)
        case_uuid = uuid.uuid4().hex
        case_identity = "coupled320_three_cycles_fresh_7200s_"+case_uuid
        destination = output/("g_"+case_uuid[:16])
        environment = ops.fresh_environment(identity, destination, bindings)
        backend = ops.load_backend()
        print(json.dumps({"phase": "fresh_short_gate_started", "identity": identity, "output": str(destination),
                          "operationalWallBudgetS": WALL_BUDGET_S}), flush=True)
        with (output/"case.stdout.log").open("w", encoding="utf-8") as out, \
                (output/"case.stderr.log").open("w", encoding="utf-8") as err, redirect_stdout(out), redirect_stderr(err):
            result = backend.run(destination, steps_per_cycle=320, cycles=3,
                                 policy_path=ops.NUMERICAL_RUNTIME/"coupling_policy.json", wall_budget_s=WALL_BUDGET_S)
        ops.verify_bindings(bindings)
        receipt["cases"].append({"label": "coupled320_three_cycles_fresh_7200s", "caseIdentity": case_identity,
                                  "environmentOverrides": environment,
                                  "operationalWallBudgetS": WALL_BUDGET_S, "result": result})
        ops.write(output/"execution_receipt.json", receipt)
        if result.get("status") != "completed":
            raise RuntimeError("Fresh extended-wall three-cycle gate failed; preserve and diagnose before the family.")
        receipt["status"], code = "completed", 0
    except Exception as exc:
        receipt.update(status="failed", failure={"type": type(exc).__name__, "message": str(exc),
                                                 "traceback": traceback.format_exc()})
    finally:
        try:
            for worker in output.glob("*/worker_ownership.json"):
                own = ops.load(worker)
                safe = safe and own.get("nativeClosed", False) and ops.absent(own["containerName"])["confirmedAbsent"]
        except Exception as exc:
            safe = False; receipt["ownershipClosureError"] = str(exc)
        if safe: ops.release(owned, identity)
        else: receipt["retainedOwnershipLocks"] = [str(p) for p in owned]
        if not safe: code, receipt["status"] = 1, "failed"
        receipt.update(endedUtc=ops.utc(), actualDriverExitCode=code, ownershipReleased=safe,
                       resourcesAtExit=ops.resources(), algorithmAccepted=False)
        ops.write(output/"execution_receipt.json", receipt)
    print(json.dumps({"identity": identity, "status": receipt["status"], "actualDriverExitCode": code,
                      "ownershipReleased": safe, "output": str(output)}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
