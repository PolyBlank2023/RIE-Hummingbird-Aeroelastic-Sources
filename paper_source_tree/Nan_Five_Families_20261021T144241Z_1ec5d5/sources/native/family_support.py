"""Frozen native admission plus this study's explicit input/closure boundary.

Import is read-only. Resource, process and Docker queries occur only on launch.
No existing process, solver, container or foreign lease is changed.
"""
from __future__ import annotations
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CPL = Path(r"D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement")
AR = CPL / "ar_f_v1_20261018"
EV = CPL / "elastic_velocity_v1"
FLUENT = Path(r"D:/A_paper_revision_RIE/Fluent_Extension_20261021T110615Z_e79eee")
ADMISSION = AR / "ar_support.py"
_name = "nan_families_original_ar_admission"
spec = importlib.util.spec_from_file_location(_name, ADMISSION)
original = importlib.util.module_from_spec(spec)
sys.modules[_name] = original
spec.loader.exec_module(original)
frozen = original.frozen
sha, load, utc, write = original.sha, original.load, original.utc, original.write
BASELINE, CRITERIA = original.BASELINE, original.CRITERIA
LOCKS = (*original.LOCKS, ROOT / ".native_five_family.lock")
FOREIGN_LOCKS = original.FOREIGN_LOCKS
SCHEMA = "owned-nan-five-family-native-study-v1"
CONTROL_NAME = "control_native_f5_r070_f25_beta16"


def binding(path):
    path = Path(path).resolve()
    return {"sha256": sha(path), "bytes": path.stat().st_size}


def source_bindings(include_readiness=True):
    values = original.source_bindings()
    paths = [*sorted(HERE.glob("*.py")), HERE / "copy_journal.json", ROOT / "study.json",
             *sorted((ROOT / "cases").glob("*/case.dat"))]
    if include_readiness:
        paths.append(HERE / "SOURCE_READY.json")
    for item in load(HERE / "copy_journal.json")["files"]:
        if sha(item["original"]) != item["originalSha256"]:
            raise ValueError("Protected original source changed: " + item["original"])
    values.update({str(path.resolve()): binding(path) for path in paths})
    frozen.verify_bindings(values)
    return values


def baseline_closed():
    return original.baseline_closed()


def resources():
    return original.resources()


def admit(remaining_cases):
    actual = resources()
    policy = load(ROOT / "study.json")["resources"]
    expected = dict(minimumAvailablePhysicalGiB=8., minimumCommitHeadroomGiB=6.,
                    minimumDfreeFloorGiB=50., liveAbortReserveGiB=16., reserveGiB=16.)
    if any(policy[key] != value for key, value in expected.items()):
        raise ValueError("Declared resource floor/live storage reserve changed")
    if (actual["availablePhysicalGiB"] < 8. or actual["commitHeadroomGiB"] < 6.
            or actual["DfreeGiB"] < 50.):
        raise RuntimeError("Resource/storage admission failed: " + json.dumps(actual))
    return {**actual, "remainingCases": remaining_cases, "DfreeRequiredGiB": 50.,
            "expectedRemainingWithReserveGiB": remaining_cases * policy["forecastExpectedPerCaseGiB"] + 18.,
            "worstIterationRemainingWithReserveGiB": remaining_cases * policy["forecastPerCaseGiB"] + 18.}


def acquire(identity):
    owned = []
    try:
        for path in LOCKS:
            with path.open("x", encoding="utf-8") as stream:
                json.dump(dict(identity=identity, pid=os.getpid(), createdUtc=utc(),
                               purpose="one exclusive fresh native five-family study"), stream)
            owned.append(path)
        return owned
    except BaseException:
        release(owned, identity)
        raise


def release(paths, identity):
    original.release(paths, identity)


def fresh_environment(identity, destination, sources):
    return original.fresh_environment(identity, destination, sources)


def native_inventory():
    return original.native_inventory()


def fresh_fluent_process_absence():
    # Observe process names/IDs only. No credentials, attach, kill or RPC calls.
    script = "$ErrorActionPreference='Stop'; $rows=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(fluent|fl[0-9]+|cx[0-9]+|cortex|fl_mpi|fluent_mpi|fluent_meshing).*\\.exe$' } | Select-Object ProcessId,Name); ConvertTo-Json -InputObject $rows -Compress"
    command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                            timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode != 0:
        raise RuntimeError("Fresh Fluent process inventory unavailable: " + result.stderr)
    rows = json.loads(result.stdout.strip() or "[]")
    if not isinstance(rows, list) or rows:
        raise RuntimeError("Preserve current Fluent processes; native admission blocked: " + json.dumps(rows))
    return dict(command=command, exitCode=0, actualProcesses=[], observedUtc=utc())


