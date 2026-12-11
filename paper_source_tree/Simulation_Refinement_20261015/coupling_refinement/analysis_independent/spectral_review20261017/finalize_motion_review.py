"""Summarize the executed endpoint extraction; rerender only small derived JSON."""
from pathlib import Path
from datetime import datetime,timezone
import csv,json,hashlib,math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
SOURCE=HERE/"closed640_native_motion"
ANALYSIS=SOURCE/"analysis_offline"
OUT=ANALYSIS/"viewed_render"
assert not OUT.exists()
report=json.loads((ANALYSIS/"analysis_receipt.json").read_text())
extraction=json.loads((SOURCE/"extraction_receipt.json").read_text())
OUT.mkdir(exist_ok=False)
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":11})
fig,axes=plt.subplots(3,1,figsize=(9.2,8.8),sharex=True,layout="constrained")
for ax,name,label,scale in zip(axes,("beamZ_m","nativeVelocityA_Z_mps","nativeAccelerationA_Z_mps2"),
    ("Tip Z displacement RMS (µm)","Native tip Z velocity RMS (m/s)","Native tip Z acceleration RMS (m/s²)"),(1e6,1,1)):
    for side,color,style in (("left","#186CA6","-"),("right","#D45D3E","--")):
        values=report["summary"][side]["tipBandRmsCycles1to12"][name]
        ax.plot(range(3,13),[v*scale for v in values[2:]],style,color=color,label=side,linewidth=1.8)
    ax.set_ylabel(label);ax.grid(alpha=.2);ax.legend()
axes[-1].set_xlabel("Completed cycle")
fig.suptitle("Closed coupled640: actual native tip motion in4–8kHz\n"
    "MaterialA-frame arrays;16kHz endpoint sampling; no energy or unique-cause claim",fontsize=12)
fig.savefig(OUT/"actual_native_tip_upper_band_clean.png",dpi=170)
fig.savefig(OUT/"actual_native_tip_upper_band_clean.svg")
plt.close(fig)

with (ANALYSIS/"same_node_force_displacement_phase.csv").open(newline="") as f:phase=list(csv.DictReader(f))
with (ANALYSIS/"mapped_aero_Q_minus_actual_native_applied_Q.csv").open(newline="") as f:deltas=list(csv.DictReader(f))
rows=[]
for side in ("left","right"):
    for cycle in (3,6,8,10,12):
        r=next(x for x in phase if x["side"]==side and int(x["cycle"])==cycle and x["node"]=="20" and float(x["frequencyHz"])==7700)
        def coeff(name,unit):return complex(float(r[name+"_fft_real_"+unit]),float(r[name+"_fft_imag_"+unit]))
        z=coeff("beamZ","m");v=coeff("nativeVelocity","mps");acc=coeff("nativeAcceleration","mps2")
        q=coeff("mappedQ","N")
        rows.append(dict(side=side,cycle=cycle,frequencyHz=7700,
            tipZ_peakBinRms_m=math.sqrt(2)*abs(z),nativeTipVelocity_peakBinRms_mps=math.sqrt(2)*abs(v),
            nativeTipAcceleration_peakBinRms_mps2=math.sqrt(2)*abs(acc),mappedTipQ_peakBinRms_N=math.sqrt(2)*abs(q),
            nativeVelocityMinusDisplacementPhaseDeg=float(r["nativeVelocity_phase_minus_beamZ_deg"]),
            nativeVelocityMinusCausalBDF2ZPhaseDeg=float(r["nativeVelocity_phase_minus_BDF2beamZ_deg"]),
            tipZMinusMappedQPhaseDeg=float(r["beamZ_phase_minus_mappedQ_deg"])))
