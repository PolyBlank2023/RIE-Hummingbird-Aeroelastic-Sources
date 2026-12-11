"""Bind the actually viewed closed320 pending plate; never promote a manuscript figure."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FINAL = HERE / "render_closed320"


def bind(path):
    path = Path(path)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size}


ledger_path = HERE / "geometry_extraction/selected_geometry_ledger.json"
ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
render_path = FINAL / "render_receipt.json"
render = json.loads(render_path.read_text(encoding="utf-8"))
assert ledger["sourceResolutionIntervalsPerCycle"] == 320
assert ledger["archive"]["sequentialReadPasses"] == 1
assert ledger["archive"]["totalAcceptedFramesObserved"] == 3841
assert len(ledger["frameLedger"]) == 20
assert all(f["actualRecordedMeshMatchesFrozenGExactly"] for f in ledger["frameLedger"])
assert [f["nativeFrameIndex"] for f in ledger["frameLedger"]] == [3520 + 16*k for k in range(20)]
assert render["palette"]["sourceFigure4DistinctSurfaceFillColorsMatchingPalette"] == 256
assert render["colour"]["range"] == [0, 0.16]
assert render["geometryMagnification"] == render["deformationMagnification"] == 1
for source in ledger["inputs"]:
    if bind(source["path"])["sha256"] != source["sha256"]:
        raise ValueError("Closed source receipt changed: " + source["path"])
for name, item in ledger["frozenFormulaSources"].items():
    if bind(item["path"])["sha256"] != item["sha256"]:
        raise ValueError("Frozen formula source changed: " + name)
for item in (ledger["source"], ledger["interfaceSource"], ledger["donorSnapshot"],
             ledger["caseDat"], ledger["selectedArrayFile"], render["source"]):
    if bind(item["path"])["sha256"] != item["sha256"]:
        raise ValueError("Bound source/selected geometry changed: " + item["path"])

receipt = {
    "schema": "pending-figure5-actual-native-geometry-and-visual-qa-1",
    "completedUtc": datetime.now(timezone.utc).isoformat(),
    "status": "PENDING_COARSE_320_SOURCE_REQUIRES_FULL_FAMILY",
    "sourceCase": ledger["case"], "testWingIdentifier": ledger["testWingIdentifier"],
    "sourceRunId": "n320_38ac69fb32f44b48", "parentCampaignId": "f_810927821fe14190",
    "sourceGeometryLedger": bind(ledger_path), "renderReceipt": bind(render_path),
    "sourceChildGate": {"completed": True, "acceptedPhysicalIntervals": 3840,
        "acceptedRecordedFrames": 3841, "actualWorkerExitCode": 0,
        "ownedWorkerConfirmedAbsent": True, "source": "Strict wrapper plus bound closed child receipts"},
    "extractionExecution": {"retainedSessionId": 77497,
        "actualTerminalChunkId": "81ed40", "actualExitCode": 0,
        "compressedArchiveSequentialReadPasses": 1,
        "compressedBytesRead": ledger["archive"]["compressedBytesRead"],
        "compressedSha256": ledger["archive"]["sha256Verified"],
        "actualFrozenGGeometryReconstructionBitwiseExactAtAll20States": True},
    "finalRenderingExecution": {"actualToolChunkId": "8fb101", "actualExitCode": 0},
    "pdfRenderingExecution": {"actualToolChunkId": "ac41de", "actualExitCode": 0,
        "renderer": "Poppler pdftoppm,100dpi"},
    "pdfInfoExecution": {"actualToolChunkId": "8d6170", "actualExitCode": 0,
        "pages": 1, "pageSizePt": [1152, 1237.78], "version": "1.4"},
    "actualPngAndPdfRenderedPngViewed": True,
    "visualQaObservations": [
        "Twenty actual right-wing states form five rows by four columns with readable phase and clock labels.",
        "The shared 0-0.16 mm gradient, real projected-mm axes and separate body-axis key have no observed overlap or clipping.",
        "The native surface is unamplified and uses the same equal-unit orthonormal camera at every phase.",
        "The PENDING closed320 source, native/quarter steps and full-membrane limitation are visible.",
        "Both direct PNG and independently rasterized PDF were viewed; degree labels and colorbar are correct."],
    "maximumSelectedVertexSeparationM": ledger["maximumSelectedVertexSeparationM"],
    "panelColourQuantity": "Mean of four same-phase vertex-separation magnitudes from G(0,m); not pressure, strain or total prescribed shape.",
    "faceTopology": "160 quadrilateral panels per right wing,21x9 recorded vertices",
    "paletteMatchesFigure4All256RgbColours": True,
    "geometryMagnification": 1, "deformationMagnification": 1,
    "nativeSolverLaunched": False, "active640DataRead": False,
    "parentExecutionReceiptRead": False, "runtimeOrManuscriptOrSchematicEdited": False,
    "executed160SourceOrOutputModified": False,
    "fullMembraneOrPI_CFRPValidationClaim": False, "viscousPressureOrWakeClaim": False,
    "positiveNativeConvergenceCertificateClaim": False,
    "finalArtifacts": {suffix: bind(FINAL / ("pending_fig5_right_wing_20_states." + suffix))
        for suffix in ("png", "pdf", "svg")},
    "pdfQaRaster": bind(FINAL / "pdf_render_qa.png"),
    "editableSources": [bind(HERE / name) for name in
        ("extract_closed320_pending.py", "extract_geometry_core.py", "render_pending_montage.py", "finalize_closed320_qa.py")],
    "replaceMainFigureAutomatically": False,
}
with (HERE / "PENDING_CLOSED320_FIGURE5_QA.json").open("x", encoding="utf-8") as stream:
    json.dump(receipt, stream, indent=2, allow_nan=False)
    stream.write("\n")

readme = """# Pending Figure 5: closed coarse320 native geometry

