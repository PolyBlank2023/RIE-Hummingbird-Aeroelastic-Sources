"""Offline archived-force integration and available-provider mirror diagnostic.

No flow/structural solver import or execution. This does not recover historical
meshes or per-wing loads, and cannot diagnose the old solver's implementation.
"""
from pathlib import Path
import csv, hashlib, importlib.util, json
from datetime import datetime, timezone
import numpy as np

HERE = Path(__file__).resolve().parent
OLD = HERE.parent


def bind(path):
    path = Path(path)
    return {"path": str(path), "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    inputs = {
        "archivedForceCSV": OLD / "archived_C1_signed_forces_SI.csv",
        "archivedResult": OLD / "inputs/C1_baseline.json",
        "archivedFrames": OLD / "inputs/C1_baseline_frames.json",
        "provider": OLD / "legacy_geometry_provider.py",
        "providerRuntimeAirfoil": OLD / "geometry_reference/airfoil_samples.json",
        "availablePteraGeometryAudit": OLD / "geometry_reference_v2/readiness.json",
    }
    initial = {k: bind(v) for k, v in inputs.items()}
    data = np.genfromtxt(inputs["archivedForceCSV"], delimiter=",", names=True)
    archival = json.loads(inputs["archivedFrames"].read_text(encoding="utf-8-sig"))
    result = json.loads(inputs["archivedResult"].read_text(encoding="utf-8-sig"))
    actual_audit = json.loads(inputs["availablePteraGeometryAudit"].read_text(encoding="utf-8"))
    assert len(data) == len(archival) == 81
    times = data["time_s"]
    wind = np.column_stack([data["F"+a+"_legacy_wind_N"] for a in "xyz"])
    world = np.column_stack([data["F"+a+"_common_WORLD_N"] for a in "xyz"])
    assert np.array_equal(wind, np.array([r["forceW"] for r in archival]))
    assert np.array_equal(times, np.array([r["timeS"] for r in archival]))
    assert np.max(np.abs(np.diff(times)-.002)) < 1e-15
    assert np.max(np.abs(times-np.arange(81)*.002)) < 1e-15
    wind_to_gp = np.array(actual_audit["windToGPActual"])
    gp_to_world = np.diag([-1., 1., 1.])
    wind_to_world = gp_to_world @ wind_to_gp
    transformed = wind @ wind_to_world.T
    csv_transform_error = float(np.max(np.abs(transformed-world)))
    assert csv_transform_error < 1e-15
    assert np.array_equal(transformed[:, 1], wind[:, 1])
    cycle_rows = []
    for cycle in range(1, 5):
        lo, hi = 20*(cycle-1), 20*cycle
        # Closed cycle contains21 endpoints and20 intervals; all81 archive
        # timestamps cover4 cycles, not21 independent samples per cycle.
        mean = np.trapezoid(world[lo:hi+1], times[lo:hi+1], axis=0)/.04
        rms = np.sqrt(np.trapezoid(world[lo:hi+1]**2, times[lo:hi+1], axis=0)/.04)
        cycle_rows.append({"cycle": cycle, "t_start_s": times[lo], "t_end_s": times[hi],
                           **{"mean_F"+a+"_WORLD_N": float(mean[i]) for i, a in enumerate("xyz")},
                           **{"rms_F"+a+"_WORLD_N": float(rms[i]) for i, a in enumerate("xyz")}})
    final = cycle_rows[-1]
    mean = np.array([final["mean_F"+a+"_WORLD_N"] for a in "xyz"])
    published_wind = np.array(result["finalMeanForcesW"])
    published_world = wind_to_world @ published_wind
    mean_error = float(np.max(np.abs(mean-published_world)))
    assert mean_error < 1e-14
    spec = importlib.util.spec_from_file_location("isolated_legacy_geometry", inputs["provider"])
    provider = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(provider)
    reflection = np.array([1., -1., 1.])
    mirror_rows = []
    for ns, nc in [(12, 6), (20, 8)]:
        for t in times:
            frame = provider.frame(float(t), span_panels=ns, chord_panels=nc)
            right, left = np.asarray(frame["right_world_m"]), np.asarray(frame["left_world_m"])
            difference = left-right*reflection
            mirror_rows.append({"time_s": float(t), "span_panels": ns, "chord_panels": nc,
                                "max_abs_mirror_residual_m": float(np.max(np.abs(difference))),
                                "max_x_residual_m": float(np.max(np.abs(difference[..., 0]))),
                                "max_y_residual_m": float(np.max(np.abs(difference[..., 1]))),
                                "max_z_residual_m": float(np.max(np.abs(difference[..., 2])))})
    for name, rows in [("archived_C1_cycle_vectors.csv", cycle_rows),
                       ("available_provider_Ymirror_residuals.csv", mirror_rows)]:
        with (HERE/name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    output = {
        "schema": "archived-C1-vector-and-reconstructed-geometry-mirror-assessment-v1",
        "createdUtc": datetime.now(timezone.utc).isoformat(),
        "sourceBindings": initial, "analysisSource": bind(__file__),
        "archiveFrameCount": 81, "sampleIntervalS": .002, "cyclePeriodS": .04,
        "forceInterpretation": "Archived summed force in legacy-ptera-wind; common WORLD lift is+Z. Per-wing force histories are unavailable.",
        "actualAvailableWindToGP": wind_to_gp.tolist(),
        "GPToLegacyViewerWORLD": gp_to_world.tolist(),
        "composedWindToWORLD": wind_to_world.tolist(),
        "actualAvailableTransformEqualsHistoricalExecutedTransformProven": False,
        "transformYIdentityExact": True, "CSVVersusActualAvailableTransformMaxDifferenceN": csv_transform_error,
        "finalCycleWindowS": [.12, .16],
        "finalCycleMeanWORLD_N": mean.tolist(),
        "finalCycleMeanWORLD_mN": (mean*1000).tolist(),
        "finalCycleRMSWORLD_N": [final["rms_F"+a+"_WORLD_N"] for a in "xyz"],
        "archivedSummaryAgreementMaxErrorN": mean_error,
        "lateralToSignedLiftMeanRatio": float(mean[1]/mean[2]),
        "finalCycleMeanVectorMagnitudeN": float(np.linalg.norm(mean)),
        "allCycleMeans": cycle_rows,
        "availableProviderMirror": {
            "definition": "left_WORLD(s,eta) minus diag(1,-1,1)*right_WORLD(s,eta), same material indices",
            "grids": [[12, 6], [20, 8]], "timestampsPerGrid": 81,
            "maximumAbsoluteResidualM": max(x["max_abs_mirror_residual_m"] for x in mirror_rows),
            "isArchivedExecutedMesh": False,
            "scope": "Available reconstructed prescribed geometry only; no force symmetry is inferred from a geometry-only check."
        },
        "interpretation": [
            "The archived final-cycle Y force is nonzero and its sign/value are retained by the source-supported available frame transformation; the vertical sign mapping does not remove lateral force.",
            "Available reconstructed left/right geometry is Y-mirrored over all81 archive timestamps on both grids. This does not establish what mesh, velocities, individual wing forces or wake the missing historical executed code used.",
            "The old/new comparison includes a substantial lateral-vector difference, not only a vertical-mean difference. This is a record/model-identity diagnostic, not proof of a historical implementation bug or of current accuracy.",
            "No flow or SHARPy solver was imported/executed. No historical or current force was fitted, rescaled or sign-adjusted to obtain agreement."
        ],
        "outputs": [bind(HERE/"archived_C1_cycle_vectors.csv"), bind(HERE/"available_provider_Ymirror_residuals.csv")],
        "sourcesUnchanged": all(bind(inputs[k]) == v for k, v in initial.items()),
    }
    assert output["sourcesUnchanged"]
    (HERE/"assessment.json").write_text(json.dumps(output, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"assessment": str(HERE/"assessment.json"), "finalMeanWORLD_mN": output["finalCycleMeanWORLD_mN"],
                      "mirrorMaxM": output["availableProviderMirror"]["maximumAbsoluteResidualM"],
                      "summaryMeanErrorN": mean_error, "sourcesUnchanged": output["sourcesUnchanged"]}))


if __name__ == "__main__":
    main()