def fluent_closed(path):
    """Verify the actual retained three-driver exits and every launched owner.

    Driver exit codes may be nonzero. They establish resource closure only;
    failed historical CFD scientific gates are not promoted by this admission.
    """
    path = Path(path).resolve()
    if path != (ROOT / "analysis/current_fluent_drivers_actual_closure.json").resolve():
        raise ValueError("Require this study's exact parent-owned closure proof")
    proof = load(path)
    required = dict(schema="actual-current-fluent-driver-resource-closure-v1",
                    allAggregateDriversActuallyExited=True,
                    allLaunchedSolverOwnersOwnershipReleased=True,
                    resourceClosureOnly=True, noCFDScientificGatePromoted=True)
    if any(proof.get(key) != value for key, value in required.items()):
        raise ValueError("Actual complete resource-closure proof missing")
    if Path(proof["campaignRoot"]).resolve() != FLUENT.resolve() or Path(proof["newStudyRoot"]).resolve() != ROOT.resolve():
        raise ValueError("Closure campaign/study identity mismatch")
    sources = {str(path): binding(path)}

    def bound(item):
        p = Path(item["path"]).resolve()
        if binding(p) != {"sha256": item["sha256"], "bytes": item["bytes"]}:
            raise ValueError("Actual closure source/receipt binding changed: " + str(p))
        sources[str(p)] = binding(p)
        return p

    if bound(proof["sourceBinding"]) != (ROOT / "sources/wait_then_run_native.py").resolve():
        raise ValueError("Closure proof is not from the exact retained parent waiter")
    registration = load(bound(proof["registration"]))
    drivers = proof["aggregateDrivers"]
    registered = registration["aggregateDrivers"]
    if len(drivers) != 3 or len(registered) != 3:
        raise ValueError("All three aggregate drivers must actually exit")
    by_name = {row["label"]: row for row in registered}
    if len(by_name) != 3 or set(by_name) != {row["label"] for row in drivers}:
        raise ValueError("Aggregate driver identities differ from live-handle registration")
    for row in drivers:
        ref = by_name[row["label"]]
        if (type(row.get("actualExitCode")) is not int
                or row.get("exitReadFromRetainedProcessHandle") is not True
                or type(row.get("rawCreationFILETIME")) is not int
                or any(row[key] != ref[key] for key in ("pid", "rawCreationFILETIME", "image", "sourceReceipt"))):
            raise ValueError("Missing genuine identity-bound retained driver exit")
        bound(row["sourceReceipt"])
        if "preexistingActualReceipt" in row:
            bound(row["preexistingActualReceipt"])
    owner_rows = proof["solverOwnerReceipts"]
    if proof["actualSolverOwnerCount"] != len(owner_rows):
        raise ValueError("Closed solver-owner count mismatch")
    declared = set()
    for item in owner_rows:
        p = bound(item["binding"])
        if not p.is_relative_to((FLUENT / "runs").resolve()) or p.name != "owner.json":
            raise ValueError("Solver closure path escaped exact Fluent campaign")
        owner = load(p)
        if not owner.get("solverLaunched") or owner.get("ownershipReleased") is not True:
            raise ValueError("Actual Fluent owner still unreleased")
        if owner.get("label") != item["label"] or owner.get("actualLauncherExitCode") != item["actualLauncherExitCode"]:
            raise ValueError("Actual owner closure identity mismatch")
        declared.add(p)
    actual = set()
    for p in (FLUENT / "runs").glob("*/owner.json"):
        owner = load(p)
        if not owner.get("solverLaunched"):
            continue
        if owner.get("ownershipReleased") is not True:
            raise ValueError("Fresh Fluent owner inventory has an unreleased solver")
        actual.add(p.resolve())
    if actual != declared:
        raise ValueError("Fresh Fluent owner set differs from actual aggregate closure")
    return {"proof": str(path), "resourceClosureOnly": True,
            "sourceBindings": sources, "freshProcessAbsence": fresh_fluent_process_absence()}
