"""Parse OBSERVED Fluent26.1 dimensional vector+projection force report text.

No solver invocation. Native four zone rows are summed ONCE into L/R/pair;
native Net is an independent arithmetic cross-check, never added a second time.
Saved decimal rounding bounds are arithmetic checks, not CFD conservation gates.
"""
import argparse
import csv
import datetime as dt
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import shutil

CLASSIFICATION = Path("D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/console_20261019T175321Z_fb4f5b46/0014_actual_parallel4_wing_classification.json")
PARTS = ("pressure", "viscous", "total")
AXES = ("x", "y", "z")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def number(token):
    token = token.replace("D", "E").replace("d", "e")
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("Nonfinite actual Fluent load/coefficient")
    # Report arithmetic must account for independently rounded printed rows.
    # Zero tokens add no inferred uncertainty; retain the actual bound in output.
    bound = 0.0 if value == 0 else float(Decimal(10) ** Decimal(Decimal(token).as_tuple().exponent)) / 2
    return value, abs(bound)


def zones_from_actual(path):
    actual = json.loads(path.read_text(encoding="utf-8-sig"))["value"]
    if len(actual) != 4 or {int(row["zoneId"]) for row in actual} != {2, 5, 7, 8}:
        raise ValueError("Require this actual current four-zone classification, not guessed identities")
    sides = {row["name"]: ("left" if row["side"] == 0 else "right") for row in actual}
    if len(sides) != 4 or list(sides.values()).count("left") != 2 or list(sides.values()).count("right") != 2:
        raise ValueError("Actual left/right wall-shadow classification is ambiguous")
    return sides


def parse(path, zone_names):
    sections, current = [], None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        text = line.strip()
        force = re.fullmatch(r"Forces(?: - Direction Vector \(([^)]+)\))?", text)
        moment = re.fullmatch(r"Moments - Moment Center \(([^)]+)\)(?: Moment Axis \(([^)]+)\))?", text)
        if force or moment:
            kind = "forces" if force else "moments"
            direction = force.group(1) if force else moment.group(2)
            current = {"kind": kind, "vectorSection": direction is None, "rows": {}, "bounds": {}}
            if moment:
                center = [number(token)[0] for token in moment.group(1).split()]
                if center != [0.0, 0.0, .2]:
                    raise ValueError("Moment center differs from actual WORLD CG[0,0,.2]")
                current["momentCenterWorldM"] = center
            if direction is not None:
                current["direction"] = [number(token)[0] for token in direction.split()]
                if len(current["direction"]) != 3:
                    raise ValueError("Invalid actual projection vector")
            sections.append(current)
            continue
        if current is None or not text or text.startswith(('"', "Zone", "---", "Forces [", "Moments [")):
            continue
        match = re.fullmatch(r"(\S+)\s+(.+)", text)
        if not match:
            raise ValueError("Unexpected report text: " + text)
        name, payload = match.groups()
        if name not in zone_names and name != "Net":
            raise ValueError("Unexpected/extra actual report zone: " + name)
        if name in current["rows"]:
            raise ValueError("Duplicate actual report zone/Net row")
        if current["vectorSection"]:
            groups = re.findall(r"\(([^)]+)\)", payload)
            if len(groups) != 6 or re.sub(r"\([^)]+\)", "", payload).strip():
                raise ValueError("Observed format requires six vector triplets:3dimensional+3coefficient")
            values = [[number(token) for token in group.split()] for group in groups]
            if any(len(group) != 3 for group in values):
                raise ValueError("Report vector is not XYZ")
            # First three are DIMENSIONAL pressure/viscous/total. Never use coefficients.
            current["rows"][name] = [[value for value, _ in group] for group in values[:3]]
            current["bounds"][name] = [[bound for _, bound in group] for group in values[:3]]
        else:
            values = [number(token) for token in payload.split()]
            if len(values) != 6:
                raise ValueError("Observed scalar format requires3dimensional+3coefficient columns")
            current["rows"][name] = [value for value, _ in values[:3]]
            current["bounds"][name] = [bound for _, bound in values[:3]]
    if len(sections) != 2 or sum(section["vectorSection"] for section in sections) != 1:
        raise ValueError("Expected exactly one actual vector table and one projection table")
    if any(set(section["rows"]) != set(zone_names) | {"Net"} for section in sections):
        raise ValueError("Actual report must contain exactly four unique zones and one Net")
    return sections


