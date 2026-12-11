"""Serialized 160/320/640 twelve-cycle family with explicit host wall budgets.

No native execution occurs without --launch, closed component/V3 proof command
receipts, exact prerequisite/source bindings, resource admission and fresh
ownership. No numerical component or executed V3 source is copied or modified.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import gc
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import traceback
import uuid


ROOT = Path(__file__).resolve().parent
NUMERICAL_RUNTIME = ROOT.parent / "v3"
V1 = ROOT.parent / "v1"
sys.dont_write_bytecode = True
sys.path[:0] = [str(NUMERICAL_RUNTIME / name) for name in
               ("transactional_aero", "structural_interface", "coupling_controller")] + [str(V1)]
from common import (V4, LOCKS as COMPONENT_LOCKS, admit, resources, sha, load,
                    write as common_write, utc, verify_bindings, absent)
from implicit_interval import json_ready, POLICY_SHA256

LOCKS = (*COMPONENT_LOCKS, ROOT / ".native_family.lock")
READ_ONLY_FOREIGN_LOCKS = (NUMERICAL_RUNTIME / ".native_experiment.lock",)
FAMILY = (("coupled160_twelve_cycles", 160),
          ("coupled320_twelve_cycles", 320),
          ("coupled640_twelve_cycles", 640))


def write(path, value):
    return common_write(path, json_ready(value))


def positive_seconds(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("Wall budget must be finite and positive.")
    return number


def _binding(path):
    path = Path(path).resolve()
    return {"sha256": sha(path), "bytes": path.stat().st_size}


def _closed(path):
    path = Path(path).resolve()
    receipt_path, terminal_path = path / "execution_receipt.json", path / "actual_retained_tool_terminal.json"
    receipt, terminal = load(receipt_path), load(terminal_path)
    if (receipt.get("status") != "completed" or receipt.get("actualDriverExitCode") != 0
            or receipt.get("ownershipReleased") is not True or not receipt.get("endedUtc")):
        raise ValueError("Prerequisite campaign is not completed/closed with released ownership: " + str(path))
    if terminal.get("exit_code") != 0 or terminal.get("session_id") is not None:
        raise ValueError("Actual retained prerequisite command exit 0 has not been observed: " + str(path))
    verify_bindings(receipt["sourceBindings"])
    bindings = {str(p): _binding(p) for p in (receipt_path, terminal_path)}
    bindings.update(receipt["sourceBindings"])
    return receipt, bindings


def _child(path):
    manifest_path = Path(path) / "run_manifest.json"
    manifest = load(manifest_path)
    if manifest.get("status") != "completed" or manifest.get("failure") is not None or not manifest.get("endedUtc"):
        raise ValueError("Prerequisite native case is not completed: " + str(path))
    # Native component and coupled manifests use sourceBindings; the transaction
    # probe instead binds its frozen source closure via nativeSourceBinding.
    if "sourceBindings" in manifest:
        binding = manifest["sourceBindings"]
        if "files" in binding:
            verify_bindings(binding["files"])
            sources = binding["files"]
        else:
            verify_bindings(binding)
            sources = binding
    else:
        sources = {}
    sources = {**sources, str(manifest_path.resolve()): _binding(manifest_path)}
    return manifest, sources


def prerequisites(component_path, proof_path, short_gate_path=None):
    """Read only CLOSED evidence; rejected prerequisites never launch a native case."""
    if short_gate_path is not None:
        from run_short_gate import timeout_prerequisites, completed_short_gate
        info, source = timeout_prerequisites(component_path, proof_path)
        gate_info, gate_source = completed_short_gate(short_gate_path, component_path, proof_path)
        source.update(gate_source)
        info.update(replacementShortGate=gate_info, boundReceiptAndCaseManifests=source)
        return info, source
    component_path, proof_path = Path(component_path).resolve(), Path(proof_path).resolve()
    if not component_path.is_relative_to(V1 / "runs"):
        raise ValueError("Component prerequisite must be the preserved v1 component campaign.")
    if not proof_path.is_relative_to(NUMERICAL_RUNTIME / "runs"):
        raise ValueError("Proof prerequisite must be an actual V3 campaign.")
    component, source = _closed(component_path)
    proof, proof_sources = _closed(proof_path)
    source.update(proof_sources)
    if proof.get("schema") != "same-time-coupling-native-experiment-v3-canonical-clock" or proof.get("stage") != "proof":
        raise ValueError("Require the canonical-clock V3 proof campaign, not an older method or family run.")
    aero, bound = _child(component_path / "aero_only_320")
    source.update(bound)
    structure, bound = _child(component_path / "structure_full_drive_320")
    source.update(bound)
    if aero.get("completedNativeFrames") != 3841 or structure.get("acceptedNativeQuarterSteps") != 15360:
        raise ValueError("Component prerequisite did not complete the requested twelve-cycle native horizon.")
    cases = proof.get("cases", [])
    labels = [case.get("label") for case in cases]
    required = {"transaction_identity_641", "coupled320_prefix7", "coupled320_three_cycles"}
    if set(labels) != required or len(labels) != 3:
        raise ValueError("V3 proof must contain exactly its three completed implementation gates.")
    proof_case_metadata = {}
    for case in cases:
        if case.get("result", {}).get("status") != "completed":
            raise ValueError("A V3 proof case did not complete.")
        path = Path(case["result"]["output"]).resolve()
        if not path.is_relative_to(proof_path):
            raise ValueError("Proof case output escaped its actual campaign.")
        manifest, bound = _child(path)
        source.update(bound)
        label = case["label"]
        if label == "transaction_identity_641":
            if manifest.get("exactAcceptedReferenceFrames") != 642 or manifest.get("nativeEquivalenceEstablishedForThisPrefix") is not True:
                raise ValueError("V3 transaction identity prefix was not established.")
            if {c.get("endpoint") for c in manifest.get("repeatedTrialChecks", []) if c.get("passed")} != {1, 2, 3, 640, 641}:
                raise ValueError("V3 transaction A/B/A wake-wrap gates are incomplete.")
        else:
            metrics = manifest["metrics"]
            expected = 6 if label == "coupled320_prefix7" else 960
            if (metrics.get("acceptedPhysicalIntervals") != expected
                    or metrics.get("acceptedRecordedFrames") != expected+1
                    or metrics.get("completeRequestedExecutedHorizon") is not True):
                raise ValueError("V3 coupled implementation horizon was incomplete.")
            if manifest.get("numericalCouplingPolicySha256") != POLICY_SHA256:
                raise ValueError("V3 proof used another numerical coupling policy.")
            if label == "coupled320_three_cycles" and manifest["resolvedConfig"].get("cycle_count") != 3:
                raise ValueError("V3 final gate is not the complete three-cycle case.")
        proof_case_metadata[label] = {"output": str(path), "manifestSha256": sha(path / "run_manifest.json"),
                                      "elapsedWallS": manifest.get("elapsedWallS")}
    return {"componentCampaign": str(component_path), "proofCampaign": str(proof_path),
            "proofCases": proof_case_metadata,
            "nativeFSIStabilityInferredFromCompletion": False,
            "scientificReviewOfClosedThreeCycleGate": "Root responsibility before --launch",
            "boundReceiptAndCaseManifests": source}, source


def source_bindings(prerequisite_sources):
    paths = [*sorted(ROOT.glob("*.py")), ROOT / "host_copy_receipt.json",
             NUMERICAL_RUNTIME / "coupled_backend.py", NUMERICAL_RUNTIME / "run_refinement_sequence.py",
             NUMERICAL_RUNTIME / "coupling_policy.json", NUMERICAL_RUNTIME / "source_readiness.json",
             V1 / "common.py", V4 / "branch_manifest.json", V4 / "01_sources/donor_native/snapshot_manifest.json",
             V4 / "03_cases/configs/bdf2_time_320_12cycles_bounded.json"]
    for component in ("transactional_aero", "structural_interface", "coupling_controller"):
        paths.extend(sorted((NUMERICAL_RUNTIME / component).glob("*.py")))
    paths.extend(V1 / "structure_component" / name for name in
                 ("guard_utils.py", "guarded_worker.py", "guarded_session.py"))
    binding = {str(path.resolve()): _binding(path) for path in paths}
    binding.update(prerequisite_sources)
    if sha(NUMERICAL_RUNTIME / "coupling_policy.json") != POLICY_SHA256:
        raise ValueError("Numerical coupling policy changed.")
    copy_receipt = load(ROOT / "host_copy_receipt.json")
    if sha(NUMERICAL_RUNTIME / "coupled_backend.py") != copy_receipt["sourceSha256"]:
        raise ValueError("Executed V3 host source differs from the overlay's recorded source.")
    # Verify the complete original frozen donor/runtime closure, not just the
    # hash of a manifest whose referred files might have changed separately.
    branch = load(V4 / "branch_manifest.json")
    if sha(V4 / "branch_manifest.json") != "41243d6acf2ad36a1dcf907a54e9efe5d5930008eb10187ad86d921e09bdf017":
        raise ValueError("Frozen V4 branch manifest changed.")
    for relative, item in branch["runtimeSourceBindings"].items():
        path = (V4 / relative).resolve()
        if not path.is_relative_to(V4) or sha(path) != item["sha256"]:
            raise ValueError("Frozen runtime source changed: " + relative)
    donor = V4 / "01_sources/donor_native"
    for row in load(donor / "snapshot_manifest.json")["rows"]:
        path = (donor / row["path"]).resolve()
        if not path.is_relative_to(donor) or sha(path) != row["sha256"]:
            raise ValueError("Frozen native donor changed: " + row["path"])
    return binding


def acquire(identity, purpose="serial twelve-cycle family with declared host wall budgets"):
    owned = []
    try:
        for path in LOCKS:
            with path.open("x", encoding="utf-8") as stream:
                json.dump({"identity": identity, "pid": os.getpid(), "folder": str(ROOT),
                           "createdUtc": utc(), "purpose": purpose}, stream)
            owned.append(path)
        return owned
    except BaseException:
        release(owned, identity)
        raise


def release(paths, identity):
    for path in reversed(paths):
        if path.exists() and load(path).get("identity") == identity:
            path.unlink()


def fresh_environment(identity, output, bindings):
    directory = Path("D:/RIE_family_ops_v1") / ("run_" + uuid.uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    for name in ("temp", "numba", "mpl"):
        (directory / name).mkdir()
    env = dict(TEMP=str(directory / "temp"), TMP=str(directory / "temp"),
               NUMBA_CACHE_DIR=str(directory / "numba"), MPLCONFIGDIR=str(directory / "mpl"),
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", NUMBA_NUM_THREADS="4",
               OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    os.environ.update(env)
    write(directory / "lease.json", {"identity": identity, "output": str(output),
          "sourceBindings": bindings, "createdUtc": utc(), "environmentOverrides": env, "staleCacheReused": False})
    return env


def load_backend():
    spec = importlib.util.spec_from_file_location("fresh_host_operational_family_backend", ROOT / "coupled_backend_ops.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    for name, path in (("fixed_rig_interface", NUMERICAL_RUNTIME / "structural_interface/fixed_rig_interface.py"),
                       ("implicit_interval", NUMERICAL_RUNTIME / "coupling_controller/implicit_interval.py"),
                       ("transactional_aero", NUMERICAL_RUNTIME / "transactional_aero/transactional_aero.py"),
                       ("guarded_session", V1 / "structure_component/guarded_session.py")):
        if Path(sys.modules[name].__file__).resolve() != path.resolve():
            raise ValueError("Actual numerical import escaped the proven source: " + name)
    return module


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component-sequence", required=True, type=Path)
    parser.add_argument("--proof-campaign", required=True, type=Path)
    parser.add_argument("--short-gate-campaign", required=True, type=Path,
                        help="Actual closed successful fresh 7200-second three-cycle replacement gate")
    for resolution in (160, 320, 640):
        parser.add_argument(f"--wall-budget-{resolution}-s", required=True, type=positive_seconds,
                            help="Explicit operational elapsed-wall abort limit; does not change physical/numerical acceptance")
    parser.add_argument("--launch", action="store_true")
    args = parser.parse_args(argv)
    budgets = {resolution: getattr(args, f"wall_budget_{resolution}_s") for resolution in (160, 320, 640)}
    existing = [str(p) for p in (*LOCKS, *READ_ONLY_FOREIGN_LOCKS) if p.exists()]
    plan = {"schema": "host-operational-twelve-cycle-family-v1", "nativeLaunched": False,
            "componentPrerequisite": str(args.component_sequence.resolve()),
            "proofPrerequisite": str(args.proof_campaign.resolve()), "numericalRuntime": str(NUMERICAL_RUNTIME),
            "replacementShortGatePrerequisite": str(args.short_gate_campaign.resolve()),
            "operationalWallBudgetsS": budgets, "originalConfigurationWallBudgetS": 3600.,
            "queue": [{"label": label, "stepsPerCycle": n, "cycles": 12,
                       "effectiveOperationalWallBudgetS": budgets[n]} for label, n in FAMILY],
            "existingOwnershipLocks": existing, "resourceSnapshot": resources(),
            "numericalCouplingPolicySha256": POLICY_SHA256,
            "additional641FrameProofScheduled": False, "algorithmAccepted": False,
            "physicalValidationEstablished": False}
    if not args.launch:
        print(json.dumps(plan, indent=2))
        return 0
    prerequisite_info, prerequisite_sources = prerequisites(args.component_sequence, args.proof_campaign,
                                                           args.short_gate_campaign)
    bindings = source_bindings(prerequisite_sources)
    if existing:
        raise RuntimeError("Native ownership exists; no overlapping or resumed family action.")
    plan.update(prerequisites=prerequisite_info, sourceBindings=bindings, resourceAdmission=admit())
    run_uuid = uuid.uuid4().hex
    identity = "familyops1_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + run_uuid
    output = ROOT / "runs" / ("f_" + run_uuid[:16])
    output.mkdir(parents=True, exist_ok=False)
    receipt = {**plan, "identity": identity, "output": str(output), "status": "admitting",
               "startedUtc": utc(), "driverPid": os.getpid(), "cases": []}
    write(output / "execution_receipt.json", receipt)
    owned, safe, code = [], True, 1
    try:
        owned = acquire(identity)
        receipt.update(nativeLaunched=True, status="running")
        write(output / "execution_receipt.json", receipt)
        for label, n in FAMILY:
            gc.collect()
            admitted = admit()
            verify_bindings(bindings)
            case_uuid = uuid.uuid4().hex
            case_identity = label + "_" + case_uuid
            destination = output / ("n" + str(n) + "_" + case_uuid[:16])
            environment = fresh_environment(identity + "/" + case_identity, destination, bindings)
            backend = load_backend()
            print(json.dumps({"phase": "case_started", "identity": identity, "label": label,
                              "output": str(destination), "operationalWallBudgetS": budgets[n],
                              "resources": admitted}), flush=True)
            with (output / (destination.name + ".stdout.log")).open("w", encoding="utf-8") as out, \
                    (output / (destination.name + ".stderr.log")).open("w", encoding="utf-8") as err, \
                    redirect_stdout(out), redirect_stderr(err):
                result = backend.run(destination, steps_per_cycle=n, cycles=12,
                                     policy_path=NUMERICAL_RUNTIME / "coupling_policy.json", wall_budget_s=budgets[n])
            verify_bindings(bindings)
            receipt["cases"].append({"label": label, "caseIdentity": case_identity,
                "environmentOverrides": environment, "operationalWallBudgetS": budgets[n], "result": result})
            write(output / "execution_receipt.json", receipt)
            print(json.dumps({"phase": "case_exited", "label": label, "status": result.get("status"),
                              "output": str(destination)}), flush=True)
            worker = destination / "worker_ownership.json"
            if worker.exists():
                own = load(worker)
                if not own.get("nativeClosed") or not absent(own["containerName"])["confirmedAbsent"]:
                    safe = False
                    raise RuntimeError("Owned worker closure is unconfirmed; no subsequent family case.")
            if result.get("status") != "completed":
                raise RuntimeError("Family case failed and remains preserved; diagnose before further native work: " + label)
        receipt["status"], code = "completed", 0
    except Exception as exc:
        receipt.update(status="failed", failure={"type": type(exc).__name__, "message": str(exc),
                                                 "traceback": traceback.format_exc()})
    finally:
        try:
            for worker in output.glob("*/worker_ownership.json"):
                own = load(worker)
                safe = safe and own.get("nativeClosed", False) and absent(own["containerName"])["confirmedAbsent"]
        except Exception as exc:
            safe = False
            receipt["ownershipClosureError"] = str(exc)
        if safe:
            release(owned, identity)
        else:
            receipt["retainedOwnershipLocks"] = [str(p) for p in owned]
        receipt.update(endedUtc=utc(), actualDriverExitCode=code, ownershipReleased=safe,
                       resourcesAtExit=resources(), algorithmAccepted=False)
        write(output / "execution_receipt.json", receipt)
    print(json.dumps({"identity": identity, "status": receipt["status"], "actualDriverExitCode": code,
                      "ownershipReleased": safe, "output": str(output)}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