PENDING outside the manuscript until full-family assessment. The original
manuscript, schematics, native runtime and executed160 sources/results remain
unchanged. Review `render_closed320/pending_fig5_right_wing_20_states.png`, its
matching PDF/vector SVG and `render_closed320/PENDING_CAPTION.txt`.

Source: closed child `n320_38ac69fb32f44b48`, campaign `f_810927821fe14190`.
The strict wrapper admitted only the completed 3840-interval / 3841-frame child
with actual worker exit0 and confirmed absence. The right wing is S6 C1 baseline.
Twenty saved cycle12 frames are3520,3536,...,3824, at0.4400-0.4780s and0-342deg
in18deg increments. Native step0.125ms; four0.03125ms structural quarters;
20x8 quadrilateral panels and21x9 vertices per wing.

All20 recorded surfaces reconstruct bit-for-bit from the unchanged frozen map
G(q_z,m). The reference is the geometric G(0,m), at the exact same recorded time,
phase, prescribed camber, feathering, flap, root constraint and fixture. This is
not a newly executed feedback-suppressed native case. Colour is the four-corner
mean of Euclidean corresponding-vertex distances. The maximum selected-vertex
distance is0.1517436518mm and the shared scale is0-0.16mm, without clipping.
That selected-frame maximum does not claim the full trajectory maximum.

Large pose/shape changes include prescribed motion and camber. Colour isolates
only the represented SHARPy-driven effective-beam Z contribution, not a full
SHARPy membrane solution, film strain, or measured polyimide/carbon-rod mechanics.
Geometry and deformation magnifications are both one. No pressure, viscous wake,
or positive native structural convergence certificate is inferred.

Display applies the explicit inverse fixture transform
`X_body_rig=((X_world-r_world) @ R_body_to_world)+cg_body`. The common orthonormal
camera uses20deg elevation and5deg azimuth. Actual/reference3D arrays, camera
matrix, phase/time/hex clocks and source hashes remain in the selected NPZ and
ledger. All256 Figure4 RdBu_r surface palette colors match the Rev11 working ZIP.

The accepted archive was read exactly once sequentially:1405843199 compressed
bytes, SHA2568b278735ae5df0262caaefec6b97e5ec2e301b85cf728806a91ee5e29dba762a.
All3841 frame indices were observed in order. No active640 child, parent
execution receipt or all-trial archive was read. Rendering read selected NPZ
only. Extraction and rendering both exited0; the actual PNG and a Poppler PDF
raster were viewed with readable labels/colorbar and no observed clipping.
`PENDING_CLOSED320_FIGURE5_QA.json` binds source, actual execution and viewed files.
"""
with (HERE / "PENDING_CLOSED320_FIGURE5_README.md").open("x", encoding="utf-8") as stream:
    stream.write(readme)
print(json.dumps({"qaReceipt": bind(HERE / "PENDING_CLOSED320_FIGURE5_QA.json"),
                  "finalPdf": receipt["finalArtifacts"]["pdf"],
                  "status": receipt["status"]}, indent=2))