def arithmetic(vector, projection, sides):
    checks = []
    rows, bounds = vector["rows"], vector["bounds"]
    values = {wing: [[sum(rows[name][part][axis] for name in sides if sides[name] == wing)
                     for axis in range(3)] for part in range(3)] for wing in ("left", "right")}
    values["pair"] = [[values["left"][part][axis] + values["right"][part][axis]
                       for axis in range(3)] for part in range(3)]
    def check(name, difference, printed_bound):
        tolerance = max(1e-12, printed_bound)
        checks.append({"name": name, "difference": difference, "printedRoundingPlusArithmeticBound": tolerance,
                       "passed": abs(difference) <= tolerance})
    for part in range(3):
        for axis in range(3):
            check("four_zone_sum_vs_native_Net_%s_%s" % (PARTS[part], AXES[axis]),
                  values["pair"][part][axis] - rows["Net"][part][axis],
                  sum(bounds[name][part][axis] for name in sides) + bounds["Net"][part][axis])
    for name in rows:
        for axis in range(3):
            check("pressure_plus_viscous_vs_total_%s_%s" % (name, AXES[axis]),
                  rows[name][0][axis] + rows[name][1][axis] - rows[name][2][axis],
                  sum(bounds[name][part][axis] for part in range(3)))
        direction = projection["direction"]
        for part in range(3):
            check("vector_projection_%s_%s" % (name, PARTS[part]),
                  sum(rows[name][part][axis] * direction[axis] for axis in range(3)) - projection["rows"][name][part],
                  sum(abs(direction[axis]) * bounds[name][part][axis] for axis in range(3)) + projection["bounds"][name][part])
    return values, checks


