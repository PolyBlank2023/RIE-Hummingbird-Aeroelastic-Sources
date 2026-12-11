"""Bind the viewed layout and unchanged closed inputs; no native execution."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def binding(path):
    path = Path(path)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


report_path = HERE/"matched_comparison.json"
report = json.loads(report_path.read_text())
for source in report["inputs"]:
    if binding(source["path"])["sha256"] != source["sha256"]:
        raise ValueError("Closed original input changed: "+source["path"])
receipt = {"schema": "matched-coupling-plot-source-and-visual-qa-1", "completedUtc": datetime.now(timezone.utc).isoformat(),
    "scientificAnalysis": {"actualToolChunkId": "5d986f", "actualExitCode": 0, "report": binding(report_path)},
    "layout2Render": {"actualToolChunkId": "ac24f1", "actualExitCode": 0,
                      "source": binding(HERE/"render_comparison_layout2.py"), "recomputedScientificValues": False},
    "viewedPng": binding(HERE/"matched_coupling_first_three_cycles_layout2.png"),
    "vectorFigure": binding(HERE/"matched_coupling_first_three_cycles_layout2.svg"),
    "actualViewImageInspectionCompleted": True,
    "visualObservations": ["Both actual cycles2–3 traces, signed Fz axis and native time axis are visible.",
        "Inclusive band comparison shows cycles1–3, later-failed label and separate numeric cycle3 values.",
        "Layout2 annotation sits between the curves without covering them; titles, legend, units and footer are legible."],
    "sourceAndDataInputsRemainHashIdentical": True, "rawArchiveOpened": False,
    "activeFamilyDataRead": False, "nativeEngineLaunched": False, "runtimeSourcesEdited": False,
    "physicalValidationOrUniqueCauseClaim": False,
    "allSixSignedComponentsPreserved": [binding(HERE/name) for name in (
        "matched_first_three_cycles_six_signed_loads.csv", "matched_six_signed_cycle_spectra.csv", "matched_six_signed_band_rms.csv")]}
with (HERE/"viewed_artifact_receipt.json").open("x", encoding="utf-8") as stream:
    json.dump(receipt, stream, indent=2, allow_nan=False)
    stream.write("\n")
text = "# Viewed matched coupling comparison\n\n"
text += "The closed recordings share the same physical setup and native kernels: 25 Hz, 0.125 ms native step, four 0.03125 ms structural quarters, 20×8 wing panels and 640 wake rows. The requested horizons differ, so this comparison uses only their common first three complete cycles. Coupling policy and endpoint-clock handling also differ.\n\n"
text += "| Cycle | Held-load coupling, later failed (mN) | Same-time iterative coupling (mN) |\n|---|---:|---:|\n"
for row in report["FzCycles"]:
    text += f"| {row['cycle']} | {1000*row['oldInclusiveRmsN']:.6f} | {1000*row['newInclusiveRmsN']:.6f} |\n"
text += "\nValues are inclusive 3.0–3.5 kHz total signed-Fz band RMS, using identical 21 native Fourier bins and 320 original samples per cycle; no window, filtering, detrending or resampling.\n\n"
text += f"Cycle 3 RMS is **{report['cycle3OldDividedByNewRms']:.1f} times lower** in the iterative recording. Cycle 1 RMS is slightly higher; this is not a uniform improvement across every cycle. The old recording failed later, after the three cycles compared here. This remains a descriptive numerical comparison, not proof of a unique cause, full twelve-cycle stability or physical PI/CFRP wing accuracy.\n\n"
text += "![Viewed matched coupling comparison](matched_coupling_first_three_cycles_layout2.png)\n\n"
text += "The vector figure, all six signed total-load traces, complex spectra, detailed basis checks and original-input SHA256 bindings are retained alongside this report.\n"
with (HERE/"MATCHED_COMPARISON_VIEWED.md").open("x", encoding="utf-8") as stream:
    stream.write(text)
print(json.dumps({"viewedArtifactReceipt": binding(HERE/"viewed_artifact_receipt.json"),
                  "viewedReport": str(HERE/"MATCHED_COMPARISON_VIEWED.md"),
                  "viewedFigure": receipt["viewedPng"]}, indent=2))
