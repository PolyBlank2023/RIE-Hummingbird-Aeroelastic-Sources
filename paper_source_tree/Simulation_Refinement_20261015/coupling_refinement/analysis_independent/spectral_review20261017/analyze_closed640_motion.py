"""Engine-free phase/operator observations from the one-pass selected NPZ only."""
from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,json,math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
SOURCE=HERE/"closed640_native_motion"
OUT=SOURCE/"analysis_offline"
FS,N,CYCLES=16000.,640,12
FREQ=np.fft.rfftfreq(N,1/FS)
WEIGHT=np.full(len(FREQ),2.);WEIGHT[[0,-1]]=1.
UPPER=(FREQ>=4000)&(FREQ<=8000)
PEAKS=(7675.,7700.,7725.)
SIDES=("left","right")


def bind(p):
    p=Path(p);return dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
def write_csv(name,rows):
    with (OUT/name).open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def fft(x):return np.fft.rfft(x,axis=0)/len(x)
def power(z):return WEIGHT.reshape((-1,)+(1,)*(z.ndim-1))*np.abs(z)**2
def band_rms(z):return np.sqrt(power(z)[UPPER].sum(axis=0))
def phase(a,b):
    return float(np.degrees(np.angle(a*np.conj(b)))) if a!=0 and b!=0 else None
def ratio(a,b):return float(a/b) if b else None
def rms(x):return np.sqrt(np.mean(np.asarray(x)**2,axis=0))
def bdf2(x):
    out=np.full_like(x,np.nan);out[2:]=(3*x[2:]-4*x[1:-1]+x[:-2])*(FS/2);return out


