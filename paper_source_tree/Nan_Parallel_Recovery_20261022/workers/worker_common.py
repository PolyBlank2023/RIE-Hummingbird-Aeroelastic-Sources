"""Ownership-only validation for isolated native case processes.

Import never launches or attaches to a solver. Numerical imports are deferred to
the explicitly admitted worker, after a source-bound coordinator grant is checked.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path

NAN_ROOT = Path("D:/A_paper_revision_RIE/Nan_Five_Families_20261021T144241Z_1ec5d5")
NATIVE_PYTHON = Path("D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe")
OWNER_SCHEMA = "isolated-nan-parallel-campaign-owner-v1"


def utc():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def binding(path):
    path = Path(path).resolve()
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return {"sha256": digest.hexdigest(), "bytes": path.stat().st_size}


def verify_bindings(values):
    for path, expected in values.items():
        actual = binding(path)
        if actual != {"sha256": expected["sha256"], "bytes": expected["bytes"]}:
            raise ValueError("Source/receipt binding changed: " + str(path))


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def write_atomic(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + ".pending")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
    os.replace(temporary, path)


def process_identity(pid):
    """Return a live PID+creation+image identity; never change the process."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.GetProcessTimes.restype = wintypes.BOOL
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    handle = kernel.OpenProcess(0x100000 | 0x1000, False, int(pid))
    if not handle:
        return None
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(handle, *(ctypes.byref(x) for x in times)):
            raise ctypes.WinError(ctypes.get_last_error())
        image = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(image))
        if not kernel.QueryFullProcessImageNameW(handle, 0, image, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        return {"pid": int(pid), "rawCreationFILETIME": created, "image": image.value,
                "live": kernel.WaitForSingleObject(handle, 0) == 258}
    finally:
        kernel.CloseHandle(handle)


def require_live_identity(expected):
    observed = process_identity(expected["pid"])
    if not (observed and observed["live"]
            and observed["rawCreationFILETIME"] == expected["rawCreationFILETIME"]
            and observed["image"].lower() == expected["image"].lower()):
        raise ValueError("Coordinator identity is not currently live")
    return observed


def validate_grant(owner_path, case, output, worker_token, control=None, *, isolation_probe=False,
                   live_check=require_live_identity):
    """Read one atomic coordinator snapshot; grant tokens cannot select another case."""
    owner_path, output = Path(owner_path).resolve(), Path(output).resolve()
    owner = read(owner_path)
    if owner.get("schema") != OWNER_SCHEMA or owner.get("status") != "running":
        raise ValueError("A live isolated campaign owner is required")
    if not isinstance(worker_token, str) or not worker_token.isalnum() or len(worker_token) < 16:
        raise ValueError("Worker token is invalid")
    campaign_token = owner.get("campaignToken")
    if not isinstance(campaign_token, str) or not campaign_token:
        raise ValueError("Campaign token is absent")
    live_check(owner["coordinatorIdentity"])
    grant = owner.get("grants", {}).get(worker_token)
    if not isinstance(grant, dict):
        raise ValueError("No exact coordinator grant for this worker token")
    if not (grant.get("workerToken") == worker_token and grant.get("campaignToken") == campaign_token
            and grant.get("case") == case and Path(grant.get("output", "")).resolve() == output
            and grant.get("status") in ("reserved", "running")):
        raise ValueError("Worker grant does not match this case/output/identity")
    expected_control = grant.get("control")
    if (expected_control is None) != (control is None):
        raise ValueError("Worker control argument differs from its exact grant")
    if control is not None and Path(expected_control).resolve() != Path(control).resolve():
        raise ValueError("Worker control path differs from its grant")
    if bool(grant.get("isolationProbe", False)) != bool(isolation_probe):
        raise ValueError("Probe role differs from the exact grant")
    root = (NAN_ROOT / "runs").resolve()
    if not output.is_relative_to(root) or output.parent == root or output.name in ("", ".", ".."):
        raise ValueError("Output must be a fresh case within a new original-study runs campaign")
    if output.exists():
        raise ValueError("An existing case output cannot be reused")
    if not owner.get("sourceBindings"):
        raise ValueError("Sealed coordinator source bindings are absent")
    verify_bindings(owner["sourceBindings"])
    return owner, grant


def verify_closed_control(path):
    path = Path(path).resolve()
    if not path.is_relative_to((NAN_ROOT / "runs").resolve()):
        raise ValueError("Control must belong to this independent Nan study")
    result = read(path / "worker_result.json")
    if not (result.get("schema") == "isolated-nan-worker-result-v1"
            and result.get("status") == "completed" and result.get("actualDriverExitCode") == 0
            and result.get("ownershipReleased") is True and result.get("control") is True
            and result.get("nativeLaunched") is True and result.get("isolationProbe") is False):
        raise ValueError("A completed isolated source-equivalence control is required")
    verify_bindings(result["outputBindings"])
    manifest = read(path / "run_manifest.json")
    analysis = read(path / "sensitivity_assessment.json")
    ownership = read(path / "worker_ownership.json")
    if not (manifest.get("status") == "completed" and manifest.get("studyCase", {}).get("control") is True
            and manifest.get("metrics", {}).get("acceptedPhysicalIntervals") == 1920
            and manifest.get("metrics", {}).get("acceptedRecordedFrames") == 1921
            and manifest.get("metrics", {}).get("acceptedRecordedNativeQuarterRows") == 7681
            and manifest.get("metrics", {}).get("completeFullResearchHorizon") is True
            and ownership.get("nativeClosed") is True and ownership.get("actualDockerClientExitCode") == 0
            and ownership.get("ownedContainerFinalCheck", {}).get("confirmedAbsent") is True
            and analysis.get("control") is True and analysis.get("admitNextCase") is True
            and analysis.get("interfaceStoppingCriteriaUnchanged") is True
            and analysis["comparison"].get("comparedAcceptedFrames") == 1921
            and analysis["comparison"].get("allFieldsWithinFrozenSourceEquivalence") is True
            and analysis["telemetryComparison"].get("allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence") is True):
        raise ValueError("Recorded full-field control equivalence and actual closure are required")
    return result


def verify_trusted_control_reference(owner, grant, control, control_result):
    """Verify an explicitly bound, completed PRIOR control; never a partial case.

    This changes only the operational reference boundary after an interruption.
    The original numerical sources, complete control recording and original full
    field/tolerance assessment stay unchanged. A fresh two-container native
    isolation gate is still required by the new coordinator before designs.
    """
    if control_result["campaignToken"] == owner["campaignToken"]:
        return None
    owner_bound = owner.get("trustedControlReference")
    granted_bound = grant.get("trustedControlReference")
    if not (isinstance(owner_bound, dict) and owner_bound == granted_bound
            and all(key in owner_bound for key in ("path", "sha256", "bytes"))):
        raise ValueError("A prior campaign control requires the same explicit bound owner and grant reference")
    path = Path(owner_bound["path"]).resolve()
    verify_bindings({str(path): owner_bound})
    sealed = owner.get("sourceBindings", {}).get(str(path))
    if not sealed or {k: sealed[k] for k in ("sha256", "bytes")} != {k: owner_bound[k] for k in ("sha256", "bytes")}:
        raise ValueError("The trusted control reference must belong to the new sealed source packet")
    reference = read(path)
    control = Path(control).resolve()
    if not (reference.get("schema") == "verified-closed-nan-control-reference-v1"
            and Path(reference.get("controlOutput", "")).resolve() == control
            and reference.get("sourceCampaignToken") == control_result["campaignToken"]):
        raise ValueError("Trusted prior control identity/path differs from the exact closed recording")
    required = {"workerResultBinding": "worker_result.json",
                "actualParentExitBinding": "actual_retained_child_exit.json",
                "assessmentBinding": "sensitivity_assessment.json",
                "manifestBinding": "run_manifest.json"}
    for field, filename in required.items():
        item = reference.get(field)
        if not isinstance(item, dict) or Path(item.get("path", "")).resolve() != control / filename:
            raise ValueError("Trusted prior control is missing its exact closed receipt: " + field)
        verify_bindings({item["path"]: item})
    if reference.get("outputBindings") != control_result["outputBindings"]:
        raise ValueError("Trusted prior control output bindings differ from the original actual result")
    verify_bindings(reference["outputBindings"])
    prior_sources = reference.get("sourceBindings")
    if not isinstance(prior_sources, dict) or not prior_sources:
        raise ValueError("The prior closed control's protected source bindings are required")
    verify_bindings(prior_sources)
    expected_sources = control_result.get("adapterSourceBindings", {})
    if prior_sources != expected_sources:
        raise ValueError("Trusted prior source packet differs from the actual executed control's bound sources")
    prior_exit = read(reference["actualParentExitBinding"]["path"])
    if not (prior_exit.get("schema") == "actual-retained-isolated-nan-child-exit-v1"
            and prior_exit.get("actualRetainedPopenWaitReturned") is True
            and prior_exit.get("actualExitCode") == 0
            and prior_exit.get("campaignToken") == control_result["campaignToken"]
            and prior_exit.get("workerToken") == control_result["workerToken"]
            and Path(prior_exit.get("output", "")).resolve() == control):
        raise ValueError("Trusted prior control lacks its actual retained parent exit0")
    historical = reference.get("nativeIsolationAssessmentBinding")
    if not isinstance(historical, dict) or "path" not in historical:
        raise ValueError("Prior native isolation evidence must remain explicitly bound as historical reference")
    verify_bindings({historical["path"]: historical})
    old_isolation = read(historical["path"])
    if not (old_isolation.get("schema") == "actual-closed-parallel-native-isolation-v1"
            and old_isolation.get("nativeParallelIsolationPassed") is True
            and old_isolation.get("bothActualRetainedChildExitCodesZero") is True
            and old_isolation.get("bothPrefixSourceEquivalent") is True):
        raise ValueError("The explicitly referenced historical native isolation record is incomplete")
    # Rebind its actual concurrent-container barrier and both actual probe result
    # receipts as well. This preserves historical evidence, without promoting it
    # to the newly required recovery-worker native isolation pass.
    concurrent = old_isolation.get("actualConcurrentNativeContainersProven", {})
    verify_bindings({concurrent["path"]: concurrent})
    for old_result in old_isolation.get("probeResults", []):
        verify_bindings({old_result["path"]: old_result})
    if len(old_isolation.get("probeResults", [])) != 2:
        raise ValueError("Two historical native probe result bindings are required")
    return reference


def verify_control_parent_exit(owner, control, control_result, trusted_reference=None):
    witness = owner.get("closedControlExecution")
    if not isinstance(witness, dict) or "path" not in witness:
        raise ValueError("Parent-retained actual control exit witness is required")
    path = Path(witness["path"]).resolve()
    if path != Path(control).resolve() / "actual_retained_child_exit.json":
        raise ValueError("Parent control exit witness does not belong to this control")
    verify_bindings({str(path): witness})
    execution = read(path)
    expected_campaign = (control_result["campaignToken"] if trusted_reference is not None
                         else owner["campaignToken"])
    if (trusted_reference is not None
            and trusted_reference.get("sourceCampaignToken") != expected_campaign):
        raise ValueError("Verified trusted source campaign differs from this control")
    if not (execution.get("schema") == "actual-retained-isolated-nan-child-exit-v1"
            and execution.get("actualRetainedPopenWaitReturned") is True
            and execution.get("actualExitCode") == 0
            and execution.get("campaignToken") == expected_campaign
            and execution.get("workerToken") == control_result["workerToken"]
            and Path(execution.get("output", "")).resolve() == Path(control).resolve()):
        raise ValueError("Actual successful retained control Popen exit is not proven")
    return execution
