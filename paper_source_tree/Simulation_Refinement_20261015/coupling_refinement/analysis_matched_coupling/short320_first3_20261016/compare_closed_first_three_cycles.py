"""Closed-data comparison only; no native imports, archives or active runs."""
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


HERE = Path(__file__).resolve().parent
FRESH = HERE.parents[2]
OLD = FRESH / "experimental_bdf2/v4/runtime_revision/04_runs/bdf2v4_qd684a303_time320_20261015T085003Z_dcef6a4da1464a13ad21dcda4dd6b0fe"
OLD_DIAGNOSTICS = FRESH / "analysis/failed_bdf2_320_20261015_v2"
SHORT = FRESH / "coupling_refinement/family_ops_v1/runs/s_8a3f6715acc4417a"
NEW = SHORT / "g_e01b78d3ce3a42e5"
NEW_ANALYSIS = SHORT / "analysis_three_cycle_screen"
COMPONENTS = ("Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm")
LABELS = ("Held-load coupling (later failed)", "Same-time iterative coupling")
COLORS = ("#D55E00", "#17669C")
N, DT, FREQUENCY = 320, .000125, 25.


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def bind(path):
    path = Path(path)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def spectrum(values):
    require(len(values) == N and np.isfinite(values).all(), "Exact complete native cycle required.")
    coefficients = np.fft.rfft(values)/N
    frequencies = np.fft.rfftfreq(N, DT)
    weights = np.full(len(coefficients), 2.)
    weights[0] = weights[-1] = 1.
    power = weights*np.abs(coefficients)**2
    require(math.isclose(float(power.sum()), float(np.mean(values**2)), abs_tol=1e-26, rel_tol=1e-12),
            "One-sided spectrum failed Parseval normalization.")
    return frequencies, coefficients, power


