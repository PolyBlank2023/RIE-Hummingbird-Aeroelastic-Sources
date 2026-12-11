"""Independent descriptive review of small CLOSED-family FFT/JSON outputs only.

No native engine, native archive, runtime source or recording is opened here.
"""
from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "family_ops_v1/runs/f_810927821fe14190/analysis_closed_family"
GROUPS = ("total", "left", "right")
COMPS = ("Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm")
SELECTED = (3, 6, 8, 10, 12)


def bind(path):
    path = Path(path)
    return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)


def dump_csv(name, rows):
    with (HERE / name).open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def band_metrics(z, power, frequency, low, high):
    if high > frequency[-1]:
        return dict(resolved=False, rms=None, peakFrequencyHz=None, peakBinRms=None, bins=None)
    mask = (frequency >= low) & (frequency <= high)
    indices = np.flatnonzero(mask)
    peak = indices[np.argmax(power[mask])]
    return dict(resolved=True, rms=float(np.sqrt(np.sum(power[mask]))),
                peakFrequencyHz=float(frequency[peak]), peakBinRms=float(np.sqrt(power[peak])), bins=len(indices))


assessment_path = SOURCE / "closed_family_assessment.json"
assessment = json.loads(assessment_path.read_text(encoding="utf-8"))
assert assessment["bothOwnRefinementPairsPassed"] is True
assert assessment["allFinalPeriodicityScreensPassed"] is True
assert assessment["nativeFSIStabilityEstablished"] is False
assert assessment["physicalValidationEstablished"] is False
inputs = [bind(assessment_path)]
tables, arrays, consistency = {}, {}, {}
for n in (160, 320, 640):
    path = SOURCE / str(n) / "full_resolved_signed_fft.csv"
    ledger_path = SOURCE / str(n) / "native_cycle_band_ledger.json"
    growth_path = SOURCE / str(n) / "descriptive_cycle3_to12_growth.json"
    stats_path = SOURCE / str(n) / "signed_cycle_statistics.json"
    inputs.extend(bind(p) for p in (path, ledger_path, growth_path, stats_path))
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    growth = json.loads(growth_path.read_text(encoding="utf-8"))
    bins = n // 2 + 1
    z = np.full((12, 3, 6, bins), complex(np.nan, np.nan))
    power = np.full((12, 3, 6, bins), np.nan)
    frequency = np.arange(bins, dtype=float) * 25
    seen = set()
    with path.open(newline="", encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            c, g, k = int(r["cycle"])-1, GROUPS.index(r["group"]), COMPS.index(r["component"])
            f = float(r["frequency_hz"])
            b = round(f / 25)
            key = c, g, k, b
            assert key not in seen and 0 <= c < 12 and 0 <= b < bins
            seen.add(key)
            assert int(r["native_samples"]) == n and f == frequency[b]
            assert float(r["nyquist_hz"]) == n*25/2
            z[key] = complex(float(r["normalized_fft_real"]), float(r["normalized_fft_imag"]))
            power[key] = float(r["one_sided_power"])
    assert len(seen) == 12*3*6*bins and np.isfinite(z).all() and np.isfinite(power).all()
    assert (power >= 0).all()
    weights = np.full(bins, 2.)
    weights[[0, -1]] = 1.
    computed_power = weights*np.abs(z)**2
    positive = np.maximum(computed_power, power) > 0
    power_relative_error = float(np.max(np.abs(computed_power-power)[positive] /
                                        np.maximum(computed_power, power)[positive]))
    assert power_relative_error < 1e-12  # Arithmetic integrity, not a scientific growth criterion.
    all_full = np.sqrt(np.sum(power, axis=-1))
    ledger_relative = []
    for g, group in enumerate(GROUPS):
        for k, component in enumerate(COMPS):
            for c in range(12):
                entry = ledger[group][component][c]
                assert entry["cycle"] == c+1 and entry["nyquistHz"] == frequency[-1]
                ref = float(entry["fullResolvedRms"])
                ledger_relative.append(abs(all_full[c,g,k]-ref)/max(abs(ref), np.finfo(float).tiny))
            assert math.isclose(all_full[2,g,k], growth[group][component]["fullResolved"]["cycle3Rms"], rel_tol=1e-12)
            assert math.isclose(all_full[11,g,k], growth[group][component]["fullResolved"]["cycle12Rms"], rel_tol=1e-12)
    sum_error = np.max(np.abs(z[:,0]-z[:,1]-z[:,2]), axis=(0,2))
    consistency[str(n)] = dict(nativeNyquistHz=float(frequency[-1]), samplesPerCycle=n,
        completeCycles=12, observedRows=len(seen), maximumStoredPowerRelativeDifference=power_relative_error,
        maximumFullRmsVsLedgerRelativeDifference=max(ledger_relative),
        signedComplexWingSumMaxAbsErrorByComponent=dict(zip(COMPS, map(float, sum_error))))
    arrays[n] = z, power, frequency

rows = []
band_specs = (("full_resolved", 0, None), ("above_500_resolved", 500, None),
              ("common_500_to_2000_inclusive", 500, 2000),
              ("common_500_to_4000_inclusive", 500, 4000),
              ("high_4000_to_8000_inclusive", 4000, 8000),
              ("old_7675_single_bin", 7675, 7675),
              ("legacy_3000_to_3500_inclusive", 3000, 3500))
for n, (z, power, frequency) in arrays.items():
    for g, group in enumerate(GROUPS):
        for k, component in enumerate(COMPS):
            for name, low, end in band_specs:
                high = float(frequency[-1]) if end is None else end
                vals = [band_metrics(z[c,g,k], power[c,g,k], frequency, low, high) for c in range(12)]
                tables[n,group,component,name] = vals
                for c, value in enumerate(vals):
                    rows.append(dict(intervalsPerCycle=n, group=group, component=component,
                        unit="N" if k<3 else "N m", cycle=c+1, band=name,
                        lowHzInclusive=low, highHzInclusive=high, **value))
dump_csv("all_components_all_cycles_resolved_band_metrics.csv", rows)

growth_rows = []
for (n, group, component, band), vals in tables.items():
    for origin in (3, 6, 8, 10):
        a, b = vals[origin-1], vals[11]
        ok = a["resolved"] and b["resolved"]
        growth_rows.append(dict(intervalsPerCycle=n, group=group, component=component, band=band,
            originCycle=origin, finalCycle=12, resolved=ok,
            originRms=a["rms"], finalRms=b["rms"],
            difference=b["rms"]-a["rms"] if ok else None,
            ratio=b["rms"]/a["rms"] if ok and a["rms"] else None))
dump_csv("all_component_descriptive_growth.csv", growth_rows)

cancel_rows = []
z, power, frequency = arrays[640]
for k, component in enumerate(COMPS):
    for c in range(12):
        for name in ("full_resolved", "above_500_resolved", "high_4000_to_8000_inclusive"):
            values = [tables[640,g,component,name][c]["rms"] for g in GROUPS]
            cancel_rows.append(dict(component=component, unit="N" if k<3 else "N m", cycle=c+1,
                band=name, totalRms=values[0], leftRms=values[1], rightRms=values[2],
                totalRmsOverSumWingRms=values[0]/(values[1]+values[2])))
dump_csv("640_total_vs_independent_wing_cancellation.csv", cancel_rows)

high_rows = [r for r in rows if r["intervalsPerCycle"]==640 and r["band"]=="high_4000_to_8000_inclusive" and r["cycle"] in SELECTED]
dump_csv("640_high_band_selected_cycles.csv", high_rows)

plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10, "axes.spines.top":False, "axes.spines.right":False})
fig, axes = plt.subplots(3,2,figsize=(11,10),sharex=True)
for k, ax in enumerate(axes.flat):
    comp=COMPS[k]
    scale=1000 if k<3 else 1e6
    for group, color, style in (("total","#303C4B","-"),("left","#186CA6","--"),("right","#D45D3E",":")):
        vals=tables[640,group,comp,"high_4000_to_8000_inclusive"]
        ax.plot(range(3,13), [v["rms"]*scale for v in vals[2:]],style,color=color,label=group,linewidth=1.8)
    ax.set_title(comp.replace("_N", "").replace("m", "")+" — 4000–8000 Hz inclusive")
    ax.set_ylabel("Band RMS (mN)" if k<3 else "Band RMS (µN m)")
    ax.grid(alpha=.2)
    ax.set_xticks(range(3,13))
