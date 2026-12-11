"""Fresh conditional 640 x 12 elastic-velocity diagnostic, with no auto-admission.

Uses the exact frozen candidate backend; no numerical solver is copied or edited.
Dry plans require the actually closed three-cycle gate and root's bound review.
Only --launch starts one owned native command. No simulation runs on import.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import traceback
import uuid

ROOT = Path(__file__).resolve().parent
CPL = ROOT.parent
ORIGINAL_ROOT = CPL / "elastic_velocity_v1"
FROZEN_BACKEND = ORIGINAL_ROOT / "coupled_backend_elastic.py"
FROZEN_DRIVER = ORIGINAL_ROOT / "run_candidate.py"
FROZEN_READINESS = ORIGINAL_ROOT / "source_readiness.json"
FROZEN_BACKEND_SHA = "a8fd6d9527411bbf744e14a39bedfff18be493325e9e5853b62de13314bcbed9"
FROZEN_DRIVER_SHA = "41532e84b0c81f459a135bb45d6987be6212ad0f789eae3bc7b1e0c01f2e41f2"
FROZEN_READINESS_SHA = "3a2ec8f963740911e501231a978495d21429026ee1fde37c8d14ad6fb91b95ae"
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("_frozen_elastic_velocity_admission", FROZEN_DRIVER)
frozen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = frozen
_spec.loader.exec_module(frozen)

SCHEMA = "elastic-velocity-owned-long-experiment-v1"
STEPS_PER_CYCLE, CYCLES = 640, 12
INTERVALS, FRAMES, QUARTER_ROWS = 7680, 7681, 30721
WALL_BUDGET_S = 86400.
RESOURCE_MINIMUM = {"availablePhysicalGiB": 8., "commitHeadroomGiB": 6., "DfreeGiB": 50.}
LOCKS = (*frozen.LOCKS, ROOT / ".native_long.lock")
FOREIGN_LOCKS = frozen.FOREIGN_LOCKS


def write(path, value):
    frozen.write(path, value)


def resource_admission(snapshot=None):
    snapshot = frozen.resources() if snapshot is None else dict(snapshot)
    for key, limit in RESOURCE_MINIMUM.items():
        value = snapshot.get(key)
        if not isinstance(value, (int, float)) or not math.isfinite(value) or value < limit:
            raise RuntimeError("Long diagnostic resource admission failed: " + json.dumps(snapshot))
    return snapshot


def verify_frozen_sources():
    expected = {FROZEN_BACKEND: FROZEN_BACKEND_SHA, FROZEN_DRIVER: FROZEN_DRIVER_SHA,
                FROZEN_READINESS: FROZEN_READINESS_SHA}
    for path, sha256 in expected.items():
        if frozen.sha(path) != sha256:
            raise ValueError("Frozen elastic-velocity candidate changed: " + str(path))
    frozen.verify_bindings(frozen.load(FROZEN_READINESS)["sourceBindings"])


def gate_prerequisites(gate_path, review_path):
    """Only genuinely closed native evidence and a review can admit this horizon."""
    gate_path, review_path = Path(gate_path).resolve(), Path(review_path).resolve()
    if not gate_path.is_relative_to(ORIGINAL_ROOT / "runs"):
        raise ValueError("Require the actual three-cycle candidate campaign under the original runtime.")
    receipt, sources = frozen.closed_campaign(gate_path, frozen.SCHEMA)
    entries = receipt.get("cases", [])
    if (receipt.get("stage") != "gate" or receipt.get("nativeLaunched") is not True
            or Path(receipt.get("output", "")).resolve() != gate_path or len(entries) != 1
            or entries[0].get("result", {}).get("status") != "completed"):
        raise ValueError("Require the actual sole fresh completed three-cycle gate, not a prefix or retry.")
    destination = Path(entries[0]["result"]["output"]).resolve()
    if destination.parent != gate_path:
        raise ValueError("Gate case output escaped its actual campaign.")
    manifest, extra = frozen.closed_case(destination, "native-elastic-velocity-coupled-v1")
    metrics, cfg = manifest["metrics"], manifest["resolvedConfig"]
    if (cfg.get("steps_per_cycle") != 640 or cfg.get("cycle_count") != 3
            or cfg.get("num_intervals") != 1920 or cfg.get("num_frames") != 1921
            or manifest.get("requestedFullResearchIntervals") != 1920
            or manifest.get("requestedExecutedIntervals") != 1920
            or manifest.get("explicitLimitedPrefix") is not False
            or metrics.get("acceptedPhysicalIntervals") != 1920
            or metrics.get("acceptedRecordedFrames") != 1921
            or metrics.get("acceptedRecordedNativeQuarterRows") != 7681
            or metrics.get("completeRequestedExecutedHorizon") is not True
            or metrics.get("completeFullResearchHorizon") is not True):
        raise ValueError("Actual three-cycle native horizons/counts are incomplete.")
    if (manifest.get("fourQuarterCheckpointReplayIndicesRequested") != [0, 320]
            or metrics.get("successfulFourQuarterReplayProbeIndices") != [0, 320]
            or manifest.get("elasticRateReplayEndpointsRequested") != [1, 2, 1280, 1281]
            or metrics.get("successfulElasticRateReplayEndpoints") != [1, 2, 1280, 1281]
            or manifest.get("numericalCouplingPolicySha256") != frozen.POLICY_SHA256):
        raise ValueError("The actual gate's native checkpoint/rate-replay/policy evidence is incomplete.")
    txn = metrics.get("aerodynamicTransactionDiagnostics", {})
    if (txn.get("state") != "accepted" or txn.get("acceptedStep") != 1920
            or txn.get("acceptedPointCaptureCount") != 1921 or txn.get("acceptedGammaShiftCount") != 1921
            or txn.get("elasticVelocityAdapter", {}).get("acceptedMotionCommitCount") != 1921):
        raise ValueError("The gate did not commit native aerodynamic/motion history once per accepted frame.")
    review = frozen.load(review_path)
    if (review.get("schema") != "elastic-velocity-three-cycle-review-v1"
            or review.get("scientificReviewCompleted") is not True
            or review.get("admitFreshTwelveCycleDiagnostic") is not True
            or Path(review.get("gateCampaign", "")).resolve() != gate_path
            or review.get("gateExecutionReceiptSha256") != frozen.sha(gate_path / "execution_receipt.json")):
        raise ValueError("Root's explicit review does not admit this exact closed three-cycle gate.")
    sources.update(extra)
    sources[str(review_path)] = frozen.binding(review_path)
    return {"gateCampaign": str(gate_path), "gateCase": str(destination), "scientificReviewReceipt": str(review_path),
            "closedGateDoesNotEstablishStability": True}, sources


def source_bindings(extra=None, include_readiness=True):
    verify_frozen_sources()
    # This verifies the entire existing donor/runtime closure without copying it.
    sources = frozen.source_bindings(extra or {})
    paths = [*sorted(ROOT.glob("*.py")), ROOT / "source_copy_receipt.json"]
    if include_readiness:
        paths.append(ROOT / "source_readiness.json")
    sources.update({str(p.resolve()): frozen.binding(p) for p in paths})
    frozen.verify_bindings(sources)
    return sources


def acquire(identity):
    owned = []
    try:
        for path in LOCKS:
            with path.open("x", encoding="utf-8") as stream:
                json.dump({"identity": identity, "pid": os.getpid(), "folder": str(ROOT),
                           "createdUtc": frozen.utc(), "purpose": "one fresh conditional 12-cycle elastic diagnostic"}, stream)
            owned.append(path)
        return owned
    except BaseException:
        release(owned, identity)
        raise


def release(paths, identity):
    frozen.release(paths, identity)


def fresh_paths():
    run_uuid, case_uuid = uuid.uuid4().hex, uuid.uuid4().hex
    identity = "elasticlong1_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + run_uuid
    campaign = ORIGINAL_ROOT / "runs" / ("l_" + run_uuid[:16])
    return identity, "elastic640long_"+case_uuid, campaign, campaign/("c_"+case_uuid[:16])


def fresh_environment(identity, destination, bindings):
    path = Path("D:/RIE_elastic_long_v1") / ("e_"+uuid.uuid4().hex[:12])
    path.mkdir(parents=True, exist_ok=False)
    for name in ("temp", "numba", "mpl"):
        (path/name).mkdir()
    env = dict(TEMP=str(path/"temp"), TMP=str(path/"temp"), NUMBA_CACHE_DIR=str(path/"numba"),
               MPLCONFIGDIR=str(path/"mpl"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONUNBUFFERED="1",
               NUMBA_NUM_THREADS="4", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    os.environ.update(env)
    write(path/"lease.json", {"identity": identity, "output": str(destination), "createdUtc": frozen.utc(),
          "sourceBindings": bindings, "environmentOverrides": env, "staleCacheReused": False})
    return env


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate-campaign", required=True, type=Path)
    parser.add_argument("--gate-review", required=True, type=Path)
    parser.add_argument("--launch", action="store_true")
    args = parser.parse_args(argv)
    prerequisite, extra = gate_prerequisites(args.gate_campaign, args.gate_review)
    bindings = source_bindings(extra)
    ready = frozen.load(ROOT/"source_readiness.json")
    if ready.get("readyForConditionalRootLongReview") is not True:
        raise ValueError("Independent source/mock operational readiness is missing.")
    frozen.verify_bindings(ready["sourceBindings"])
    existing = [str(p) for p in (*LOCKS, *FOREIGN_LOCKS) if p.exists()]
    plan = {"schema": SCHEMA, "stage": "long", "nativeLaunched": False, "sourceBindings": bindings,
        "prerequisites": prerequisite, "wrapperRuntimeRoot": str(ROOT), "nativeBackendRuntimeRoot": str(ORIGINAL_ROOT),
        "frozenBackendPath": str(FROZEN_BACKEND), "frozenBackendSha256": FROZEN_BACKEND_SHA,
        "existingOwnershipLocks": existing, "resourceSnapshot": frozen.resources(),
        "resourceAdmissionMinimumGiB": RESOURCE_MINIMUM, "stepsPerCycle": STEPS_PER_CYCLE, "cycles": CYCLES,
        "requestedExecutedIntervals": INTERVALS, "requestedAcceptedFrames": FRAMES,
        "requestedAcceptedQuarterRows": QUARTER_ROWS, "originalConfigurationWallBudgetS": 3600.,
        "effectiveOperationalWallBudgetS": WALL_BUDGET_S, "automaticFollowingStage": False,
        "numericalCouplingPolicySha256": frozen.POLICY_SHA256,
        "actualCommandArguments": list(sys.argv[1:] if argv is None else argv),
        "algorithmAccepted": False, "nativeFSIStabilityEstablished": False, "physicalValidationEstablished": False}
    if not args.launch:
        print(json.dumps(plan, indent=2))
        return 0
    if existing:
        raise RuntimeError("Native ownership exists; no concurrent or resumed long diagnostic is admitted.")
    admitted = resource_admission()
    backend = frozen.load_backend()
    identity, case_identity, output, destination = fresh_paths()
    backend.validate_generated_output_paths(destination)
    output.mkdir(parents=True, exist_ok=False)
    receipt = {**plan, "identity": identity, "output": str(output), "driverPid": os.getpid(),
               "status": "admitting", "startedUtc": frozen.utc(), "resourceAdmission": admitted, "cases": []}
    write(output/"execution_receipt.json", receipt)
    owned, safe, code = [], True, 1
    try:
        owned = acquire(identity)
        frozen.verify_bindings(bindings)
        environment = fresh_environment(identity+"/"+case_identity, destination, bindings)
        receipt.update(status="running", nativeLaunched=True, environmentOverrides=environment)
        write(output/"execution_receipt.json", receipt)
        print(json.dumps({"phase": "case_started", "identity": identity, "stage": "long", "output": str(destination),
                          "operationalWallBudgetS": WALL_BUDGET_S}), flush=True)
        with (output/"case.stdout.log").open("w", encoding="utf-8") as out, \
             (output/"case.stderr.log").open("w", encoding="utf-8") as err, redirect_stdout(out), redirect_stderr(err):
            result = backend.run(destination, steps_per_cycle=STEPS_PER_CYCLE, cycles=CYCLES, interval_limit=None,
                                 policy_path=frozen.V3/"coupling_policy.json", wall_budget_s=WALL_BUDGET_S)
        receipt["cases"].append({"label": "elastic640_twelve_cycles", "caseIdentity": case_identity,
                                 "environmentOverrides": environment, "result": result})
        frozen.verify_bindings(bindings)
        if result.get("status") != "completed":
            raise RuntimeError("Fresh twelve-cycle diagnostic failed; preserve actual evidence and stop.")
        receipt["status"], code = "completed", 0
    except Exception as exc:
        receipt.update(status="failed", failure={"type": type(exc).__name__, "message": str(exc),
                                                 "traceback": traceback.format_exc()})
    finally:
        # This exit guard also covers an unexpected backend exception before
        # return. The backend's own guards do not bind this external wrapper.
        try:
            frozen.verify_bindings(bindings)
        except Exception as exc:
            code = 1
            failure = {"type": "SourceChangedDuringExecution",
                "message": "Final original/wrapper source verification failed: " + str(exc),
                "verificationErrorType": type(exc).__name__, "priorFailure": receipt.get("failure")}
            receipt.update(status="failed", failure=failure, sourceBindingVerificationFailure=failure)
            write(output/"source_change_failure.json", failure)
        try:
            for path in output.glob("*/worker_ownership.json"):
                own = frozen.load(path)
                safe = safe and own.get("nativeClosed", False) and frozen.absent(own["containerName"])["confirmedAbsent"]
        except Exception as exc:
            safe = False
            receipt["ownershipClosureError"] = str(exc)
        if safe:
            release(owned, identity)
        else:
            code = 1
            failure = {"type": "NativeOwnershipClosureUnconfirmed",
                "message": "Owned worker closure is unconfirmed; only this command's fresh owned locks remain retained.",
                "priorFailure": receipt.get("failure")}
            receipt.update(status="failed", failure=failure)
            receipt["retainedOwnershipLocks"] = [str(p) for p in owned]
        receipt.update(endedUtc=frozen.utc(), actualDriverExitCode=code, ownershipReleased=safe,
                       resourcesAtExit=frozen.resources())
        write(output/"execution_receipt.json", receipt)
    print(json.dumps({"identity": identity, "status": receipt["status"], "actualDriverExitCode": code,
                      "ownershipReleased": safe, "output": str(output)}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
