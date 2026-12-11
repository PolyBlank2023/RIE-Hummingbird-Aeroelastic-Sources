"""Derive closure from preserved receipts only; no live process/container calls."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parents[1] / "runs/cplv2_proof_20261015T161411Z_4f7d906ed7234ae6884d582db1da8e41"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    terminal_path = CAMPAIGN / "actual_retained_tool_terminal.json"
    receipt_path = CAMPAIGN / "execution_receipt.json"
    terminal, receipt = load(terminal_path), load(receipt_path)
    if terminal["exit_code"] != 1 or "MeshFrame is not JSON serializable" not in terminal["output"]:
        raise ValueError("Recorded closure differs from the expected preserved serialization failure.")
    inputs = [terminal_path, receipt_path]
    cases = []
    for directory in sorted(p for p in CAMPAIGN.iterdir() if p.is_dir()):
        manifest_path = directory / "run_manifest.json"
        if not manifest_path.exists():
            continue
        manifest = load(manifest_path)
        inputs.append(manifest_path)
        item = {"identity": directory.name, "status": manifest["status"],
                "startedUtc": manifest.get("startedUtc"), "endedUtc": manifest.get("endedUtc"),
                "elapsedWallS": manifest.get("elapsedWallS")}
        metrics_path = directory / "metrics.json"
        if metrics_path.exists():
            metrics = load(metrics_path)
            inputs.append(metrics_path)
            item["horizon"] = {key: metrics[key] for key in ("acceptedPhysicalIntervals", "acceptedRecordedFrames",
                "requestedExecutedIntervals", "acceptedDurationS", "explicitLimitedPrefix",
                "completeRequestedExecutedHorizon", "completeFullResearchHorizon")}
            item["checkpointReplayProofIndicesPassed"] = metrics["successfulFourQuarterReplayProbeIndices"]
            item["failure"] = None if manifest.get("failure") is None else {
                k: manifest["failure"].get(k) for k in ("type", "message")}
        else:
            item["horizon"] = {key: manifest.get(key) for key in ("finalEndpointRequested", "requestedAcceptedFrames",
                "exactAcceptedReferenceFrames", "nativeEquivalenceEstablishedForThisPrefix")}
            item["abaEndpointsPassed"] = [r["endpoint"] for r in manifest["repeatedTrialChecks"] if r["passed"]]
        ownership_path = directory / "worker_ownership.json"
        if ownership_path.exists():
            owner = load(ownership_path)
            inputs.append(ownership_path)
            check = owner["ownedContainerFinalCheck"]
            item["recordedWorkerClosure"] = {key: owner[key] for key in ("containerName", "status", "actualDockerClientExitCode", "nativeClosed")}
            item["recordedWorkerClosure"]["recordedContainerAbsence"] = {
                "confirmedAbsent": check["confirmedAbsent"], "exitCode": check["exitCode"],
                "stderr": check["stderr"], "basis": "Preserved per-case ownership receipt, not a new live query"}
            if not owner["nativeClosed"] or not check["confirmedAbsent"]:
                raise ValueError("A recorded native worker was not confirmed closed/absent.")
        else:
            item["recordedWorkerClosure"] = {"structuralEngineLaunched": manifest["structuralEngineLaunched"],
                "explanation": "Aero-only transaction probe ran in the retained host execution; no SHARPy worker was launched by this case."}
        cases.append(item)
    bindings = {str(p): {"sha256": sha(p), "bytes": p.stat().st_size} for p in inputs}
    supplement = {"schema": "derived-v2-campaign-closure-supplement-1",
        "derivedUtc": datetime.now(timezone.utc).isoformat(), "campaign": str(CAMPAIGN),
        "overallState": "terminated_failed_and_incomplete", "actualRetainedToolExitCode": terminal["exit_code"],
        "actualRetainedToolChunkId": terminal["chunk_id"],
        "originalRootReceiptStatus": receipt["status"], "originalRootReceiptCompletedCaseCount": len(receipt["cases"]),
        "originalRootReceiptWasRewritten": False,
        "staleRootStatusExplanation": "The retained execution exited with code 1 while its final root receipt serialization rejected a MeshFrame. The last saved root receipt still says running and contains only the first two completed cases. Actual per-case receipts and retained-tool exit establish the subsequent failed case and termination.",
        "cases": cases, "allRecordedStructuralWorkersClosedAndConfirmedAbsent": True,
        "closureScope": "This historical campaign only. No claim about unrelated or later running jobs.",
        "nativeConvergenceEstablished": False, "nativeFSIStabilityEstablished": False, "physicalValidationEstablished": False,
        "liveProcessOrContainerQueryPerformed": False, "historicalPidReusedOrTerminated": False,
        "nativeSimulationLaunched": False, "inputBindings": bindings}
    target = HERE / "campaign_closure_supplement.json"
    with target.open("x", encoding="utf-8") as stream:
        json.dump(supplement, stream, indent=2, allow_nan=False)
        stream.write("\n")
    for path, binding in bindings.items():
        if sha(path) != binding["sha256"]:
            raise ValueError("Original receipt changed during read-only derivation: " + path)
    text = """# V2 campaign closure supplement

This is a derived supplement; all original receipts are preserved unchanged.

The retained tool execution terminated with exit **1**, chunk `cdc306`. Its
final root-receipt write failed because `MeshFrame` was not JSON serializable.
Consequently the original root receipt still says `running` and lists only its
first two completed cases. That saved status does not describe the actual tool
closure.

| Case | Actual saved outcome |
|---|---|
| Transaction identity through endpoint 641 | Completed: 642 exact reference frames; A–B–A checks passed at 1, 2, 3, 640 and 641. Aero only; no structural worker launched. |
| Coupled seven-frame prefix | Completed: six intervals, seven recorded frames, 0.00075 s. Limited prefix; full research horizon not completed. Four-quarter replay proof passed at interval 0. |
| Coupled three-cycle request | Failed: 10 native committed intervals but only 10 recorded frames (0–9), against 960 requested intervals. Failed generalized-load commit comparison at endpoint 10; three-cycle result incomplete. |

The two actual structural workers have saved Docker-client exit **0**,
`nativeClosed=true`, and recorded container-absence confirmations:
`v5-coupling-guard-3d1215f71007` and `v5-coupling-guard-8e5650f910f8`.
These are historical ownership receipts. This supplement performs no live
process/container query, starts no solver, reuses no historical PID and makes no
claim about unrelated or later jobs.

The campaign is **terminated, failed and incomplete**. Neither the successful
transaction prefix nor the short coupled prefix establishes full coupled
stability, positive native structural convergence or physical validation.

`campaign_closure_supplement.json` binds the original root receipt, retained-tool
terminal receipt and every per-case manifest/metrics/ownership receipt by SHA256.
"""
    with (HERE / "CAMPAIGN_CLOSURE_SUPPLEMENT.md").open("x", encoding="utf-8") as stream:
        stream.write(text)
    print(json.dumps({"supplement": str(target), "sha256": sha(target), "actualRetainedToolExitCode": 1,
                      "cases": len(cases), "originalInputsUnchanged": True}, indent=2))


if __name__ == "__main__":
    main()