def run(paths, classification, output, receipt_path=None):
    if output.exists():
        raise FileExistsError("Preserve raw/parsed evidence; select fresh output")
    sides = zones_from_actual(classification)
    parsed, vectors, projections = [], {}, []
    all_checks = []
    for path in paths:
        sections = parse(path, sides)
        vector = next(section for section in sections if section["vectorSection"])
        projection = next(section for section in sections if not section["vectorSection"])
        values, checks = arithmetic(vector, projection, sides)
        kind = vector["kind"]
        if projection["kind"] != kind:
            raise ValueError("Vector/projection quantity differs")
        if kind in vectors:
            old = vectors[kind]
            for name in vector["rows"]:
                for part in range(3):
                    for axis in range(3):
                        difference = vector["rows"][name][part][axis] - old["rows"][name][part][axis]
                        if abs(difference) > max(1e-12, vector["bounds"][name][part][axis] + old["bounds"][name][part][axis]):
                            raise ValueError("Repeated XYZ report vectors differ; mixed states/times may have been supplied")
        else:
            vectors[kind] = vector
        projections.append({"kind": kind, "direction": projection["direction"], "source": str(path)})
        parsed.append({"source": str(path), "sha256": sha(path), "kind": kind,
                       "dimensionalUnits": "N" if kind == "forces" else "N m",
                       "perZoneDimensionalPressureViscousTotalXYZ": vector["rows"],
                       "leftRightPairSummedOnce": values, "arithmeticChecks": checks})
        all_checks.extend(checks)
    output.mkdir(parents=True)
    raw = output / "raw_reports"
    raw.mkdir()
    for number, path in enumerate(paths):
        target = raw / ("%02d_" % number + path.name)
        shutil.copyfile(path, target)
        if sha(path) != sha(target):
            raise ValueError("Raw report changed during snapshot")
    expected = {(kind, tuple(1 if i == axis else 0 for i in range(3))) for kind in ("forces", "moments") for axis in range(3)}
    supplied = {(row["kind"], tuple(row["direction"])) for row in projections}
    record = json.loads(receipt_path.read_text()) if receipt_path else None
    result = {"schema": "actual-Fluent261-signed-vector-load-parse-v1", "createdUtc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "formatSource": "Actual initial_force_z_report.txt and initial_moment_x_report.txt from currentFluent26.1 session39349",
        "actualZoneClassification": {"path": str(classification), "sha256": sha(classification), "zoneToWing": sides},
        "allFourZonesUniquePerReport": True, "dimensionalVectorQuantityTypes": sorted(vectors),
        "allSixSignedComponentsAvailableInVectorTables": set(vectors) == {"forces", "moments"},
        "allSixAxisProjectionReportsPresent": expected <= supplied,
        "projectionReportCoverage": projections,
        "reportCollectionCompleteSixFiles": len(paths) == 6 and expected == supplied,
        "arithmeticChecksPassed": all(row["passed"] for row in all_checks),
        "maximumAbsoluteNativeNetMinusFourZoneSum": max(abs(row["difference"]) for row in all_checks if row["name"].startswith("four_zone_sum")),
        "arithmeticPolicy": "Actual printed decimal rounding bounds plus1e-12 arithmetic floor; not CFD conservation/accuracy admission",
        "netCounting": "L=actualleftwall+shadow once,R=actualrightwall+shadow once,pair=L+R; nativeNetcrosscheckonly",
        "flowTimeS": record.get("flowTimeS") if record else None,
        "actualReportReceipt": {"path": str(receipt_path), "sha256": sha(receipt_path)} if receipt_path else None,
        "parsedReports": parsed, "parserSourceSha256": sha(__file__), "engineInvoked": False,
        "CFDAccuracyOrConvergenceQualified": False}
    (output / "parsed_loads.json").write_text(json.dumps(result, indent=2) + "\n")
    with (output / "signed_dimensional_loads.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["quantity", "wing_or_pair", "part", "x", "y", "z", "units"])
        for kind in vectors:
            values = next(row["leftRightPairSummedOnce"] for row in parsed if row["kind"] == kind)
            for wing in ("left", "right", "pair"):
                for part, value in zip(PARTS, values[wing]):
                    writer.writerow([kind, wing, part, *value, "N" if kind == "forces" else "N m"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--report", nargs="+", type=Path)
    group.add_argument("--directory", type=Path)
    parser.add_argument("--classification", type=Path, default=CLASSIFICATION)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = None
    if args.directory:
        paths = [args.directory / (kind + "_" + axis + ".txt") for kind in ("forces", "moments") for axis in AXES]
        if not all(path.is_file() for path in paths):
            raise FileNotFoundError("Six actual dimensional XYZ report files not yet complete")
        receipt = args.directory / "actual_report_receipt.json"
        if not receipt.is_file():
            raise FileNotFoundError("Actual report collection time/arguments receipt required")
    else:
        paths = args.report
    result = run(paths, args.classification, args.output, receipt)
    print(json.dumps({"output": str(args.output), "arithmeticChecksPassed": result["arithmeticChecksPassed"],
        "sixAxisReportCollectionComplete": result["reportCollectionCompleteSixFiles"],
        "sixSignedComponentsInVectorTables": result["allSixSignedComponentsAvailableInVectorTables"],
        "maximumNativeNetArithmeticDifference": result["maximumAbsoluteNativeNetMinusFourZoneSum"],
        "flowTimeS": result["flowTimeS"], "engineInvoked": False}, indent=2))
    return 0 if result["arithmeticChecksPassed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
