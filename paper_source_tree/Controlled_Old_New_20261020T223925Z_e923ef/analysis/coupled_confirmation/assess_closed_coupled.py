"""Independent offline assessment; no solver imports, sessions or live queries.

Default prints a plan. --assess-closed requires a parent-saved genuine completed
tool terminal before reading the execution receipt or any scientific output.
Numerical acceptance summaries are checked against the original policy; these
checks do not establish a positive native structural convergence flag/accuracy.
"""
from pathlib import Path
import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import tempfile

HERE = Path(__file__).resolve().parent
CAMP = HERE.parents[1]
EXPECTED = ("baseline80", "fixture_ry90_80")
AXES = ("Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm")
CHANNELS = tuple(s+"_"+a for s in ("left", "right", "total") for a in AXES)
POLICY = Path("D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v3/coupling_policy.json")


def bind(path):
    path = Path(path).resolve(); digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            digest.update(block)
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def verify(path, record):
    actual = bind(path)
    if actual["sha256"] != record["sha256"] or actual["bytes"] != record["bytes"]:
        raise ValueError("Closed source/output binding differs: "+str(path))
    return actual


def near(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-12)


def finite_flat(value):
    if isinstance(value, (list, tuple)):
        return all(finite_flat(x) for x in value)
    return isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value)


def mean_interval(times, values, start, end):
    """Exact trapezoidal integral of the saved piecewise-linear trace/window."""
    if not times or not start < end or times[0] > start or times[-1] < end:
        raise ValueError("A complete recorded window is required; extrapolation rejected")
    terms = []
    for i in range(len(times)-1):
        lo, hi = max(times[i], start), min(times[i+1], end)
        if hi <= lo:
            continue
        slope = (values[i+1]-values[i])/(times[i+1]-times[i])
        y0 = values[i]+slope*(lo-times[i]); y1 = values[i]+slope*(hi-times[i])
        terms.append((hi-lo)*(y0+y1)/2)
    return math.fsum(terms)/(end-start)


