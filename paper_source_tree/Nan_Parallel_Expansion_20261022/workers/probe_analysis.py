"""Real recorded PREFIX comparison at unchanged original source-equivalence tolerances.

Only the first three accepted physical frames and first nine native quarter rows
are compared with the newly completed full control. This is an IPC/isolation
diagnostic, never a full three-cycle design result or physical validation.
"""
from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path

import numpy as np


def compare_prefix(case, reference, original_analysis, criteria_path):
    case, reference = Path(case), Path(reference)
    policy = json.loads(Path(criteria_path).read_text(encoding="utf-8-sig"))["sourceEquivalence"]
    atol, rtol = policy["absoluteTolerance"], policy["relativeTolerance"]
    frames = {}
    passed = True
    with gzip.open(case / "raw_outputs/accepted_frames.jsonl.gz", "rt", encoding="utf-8") as left, \
         gzip.open(reference / "raw_outputs/accepted_frames.jsonl.gz", "rt", encoding="utf-8") as right:
        for index in range(3):
            la, lb = left.readline(), right.readline()
            if not la or not lb:
                raise ValueError("Actual probe/control prefix has fewer than three frames")
            a, b = json.loads(la), json.loads(lb)
            if a["step"] != index or b["step"] != index or a["timestampS"] != b["timestampS"]:
                raise ValueError("Probe and control clocks/indices differ")
            if not np.isclose(a["unwrappedPhaseRad"], b["unwrappedPhaseRad"], rtol=0., atol=1e-12):
                raise ValueError("Probe and control phases differ")
            if index:
                coupling = a["sameTimeCoupling"]
                last = coupling["iterations"][-1]
                if not (coupling["converged"] and last["generalizedLoadGate"]["passed"]
                        and last["actualFullMeshChangeGate"]["passed"]):
                    raise ValueError("Actual probe committed endpoint misses original coupling criteria")
            af, bf = original_analysis.frame_fields(a), original_analysis.frame_fields(b)
            if set(af) != set(bf):
                raise ValueError("Probe/control physical fields differ")
            for field in af:
                x = np.asarray(original_analysis.numeric(af[field]))
                y = np.asarray(original_analysis.numeric(bf[field]))
                if x.shape != y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():
                    raise ValueError("Probe/control physical topology or finite-state mismatch: " + field)
                within = bool(np.all(np.abs(x - y) <= atol + rtol * np.abs(y)))
                entry = frames.setdefault(field, {"scalarComparisons": 0,
                    "maximumAbsDifference": 0., "withinFrozenSourceEquivalence": True})
                entry["scalarComparisons"] += x.size
                entry["maximumAbsDifference"] = max(entry["maximumAbsDifference"],
                    float(np.max(np.abs(x - y), initial=0.)))
                entry["withinFrozenSourceEquivalence"] &= within
                passed &= within
        if left.readline():
            raise ValueError("Probe contains extra accepted frames; it is not the declared two-interval diagnostic")
    tables = {}
    for filename, length in (("history.csv", 3), ("accepted_quarters.csv", 9)):
        with (case / filename).open(newline="", encoding="utf-8") as left, \
             (reference / filename).open(newline="", encoding="utf-8") as right:
            a, b = csv.DictReader(left), csv.DictReader(right)
            if a.fieldnames != b.fieldnames:
                raise ValueError("Probe/control telemetry columns differ")
            rows_a = list(a)
            rows_b = [next(b) for _ in range(length)]
            if len(rows_a) != length:
                raise ValueError("Probe telemetry count differs: " + filename)
            fields = {}
            for key in a.fieldnames:
                x = np.asarray([float(row[key]) for row in rows_a])
                y = np.asarray([float(row[key]) for row in rows_b])
                if not np.isfinite(x).all() or not np.isfinite(y).all():
                    raise ValueError("Probe/control nonfinite telemetry")
                within = bool(np.all(np.abs(x - y) <= atol + rtol * np.abs(y)))
                fields[key] = {"maximumAbsDifference": float(np.max(np.abs(x-y))),
                               "withinFrozenSourceEquivalence": within}
                passed &= within
            tables[filename] = fields
    return {"schema": "isolated-nan-native-prefix-isolation-v1", "case": str(case),
            "reference": str(reference), "sourceEquivalencePassed": bool(passed),
            "comparedAcceptedFrames": 3, "comparedAcceptedQuarterRows": 9,
            "absoluteTolerance": atol, "relativeTolerance": rtol,
            "originalPolicyUnchanged": True, "physicalFields": frames, "telemetry": tables,
            "fullStudyCaseCompleted": False, "physicalValidationEstablished": False,
            "scope": "Two actual coupled native physical intervals; operational worker-isolation diagnostic only"}