def main():
    target = HERE / "matched_comparison.json"
    require(not target.exists(), "Preserve existing derived comparison; do not overwrite it.")
    old_manifest, new_manifest = load(OLD/"run_manifest.json"), load(NEW/"run_manifest.json")
    old_cfg, new_cfg = load(OLD/"resolved_config.json"), load(NEW/"resolved_config.json")
    old_diagnosis = load(OLD_DIAGNOSTICS/"diagnosis.json")
    new_ledger = load(NEW_ANALYSIS/"native_three_cycle_band_ledger.json")
    terminal = load(SHORT/"actual_retained_tool_terminal.json")
    new_owner = load(NEW/"worker_ownership.json")
    require(terminal["exit_code"] == 0 and new_manifest["status"] == "completed", "New comparison run must actually be closed and complete.")
    require(new_owner["nativeClosed"] and new_owner["ownedContainerFinalCheck"]["confirmedAbsent"], "New native worker closure required.")
    require(old_manifest["status"] == "failed" and old_diagnosis["workerAbsent"], "Old failed recording must be closed.")
    old_history_binding = next(x for x in old_diagnosis["inputBindings"] if Path(x["path"]).name == "history.csv")
    require(bind(OLD/"history.csv")["sha256"] == old_history_binding["sha256"], "Old compact history no longer matches preserved diagnosis.")
    config_differences = {k: {"old": old_cfg.get(k), "new": new_cfg.get(k)} for k in set(old_cfg)|set(new_cfg) if old_cfg.get(k) != new_cfg.get(k)}
    require(set(config_differences) == {"num_intervals", "num_frames", "cycle_count", "resolved_duration_s"},
            "Physical/temporal setup differs beyond requested horizon; do not call this a matched comparison.")
    require(new_cfg["steps_per_cycle"] == N and new_cfg["resolved_native_dt_s"] == DT and new_cfg["frequency_hz"] == FREQUENCY,
            "Required matched native sampling differs.")
    provenance = new_manifest["metrics"]["aerodynamicTransactionDiagnostics"]["sourceBinding"]
    donor = Path(provenance["donorRoot"])
    snapshot_path = donor/"snapshot_manifest.json"
    snapshot = load(snapshot_path)
    common_snapshot = bind(snapshot_path)["sha256"]
    require(common_snapshot == old_manifest["sourceBindings"]["donor_manifest_sha256"] == provenance["snapshotManifestSha256"],
            "Native donor source closures differ.")
    require(snapshot["sharpyImage"] == old_manifest["sourceBindings"]["sharpy_image"], "Pinned structural image differs.")
    require(snapshot["pteraCommit"] == old_manifest["sourceBindings"]["ptera_commit"], "Pinned aerodynamic base commit differs.")
    methods = provenance["nativeNumericalMethodsInherited"]
    require(methods and all(methods.values()), "Native aerodynamic kernel identity evidence failed.")
    verified_kernels = {}
    names = ("v5_app/sharpy_worker.py", "v5_app/load_transfer.py", "v5_app/structural.py", "v5_app/frames.py",
             "experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py")
    for name in names:
        expected = next(row["sha256"] for row in snapshot["rows"] if row["path"] == name)
        actual = bind(donor/name)
        require(actual["sha256"] == expected, "Frozen native formula source changed: "+name)
        verified_kernels[name] = actual
    histories = [np.genfromtxt(root/"history.csv", delimiter=",", names=True) for root in (OLD, NEW)]
    for history in histories:
        require(len(history) >= 3*N+1 and np.array_equal(history["step"][:3*N+1], np.arange(3*N+1)), "Closed three-cycle native step coverage missing.")
        require(all(np.isfinite(history[c][:3*N+1]).all() for c in COMPONENTS), "Signed load data are nonfinite.")
        require(np.allclose(history["time_s"][:3*N+1], np.arange(3*N+1)*DT, atol=1e-10, rtol=0.), "Native recorded clock mismatch.")
    frequencies = np.fft.rfftfreq(N, DT)
    band = (frequencies >= 3000.) & (frequencies <= 3500.)
    require(np.array_equal(np.flatnonzero(band), np.arange(120, 141)), "Inclusive FFT band changed.")
    rms = np.empty((2, 6, 3))
    with (HERE/"matched_six_signed_cycle_spectra.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "component", "unit", "cycle", "native_samples", "frequency_hz", "normalized_fft_real", "normalized_fft_imag", "one_sided_power"])
        for k, history in enumerate(histories):
            for j, component in enumerate(COMPONENTS):
                for c in range(3):
                    f, coefficient, power = spectrum(history[component][c*N:(c+1)*N])
                    rms[k, j, c] = np.sqrt(power[band].sum())
                    writer.writerows([LABELS[k], component, "N" if j < 3 else "N m", c+1, N, fr, co.real, co.imag, po]
                                     for fr, co, po in zip(f, coefficient, power))
    for c in range(3):
        require(rms[0, 2, c] == old_diagnosis["completeCycleBands"][c]["3000to3500RmsN"], "Old inclusive band did not reproduce its existing diagnosis exactly.")
        for j, component in enumerate(COMPONENTS):
            require(rms[1, j, c] == new_ledger["total"][component][c]["diagnostic3000to3500HzClosedRms"],
                    "New inclusive band did not reproduce its closed ledger exactly.")
    with (HERE/"matched_six_signed_band_rms.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "component", "unit", "cycle", "low_hz_inclusive", "high_hz_inclusive", "rms"])
        writer.writerows([LABELS[k], component, "N" if j < 3 else "N m", c+1, 3000., 3500., rms[k, j, c]]
                         for k in range(2) for j, component in enumerate(COMPONENTS) for c in range(3))
    with (HERE/"matched_first_three_cycles_six_signed_loads.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "native_step", "recorded_time_s", *COMPONENTS])
        writer.writerows([LABELS[k], int(history["step"][i]), history["time_s"][i], *[history[c][i] for c in COMPONENTS]]
                         for k, history in enumerate(histories) for i in range(3*N+1))
    ratio = float(rms[0, 2, 2]/rms[1, 2, 2])
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
        "axes.spines.right": False, "axes.labelcolor": "#243746", "text.color": "#243746",
        "axes.titleweight": "semibold", "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.05), gridspec_kw={"width_ratios": [1.65, 1.]})
    for k, history in enumerate(histories):
        sl = slice(N, 3*N+1)
        axes[0].plot(history["time_s"][sl], 1000*history["Fz_N"][sl], color=COLORS[k], lw=1.15, label=LABELS[k], alpha=.9)
        axes[1].semilogy([1, 2, 3], 1000*rms[k, 2], "o-", color=COLORS[k], lw=1.7, ms=5)
    axes[0].set(title="(a) Actual native vertical force: cycles 2–3", xlabel="Recorded time (s)", ylabel=r"Signed total $F_z$ (mN)", xlim=(.04, .12))
    axes[0].axvline(.08, color="#94A3AD", lw=.8, linestyle="--", zorder=0)
    axes[0].axhline(0, color="#94A3AD", lw=.7, zorder=0)
    axes[0].text(.0598, .97, "Cycle 2", transform=axes[0].get_xaxis_transform(), ha="center", va="top", color="#647785", fontsize=9)
    axes[0].text(.0998, .97, "Cycle 3", transform=axes[0].get_xaxis_transform(), ha="center", va="top", color="#647785", fontsize=9)
    axes[1].set(title="(b) Inclusive 3.0–3.5 kHz band", xlabel="Complete flapping cycle", ylabel=r"Native $F_z$ band RMS (mN)", xticks=[1, 2, 3], xlim=(.8, 3.75))
    axes[1].text(3.10, 1000*rms[0, 2, 2], f"{1000*rms[0,2,2]:.3f}", color=COLORS[0], va="center", fontsize=9)
    axes[1].text(3.10, 1000*rms[1, 2, 2], f"{1000*rms[1,2,2]:.4f}", color=COLORS[1], va="center", fontsize=9)
    axes[1].annotate(f"Cycle 3: {ratio:.1f}× lower RMS", xy=(2.25, .43), xycoords="axes fraction", xytext=(.06, .08), textcoords="axes fraction",
                     color=COLORS[1], fontsize=10, fontweight="semibold")
    for ax in axes:
        ax.grid(True, color="#DBE5EC", linewidth=.6, alpha=.8)
        ax.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, 1.01), ncol=2, frameon=False, fontsize=9)
    fig.text(.5, .015, "Same physical setup and native kernels; coupling policy and endpoint-clock handling differ. Cycle 1 includes start-up.", ha="center", fontsize=8.6, color="#647785")
    fig.subplots_adjust(top=.83, bottom=.19, left=.075, right=.97, wspace=.30)
    fig.savefig(HERE/"matched_coupling_first_three_cycles.png", dpi=210, facecolor="white")
    fig.savefig(HERE/"matched_coupling_first_three_cycles.svg", facecolor="white")
    plt.close(fig)
    inputs = [OLD/"history.csv", OLD/"resolved_config.json", OLD/"run_manifest.json", OLD_DIAGNOSTICS/"diagnosis.json",
        OLD_DIAGNOSTICS/"actual_partial_native_force_derivative_structure.csv", NEW/"history.csv", NEW/"resolved_config.json",
        NEW/"run_manifest.json", NEW/"worker_ownership.json", SHORT/"actual_retained_tool_terminal.json",
        SHORT/"execution_receipt.json", NEW_ANALYSIS/"native_three_cycle_band_ledger.json", snapshot_path]
    report = {"schema": "closed-matched-physical-config-first-three-cycle-coupling-comparison-1",
        "completedUtc": datetime.now(timezone.utc).isoformat(), "source": bind(__file__), "inputs": [bind(p) for p in inputs],
        "closedInputsOnly": True, "activeFamilyDataRead": False, "rawArchiveRead": False,
        "nativeSolverLaunched": False, "inputSourcesOrResultsModified": False,
        "basis": {"resolvedConfigDifferences": config_differences, "physicalConfigurationEqual": True,
            "commonPhysicalInputs": {k: old_cfg[k] for k in ("frequency_hz", "flap_amplitude_deg", "twist_amplitude_deg", "twist_phase_deg",
                "resolved_native_dt_s", "resolved_structural_dt_s", "span_panels", "chord_panels", "structural_substeps", "beam_elements",
                "stiffness_scale", "effective_beam_thickness_m", "membrane_flexibility", "max_wake_rows", "resolved_wake_horizon_s",
                "wake_marker_velocity_world_mps", "physical_ambient_world_mps", "gravity_mps2", "position_world_m", "quaternion_body_to_world",
                "shared_root_x_mm", "shared_root_y_mm", "geometry_branch", "temporal_algorithm_branch")},
            "commonDonorSnapshotSha256": common_snapshot, "commonPinnedSHARPyImage": snapshot["sharpyImage"],
            "commonPteraBaseCommit": snapshot["pteraCommit"], "nativeAerodynamicMethodIdentity": methods,
            "verifiedUnchangedFormulaSources": verified_kernels,
            "intentionalNumericalDifferences": ["Old current-step loads held during four quarters; new same-time iterative endpoint loads interpolated through four quarters.",
                "New canonical integer-based endpoint/quarter clock avoids inconsistent floating-point re-evaluation.",
                "New synchronous structural error-output/finite-state observation guards; no beam/material/damping/integrator setting change.",
                "Declared run horizons, export cadence and operational wall budgets differ without redefining the compared native physics."]},
        "fft": {"nativeSamplesPerCycle": N, "nativeDtS": DT, "sampleRateHz": 1/DT, "nyquistHz": 1/(2*DT),
            "binSpacingHz": FREQUENCY, "binIndicesInclusive": np.flatnonzero(band).tolist(), "frequenciesHz": frequencies[band].tolist(),
            "definition": "Cycle c uses native indices [(c-1)*320,c*320), excludes repeated closing endpoint; rFFT/N; one-sided Parseval weights 1 at DC/Nyquist and 2 elsewhere; sum bins3000<=f<=3500 then square-root.",
            "windowOrFilteringOrDetrendingOrResampling": False, "signedComplexSixLoadCoefficientsPreserved": True},
        "FzCycles": [{"cycle": c+1, "oldInclusiveRmsN": float(rms[0, 2, c]), "newInclusiveRmsN": float(rms[1, 2, c]),
                      "oldDividedByNew": float(rms[0, 2, c]/rms[1, 2, c])} for c in range(3)],
        "cycle3OldDividedByNewRms": ratio, "cycle3NewRmsRelativeReductionPercent": float(100*(1-rms[1, 2, 2]/rms[0, 2, 2])),
        "oldRecordingContext": {"status": "later_failed", "laterFailureTimeS": old_diagnosis["lastRecordedTimeS"],
                                "comparedFirstThreeCyclesWereRecorded": True, "failedWithinComparedThreeCycles": False},
        "newRecordingContext": {"status": "completed_three_cycle_native_recording", "requestedCycles": 3,
                                "positiveNativeStructuralConvergenceEstablished": False, "fullTwelveCycleStabilityEstablished": False},
        "limitations": ["Descriptive matched-window comparison of two numerical coupling paths; not an isolated causal experiment on every implementation difference.",
            "Cycle3 selected before this comparison because it is the latest common complete cycle in the new closed short run. Cycle1 shows slightly higher band RMS in the new path.",
            "No new empirical acceptance threshold, physical flutter claim or unique instability cause is inferred.",
            "No membrane/PI-film/CFRP constitutive validation, full-horizon temporal refinement or hardware qualification follows from this plot.",
            "Only total six signed components are available in the old compact history; no old per-wing result is reconstructed or invented."]}
    report["outputs"] = [bind(p) for p in HERE.iterdir() if p.is_file() and p.suffix in (".csv", ".png", ".svg")]
    with target.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    text = "# Matched three-cycle coupling comparison\n\n"
    text += "Closed native histories use the same physical configuration, 0.125 ms aerodynamic step, four 0.03125 ms structural quarters, 20×8 panels per wing and 640 retained wake rows. The same pinned SHARPy image and frozen donor aerodynamic/geometry/load-transfer kernels are source-bound. Resolved configuration differences are confined to requested run horizon (12 versus 3 cycles). The coupling policy, canonical endpoint-clock handling and observation/export machinery differ.\n\n"
    text += "| Cycle | Held-load coupling, later failed (mN RMS) | Same-time iterative coupling (mN RMS) | Old / new |\n|---|---:|---:|---:|\n"
    for c in range(3):
        text += f"| {c+1} | {1000*rms[0,2,c]:.6f} | {1000*rms[1,2,c]:.6f} | {rms[0,2,c]/rms[1,2,c]:.3f} |\n"
    text += f"\nFor cycle 3, inclusive 3.0–3.5 kHz vertical-force RMS is **{ratio:.1f} times lower** in the iterative run. Both endpoints of the frequency band are included: the same 21 native bins from 3000 through 3500 Hz in 25 Hz increments. Each spectrum uses 320 original samples per cycle with the repeated endpoint excluded; no filtering, window, detrending, resampling or sign modification. All six signed total-load traces and complex spectra are retained in CSV.\n\n"
    text += "The old recording failed later at approximately 0.34225 s; it had not failed during the first three cycles shown. The new three-cycle recording completed, but neither this comparison nor its smaller cycle-3 band establishes twelve-cycle stability, a unique cause of the original instability, physical wing flutter or a validated polyimide/carbon-rod membrane. The new cycle-1 band is slightly larger, so the improvement is not uniform across every cycle. No new acceptance threshold is introduced.\n\n"
    text += "![Matched coupling comparison](matched_coupling_first_three_cycles.png)\n"
    with (HERE/"MATCHED_COMPARISON.md").open("x", encoding="utf-8") as stream:
        stream.write(text)
    print(json.dumps({"report": str(target), "plot": str(HERE/"matched_coupling_first_three_cycles.png"),
                      "cycle3RmsRatioOldOverNew": ratio, "physicalConfigMatched": True, "nativeRunLaunched": False}, indent=2))


if __name__ == "__main__":
    main()
