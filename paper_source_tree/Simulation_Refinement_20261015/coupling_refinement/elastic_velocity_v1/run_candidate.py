"""One fresh elastic-velocity prefix OR a separately reviewed three-cycle gate.

Import and dry plans never launch native engines. Root retains the actual command
and records its terminal exit. No automatic next-stage admission or result reuse.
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
V3 = CPL / "v3"
V1 = CPL / "v1"
OPS = CPL / "family_ops_v1"
COMPONENTS = CPL / "components640_v1"
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(V1), str(V3 / "coupling_controller")]
from common import (V4, LOCKS as COMPONENT_LOCKS, admit, resources, sha, load,
                    write as common_write, utc, verify_bindings, absent)
from implicit_interval import json_ready, POLICY_SHA256

SCHEMA = "elastic-velocity-owned-experiment-v1"
LOCKS = (*COMPONENT_LOCKS, ROOT / ".native_candidate.lock")
FOREIGN_LOCKS = (V3 / ".native_experiment.lock", OPS / ".native_family.lock",
                 COMPONENTS / ".native_sequence.lock")
PREFIX_INTERVALS = 32
STEPS_PER_CYCLE = 640
CYCLES = 3


def write(path, value):
    common_write(path, json_ready(value))


def binding(path):
    path = Path(path).resolve()
    return {"sha256": sha(path), "bytes": path.stat().st_size}


def positive_seconds(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("Explicit finite positive host wall budget required.")
    return value


def closed_campaign(path, expected_schema):
    path = Path(path).resolve()
    receipt_path = path / "execution_receipt.json"
    terminal_path = path / "actual_retained_tool_terminal.json"
    receipt, terminal = load(receipt_path), load(terminal_path)
    if (receipt.get("schema") != expected_schema or receipt.get("status") != "completed"
            or receipt.get("actualDriverExitCode") != 0 or receipt.get("ownershipReleased") is not True
            or not receipt.get("endedUtc") or terminal.get("exit_code") != 0
            or terminal.get("session_id") is not None):
        raise ValueError("Require actually exited-0, closed and ownership-released prerequisite: " + str(path))
    verify_bindings(receipt["sourceBindings"])
    sources = {**receipt["sourceBindings"], str(receipt_path): binding(receipt_path), str(terminal_path): binding(terminal_path)}
    return receipt, sources


def closed_case(path, schema=None):
    path = Path(path).resolve()
    manifest_path = path / "run_manifest.json"
    manifest = load(manifest_path)
    if (manifest.get("status") != "completed" or manifest.get("failure") is not None
            or not manifest.get("endedUtc") or schema is not None and manifest.get("schema") != schema):
        raise ValueError("Prerequisite native case is incomplete: " + str(path))
    source = manifest.get("sourceBindings", {})
    source = source.get("files", source)
    verify_bindings(source)
    worker = manifest.get("workerOwnership", manifest.get("ownership", {}))
    if manifest.get("schema") == "true-aero-only-component640-v1":
        return manifest, {**source, str(manifest_path): binding(manifest_path)}
    if not worker:
        worker = load(path / "worker_ownership.json")
    if (worker.get("nativeClosed") is not True or worker.get("actualDockerClientExitCode") != 0
            or worker.get("ownedContainerFinalCheck", {}).get("confirmedAbsent") is not True):
        raise ValueError("Native worker exit-0 and absence are not both recorded: " + str(path))
    return manifest, {**source, str(manifest_path): binding(manifest_path)}


def prerequisites(family_path, components_path):
    family_path, components_path = Path(family_path).resolve(), Path(components_path).resolve()
    if not family_path.is_relative_to(OPS / "runs") or not components_path.is_relative_to(COMPONENTS / "runs"):
        raise ValueError("Use the preserved closed family and fresh component640 campaigns on D:.")
    family, sources = closed_campaign(family_path, "host-operational-twelve-cycle-family-v1")
    if [x.get("label") for x in family.get("cases", [])] != [f"coupled{n}_twelve_cycles" for n in (160, 320, 640)]:
        raise ValueError("Closed baseline family is incomplete or reordered.")
    for entry, n in zip(family["cases"], (160, 320, 640)):
        destination = Path(entry["result"]["output"]).resolve()
        if not destination.is_relative_to(family_path):
            raise ValueError("Baseline case escaped its closed campaign.")
        manifest, extra = closed_case(destination)
        if (manifest["resolvedConfig"]["steps_per_cycle"] != n
                or manifest["resolvedConfig"]["cycle_count"] != 12
                or manifest["metrics"]["acceptedPhysicalIntervals"] != n*12):
            raise ValueError("Baseline family native horizon differs.")
        sources.update(extra)
    components, extra = closed_campaign(components_path, "components640-sequence-v1")
    sources.update(extra)
    entries = components.get("components", [])
    if [x.get("component") for x in entries] != ["aero_only", "structure_full_drive"]:
        raise ValueError("Fresh matched component640 sequence is incomplete.")
    for entry in entries:
        destination = Path(entry["output"]).resolve()
        if not destination.is_relative_to(components_path):
            raise ValueError("Component case escaped its closed campaign.")
        manifest, extra = closed_case(destination)
        key, expected = (("completedNativeFrames", 7681) if entry["component"] == "aero_only"
                         else ("acceptedNativeQuarterSteps", 30720))
        if manifest.get(key) != expected or entry.get("status") != "completed":
            raise ValueError("Fresh matched component640 horizon is incomplete.")
        sources.update(extra)
    return {"closedBaselineFamily": str(family_path), "closedFreshComponent640": str(components_path),
            "completionDoesNotEstablishStabilityOrPhysicalValidation": True}, sources


def prefix_prerequisite(path, review_path):
    path = Path(path).resolve()
    if not path.is_relative_to(ROOT / "runs"):
        raise ValueError("The candidate prefix must be a fresh local candidate campaign.")
    receipt, sources = closed_campaign(path, SCHEMA)
    if receipt.get("stage") != "prefix" or len(receipt.get("cases", [])) != 1:
        raise ValueError("Require the actual standalone candidate prefix campaign.")
    destination = Path(receipt["cases"][0]["result"]["output"]).resolve()
    if not destination.is_relative_to(path):
        raise ValueError("Candidate prefix case escaped its campaign.")
    case, extra = closed_case(destination, "native-elastic-velocity-coupled-v1")
    m = case["metrics"]
    if (case["resolvedConfig"].get("steps_per_cycle") != STEPS_PER_CYCLE
            or case["resolvedConfig"].get("cycle_count") != CYCLES
            or m.get("requestedFullResearchIntervals") != STEPS_PER_CYCLE*CYCLES
            or m.get("acceptedPhysicalIntervals") != PREFIX_INTERVALS or m.get("acceptedRecordedFrames") != PREFIX_INTERVALS+1
            or m.get("acceptedRecordedNativeQuarterRows") != 4*PREFIX_INTERVALS+1
            or m.get("completeRequestedExecutedHorizon") is not True
            or m.get("successfulFourQuarterReplayProbeIndices") != [0]
            or m.get("successfulElasticRateReplayEndpoints") != [1, 2]
            or case.get("numericalCouplingPolicySha256") != POLICY_SHA256):
        raise ValueError("Fresh prefix clocks/counts/replay/policy do not satisfy implementation admission.")
    sources.update(extra)
    review_path = Path(review_path).resolve()
    review = load(review_path)
    if (review.get("schema") != "elastic-velocity-prefix-review-v1"
            or review.get("scientificReviewCompleted") is not True
            or review.get("admitFreshThreeCycleGate") is not True
            or Path(review.get("prefixCampaign", "")).resolve() != path
            or review.get("prefixExecutionReceiptSha256") != sha(path / "execution_receipt.json")):
        raise ValueError("Root's explicit scientific prefix review does not bind this actual closed prefix.")
    sources[str(review_path)] = binding(review_path)
    return {"campaign": str(path), "reviewReceipt": str(review_path)}, sources


def source_bindings(extra=None, include_readiness=True):
    paths = [*sorted(ROOT.glob("*.py")), ROOT / "source_copy_receipt.json", V3 / "coupled_backend.py",
             V3 / "coupling_policy.json", V3 / "source_readiness.json", V1 / "common.py",
             OPS / "coupled_backend_ops.py", V4 / "branch_manifest.json", V4 / "01_sources/donor_native/snapshot_manifest.json",
             V4 / "03_cases/configs/bdf2_time_320_12cycles_bounded.json"]
    for component in ("transactional_aero", "structural_interface", "coupling_controller"):
        paths.extend(sorted((V3 / component).glob("*.py")))
    paths.extend(sorted((V1 / "structure_component").glob("*.py")))
    if include_readiness:
        paths.append(ROOT / "source_readiness.json")
    sources = {str(path.resolve()): binding(path) for path in paths}
    if sha(V3 / "coupling_policy.json") != POLICY_SHA256:
        raise ValueError("Frozen numerical coupling policy changed.")
    copied = load(ROOT / "source_copy_receipt.json")
    if sha(OPS / "coupled_backend_ops.py") != copied["sourceSha256"]:
        raise ValueError("The preserved copied host backend changed.")
    if sha(V4 / "branch_manifest.json") != "41243d6acf2ad36a1dcf907a54e9efe5d5930008eb10187ad86d921e09bdf017":
        raise ValueError("Frozen V4 branch changed.")
    for relative, item in load(V4 / "branch_manifest.json")["runtimeSourceBindings"].items():
        path = (V4 / relative).resolve()
        if not path.is_relative_to(V4) or sha(path) != item["sha256"]:
            raise ValueError("Frozen runtime source changed: " + relative)
        sources[str(path)] = binding(path)
    donor = V4 / "01_sources/donor_native"
    for item in load(donor / "snapshot_manifest.json")["rows"]:
        path = (donor / item["path"]).resolve()
        if not path.is_relative_to(donor) or sha(path) != item["sha256"]:
            raise ValueError("Frozen donor source changed: " + item["path"])
        sources[str(path)] = binding(path)
    sources.update(extra or {})
    verify_bindings(sources)
    return sources


def acquire(identity):
    owned = []
    try:
        for path in LOCKS:
            with path.open("x", encoding="utf-8") as stream:
                json.dump({"identity": identity, "pid": os.getpid(), "folder": str(ROOT),
                           "createdUtc": utc(), "purpose": "fresh isolated elastic-velocity candidate stage"}, stream)
            owned.append(path)
        return owned
    except BaseException:
        release(owned, identity)
        raise


def release(paths, identity):
    for path in reversed(paths):
        if path.exists() and load(path).get("identity") == identity:
            path.unlink()


def fresh_environment(identity, destination, sources):
    path = Path("D:/RIE_elastic_velocity_v1") / ("e_" + uuid.uuid4().hex[:12])
    path.mkdir(parents=True, exist_ok=False)
    for name in ("temp", "numba", "mpl"):
        (path / name).mkdir()
    env = dict(TEMP=str(path/"temp"), TMP=str(path/"temp"), NUMBA_CACHE_DIR=str(path/"numba"),
               MPLCONFIGDIR=str(path/"mpl"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONUNBUFFERED="1",
               NUMBA_NUM_THREADS="4", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    os.environ.update(env)
    write(path / "lease.json", {"identity": identity, "output": str(destination), "sourceBindings": sources,
          "createdUtc": utc(), "environmentOverrides": env, "staleCacheReused": False})
    return env


def load_backend():
    spec = importlib.util.spec_from_file_location("fresh_elastic_velocity_backend", ROOT / "coupled_backend_elastic.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    expected = {"elastic_interface": ROOT/"elastic_interface.py", "elastic_aero": ROOT/"elastic_aero.py",
        "fixed_rig_interface": V3/"structural_interface/fixed_rig_interface.py",
        "transactional_aero": V3/"transactional_aero/transactional_aero.py",
        "implicit_interval": V3/"coupling_controller/implicit_interval.py",
        "guarded_session": V1/"structure_component/guarded_session.py"}
    for name, path in expected.items():
        if Path(sys.modules[name].__file__).resolve() != path.resolve():
            raise ValueError("Actual numerical import escaped the declared candidate/frozen source: " + name)
    return module


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("prefix", "gate"))
    parser.add_argument("--closed-family-campaign", required=True, type=Path)
    parser.add_argument("--closed-component-campaign", required=True, type=Path)
    parser.add_argument("--wall-budget-s", required=True, type=positive_seconds)
    parser.add_argument("--prefix-campaign", type=Path)
    parser.add_argument("--prefix-review", type=Path)
    parser.add_argument("--launch", action="store_true")
    args = parser.parse_args(argv)
    if args.stage == "gate" and (args.prefix_campaign is None or args.prefix_review is None):
        parser.error("A separately fresh gate requires --prefix-campaign and --prefix-review after actual prefix inspection.")
    if args.stage == "prefix" and (args.prefix_campaign is not None or args.prefix_review is not None):
        parser.error("Prefix admission does not consume or resume an earlier prefix.")
    info, prerequisite_sources = prerequisites(args.closed_family_campaign, args.closed_component_campaign)
    if args.stage == "gate":
        info["reviewedPrefix"], extra = prefix_prerequisite(args.prefix_campaign, args.prefix_review)
        prerequisite_sources.update(extra)
    sources = source_bindings(prerequisite_sources)
    readiness = load(ROOT / "source_readiness.json")
    if readiness.get("readyForRootNativePrefixReview") is not True or readiness.get("nativeCandidateExecuted") is not False:
        raise ValueError("Source-only candidate readiness is missing.")
    verify_bindings(readiness["sourceBindings"])
    existing = [str(p) for p in (*LOCKS, *FOREIGN_LOCKS) if p.exists()]
    count = PREFIX_INTERVALS if args.stage == "prefix" else STEPS_PER_CYCLE*CYCLES
    plan = {"schema": SCHEMA, "stage": args.stage, "nativeLaunched": False, "sourceBindings": sources,
            "prerequisites": info, "existingOwnershipLocks": existing, "resourceSnapshot": resources(),
            "stepsPerCycle": STEPS_PER_CYCLE, "cycles": CYCLES, "requestedExecutedIntervals": count,
            "requestedAcceptedFrames": count+1, "requestedAcceptedQuarterRows": 4*count+1,
            "originalConfigurationWallBudgetS": 3600., "effectiveOperationalWallBudgetS": args.wall_budget_s,
            "numericalCouplingPolicySha256": POLICY_SHA256, "automaticFollowingStage": False,
            "actualCommandArguments": list(sys.argv[1:] if argv is None else argv),
            "algorithmAccepted": False, "physicalValidationEstablished": False}
    if not args.launch:
        print(json.dumps(plan, indent=2))
        return 0
    if existing:
        raise RuntimeError("Native ownership exists; overlapping or resumed candidate execution is forbidden.")
    admitted = admit()
    run_uuid, case_uuid = uuid.uuid4().hex, uuid.uuid4().hex
    identity = "elasticvel1_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + run_uuid
    output = ROOT / "runs" / ("p_" if args.stage == "prefix" else "g_")
    output = output.with_name(output.name + run_uuid[:16])
    destination = output / ("c_" + case_uuid[:16])
    backend = load_backend()
    backend.validate_generated_output_paths(destination)
    output.mkdir(parents=True, exist_ok=False)
    receipt = {**plan, "identity": identity, "output": str(output), "driverPid": os.getpid(),
               "status": "admitting", "startedUtc": utc(), "resourceAdmission": admitted, "cases": []}
    write(output / "execution_receipt.json", receipt)
    owned, safe, code = [], True, 1
    try:
        owned = acquire(identity)
        verify_bindings(sources)
        environment = fresh_environment(identity+"/"+case_uuid, destination, sources)
        receipt.update(status="running", nativeLaunched=True, environmentOverrides=environment)
        write(output / "execution_receipt.json", receipt)
        print(json.dumps({"phase": "case_started", "identity": identity, "stage": args.stage,
                          "output": str(destination), "operationalWallBudgetS": args.wall_budget_s}), flush=True)
        with (output / "case.stdout.log").open("w", encoding="utf-8") as out, \
             (output / "case.stderr.log").open("w", encoding="utf-8") as err, redirect_stdout(out), redirect_stderr(err):
            result = backend.run(destination, steps_per_cycle=STEPS_PER_CYCLE, cycles=CYCLES,
                interval_limit=PREFIX_INTERVALS if args.stage == "prefix" else None,
                policy_path=V3 / "coupling_policy.json", wall_budget_s=args.wall_budget_s)
        receipt["cases"].append({"label": "elastic640_"+args.stage, "caseIdentity": "elastic640_"+case_uuid,
                                 "environmentOverrides": environment, "result": result})
        verify_bindings(sources)
        if result.get("status") != "completed":
            raise RuntimeError("Candidate stage failed; preserve and diagnose actual evidence before any new stage.")
        receipt["status"], code = "completed", 0
    except Exception as exc:
        receipt.update(status="failed", failure={"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()})
    finally:
        try:
            for path in output.glob("*/worker_ownership.json"):
                own = load(path)
                safe = safe and own.get("nativeClosed", False) and absent(own["containerName"])["confirmedAbsent"]
        except Exception as exc:
            safe = False
            receipt["ownershipClosureError"] = str(exc)
        if safe:
            release(owned, identity)
        else:
            receipt["retainedOwnershipLocks"] = [str(p) for p in owned]
        receipt.update(endedUtc=utc(), actualDriverExitCode=code, ownershipReleased=safe, resourcesAtExit=resources())
        write(output / "execution_receipt.json", receipt)
    print(json.dumps({"identity": identity, "status": receipt["status"], "actualDriverExitCode": code,
                      "ownershipReleased": safe, "output": str(output)}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