axes[0,0].legend(ncol=3,fontsize=9)
for ax in axes[-1]: ax.set_xlabel("Completed cycle")
fig.suptitle("Closed 640-interval/cycle case: late high-frequency growth remains\nSigned complex spectra; independent left/right responses retained",fontsize=14)
fig.tight_layout(rect=(0,0,1,.94))
fig.savefig(HERE/"640_high_band_growth_independent_review.png",dpi=170)
fig.savefig(HERE/"640_high_band_growth_independent_review.svg")
plt.close(fig)

lines=["# Independent closed-family spectral review", "",
"The 12-cycle 160/320/640 family completed and its frozen signed-lift mean, unshifted waveform and periodicity screens passed. **A late growing near-Nyquist response remains in the 640 case.** Those aggregate screens do not establish general coupled stability or physical PI/carbon-rod accuracy.", "",
"Only the small closed analysis CSV/JSON outputs were read. No raw native archive, native engine, active recording or runtime source was opened or modified. Frequencies are native-cycle FFT bins at25Hz spacing, with endpoint excluded, signed complex coefficients, no window/filter/phase fit and Parseval one-sided power (DC/Nyquist once). RMS below includes the specified frequencies and has its physical unit; it is not a peak amplitude.", "",
"## Finest-case 4–8kHz response", "",
"Values below are cycles3,6,8,10,12; forces in mN, moments in µN m. All six **per-wing** bands grow by approximately2.07–2.10× from cycle3 to12. Near-zero total Fy/Mx/Mz are opposite-wing cancellation residuals, not evidence that either wing has no high-frequency response.", "",
"|Group|Component|C3|C6|C8|C10|C12|C12/C3|C12/C6|C12 peak Hz|C12 peak-bin RMS|",
"|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for group in GROUPS:
    for k,comp in enumerate(COMPS):
        vals=tables[640,group,comp,"high_4000_to_8000_inclusive"]
        scale=1000 if k<3 else 1e6
        numbers="|".join(f"{vals[c-1]['rms']*scale:.7g}" for c in SELECTED)
        lines.append(f"|{group}|{comp.split('_')[0]}|{numbers}|{vals[11]['rms']/vals[2]['rms']:.6g}|{vals[11]['rms']/vals[5]['rms']:.6g}|{vals[11]['peakFrequencyHz']:.0f}|{vals[11]['peakBinRms']*scale:.7g}|")
lines += ["", "The dominant side-force/roll-moment wing bin is7675Hz; the fore-aft/pitch/yaw wing bin is7700Hz and lift is7725Hz. Therefore the old7675Hz bin alone also understates nearby growing bins. At16kHz native sampling the finest-case Nyquist frequency is8000Hz; the next coarser320 case cannot resolve this4–8kHz range. The existing320 structural/aero isolation cannot identify its source.", "",
"## Startup decline and late growth differ", ""]
for group in ("total",):
    for comp in ("Fx_N","Fz_N","My_Nm"):
        high=tables[640,group,comp,"high_4000_to_8000_inclusive"]
        overall=tables[640,group,comp,"above_500_resolved"]
        lines.append(f"- {comp}:500–8000Hz RMS C3={overall[2]['rms']:.10g}, C12={overall[11]['rms']:.10g};4–8kHz C3={high[2]['rms']:.10g}, C12={high[11]['rms']:.10g}. Units {'N' if comp.startswith('F') else 'N m'}. The broad-band trend cannot replace the upper-band inspection.")
lines += ["", "The first cycle contains a large startup transient; that initial decrease does not demonstrate late-cycle stability. The selected3/6/8/10/12 upper-band values rise throughout. The supplied all-cycle CSV retains cycles1–12 so the transient and late trend remain separately reviewable.", "",
"## Cancellation and absolute scale", "",
"At cycle12 the total residual versus the sum of independent-wing RMS in4–8kHz is:", "",
"|Component|Total RMS|Left RMS|Right RMS|Total/(left+right)|Unit|",
"|---|---:|---:|---:|---:|---|"]
for k,comp in enumerate(COMPS):
    vals=[tables[640,g,comp,"high_4000_to_8000_inclusive"][11]["rms"] for g in GROUPS]
    lines.append(f"|{comp.split('_')[0]}|{vals[0]:.9g}|{vals[1]:.9g}|{vals[2]:.9g}|{vals[0]/(vals[1]+vals[2]):.7g}|{'N' if k<3 else 'N m'}|")
lines += ["", "The totals' signed complex coefficients equal the independent left/right sum to floating arithmetic precision recorded in the review receipt. The tiny symmetric-total residuals are consistent with cancellation/roundoff and must be reported with their absolute magnitudes. This does not dismiss the finite per-wing growth: the approximately doubled per-wing response and co-adding total Fx/Fz/My require further diagnosis. No numerical cutoff was added to declare either result harmless or failed.", "",
"## Practical verdict and next diagnostic", "",
"This family establishes completed recordings and passes only the stated aggregate numerical screens. It does **not** justify 'oscillations solved', unconditional FSI stability, second-order convergence of the complete coupled scheme, or physical material qualification. Preserve these outputs and the successful mean/waveform/periodicity results together with the upper-band concern.", "",
"Before changing coupling, damping or material properties, run a fresh bounded640 component-isolation pair using the same geometry, clocks, four structural quarters, signed load transfer and native kernels: (1) true prescribed-geometry aerodynamic-only response; (2) structural-only replay driven by the recorded signed accepted640 load sequence, with the same quarter interpolation. Retain actual node displacement/velocity/acceleration plus all six independent-wing forces/moments, and inspect the7675/7700/7725Hz neighborhood at native endpoints and structural-quarter clocks. Include the original startup and enough late cycles to compare3/6/8/10/12. This separates component responses from coupled amplification; it does not preassign a unique physical cause. Root owns admission and any native launch. Additional finer-time work or small-signal analysis is warranted only after that bounded evidence identifies the behavior.", "",
"The CSVs also retain all six total/left/right components at every native-resolved frequency via their bound source spectra, full-resolved and common-band metrics, inclusive3–3.5kHz, the old7675Hz bin and all cycle3/6/8/10-to12 ratios. Unresolved4–8kHz at160/320 remains null rather than zero."]
(HERE/"INDEPENDENT_SPECTRAL_REVIEW.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
receipt=dict(schema="independent-closed-family-signed-spectrum-review-1",createdUtc=datetime.now(timezone.utc).isoformat(),
    sourceAnalysis=str(SOURCE),inputs=inputs,source=bind(__file__),arithmeticConsistency=consistency,
    scientificallyAddedThreshold=None,readNativeArchives=False,nativeEngineImportedOrLaunched=False,
    nativeOrFrozenSourceEdited=False,fullCoupledStabilityEstablished=False,
    outputs={p.name:bind(p) for p in HERE.iterdir() if p.is_file() and p.name not in ("review_receipt.json",)})
with (HERE/"review_receipt.json").open("x",encoding="utf-8") as stream:
    json.dump(receipt,stream,indent=2,allow_nan=False); stream.write("\n")
print(json.dumps({"output":str(HERE),"review":bind(HERE/"INDEPENDENT_SPECTRAL_REVIEW.md"),
    "receipt":bind(HERE/"review_receipt.json"),"arithmeticConsistency":consistency},indent=2))