assert not OUT.exists(),"Append-only offline analysis requires fresh output"
receipt_path=SOURCE/"extraction_receipt.json"
source_receipt=json.loads(receipt_path.read_text())
assert source_receipt["status"]=="completed" and source_receipt["frames"]==7681
npz_path=SOURCE/"actual_native_endpoint_arrays.npz"
assert bind(npz_path)["sha256"]==source_receipt["outputs"][npz_path.name]["sha256"]
with np.load(npz_path,allow_pickle=False) as stored:a={k:stored[k] for k in stored.files}
assert np.array_equal(a["native_endpoint_step"],np.arange(7681))
assert all(np.isfinite(v).all() for v in a.values())
OUT.mkdir(exist_ok=False)
node_rows,phase_rows,packed_rows,delta_rows=[],[],[],[]
spectra={"frequency_Hz":FREQ}
summary={}
for si,side in enumerate(SIDES):
    channels=dict(beamZ_m=a[side+"_derived_beamZ_m"],nativeVelocityA_Z_mps=a[side+"_velocityAMps"][:,:,2],
        nativeAccelerationA_Z_mps2=a[side+"_accelerationAMps2"][:,:,2],
        mappedAerodynamicQ_Z_N=a["mapped_aerodynamic_retained_generalized_z_N"][:,si],
        nativeAppliedQ_Z_N=a[side+"_appliedNodalWrenchA"][:,:,2])
    native_q=a[side+"_q"];native_dq=a[side+"_dqdt"];native_ddq=a[side+"_dqddt"]
    derivatives=dict(BDF2_beamZ_mps=bdf2(channels["beamZ_m"]),BDF2_q=bdf2(native_q),BDF2_dq=bdf2(native_dq))
    per_channel={}
    for name,values in channels.items():
        per_channel[name]=np.stack([fft(values[c*N:(c+1)*N]) for c in range(CYCLES)])
        spectra[side+"_"+name]=per_channel[name]
        for c,z in enumerate(per_channel[name]):
            brms=band_rms(z)
            p=power(z);indices=np.flatnonzero(UPPER)
            for node in range(21):
                peak=int(indices[np.argmax(p[UPPER,node])])
                node_rows.append(dict(side=side,cycle=c+1,node=node,channel=name,upperBandRms=float(brms[node]),
                    peakHz=float(FREQ[peak]) if brms[node] else None,peakBinRms=float(np.sqrt(p[peak,node]))))
    for name,values in (("nativePackedQ",native_q),("nativePackedDQ",native_dq),("nativePackedDDQ",native_ddq)):
        spectra[side+"_"+name]=np.stack([fft(values[c*N:(c+1)*N]) for c in range(CYCLES)])
    tip_summary={name:[float(band_rms(z)[-1]) for z in zs] for name,zs in per_channel.items()}
    summary[side]=dict(tipBandRmsCycles1to12=tip_summary,
        tipBandRmsCycle12Over3={name:ratio(v[11],v[2]) for name,v in tip_summary.items()},
        initialAppliedMaxAbsN=float(np.max(np.abs(channels["nativeAppliedQ_Z_N"][0]))),
        initialMappedMaxAbsN=float(np.max(np.abs(channels["mappedAerodynamicQ_Z_N"][0]))))
    for c in range(2,CYCLES):
        sl=slice(c*N,(c+1)*N)
        z=per_channel["beamZ_m"][c];q=per_channel["mappedAerodynamicQ_Z_N"][c]
        applied=per_channel["nativeAppliedQ_Z_N"][c]
        velocity=per_channel["nativeVelocityA_Z_mps"][c]
        acceleration=per_channel["nativeAccelerationA_Z_mps2"][c]
        bdfz=fft(derivatives["BDF2_beamZ_mps"][sl])
        for node in range(21):
            for frequency in PEAKS:
                k=int(round(frequency/25))
                phase_rows.append(dict(side=side,cycle=c+1,node=node,frequencyHz=frequency,
                    beamZ_fft_real_m=float(z[k,node].real),beamZ_fft_imag_m=float(z[k,node].imag),
                    mappedQ_fft_real_N=float(q[k,node].real),mappedQ_fft_imag_N=float(q[k,node].imag),
                    appliedQ_fft_real_N=float(applied[k,node].real),appliedQ_fft_imag_N=float(applied[k,node].imag),
                    nativeVelocity_fft_real_mps=float(velocity[k,node].real),nativeVelocity_fft_imag_mps=float(velocity[k,node].imag),
                    nativeAcceleration_fft_real_mps2=float(acceleration[k,node].real),nativeAcceleration_fft_imag_mps2=float(acceleration[k,node].imag),
                    beamZ_phase_minus_mappedQ_deg=phase(z[k,node],q[k,node]),
                    beamZ_phase_minus_appliedQ_deg=phase(z[k,node],applied[k,node]),
                    nativeVelocity_phase_minus_beamZ_deg=phase(velocity[k,node],z[k,node]),
                    nativeAcceleration_phase_minus_beamZ_deg=phase(acceleration[k,node],z[k,node]),
                    nativeVelocityMagnitudeOverBeamZ_per_s=ratio(abs(velocity[k,node]),abs(z[k,node])),
                    nativeAccelerationMagnitudeOverBeamZ_per_s_squared=ratio(abs(acceleration[k,node]),abs(z[k,node])),
                    nativeVelocity_phase_minus_BDF2beamZ_deg=phase(velocity[k,node],bdfz[k,node]),
                    observedBeamZ_over_mappedQ_m_per_N=ratio(abs(z[k,node]),abs(q[k,node]))))
        for kind,actual,computed in (("native_dqdt_vs_BDF2_q",native_dq[sl],derivatives["BDF2_q"][sl]),
                                      ("native_dqddt_vs_BDF2_dqdt",native_ddq[sl],derivatives["BDF2_dq"][sl]),
                                      ("native_nodal_velocityA_Z_vs_BDF2_beamZ",channels["nativeVelocityA_Z_mps"][sl],derivatives["BDF2_beamZ_mps"][sl])):
            ra,rb,rd=rms(actual),rms(computed),rms(actual-computed)
            ha,hb,hd=band_rms(fft(actual)),band_rms(fft(computed)),band_rms(fft(actual-computed))
            for component in range(actual.shape[1]):
                packed_rows.append(dict(side=side,cycle=c+1,comparison=kind,rawComponentIndex=component,
                    actualRms=float(ra[component]),computedBDF2Rms=float(rb[component]),differenceRms=float(rd[component]),
                    differenceOverActualRms=ratio(rd[component],ra[component]),
                    actualUpperBandRms=float(ha[component]),BDF2UpperBandRms=float(hb[component]),differenceUpperBandRms=float(hd[component])))
        delta=channels["mappedAerodynamicQ_Z_N"][sl]-channels["nativeAppliedQ_Z_N"][sl]
        dr=rms(delta);dh=band_rms(fft(delta));qr=rms(channels["mappedAerodynamicQ_Z_N"][sl])
        qh=band_rms(q)
        for node in range(21):
            delta_rows.append(dict(side=side,cycle=c+1,node=node,mappedMinusAppliedMaxAbsN=float(np.max(np.abs(delta[:,node]))),
                mappedMinusAppliedRmsN=float(dr[node]),mappedMinusAppliedUpperBandRmsN=float(dh[node]),
                mappedQ_RmsN=float(qr[node]),mappedQ_UpperBandRmsN=float(qh[node]),
                differenceOverMappedUpperBandRms=ratio(dh[node],qh[node])))
np.savez_compressed(OUT/"all_node_and_native_packed_complex_spectra.npz",**spectra)
write_csv("all_nodes_upper_band_cycles.csv",node_rows)
write_csv("same_node_force_displacement_phase.csv",phase_rows)
write_csv("actual_native_derivatives_vs_causal_BDF2.csv",packed_rows)
write_csv("mapped_aero_Q_minus_actual_native_applied_Q.csv",delta_rows)

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10})
fig,axes=plt.subplots(3,1,figsize=(9,9),sharex=True,layout="constrained")
for ax,name,unit,scale in zip(axes,("beamZ_m","nativeVelocityA_Z_mps","nativeAccelerationA_Z_mps2"),("µm","m/s","m/s²"),(1e6,1,1)):
    for side,col,ls in (("left","#186CA6","-"),("right","#D45D3E","--")):
        ax.plot(range(3,13),np.asarray(summary[side]["tipBandRmsCycles1to12"][name][2:])*scale,ls,color=col,label=side)
    ax.set_ylabel("Tip "+name+" RMS ("+unit+")");ax.grid(alpha=.2);ax.legend()
