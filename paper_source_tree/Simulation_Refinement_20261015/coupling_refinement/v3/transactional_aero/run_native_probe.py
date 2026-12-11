"""Native identity/repeated-endpoint probe FUNCTION ONLY; no import-time run.

The root driver must own resource admission, serialization, a fresh retained
command, and fresh short D: cache/temp directories before calling run().
This module does not start a driver, acquire a lease, launch Docker or SHARPy,
or weaken any native/source guard. It records partial failures for inspection.
"""
from __future__ import annotations

from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

import numpy as np

from transactional_aero import TransactionalAero, TransactionError, load_frozen_bindings


HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
NATIVE_PYTHON = Path("D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe")


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(1024*1024):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def canonical_digest(value):
    h = hashlib.sha256()
    for part in json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False).iterencode(value):
        h.update(part.encode("utf-8"))
    return h.hexdigest()


def _assert_exact(expected, actual, label):
    """Exact canonical numeric/object identity, including signed zero."""
    a, b = canonical_digest(expected), canonical_digest(actual)
    if a != b:
        raise TransactionError(f"Exact native identity failed: {label}; {a} != {b}")
    return a


def _native_reference_values(raw, solver):
    parts = raw["actualNativeForceAssemblyParts"]
    perwing = {s: [*raw["wings"][s]["forceWorldN"], *raw["wings"][s]["momentAboutCgWorldNm"]]
               for s in ("left", "right")}
    contributions = {}
    n = len(raw["wings"]["left"]["panels"])
    for group in ("forcesGP1N", "momentsGP1AboutCgP1Nm"):
        contributions[group] = {}
        for name, values in parts[group].items():
            arr = np.asarray(values)
            contributions[group][name] = {"left": arr[:n].sum(axis=0).tolist(),
                                            "right": arr[n:].sum(axis=0).tolist(),
                                            "total": arr.sum(axis=0).tolist()}
    matrix = solver._currentGridWingWingInfluences__E
    return {"step": raw["step"], "timeS": raw["timestampS"], "phaseRad": raw["unwrappedPhaseRad"],
            "perWingWorldAboutReferenceWrench": perwing,
            "totalWorldWrench": np.sum(np.asarray(list(perwing.values())), axis=0).tolist(),
            "experimentalTemporalDiagnostics": raw["experimentalTemporalDiagnostics"],
            "actualNativeForceContributionSums": contributions,
            "nativeContributionFrame": parts["frame"],
            "numericalDiagnostics": raw["numericalDiagnostics"],
            "boundCirculationM2ps": {s: raw["wings"][s]["boundCirculationM2ps"] for s in ("left", "right")},
            "nativeWakeRows": {s: raw["wings"][s]["wake"]["rows"] for s in ("left", "right")},
            "aerodynamicInteractionDiagnostics": {
                "leftFromRightMaxAbs": float(np.max(np.abs(matrix[:n, n:]))),
                "rightFromLeftMaxAbs": float(np.max(np.abs(matrix[n:, :n])))},
            "meshesWorldM": raw["meshesWorldM"],
            "nativePanels": {s: raw["wings"][s]["panels"] for s in ("left", "right")}}


def _reference_selection(reference, actual):
    return {key: reference[key] for key in actual}


def _trial_replay_values(raw):
    """Actual native wake coordinates/Gamma/cores/ages and loads/derivatives."""
    return {key: raw[key] for key in (
        "step", "timestampS", "unwrappedPhaseRad", "wings", "forceWorldN",
        "momentAboutCgWorldNm", "meshesWorldM", "cgWorldM", "numericalDiagnostics",
        "actualNativeForceAssemblyParts", "trialTemporalDiagnostics", "boundCoreModel",
        "wakeConvectionPolicy")}


def _runtime_environment():
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise TransactionError("Native probe must use the retained native Python.")
    paths = {}
    for key in ("NUMBA_CACHE_DIR", "TEMP", "TMP"):
        value = os.environ.get(key)
        path = None if value is None else Path(value).resolve()
        if path is None or path.drive.lower() != "d:" or not path.is_dir():
            raise TransactionError("Caller must supply an existing fresh D: "+key)
        paths[key] = str(path)
    return paths


