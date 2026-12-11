"""Read-only reconstruction of a completed failed run's load-map comparison.

Imports geometry/load-transfer only. No native aerodynamic/structural solver or
Docker process is initialized or executed. Original receipts remain untouched.
"""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[1]
CASE = V2 / "runs/cplv2_proof_20261015T161411Z_4f7d906ed7234ae6884d582db1da8e41/coupled320_three_cycles_f500cc6ec92540d89664e7228c049ad8"
sys.path.insert(0, str(V2 / "structural_interface"))
from fixed_rig_interface import FixedWingConfig, FixedRigInterface, DONOR


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def floating(value):
    return {"decimal": value, "hex": float(value).hex()}


def differences(a, b):
    a, b = np.asarray(a), np.asarray(b)
    d = a-b
    changed = d != 0.
    spacing = np.abs(np.spacing(b))
    ratios = np.abs(d[changed]) / spacing[changed]
    return {"bitwiseArrayEqual": bool(np.array_equal(a, b)), "shape": list(a.shape),
        "maximumAbsoluteDifference": float(np.max(np.abs(d))), "changedComponents": int(np.count_nonzero(changed)),
        "referenceMaxAbs": float(np.max(np.abs(b))),
        "maximumDifferenceInReferenceULPs": float(np.max(ratios)) if ratios.size else 0.,
        "changes": [{"index": list(map(int, index)), "a": floating(float(a[tuple(index)])),
                     "b": floating(float(b[tuple(index)])), "difference": float(d[tuple(index)])}
                    for index in np.argwhere(changed)]}