axes[-1].set_xlabel("Completed cycle")
fig.suptitle("Closed coupled640: actual signed native tip arrays, 4–8 kHz inclusive\nEndpoint sampling16kHz; no energy, mode or unique-cause qualification",fontsize=12)
fig.savefig(OUT/"actual_native_tip_upper_band.png",dpi=170)
fig.savefig(OUT/"actual_native_tip_upper_band.svg")
plt.close(fig)

lines=["# Closed640 actual native-motion observations", "",
"Actual endpoint arrays were extracted from the accepted recording in one source-bound sequential pass. This analysis reads the small extracted NPZ only, uses16kHz physical endpoint samples and cannot resolve frequencies above8kHz. No trial archive or new simulation is used.", "",
"The native materialA-frame signed beamZ, velocity and acceleration are retained separately from WORLD signed aerodynamic wrenches. Packed q/dqdt/dqddt preserve130 raw native coordinates in their original order and mixed coordinate units; they are not relabeled nodal displacement. No physical work or energy is inferred.", "",
"## Native signed tip response in4–8kHz", "",
"|Side|Channel|Cycle3 RMS|Cycle6 RMS|Cycle8 RMS|Cycle10 RMS|Cycle12 RMS|C12/C3|", "|---|---|---:|---:|---:|---:|---:|---:|"]
for side in SIDES:
    for name,v in summary[side]["tipBandRmsCycles1to12"].items():
        vals="|".join(f"{v[c-1]:.10g}" for c in (3,6,8,10,12))
        growth=ratio(v[11],v[2])
        growth_text=f"{growth:.7g}" if growth is not None else "undefined: zero origin"
        lines.append(f"|{side}|{name}|{vals}|{growth_text}|")
lines += ["", "## Force and phase semantics", "",
"`same_node_force_displacement_phase.csv` preserves complex signed coefficients and phase differences between actual native beamZ and the same retained material-Z generalized force at7675,7700,7725Hz, all21nodes and cycles3–12. Native velocity/acceleration-to-displacement ratios and phases are also recorded as observed nodal quantities, not converted to a claimed physical mode. These are observed response ratios at FFT bins, not an identified transfer function or an independently validated mode. Near-zero coefficients have no artificial cutoff; an exactly zero denominator remains empty.", "",
"`mapped_aero_Q_minus_actual_native_applied_Q.csv` keeps the accepted mapped aerodynamic Qnew separate from actual worker appliedNodalWrenchA. Static source proves the latter is the actual advance loadsA copied by the worker; controller/interval source makes the final-quarter input the final trial guess. Gravity and moving-frame inertial terms enter separately through prescribed frame acceleration, with native gravity disabled. The two arrays are not silently equated. Frame0 native-applied loads are initialized zero while mapped aerodynamic Q0 is retained separately.", "",
"## Derivative diagnostic limits", "",
"The causal BDF2 operation is evaluated directly from actual adjacent saved q coordinates and separately from signed nodal beamZ. It is compared component-by-component with the actual native dqdt/dqddt or nodal velocity, keeping cycles3–12 and the prior two endpoints. This is an arithmetic comparison between different native/discrete operators, not a pass/fail condition or an assertion that packed-coordinate kinematics obey a scalar Cartesian derivative identity. Nonlinear rotation parameterization, movingA-frame conventions and native integration matter. No derivative is replaced or fitted. Full signed complex spectra for native nodal channels and packed q/dqdt/dqddt remain in the outputNPZ.", "",
"The endpoint data do not discriminate a7675Hz sampled response from its8325Hz alias, or7700/7725Hz from8300/8275Hz. The prospective matched640 structural-quarter recording is needed for that comparison. Correlation between force and displacement does not establish which component originated or amplified the response. No new stability threshold, material/damping change or physical qualification follows from these observations."]
(OUT/"ACTUAL_NATIVE_MOTION_REVIEW.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
report=dict(schema="closed640-native-motion-phase-operator-observations-1",createdUtc=datetime.now(timezone.utc).isoformat(),
    inputs=[bind(receipt_path),bind(npz_path)],source=bind(Path(__file__)),summary=summary,
    nativeEndpointSampleRateHz=FS,nyquistHz=FS/2,cycleSamples=640,cycles=12,
    qUnits="Packed mixed native generalized-coordinate units, unchanged order",rawNativeArchiveReadsByThisAnalyzer=0,
    physicalEnergyOrUniqueCauseEstablished=False,identifiedPhysicalModeEstablished=False,newPassThresholdAdded=False,
    outputs={p.name:bind(p) for p in OUT.iterdir() if p.is_file()})
(OUT/"analysis_receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf-8")
print(json.dumps(dict(output=str(OUT),summary=summary,receipt=bind(OUT/"analysis_receipt.json")),indent=2))