def run(output, reference_aero_output, endpoint_count=641):
    """Replay closed reference frames 0..endpoint_count under caller admission.

    endpoint_count is the final absolute endpoint, not the number of frames.
    Default therefore evaluates and accepts 642 frames, with A/B/A probes at
    endpoints 1,2,3,640,641. No structural engine or new wing model is used.
    Returns a completed/failed result; all run-time failures are preserved.
    """
    output, reference_root = Path(output).resolve(), Path(reference_aero_output).resolve()
    if not output.is_relative_to(EXPERIMENT) or output.exists():
        raise ValueError("Use a fresh unique output under this independent coupling runtime.")
    if type(endpoint_count) is not int or endpoint_count < 3:
        raise ValueError("Probe must include at least endpoints 0..3.")
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    manifest = {"schema": "rineng-native-monotonic-endpoint-probe-v2-1",
                "startedUtc": utc(), "status": "initializing",
                "referenceOutput": str(reference_root), "finalEndpointRequested": endpoint_count,
                "requestedAcceptedFrames": endpoint_count+1,
                "nativeEquivalenceEstablished": False, "nativeFSIStabilityEstablished": False,
                "physicalValidationEstablished": False, "structuralEngineLaunched": False,
                "callerOwnsResourceAdmissionAndSerialization": True,
                "sources": {p.name: {"path": str(p), "sha256": sha(p)}
                            for p in (HERE/"transactional_aero.py", Path(__file__))}}
    write_json(output/"run_manifest.json", manifest)
    aero, last_reference, failure = None, None, None
    checks, replay_checks = [], []
    source_paths = None
    try:
        manifest["runtimePaths"] = _runtime_environment()
        ref_manifest_path = reference_root/"run_manifest.json"
        ref_manifest = json.loads(ref_manifest_path.read_text(encoding="utf-8-sig"))
        if (ref_manifest.get("status") != "completed" or ref_manifest.get("failure") is not None
                or ref_manifest.get("completedNativeFrames", 0) < endpoint_count+1):
            raise TransactionError("Reference must be a closed completed fresh native aerodynamic component.")
        resolved = ref_manifest["resolvedConfig"]
        archive = reference_root/"native_component_frames.jsonl.gz"
        expected_sha = ref_manifest["outputs"][archive.name]["sha256"]
        if sha(archive) != expected_sha:
            raise TransactionError("Closed native reference archive differs from its recorded digest.")
        drive_path = reference_root/"drive_metadata.json"
        expected_drive = ref_manifest["outputs"][drive_path.name]["sha256"]
        if sha(drive_path) != expected_drive:
            raise TransactionError("Closed drive metadata differs from recorded digest.")
        drive = json.loads(drive_path.read_text(encoding="utf-8-sig"))
        reference_chords = {s: drive["initializeRequest"][s]["meanChordM"] for s in ("left", "right")}
        native_bindings = load_frozen_bindings()
        frame_type = native_bindings.facade.MeshFrame
        manifest["referenceBindings"] = {
            "manifestSha256": sha(ref_manifest_path), "archiveSha256": expected_sha,
            "archiveBytes": archive.stat().st_size, "driveMetadataSha256": expected_drive,
            "exactSourceMeshesReplayed": True, "nativeClockAndPhaseReconstructed": False}
        source_paths = {str(p): (p.stat().st_size, p.stat().st_mtime_ns)
                        for p in (ref_manifest_path, archive, drive_path)}
        manifest["resolvedConfig"] = resolved
        manifest["nativeSourceBinding"] = native_bindings.source_binding
        aero = TransactionalAero(
            reference_chord_m=reference_chords,
            wake_marker_velocity_world_mps=resolved["wake_marker_velocity_world_mps"],
            dt_s=resolved["resolved_native_dt_s"], num_steps=resolved["num_frames"],
            max_wake_rows=resolved["max_wake_rows"],
            ambient_world_mps=resolved["physical_ambient_world_mps"],
            diagnostics_stride=resolved["diagnostics_stride"], include_wake=True,
            _bindings_factory=lambda _: native_bindings)
        probe_endpoints = {i for i in (1, 2, 3, 640, 641) if i <= endpoint_count}
        write_json(output/"run_manifest.json", manifest)
        with gzip.open(archive, "rt", encoding="utf-8") as reference_stream, \
                gzip.open(output/"accepted_frames.jsonl.gz", "wt", encoding="utf-8", compresslevel=1) as accepted_stream, \
                gzip.open(output/"repeated_trials.jsonl.gz", "wt", encoding="utf-8", compresslevel=1) as trial_stream:
            for step, line in enumerate(reference_stream):
                if step > endpoint_count:
                    break
                reference = json.loads(line)
                last_reference = {"step": reference.get("step"), "timeS": reference.get("timeS")}
                if reference.get("step") != step:
                    raise TransactionError("Closed reference prefix has a repeated/skipped step.")
                frame = frame_type(reference["timeS"], reference["phaseRad"],
                                   np.asarray(reference["meshesWorldM"]["left"]),
                                   np.asarray(reference["meshesWorldM"]["right"]),
                                   cg_world_m=tuple(resolved["position_world_m"]))
                if step == 0:
                    raw = aero.initialize(frame)
                else:
                    aero.begin_endpoint(frame)
                    first = aero.evaluate_trial(frame)
                    if step in probe_endpoints:
                        before = canonical_digest(aero._accepted_sources())
                        trial_stream.write(json.dumps({"endpoint": step, "trial": "A1", "raw": first},
                                                       separators=(",", ":"), allow_nan=False)+"\n")
                        perturbed = np.asarray(frame.right_world_m).copy()
                        perturbed[-1, -1, 2] += 1e-6
                        altered = frame_type(frame.timestamp_s, frame.phase_rad,
                                             frame.left_world_m, perturbed, cg_world_m=frame.cg_world_m)
                        b = aero.evaluate_trial(altered)
                        trial_stream.write(json.dumps({"endpoint": step, "trial": "B", "raw": b},
                                                       separators=(",", ":"), allow_nan=False)+"\n")
                        final = aero.evaluate_trial(frame)
                        trial_stream.write(json.dumps({"endpoint": step, "trial": "A2", "raw": final},
                                                       separators=(",", ":"), allow_nan=False)+"\n")
                        trial_stream.flush()
                        exact = _assert_exact(_trial_replay_values(first), _trial_replay_values(final),
                                              f"A/B/A native endpoint {step}")
                        after = canonical_digest(aero._accepted_sources())
                        if after != before:
                            raise TransactionError("Accepted source changed across A/B/A trials.")
                        geometry_changed = canonical_digest(first["meshesWorldM"]) != canonical_digest(b["meshesWorldM"])
                        response_changed = canonical_digest(first["wings"]) != canonical_digest(b["wings"])
                        if not geometry_changed or not response_changed:
                            raise TransactionError("Perturbation did not exercise a distinct native geometry/load response.")
                        replay_checks.append({"endpoint": step, "passed": True,
                            "exactActualNativeOutputDigest": exact,
                            "acceptedSourceDigestBefore": before, "acceptedSourceDigestAfter": after,
                            "nativeResponseChangedForB": response_changed,
                            "perturbation": "right tip trailing-edge world Z +1 micrometre; both roots and left wing unchanged",
                            "nativeWakeCoordinatesGammaCoresAgesCompared": True,
                            "authoritativeNativeClock": aero.solver._current_step})
                    raw = aero.accept()
                actual = _native_reference_values(raw, aero.solver)
                expected = _reference_selection(reference, actual)
                digest = _assert_exact(expected, actual, f"accepted reference frame {step}")
                checks.append({"step": step, "passed": True, "exactReferenceOutputDigest": digest})
                accepted_stream.write(json.dumps(raw, separators=(",", ":"), allow_nan=False)+"\n")
                accepted_stream.flush()
                if step % 80 == 0 or step == endpoint_count:
                    print(json.dumps({"nativeProbeStep": step, "lastEndpointRequested": endpoint_count,
                                      "acceptedReferenceIdentityFrames": len(checks),
                                      "abaEndpointsPassed": [c["endpoint"] for c in replay_checks],
                                      "elapsedWallS": time.perf_counter()-started}), flush=True)
            if len(checks) != endpoint_count+1:
                raise TransactionError("Closed reference ended before requested native prefix.")
        for path, expected in source_paths.items():
            p = Path(path)
            if (p.stat().st_size, p.stat().st_mtime_ns) != expected:
                raise TransactionError("Closed reference changed during native probe: "+path)
        if sha(ref_manifest_path) != manifest["referenceBindings"]["manifestSha256"]:
            raise TransactionError("Reference manifest changed during native probe.")
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
                   "lastReferenceFrame": last_reference, "lastExactAcceptedFrame": checks[-1]["step"] if checks else None}
        if aero is not None:
            aero.abort()
        write_json(output/"failure.json", failure)
    diagnostics = None
    if aero is not None:
        try:
            diagnostics = aero.diagnostics()
        except Exception as exc:
            diagnostics = {"diagnosticsFailure": repr(exc), "state": aero.state}
    write_json(output/"reference_identity_checks.json", checks)
    write_json(output/"repeated_trial_checks.json", replay_checks)
    completed = failure is None and len(checks) == endpoint_count+1
    manifest.update(status="completed" if completed else "failed", endedUtc=utc(),
                    elapsedWallS=time.perf_counter()-started, failure=failure,
                    exactAcceptedReferenceFrames=len(checks), repeatedTrialChecks=replay_checks,
                    nativeEquivalenceEstablishedForThisPrefix=completed,
                    nativeEquivalenceEstablished=False,  # broader configurations remain untested
                    transactionDiagnostics=diagnostics)
    manifest["outputs"] = {p.name: {"sha256": sha(p), "bytes": p.stat().st_size}
                           for p in output.iterdir() if p.is_file() and p.name != "run_manifest.json"}
    write_json(output/"run_manifest.json", manifest)
    return {"status": manifest["status"], "output": str(output),
            "exactAcceptedReferenceFrames": len(checks), "lastEndpointRequested": endpoint_count,
            "abaEndpointsPassed": [c["endpoint"] for c in replay_checks],
            "failure": failure, "manifestSha256": sha(output/"run_manifest.json")}