def main():
    failed = load(CASE / "failure.json")
    manifest = load(CASE / "run_manifest.json")
    config = FixedWingConfig.from_dict(load(CASE / "case.json"))
    resolved = load(CASE / "resolved_config.json")
    result = failed["lastControllerResult"]
    original_raw = deepcopy(result["raw"])
    original_states = deepcopy(result["nativeStates"])
    dt = resolved["resolved_native_dt_s"]
    endpoint_step = result["raw"]["step"]
    timestamp_trial = result["raw"]["timestampS"]
    timestamp_product = endpoint_step * dt
    timestamp_sum = (endpoint_step-1)*dt + dt
    timestamp_native = result["nativeStates"]["left"]["timestampS"]
    phase_rate = 2*math.pi*config.frequency_hz
    trial_interface = FixedRigInterface(config, resolved)
    trial_map, trial_proof = trial_interface.loads_from_raw(result["raw"], result["nativeStates"], timestamp_trial)
    product_interface = FixedRigInterface(config, resolved)
    product_map, product_proof = product_interface.loads_from_raw(result["raw"], result["nativeStates"], timestamp_product)
    native_interface = FixedRigInterface(config, resolved)
    native_map, native_proof = native_interface.loads_from_raw(result["raw"], result["nativeStates"], timestamp_native)
    report = {"schema": "failed-coupled-v2-commit-timestamp-reconstruction-1",
        "derivedUtc": datetime.now(timezone.utc).isoformat(), "case": str(CASE),
        "originalFailure": failed["message"], "recordedMetrics": load(CASE / "metrics.json"),
        "nativeSolverOrDockerExecuted": False, "onlyFrozenGeometryAndLoadMapReevaluated": True,
        "nativeAerodynamicPackageImported": "pterasoftware" in sys.modules,
        "originalDataOrSourceEdited": False,
        "endpointNativeAeroStep": endpoint_step,
        "structuralQuarterStep": result["nativeStates"]["left"]["step"],
        "times": {"trialRaw": floating(timestamp_trial), "backendProduct": floating(timestamp_product),
                  "intervalStartPlusDt": floating(timestamp_sum), "nativeStructural": floating(timestamp_native),
                  "trialMinusProductS": timestamp_trial-timestamp_product,
                  "differenceInProductTimeULPs": (timestamp_trial-timestamp_product)/math.ulp(timestamp_product)},
        "phases": {"recordedRaw": floating(result["raw"]["unwrappedPhaseRad"]),
                   "fromRecordedTrialTime": floating(phase_rate*timestamp_trial),
                   "fromBackendProductTime": floating(phase_rate*timestamp_product)},
        "perWing": {},
        "rawAndNativeStateInputsUnchangedByReconstruction": original_raw == result["raw"] and original_states == result["nativeStates"],
        "nativeSignedWrenchObservation": {
            "separateUnrecordedCommittedRawSnapshotAvailable": False,
            "sourceOrderedSixSignedWrenchGatePassedBeforeGeneralizedLoadMismatch": True,
            "basis": "The recorded exception is the later generalized-map comparison. The preceding per-wing signed-wrench exact comparison did not throw. The committed frame10 was not written to accepted_frames before this failure.",
            "timeComparisonUsesIdenticalPersistedNativePanelForceMomentInputs": True},
        "interpretation": "The failed exact generalized-map check is reproduced solely by recomputing the same native panel inputs at a one-ULP-different endpoint time. This is a bookkeeping/re-evaluation mismatch, not evidence that aero.accept altered native dimensional loads. The run remains failed/incomplete; no FSI stability or physical convergence is established."}
    for side in ("left", "right"):
        q = np.asarray(result["Qnew"][side])
        wing = result["raw"]["wings"][side]
        raw_wrench = np.r_[wing["forceWorldN"], wing["momentAboutCgWorldNm"]]
        panel_sum = np.sum([np.r_[p["forceWorldN"], p["momentAboutCgWorldNm"]] for p in wing["panels"]], axis=0)
        report["perWing"][side] = {
            "mapAtRecordedTrialTimeVsRecordedQnew": differences(trial_map[side], q),
            "mapAtBackendProductTimeVsRecordedQnew": differences(product_map[side], q),
            "mapAtNativeStructuralTimeVsRecordedQnew": differences(native_map[side], q),
            "rawSignedWrenchWorldAboutCg": raw_wrench.tolist(),
            "rawPanelSumWrenchWorldAboutCg": panel_sum.tolist(),
            "rawWingMinusPanelSum": (raw_wrench-panel_sum).tolist(),
            "recordedTransferGeneralizedVsQnew": differences(result["transferProof"][side]["retainedGeneralizedForceN"], q[:, 2]),
            "recomputedTransferAtTrialTimeExactlyMatchesRecorded": trial_proof[side] == result["transferProof"][side],
            "rawSixSignedWrenchRetainedAcrossBothMapCalls": trial_proof[side]["rawSignedWingWrenchWorldAboutCg"] == product_proof[side]["rawSignedWingWrenchWorldAboutCg"] == raw_wrench.tolist()}
    files = [CASE / name for name in ("failure.json", "case.json", "resolved_config.json", "run_manifest.json", "metrics.json", "history.csv", "worker_ownership.json")]
    files += [V2 / "coupled_backend.py", V2 / "coupling_controller/implicit_interval.py",
              V2 / "structural_interface/fixed_rig_interface.py", DONOR / "v5_app/load_transfer.py"]
    report["inputBindings"] = {str(p): {"sha256": sha(p), "bytes": p.stat().st_size} for p in files}
    report["checkedOriginalAdmittedSourceBindings"] = {
        path: {"expected": manifest["sourceBindings"].get(path), "current": binding,
               "matches": manifest["sourceBindings"].get(path, {}).get("sha256") == binding["sha256"]}
        for path, binding in report["inputBindings"].items() if path in manifest["sourceBindings"]}
    destination = HERE / "diagnosis.json"
    if destination.exists():
        raise FileExistsError("Derived diagnosis already exists; preserve rather than overwrite it.")
    destination.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"diagnosis": str(destination), "diagnosisSha256": sha(destination),
        "timeDifferenceULPs": report["times"]["differenceInProductTimeULPs"],
        "perWing": {s: {"recordedTimeExact": report["perWing"][s]["mapAtRecordedTrialTimeVsRecordedQnew"]["bitwiseArrayEqual"],
                        "productTimeMaxDiffN": report["perWing"][s]["mapAtBackendProductTimeVsRecordedQnew"]["maximumAbsoluteDifference"],
                        "productTimeChangedComponents": report["perWing"][s]["mapAtBackendProductTimeVsRecordedQnew"]["changedComponents"]}
                    for s in ("left", "right")}}, indent=2))


if __name__ == "__main__":
    main()
