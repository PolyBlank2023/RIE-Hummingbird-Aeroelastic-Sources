"""Offline actual Fluent printed residuals, markers and completed Flow-time rows.

Restarted/repeated clocks are separate sequences. In-progress steps never count
as completed. No cap/count alone is treated as residual convergence.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import uuid

FLOAT = r"(?:[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][-+]?\d+)?|[-+]?(?:inf|nan))"
ROW = re.compile(r"^\s*(\d+)\s+("+FLOAT+r")\s+("+FLOAT+r")\s+("+FLOAT+r")\s+("+FLOAT+r")\s+\d+:\d+:\d+\s+(\d+)\s*$", re.I)
FLOW = re.compile(r"Flow time\s*=\s*("+FLOAT+r")s,\s*time step\s*=\s*(\d+)", re.I)
MARKER = re.compile(r"!\s*(\d+)\s+solution is converged\b", re.I)
NAMES = ("continuity", "x_velocity", "y_velocity", "z_velocity")


def analyze_text(text, target=1e-5):
    if not math.isfinite(target) or target <= 0:
        raise ValueError("Explicit positive finite residual target required")
    steps, pending, markers, selected = [], [], [], []
    sequence = 1
    previous_time = previous_step = previous_last_global = None
    for number, line in enumerate(text.splitlines(), 1):
        row = ROW.match(line)
        if row:
            values = [float(row.group(index).replace("D", "E").replace("d", "e")) for index in range(2, 6)]
            pending.append({"lineNumber": number, "globalIteration": int(row.group(1)),
                            "residuals": dict(zip(NAMES, values)), "remainingCounter": int(row.group(6)),
                            "actualPrintedLine": line})
            selected.append(line)
        matched_marker = MARKER.search(line)
        if matched_marker:
            markers.append({"lineNumber": number, "globalIteration": int(matched_marker.group(1)), "actualPrintedLine": line})
            selected.append(line)
        flow = FLOW.search(line)
        if not flow:
            continue
        time_s, step = float(flow.group(1)), int(flow.group(2))
        if not math.isfinite(time_s):
            raise ValueError("Nonfinite actual Flow-time row")
        restarted = previous_time is not None and (time_s <= previous_time + 1e-14 or step <= previous_step)
        if restarted:
            sequence += 1
        first, last = (pending[0], pending[-1]) if pending else (None, None)
        valid_markers = [marker for marker in markers if last and marker["globalIteration"] == last["globalIteration"]]
        baseline_printed = bool(first and (first["globalIteration"] == 0 or
            (not restarted and previous_last_global is not None and first["globalIteration"] == previous_last_global)))
        inner_count = (last["globalIteration"]-first["globalIteration"]+(0 if baseline_printed else 1)) if last else None
        finite = bool(last and all(math.isfinite(value) for value in last["residuals"].values()))
        met = bool(finite and all(value <= target for value in last["residuals"].values()))
        result = {"sequence": sequence, "flowTimeS": time_s, "timeStep": step,
                  "flowLineNumber": number, "actualFlowLine": line,
                  "printedResidualRows": len(pending), "firstResidualRow": first,
                  "lastResidualRow": last, "explicitConvergedMarker": bool(valid_markers),
                  "actualConvergedMarkers": valid_markers, "otherObservedConvergedMessages": [marker for marker in markers if marker not in valid_markers],
                  "lastResidualsFinite": finite,
                  "allFourLastResidualsAtOrBelowTarget": met,
                  "strictResidualAndExplicitMarkerPassed": bool(met and valid_markers),
                  "observedInnerIterationAdvances": last["globalIteration"]-first["globalIteration"] if last else None,
                  "actualInnerIterationCount": inner_count, "baselineResidualRowPrinted": baseline_printed,
                  "observedInitialRemainingCounter": first["remainingCounter"] if first else None,
                  "lastRemainingCounter": last["remainingCounter"] if last else None,
                  "counterExhaustedWithActualResidualAboveTarget": bool(last and last["remainingCounter"] == 0 and not met)}
        steps.append(result)
        selected.append(line)
        pending, markers = [], []
        previous_time, previous_step = time_s, step
        previous_last_global = last["globalIteration"] if last else None
    sequences = []
    for seq in sorted({step["sequence"] for step in steps}):
        group = [step for step in steps if step["sequence"] == seq]
        sequences.append({"sequence": seq, "completedSteps": len(group),
            "firstFlowTimeS": group[0]["flowTimeS"], "lastFlowTimeS": group[-1]["flowTimeS"],
            "firstTimeStep": group[0]["timeStep"], "lastTimeStep": group[-1]["timeStep"],
            "actualInitialCountersObserved": sorted({step["observedInitialRemainingCounter"] for step in group if step["observedInitialRemainingCounter"] is not None}),
            "explicitConvergedSteps": sum(step["explicitConvergedMarker"] for step in group),
            "lastResidualTargetMetSteps": sum(step["allFourLastResidualsAtOrBelowTarget"] for step in group),
            "strictBothPassedSteps": sum(step["strictResidualAndExplicitMarkerPassed"] for step in group),
            "actualResidualAboveTargetSteps": sum(not step["allFourLastResidualsAtOrBelowTarget"] for step in group),
            "allCompletedStepsStrictlyPassed": all(step["strictResidualAndExplicitMarkerPassed"] for step in group),
            "failureExamples": [step for step in group if not step["strictResidualAndExplicitMarkerPassed"]][:8]})
    return {"targetEachContinuityAndXYZResidual": target, "completedSteps": steps,
        "sequences": sequences, "inProgressResidualRowsAfterLastFlowTime": len(pending),
        "inProgressLastResidualRow": pending[-1] if pending else None,
        "inProgressExplicitMarkers": markers, "selectedActualLines": selected,
        "interpretation": "Actual last printed continuity/XYZ rows plus explicit Fluent solution-is-converged marker BOUND TO LASTGLOBALITERATION, grouped at completedFlowtime. A repeated prior baseline converged message cannot qualify the newstep. Repeated/backwardclock startsanewsequence. Initial row atpreviousglobaliteration oriteration0 is abaseline; otherwisefirstprintedrow is firstactualadvance. Iterationcounterexhaustion alone never establishesconvergence.",
        "CFDNumericalOrPhysicalValidationGranted": False}


def run(transcript, output, target=1e-5, start_byte=0, expected_steps=None, expected_dt=None, start_marker=None):
    if output.exists():
        raise FileExistsError("Preserve previous actual snapshot analysis")
    # Read a fixed current prefix once. Engine can append later; summary covers
    # this observed prefix and does not pretend the live pilot has closed.
    with transcript.open("rb") as stream:
        size = transcript.stat().st_size
        if start_byte < 0 or start_byte > size:
            raise ValueError("Actual transcript start offset outside current file")
        stream.seek(start_byte)
        raw = stream.read(size-start_byte)
    text = raw.decode("utf-8", errors="replace")
    # A partially written trailing line is not parsed as a complete residual row.
    if raw and not raw.endswith((b"\n", b"\r")):
        text = text.rsplit("\n", 1)[0] if "\n" in text else ""
    analyzed = analyze_text(text, target)
    output.mkdir(parents=True)
    selected = analyzed.pop("selectedActualLines")
    (output / "actual_residual_marker_flow_lines.txt").write_text("\n".join(selected)+"\n", encoding="utf-8")
    result = {"schema": "actual-Fluent-completed-timestep-residual-snapshot-v1",
        "createdUtc": dt.datetime.now(dt.timezone.utc).isoformat(), "sourceTranscript": str(transcript.resolve()),
        "sourceStartByte": start_byte, "sourceSnapshotEndByte": start_byte+len(raw),
        "sourcePrefixBytes": len(raw), "sourcePrefixSha256": hashlib.sha256(raw).hexdigest(),
        "sourceMayStillBeRunning": True, "analysisSourceSha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "engineInvoked": False, **analyzed}
    result["expectedCompletedSteps"] = expected_steps
    result["expectedDtS"] = expected_dt
    result["startMarker"] = start_marker
    result["strictExpectedPilotGatePassed"] = bool(expected_steps is not None and expected_dt is not None
        and len(result["sequences"]) == 1 and len(result["completedSteps"]) == expected_steps
        and result["inProgressResidualRowsAfterLastFlowTime"] == 0
        and all(step["timeStep"] == index+1 and abs(step["flowTimeS"]-(index+1)*expected_dt) <= 1e-12
                and step["strictResidualAndExplicitMarkerPassed"] for index, step in enumerate(result["completedSteps"])))
    (output / "summary.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    with (output / "completed_timestep_last_residuals.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["sequence", "time_step", "flow_time_s", "first_global_iter", "last_global_iter", "inner_iteration_advances",
                         "actual_inner_iterations", "initial_counter", "last_counter", *NAMES, "explicit_converged", "last_residuals_met_target", "strict_both_passed"])
        for step in result["completedSteps"]:
            first, last = step["firstResidualRow"], step["lastResidualRow"]
            writer.writerow([step["sequence"], step["timeStep"], step["flowTimeS"],
                first["globalIteration"] if first else None, last["globalIteration"] if last else None,
                step["observedInnerIterationAdvances"], step["actualInnerIterationCount"], step["observedInitialRemainingCounter"], step["lastRemainingCounter"],
                *[last["residuals"][name] if last else None for name in NAMES],
                step["explicitConvergedMarker"], step["allFourLastResidualsAtOrBelowTarget"], step["strictResidualAndExplicitMarkerPassed"]])
    print(json.dumps({"output": str(output), "sourcePrefixBytes": len(raw),
        "completedStepCount": len(result["completedSteps"]), "sequences": result["sequences"],
        "inProgressResidualRows": result["inProgressResidualRowsAfterLastFlowTime"],
        "strictExpectedPilotGatePassed": result["strictExpectedPilotGatePassed"]}, indent=2))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target", type=float, default=1e-5)
    parser.add_argument("--start-byte", type=int, default=0)
    parser.add_argument("--start-marker", type=Path)
    parser.add_argument("--expected-steps", type=int)
    parser.add_argument("--expected-dt", type=float)
    args = parser.parse_args()
    output = args.output or Path(__file__).resolve().parent / ("actual_residual_snapshot_" +
        dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8])
    marker = None
    if args.start_marker:
        marker_value = json.loads(args.start_marker.read_text())
        args.start_byte = marker_value["logStartByte"]
        marker = {"path": str(args.start_marker.resolve()), "sha256": hashlib.sha256(args.start_marker.read_bytes()).hexdigest(), "value": marker_value}
    run(args.transcript, output, args.target, args.start_byte, args.expected_steps, args.expected_dt, marker)


if __name__ == "__main__":
    main()