with (ANALYSIS/"observed_7700Hz_tip_bins.csv").open("x",newline="",encoding="utf-8") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
a,b=[next(r for r in rows if r["side"]=="left" and r["cycle"]==c) for c in (3,12)]
diff=next(r for r in deltas if r["side"]=="left" and r["cycle"]=="12" and r["node"]=="20")
lines=["# Actual closed640 native state: observations and viewed figure", "",
"The authorized accepted archive was read exactly once:7681 endpoints,3665149658 compressed bytes; same-pass SHA2567e155d0888304ed8cfdb9d36bbdc98ca724e4ff7d070e86692f4a8883962cced. Extraction actual terminal exit0:dd8a13 (retained67569). Subsequent NPZ-only analysis actual exit0:98c554. No trial archive or active component history was read.", "",
"All actual native21-node position/velocity/acceleration arrays,130-component packed q/dqdt/dqddt, native frame arrays, appliedA-frame nodal wrenches, mapped aerodynamic generalizedZ loads, reaction wrenches and raw six signed TOTAL/LR loads were preserved. Archive loads/clocks match the compact history bit-for-bit. Missing fields were rejected rather than invented.", "",
"## Actual load semantics", "",
"Worker source stores the received advance loadsA as appliedNodalWrenchA; it applies a separate A-to-local-follower rotation for native loading. Gravity is disabled in the worker and represented separately in the prescribed frame acceleration together with actual frame inertia. Aerodynamic mapped Qnew is retainedGeneralizedForceN from the accepted load transfer. Final native-applied input is the last structural trial endpoint, not silently replaced by accepted Qnew. Both arrays remain in the extraction. In this actual case, frame0 maxima of both initialized native-applied and mapped cold-startQ0 are zero. Q0 still comes from the actual cold-start aerodynamic solve; it was not forced to zero by the extractor.", "",
"## Growing derivatives and a narrower displacement bin", "",
"The broad4–8kHz tip displacement band is nonmonotonic: leftC3=0.3322064µm, C12=0.1746106µm. It cannot alone stand in for the force/velocity/acceleration trend. The native tip velocity band grows1.787768→3.741648mm/s (2.09292×), acceleration96.83817→203.9829m/s² (2.10643×), and mapped tip generalized-force band3.375706→7.108906µN (2.10590×). Right-wing values closely agree.", "",
"The actual7700Hz displacement bin grows despite the broad-band decrease:", "",
"|Left tip7700Hz bin RMS|Cycle3|Cycle12|Ratio|", "|---|---:|---:|---:|"]
for field,label,scale in (("tipZ_peakBinRms_m","Displacement (µm)",1e6),
    ("nativeTipVelocity_peakBinRms_mps","Native velocity (mm/s)",1000),
    ("nativeTipAcceleration_peakBinRms_mps2","Native acceleration (m/s²)",1),
    ("mappedTipQ_peakBinRms_N","Mapped generalized force (µN)",1e6)):
    lines.append(f"|{label}|{a[field]*scale:.9g}|{b[field]*scale:.9g}|{b[field]/a[field]:.7g}|")
lines += ["",f"At cycle12/7700Hz the native tip velocity-minus-displacement phase is{b['nativeVelocityMinusDisplacementPhaseDeg']:.6f}deg, and native velocity-minus-direct-causal-BDF2(beamZ) is{b['nativeVelocityMinusCausalBDF2ZPhaseDeg']:.6f}deg. These are observed signed coefficients on the same clock. The near-negative-quadrature velocity/displacement relation makes an above-Nyquist alias a relevant hypothesis to test with the fresh64kHz structural-quarter recording. It does not identify an8300Hz mode, select a unique cause, or prove native kinematic inconsistency.", "",
f"At the left tip in cycle12, mapped-minus-actually-applied generalizedZ upper-band RMS is{float(diff['mappedMinusAppliedUpperBandRmsN']):.9g}N, versus mappedQ upper-band RMS{float(diff['mappedQ_UpperBandRmsN']):.9g}N (ratio{float(diff['differenceOverMappedUpperBandRms']):.9g}); maximum instantaneous difference is{float(diff['mappedMinusAppliedMaxAbsN']):.9g}N. Thus the finite accepted coupling residual is measured and preserved separately; these data do not establish it as the cause.", "",
"## Available diagnostics and limits", "",
"`actual_native_endpoint_arrays.npz` retains every requested raw array with native coordinates/units. The offline subfolder contains all-node/native-packed signed complex spectra, same-node generalized-load/motion phases at7675/7700/7725Hz, direct causalBDF2-versus-native derivative comparisons, mapped/applied-load discrepancies and all-cycle upper-band ledgers. Packed-coordinate derivative comparisons are arithmetic, component-wise diagnostics; native nonlinear/moving-frame conventions are not replaced by a scalar Cartesian identity.", "",
"Endpoint sampling is16kHz, Nyquist8kHz; no above8kHz frequency is resolved by this archive. The native quarter recording is needed to test the8325/8300/8275Hz alias alternatives. No physical work/energy, eigenmode, unique cause, new acceptance threshold, damping/material adjustment, or stability qualification is claimed. The actual completed mean/waveform/periodicity screens remain distinct from this remaining high-frequency concern.", "",
"Use the clean plot in`viewed_render/actual_native_tip_upper_band_clean.png`; the first executed plot remains preserved. The clean figure uses the same derived numbers and shorter labels only."]
(ANALYSIS/"OBSERVATIONS_AND_QA.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
print(json.dumps(dict(output=str(ANALYSIS),selected7700Bins=rows,extractionReceipt=str(SOURCE/"extraction_receipt.json")),indent=2))