def csv_rows(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    converted = [{k: float(v) for k, v in row.items()} for row in rows]
    if any(not all(math.isfinite(v) for v in row.values()) for row in converted):
        raise ValueError("Nonfinite value in accepted CSV: "+str(path))
    return converted


def check_gate(gate, atol, rtol):
    if not (gate.get("passed") is True and gate.get("componentsExceedingTolerance") == 0
            and gate.get("maxComponentwiseToleranceRatio", math.inf) <= 1
            and gate.get("absoluteTolerance") == atol and gate.get("relativeTolerance") == rtol):
        raise ValueError("Saved accepted gate does not meet original declared componentwise criterion")


def terminal_first(run):
    path = run/"actual_retained_tool_terminal.json"
    terminal = load(path)  # Deliberately before any potentially mutable run file.
    if terminal.get("session_id") is not None:
        raise ValueError("Tool terminal still carries a running session")
    codes = [terminal[k] for k in ("exit_code", "actualExitCode", "exitCode") if k in terminal]
    if not codes or any(type(v) is not int for v in codes) or len(set(codes)) != 1:
        raise ValueError("Completed genuine integer terminal exit code required")
    if codes[0] not in (0, 1):
        raise ValueError("Unexpected parent terminal; preserve and assess operational failure separately")
    return bind(path), codes[0]


def parse_accepted(path, history, quarters, metrics, policy, dt, policy_sha):
    count = 0; gates = 0; native_guards = 0; maximum_ratio = 0.; iterations = []
    force_error = 0.; tip_error = 0.
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            frame = json.loads(line); i = count
            if i >= len(history) or frame["step"] != i or not near(frame["timestampS"], i*dt):
                raise ValueError("Accepted JSONL/CSV endpoint clock/count mismatch")
            if frame.get("endpointTransaction", {}).get("accepted") is not True:
                raise ValueError("Uncommitted endpoint in accepted archive")
            if frame.get("nativeConvergenceEstablished") is not False:
                raise ValueError("Do not promote observation guards to native structural convergence")
            row = history[i]
            total = list(frame["forceWorldN"])+list(frame["momentAboutCgWorldNm"])
            for j, a in enumerate(AXES):
                force_error = max(force_error, abs(total[j]-row[a]))
                if not near(total[j], row[a]):
                    raise ValueError("Accepted total load differs from CSV")
            for side in ("left", "right"):
                wing = frame["wings"][side]
                wrench = list(wing["forceWorldN"])+list(wing["momentAboutCgWorldNm"])
                if not finite_flat(wrench):
                    raise ValueError("Nonfinite accepted signed wrench")
                for j, a in enumerate(AXES):
                    force_error = max(force_error, abs(wrench[j]-row[side+"_"+a]))
                    if not near(wrench[j], row[side+"_"+a]):
                        raise ValueError("Accepted wing load differs from CSV")
                state = frame["liveStructuralStates"][side]
                if state["step"] != 4*i or not near(state["timestampS"], i*dt):
                    raise ValueError("Accepted structural endpoint clock mismatch")
                for key in ("nodesAM", "referenceNodesAM", "velocityAMps", "accelerationAMps2"):
                    if not finite_flat(state[key]):
                        raise ValueError("Nonfinite accepted native material state")
                if i:
                    guard = state.get("structuralGuard") or {}
                    if not (guard.get("nativeStepReturned") is True and guard.get("finiteArraysPassed") is True
                            and guard.get("nativeFailureMarkerObserved") is False
                            and guard.get("nativeConvergenceEstablished") is False):
                        raise ValueError("Accepted endpoint lacks original finite/native-output observation guard")
                    native_guards += 1
                tip = [state["nodesAM"][-1][2]-state["referenceNodesAM"][-1][2],
                       state["velocityAMps"][-1][2], state["accelerationAMps2"][-1][2]]
                qrow = quarters[4*i]
                for j, name in enumerate(("tip_z_m", "tip_velocity_z_mps", "tip_acceleration_z_mps2")):
                    tip_error = max(tip_error, abs(tip[j]-qrow[side+"_"+name]))
                    if not near(tip[j], qrow[side+"_"+name]):
                        raise ValueError("Accepted quarter tip differs from endpoint state")
            if i:
                diag = frame["sameTimeCoupling"]
                if not (diag.get("converged") is True and diag.get("policySha256") == policy_sha
                        and diag.get("positiveStructuralConvergenceEstablished") is False
                        and diag.get("physicalValidationEstablished") is False):
                    raise ValueError("Invalid accepted same-time numerical-policy summary")
                its = diag["iterations"]; final = its[-1]
                n = len(its)
                if not (2 <= n <= policy["maximumIterationsPerInterval"] and final["iteration"] == n
                        and frame["sameTimeCouplingIterations"] == n and row["coupling_iterations"] == n
                        and final.get("converged") is True):
                    raise ValueError("Accepted iteration count/first-mesh criterion mismatch")
                check_gate(final["generalizedLoadGate"], policy["generalizedLoadAbsoluteToleranceN"],
                           policy["generalizedLoadRelativeTolerance"])
                geometry = final["actualFullMeshChangeGate"]
                if not (geometry.get("passed") is True and geometry.get("firstTrialHasNoPreviousMesh") is False):
                    raise ValueError("Accepted geometry gate is not a same-endpoint mesh change")
                for side in ("left", "right"):
                    check_gate(geometry["perWing"][side], policy["interfaceGeometryAbsoluteToleranceM"],
                               policy["interfaceGeometryRelativeTolerance"])
                maximum_ratio = max(maximum_ratio, final["generalizedLoadGate"]["maxComponentwiseToleranceRatio"],
                                    geometry["maxComponentwiseToleranceRatio"])
                gates += 1; iterations.append(n)
            count += 1
    if count != len(history) or gates != max(0, len(history)-1):
        raise ValueError("Accepted raw archive count differs from actual metrics/history")
    if iterations != metrics["acceptedEndpointCouplingIterations"][:gates]:
        raise ValueError("Accepted coupling iteration history differs from metrics")
    return {"acceptedRawFramesReparsed": count, "acceptedEndpointNumericalGateSummariesVerified": gates,
            "endpointNativeObservationGuardsVerified": native_guards,
            "maximumAcceptedComponentwiseToleranceRatio": maximum_ratio,
            "maximumCSVVersusAcceptedLoadDifferenceSI": force_error,
            "maximumCSVQuarterVersusEndpointTipDifferenceSI": tip_error,
            "minimumCouplingIterations": min(iterations) if iterations else None,
            "maximumCouplingIterations": max(iterations) if iterations else None,
            "gateVerificationScope": "Independent parsing/numeric consistency of saved accepted summaries and policy; native/FSI/physical accuracy not established; discarded trial stencils not recomputed."}


def assess_case(run, item, protocol, policy, policy_binding):
    label = item["label"]; directory = Path(item["output"]).resolve()
    if label not in EXPECTED or directory != (run/label).resolve():
        raise ValueError("Foreign/unknown coupled case")
    result = {"case": label, "status": "failed", "actualChildExitCode": item["actualChildExitCode"],
              "directory": str(directory), "workerActuallyCreated": False,
              "physicalValidationEstablished": False, "numericalConvergenceEstablished": False}
    paths = {name: directory/name for name in ("run_manifest.json", "history.csv", "metrics.json",
             "accepted_quarters.csv", "worker_ownership.json", "raw_outputs/accepted_frames.jsonl.gz")}
    bindings = []
    child_path = Path(item["resultFile"]).resolve()
    if child_path != (run/(label+"_child_result.json")).resolve():
        raise ValueError("Foreign child result path")
    if child_path.exists():
        child = load(child_path); result["childResult"] = bind(child_path); bindings.append(bind(child_path))
        if child["actualChildReturnCode"] != item["actualChildExitCode"]:
            raise ValueError("Actual retained child and result exit differ")
    if paths["worker_ownership.json"].exists():
        own = load(paths["worker_ownership.json"]); result["workerOwnership"] = bind(paths["worker_ownership.json"])
        bindings.append(result["workerOwnership"])
        result["workerActuallyCreated"] = own.get("createdByThisFreshBackend") is True
        result["actualOwnedWorkerSafelyClosed"] = (own.get("nativeClosed") is True
            and type(own.get("actualDockerClientExitCode")) is int
            and own.get("ownedContainerFinalCheck", {}).get("confirmedAbsent") is True)
        if not result["actualOwnedWorkerSafelyClosed"]:
            raise ValueError("Parent release conflicts with saved own worker closure")
    if not paths["run_manifest.json"].exists():
        result["failureSummary"] = {"type": "NoBackendManifest", "message": "Returned child did not leave a backend manifest; no completed native horizon inferred"}
        return result, bindings, []
    manifest = load(paths["run_manifest.json"]); result["manifest"] = bind(paths["run_manifest.json"])
    bindings.append(result["manifest"])
    if manifest["schema"] != "native-elastic-velocity-coupled-v1" or manifest["status"] not in ("completed", "failed"):
        raise ValueError("Not a final returned coupled backend manifest")
    if manifest["numericalCouplingPolicySha256"] != policy_binding["sha256"]:
        raise ValueError("Scientific coupling policy changed")
    for path, record in manifest["sourceBindings"].items():
        bindings.append(verify(path, record))
    for relative, record in manifest.get("outputs", {}).items():
        path = (directory/relative).resolve()
        if not path.is_relative_to(directory):
            raise ValueError("Output escaped owned case")
        bindings.append(verify(path, record))
    cfg = manifest["resolvedConfig"]
    if not (cfg["steps_per_cycle"] == 80 and cfg["cycle_count"] == 4 and cfg["num_intervals"] == 320
            and near(cfg["resolved_native_dt_s"], .0005) and near(cfg["resolved_structural_dt_s"], .000125)
            and near(cfg["resolved_duration_s"], .16)):
        raise ValueError("Not the declared80×4 confirmation")
    case_protocol = next(x for x in protocol["cases"] if x["label"] == label)
    if manifest["explicitConfigOverrides"] != case_protocol["overrides"]:
        raise ValueError("Actual overrides differ from frozen before-run protocol")
    expected_q = ([1., 0., 0., 0.] if label == "baseline80" else
                  [math.sqrt(.5), 0., math.sqrt(.5), 0.])
    if not all(near(x, y) for x, y in zip(cfg["quaternion_body_to_world"], expected_q)):
        raise ValueError("Fixture quaternion differs from declared physical case")
    result["resolvedConfig"] = cfg
    failure = manifest.get("failure") or {}
    result["failureSummary"] = {k: failure[k] for k in ("type", "message") if k in failure} or None
    if not paths["metrics.json"].exists():
        result["failureSummary"] = result["failureSummary"] or {"type": "NoFinalMetrics", "message": "No full-horizon success inferred"}
        return result, bindings, []
    metrics = load(paths["metrics.json"]); result["metrics"] = bind(paths["metrics.json"])
    if metrics != manifest["metrics"]:
        raise ValueError("Final metrics and manifest differ")
    for flag in ("nativeConvergenceEstablished", "temporalRefinementEstablished", "nativeFSIStabilityEstablished", "physicalValidationEstablished"):
        if metrics.get(flag) is not False:
            raise ValueError("Unsupported qualification flag: "+flag)
    history = csv_rows(paths["history.csv"]); quarters = csv_rows(paths["accepted_quarters.csv"])
    result["history"] = bind(paths["history.csv"]); result["acceptedQuarters"] = bind(paths["accepted_quarters.csv"])
    dt = cfg["resolved_native_dt_s"]
    for i, row in enumerate(history):
        if row["step"] != i or not near(row["time_s"], i*dt) or not near(row["phase_rad"], 2*math.pi*25*i*dt):
            raise ValueError("History clock/phase sequence changed")
    for i, row in enumerate(quarters):
        if row["native_step"] != i or not near(row["time_s"], i*dt/4):
            raise ValueError("Accepted structural-quarter clock sequence changed")
    n = metrics["acceptedPhysicalIntervals"]
    if not (len(history) == metrics["acceptedRecordedFrames"] and len(quarters) == metrics["acceptedRecordedNativeQuarterRows"]):
        raise ValueError("Accepted endpoint/quarter counts differ from metrics")
    if manifest["status"] == "completed" and not (len(history) == n+1 and len(quarters) == 4*n+1):
        raise ValueError("Completed horizon has missing cold/endpoint/quarter rows")
    pair_errors = {a: max((abs(r[a]-r["left_"+a]-r["right_"+a]) for r in history), default=0.) for a in AXES}
    if any(not all(near(r[a], r["left_"+a]+r["right_"+a]) for r in history) for a in AXES):
        raise ValueError("Signed per-wing forces/moments do not sum to recorded total")
    result.update(acceptedPhysicalIntervals=n, acceptedRecordedFrames=len(history),
                  acceptedRecordedNativeQuarterRows=len(quarters),
                  actualAcceptedDurationS=history[-1]["time_s"] if history else 0.,
                  pairSummationMaximumErrorsSI=pair_errors,
                  acceptedPhysicalIntervalsMatchRecordedEndpoints=(n == max(0, len(history)-1)),
                  completeQuarterRowsForEveryRecordedEndpoint=(not history or len(quarters) >= 4*(len(history)-1)+1))
    if history:
        if result["completeQuarterRowsForEveryRecordedEndpoint"]:
            result["acceptedEvidenceVerification"] = parse_accepted(paths["raw_outputs/accepted_frames.jsonl.gz"],
                history, quarters, metrics, policy, dt, policy_binding["sha256"])
        elif manifest["status"] == "failed":
            result["acceptedEvidenceVerificationUnavailableReason"] = "Failed recording ended before all quarter telemetry for its last recorded endpoint; no full-horizon qualification. Raw files and hashes retained."
    complete = (manifest["status"] == "completed" and item["actualChildExitCode"] == 0 and n == 320
                and len(history) == 321 and len(quarters) == 1281 and metrics["completeRequestedExecutedHorizon"] is True
                and metrics["completeFullResearchHorizon"] is True and result.get("actualOwnedWorkerSafelyClosed") is True)
    if manifest["status"] == "completed" and not complete:
        raise ValueError("Completed manifest lacks independent horizon/closure evidence")
    result["status"] = "completed" if complete else "failed"
    result["sameTimeCoupledHorizonCompleted"] = complete
    result["hasCompleteCycle4"] = bool(history and history[0]["time_s"] <= .12 and history[-1]["time_s"] >= .16)
    means = []
    if result["hasCompleteCycle4"]:
        times = [r["time_s"] for r in history]
        for channel in CHANNELS:
            column = channel if not channel.startswith("total_") else channel[len("total_"):]
            value = mean_interval(times, [r[column] for r in history], .12, .16)
            means.append({"case": label, "channel": channel, "start_s": .12, "end_s": .16, "signed_mean_SI": value,
                          "unit": "Nm" if "_M" in channel else "N"})
        result["cycle4Mean18SI"] = {r["channel"]: r["signed_mean_SI"] for r in means}
        result["cycle4SignedPairLiftMeanMN"] = result["cycle4Mean18SI"]["total_Fz_N"]*1000
    result["coupledCompletionIsNativeFSIAccuracyOrPhysicalValidation"] = False
    return result, bindings, means


def assess(run, output):
    run = Path(run).resolve(); output = Path(output).resolve()
    if not run.is_relative_to(CAMP/"new_engine/coupled_confirmation/runs"):
        raise ValueError("Only this independent owned coupled campaign is accepted")
    terminal, exit_code = terminal_first(run)
    receipt_path = run/"execution_receipt.json"; receipt = load(receipt_path)
    if not (receipt["schema"] == "controlled-coupled-confirmation80x4-v1" and receipt["status"] in ("completed", "failed")
            and receipt["driverReturnCode"] == exit_code and receipt["ownershipReleased"] is True
            and receipt.get("operationalCleanupUnresolved") is not True
            and receipt["actualOwnedClosureEvidence"]["safeToReleaseOwnLease"] is True
            and receipt["actualOwnedClosureEvidence"]["freshDockerAbsence"]["confirmedAbsent"] is True):
        raise ValueError("Actual parent completion/ownership closure not established")
    protocol_path = run/"PROTOCOL_BEFORE_COUPLED.json"; protocol = load(protocol_path)
    if receipt["owner"] != protocol["owner"] or {x["label"] for x in protocol["cases"]} != set(EXPECTED):
        raise ValueError("Before-run owner/case protocol mismatch")
    bindings = [terminal, bind(receipt_path), bind(protocol_path), bind(__file__)]
    for item in protocol["sourceBindings"]:
        bindings.append(verify(item["path"], item))
    policy_binding = bind(POLICY); policy = load(POLICY); bindings.append(policy_binding)
    cases = []; means = []
    labels = [x["label"] for x in receipt["cases"]]
    if len(set(labels)) != len(labels) or set(labels)-set(EXPECTED):
        raise ValueError("Duplicate/foreign retained child records")
    for item in receipt["cases"]:
        row, source, values = assess_case(run, item, protocol, policy, policy_binding)
        cases.append(row); bindings.extend(source); means.extend(values)
    completed = sum(x["status"] == "completed" for x in cases)
    status = ("completed" if completed == 2 and exit_code == 0 else "completed_with_failures" if completed else "failed")
    if not output.is_relative_to(HERE):
        raise ValueError("Write only a fresh assessment folder under analysis/coupled_confirmation")
    output.mkdir(parents=True, exist_ok=False)
    if means:
        with (output/"cycle4_signed18_component_means.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(means[0])); writer.writeheader(); writer.writerows(means)
    summary = {"schema": "independent-closed-coupled-confirmation-analysis-v1", "status": status,
        "createdUtc": datetime.now(timezone.utc).isoformat(), "stepsPerCycle": 80, "cycles": 4,
        "physicalValidationEstablished": False, "numericalConvergenceEstablished": False,
        "sourceExecutionReceipt": bind(receipt_path), "terminal": terminal,
        "parentActualExitCode": exit_code, "sourceProtocol": bind(protocol_path), "sourcePolicy": policy_binding,
        "resultBindings": list({x["path"]: x for x in bindings}.values()), "caseResults": cases,
        "actualCoupledSHARPyCasesStarted": sum(x["workerActuallyCreated"] for x in cases),
        "actualCoupledSHARPyCasesCompleted": completed, "completedCases": completed,
        "attemptedReturnedCases": len(cases), "missingPlannedCaseRecords": sorted(set(EXPECTED)-set(labels)),
        "meanDefinition": "Signed WORLD+Z pair lift; fourth-cycle trapezoidal means over.12–.16s. All18 signed force/moment means use the same common-CG WORLD frame; no clipping, fitted scale or phase alignment.",
        "scope": "Fresh coupled confirmation is separate from held-recorded-response aerodynamic replay. Safe closure is not scientific completion. Numerical endpoint acceptance does not establish native FSI, temporal or physical accuracy.",
        "reportingConventions": {"forceUnit": "N", "momentUnit": "Nm", "liftUnit": "mN", "numericalGateThresholdsChanged": False,
            "analysisConsistencyTolerance": "CSV/raw serialization comparison only: abs1e-12+relative1e-10; not a solver-convergence gate"}}
    write(output/"analysis.json", summary)
    write(output/"assessment_receipt.json", {"analysis": bind(output/"analysis.json"),
        "tables": [bind(output/"cycle4_signed18_component_means.csv")] if means else [],
        "terminalFirstReadRequired": True, "nativeOrDockerQueriedOrExecuted": False})
    print(json.dumps({"analysis": bind(output/"analysis.json"), "status": status,
                      "completedCases": completed, "parentActualExitCode": exit_code}))
    return 0


def source_checks():
    assert near(mean_interval([0., .5, 1.], [2., 2., 2.], .2, .8), 2.)
    assert near(mean_interval([0., .25, 1.], [0., -.5, -2.], .2, .8), -1.)
    try:
        mean_interval([0., 1.], [0., 1.], -.1, .5)
    except ValueError:
        pass
    else:
        raise AssertionError("Extrapolation fixture must fail")
    with tempfile.TemporaryDirectory(prefix="closed_terminal_fixture_", dir=HERE) as temp:
        root = Path(temp)
        for code in (0, 1):
            write(root/"actual_retained_tool_terminal.json", {"exit_code": code, "session_id": None})
            assert terminal_first(root)[1] == code
        write(root/"actual_retained_tool_terminal.json", {"exit_code": 0, "session_id": 999})
        try:
            terminal_first(root)
        except ValueError:
            pass
        else:
            raise AssertionError("An active terminal must fail before reading run outputs")
    write(HERE/"source_readiness.json", {"schema": "closed-coupled-assessor-source-readiness-v1",
        "analysisSource": bind(__file__), "sourceChecksPassed": True,
        "checks": ["constant-window integral", "signed linear/window integral", "extrapolation rejection",
                   "closed success terminal", "closed failed terminal retained", "active terminal rejection"],
        "nativeOrDockerQueriedOrExecuted": False, "actualFutureRunRead": False,
        "futureOutputSchema": "independent-closed-coupled-confirmation-analysis-v1"})
    print(json.dumps({"readiness": bind(HERE/"source_readiness.json")}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assess-closed", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--source-checks", action="store_true")
    args = parser.parse_args()
    if args.source_checks:
        source_checks(); return 0
    if args.assess_closed:
        if args.out is None:
            parser.error("--out must name a fresh independent assessment folder")
        return assess(args.assess_closed, args.out)
    print(json.dumps({"mode": "source-only plan", "futureSchema": "independent-closed-coupled-confirmation-analysis-v1",
        "expectedCases": EXPECTED, "stepsPerCycle": 80, "cycles": 4,
        "terminalBeforeAnyRunRead": True, "noEngineOrProcessQuery": True}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
