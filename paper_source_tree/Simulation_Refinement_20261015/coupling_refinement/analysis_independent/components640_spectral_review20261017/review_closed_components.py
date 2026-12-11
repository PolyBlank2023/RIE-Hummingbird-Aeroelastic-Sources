"""Independent spectra/alias observations from small CLOSED derived outputs only."""
from pathlib import Path
from datetime import datetime,timezone
import csv,gzip,hashlib,json,math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
CPL=HERE.parents[1]
SOURCE=CPL/"components640_v1/runs/s_e311cb4dec62484b/analysis640"
OLD=CPL/"analysis_independent/spectral_review20261017/closed640_native_motion/analysis_offline"
AXES=("Fx_N","Fy_N","Fz_N","Mx_Nm","My_Nm","Mz_Nm")
STRUCT=("tip_displacement_z_m","tip_velocity_z_mps","tip_acceleration_z_mps2")
GROUPS=("total","left","right")
SIDES=("left","right")
SELECTED=(3,6,8,10,12)
PEAKS=(7675.,7700.,7725.)


def bind(p):
    p=Path(p);return dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
def load(p):return json.loads(Path(p).read_text(encoding="utf-8-sig"))
def csvwrite(name,rows):
    with (HERE/name).open("x",newline="",encoding="utf-8") as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def power(z,n):
    w=np.full(n//2+1,2.);w[[0,-1]]=1
    return w*np.abs(z)**2
def phase(z):return float(np.degrees(np.angle(z)))
def ratio(a,b):return float(a/b) if b else None


assessment=load(SOURCE/"component_assessment.json")
assert assessment["freshIsolationComponentsCompleted"] is True and assessment["causalityEstablished"] is False
assert assessment["aeroNativeFrames"]==7681 and assessment["nativeStructuralQuarterSteps"]==30720
assert assessment["aeroNyquistHz"]==8000 and assessment["structuralNyquistHz"]==32000
channels=load(SOURCE/"all_native_spectral_channels.json")
inputs=[bind(SOURCE/name) for name in ("component_assessment.json","all_native_spectral_channels.json",
    "aerodynamics_all_numeric_history.npz","structure_all_numeric_history.npz","all_native_complete_cycle_fft.csv.gz")]
numeric={}
for domain,file in (("aerodynamics","aerodynamics_all_numeric_history.npz"),("structure","structure_all_numeric_history.npz")):
    with np.load(SOURCE/file,allow_pickle=False) as a:
        numeric[domain]={str(k):a["all_columns"][:,i] for i,k in enumerate(a["header"])}
spectra={};times={};counts={};fsmap={}
for domain in ("aerodynamics","structure"):
    n,fs,groups,axes=(640,16000.,GROUPS,AXES) if domain=="aerodynamics" else (2560,64000.,SIDES,STRUCT)
    counts[domain],fsmap[domain]=n,fs
    times[domain]=np.fft.rfftfreq(n,1/fs)
    for group in groups:
        for axis in axes:
            x=numeric[domain][group+"_"+axis]
            if domain=="aerodynamics":x=x[:-1]
            assert len(x)==12*n and np.isfinite(x).all()
            spectra[domain,group,axis]=np.stack([np.fft.rfft(x[c*n:(c+1)*n])/n for c in range(12)])

# Independently recompute every small stored FFT row, preserving signed phase.
row_count=0;max_complex_difference=0.;max_power_relative_difference=0.
with gzip.open(SOURCE/"all_native_complete_cycle_fft.csv.gz","rt",newline="",encoding="utf-8") as f:
    for r in csv.DictReader(f):
        domain,group,axis=r["domain"],r["wing_or_total"],r["component"]
        c,k=int(r["cycle"])-1,round(float(r["frequency_hz"])/25)
        z=spectra[domain,group,axis][c,k]
        stored=complex(float(r["normalized_fft_real"]),float(r["normalized_fft_imag"]))
        max_complex_difference=max(max_complex_difference,abs(z-stored))
        assert int(r["native_samples_per_cycle"])==counts[domain]
        assert float(r["first_sample_offset_s"])==(0. if domain=="aerodynamics" else 1/64000)
        assert float(r["nyquist_hz"])==fsmap[domain]/2
        expected=(1 if k in (0,counts[domain]//2) else 2)*abs(z)**2
        actual=float(r["one_sided_power"])
        if max(expected,actual):max_power_relative_difference=max(max_power_relative_difference,abs(expected-actual)/max(expected,actual))
        row_count+=1
assert row_count==12*(18*321+6*1281)
assert max_complex_difference==0 and max_power_relative_difference<1e-12

band_rows=[];bin_rows=[];local_peak_rows=[]
bands=(("4_to_8kHz_inclusive",4000,8000),("8_to_32kHz_inclusive",8000,32000),
       ("8300_neighborhood",8250,8350),("23700_neighborhood",23500,23900),
       ("24300_neighborhood",24100,24500),("23_to_25kHz_inclusive",23000,25000))
for (domain,group,axis),allz in spectra.items():
    f=times[domain];n=counts[domain]
    for c,z in enumerate(allz):
        p=power(z,n)
        for name,lo,hi in bands:
            resolved=hi<=f[-1]
            value=float(np.sqrt(p[(f>=lo)&(f<=hi)].sum())) if resolved else None
            band_rows.append(dict(domain=domain,group=group,component=axis,cycle=c+1,band=name,
                lowHzInclusive=lo,highHzInclusive=hi,resolved=resolved,rms=value))
        if domain=="structure":
            for frequency in (575,3350,7675,7700,7725,8275,8300,8325,13425,23700,24300):
                k=round(frequency/25)
                bin_rows.append(dict(side=group,component=axis,cycle=c+1,frequencyHz=frequency,
                    binRms=float(np.sqrt(p[k])),fftReal=float(z[k].real),fftImag=float(z[k].imag),
                    sampleOriginOffsetS=1/64000))
            candidates=[k for k in range(1,len(f)-1) if f[k]>=500 and p[k]>=p[k-1] and p[k]>=p[k+1]]
            for rank,k in enumerate(sorted(candidates,key=lambda k:p[k],reverse=True)[:10],1):
                local_peak_rows.append(dict(side=group,component=axis,cycle=c+1,rank=rank,frequencyHz=float(f[k]),binRms=float(np.sqrt(p[k]))))
csvwrite("all_component_full_clock_band_metrics.csv",band_rows)
csvwrite("structural_selected_actual_frequency_bins.csv",bin_rows)
csvwrite("structural_top_local_peaks_above500Hz.csv",local_peak_rows)

alias_rows=[];endpoint_rows=[];boundary_rows=[];max_alias_error=0.
for side in SIDES:
    for axis in STRUCT:
        allx=numeric["structure"][side+"_"+axis].reshape(12,2560)
        for c,x in enumerate(allx):
            full=np.fft.fft(x)/2560
            # Quarter data starts at h_s. Selecting indices3,7,... gives actual
            # native endpoints h,2h,..., with first offset h=1/16000.
            endpoint=np.fft.rfft(x[3::4])/640
            epower=power(endpoint,640)
            for fa in PEAKS:
                k=round(fa/25)
                corrected_endpoint=endpoint[k]*np.exp(-2j*np.pi*fa/16000)
                contribution_sum=0j
                for branch in range(4):
                    index=k+branch*640
                    signed_index=index if index<=1280 else index-2560
                    signed_frequency=signed_index*25.
                    physical_coeff=full[index]*np.exp(-2j*np.pi*signed_frequency/64000)
                    contribution_sum+=physical_coeff
                    alias_rows.append(dict(side=side,component=axis,cycle=c+1,apparentEndpointFrequencyHz=fa,
                        actualSignedQuarterFrequencyHz=signed_frequency,
                        absoluteActualQuarterFrequencyHz=abs(signed_frequency),
                        zeroOriginComplexReal=float(physical_coeff.real),zeroOriginComplexImag=float(physical_coeff.imag),
                        contributionBinRms=math.sqrt(2)*abs(physical_coeff),
                        quarterSampleOriginOffsetS=1/64000,endpointSampleOriginOffsetS=1/16000))
                err=abs(contribution_sum-corrected_endpoint);max_alias_error=max(max_alias_error,err)
                assert err<=1e-12*max(1.,abs(corrected_endpoint))  # Algebraic arithmetic only.
                endpoint_rows.append(dict(side=side,component=axis,cycle=c+1,frequencyHz=fa,
                    endpointBinRms=float(np.sqrt(epower[k])),zeroOriginReal=float(corrected_endpoint.real),
                    zeroOriginImag=float(corrected_endpoint.imag),aliasComplexSumDifference=err))
            for frequency in (23700.,24300.):
                k=round(frequency/25);theta=2*np.pi*k/2560
                # Exact finite-window DFT identity: X=(Dinterior+boundary/N)/(1-e^-iθ).
                # No filtering/detrending or replacement of reported spectra.
                interior=np.r_[0.,np.diff(x)]
                d=np.fft.rfft(interior)/2560
                boundary=(x[0]-x[-1])/2560/(1-np.exp(-1j*theta))
                remainder=d[k]/(1-np.exp(-1j*theta))
                assert abs(boundary+remainder-full[k])<=1e-12*max(1.,abs(full[k]))
                boundary_rows.append(dict(side=side,component=axis,cycle=c+1,frequencyHz=frequency,
                    firstMinusLastSample=float(x[0]-x[-1]),originalBinRms=math.sqrt(2)*abs(full[k]),
                    exactBoundaryTermBinRms=math.sqrt(2)*abs(boundary),interiorDifferenceTermBinRms=math.sqrt(2)*abs(remainder),
                    boundaryMagnitudeOverOriginal=ratio(abs(boundary),abs(full[k])),
                    interiorDifferenceMagnitudeOverOriginal=ratio(abs(remainder),abs(full[k])),
                    exactIdentityResidual=float(abs(boundary+remainder-full[k]))))
csvwrite("actual_quarter_to_endpoint_alias_decomposition.csv",alias_rows)
csvwrite("structural_decimated_actual_endpoint_bins.csv",endpoint_rows)
csvwrite("finite_cycle_boundary_DFT_identity.csv",boundary_rows)

old_phase_path=OLD/"same_node_force_displacement_phase.csv"
inputs.append(bind(old_phase_path))
with old_phase_path.open(newline="",encoding="utf-8") as f:old_phase=list(csv.DictReader(f))
comparison=[]
for r in endpoint_rows:
    if r["cycle"] not in SELECTED:continue
    old=next(q for q in old_phase if q["side"]==r["side"] and int(q["cycle"])==r["cycle"] and q["node"]=="20" and float(q["frequencyHz"])==r["frequencyHz"])
    prefix,unit={"tip_displacement_z_m":("beamZ","m"),"tip_velocity_z_mps":("nativeVelocity","mps"),"tip_acceleration_z_mps2":("nativeAcceleration","mps2")}[r["component"]]
    z=complex(float(old[prefix+"_fft_real_"+unit]),float(old[prefix+"_fft_imag_"+unit]))
    comparison.append({**r,"originalCoupledEndpointBinRms":math.sqrt(2)*abs(z),
        "originalCoupledZeroOriginReal":float(z.real),"originalCoupledZeroOriginImag":float(z.imag),
        "newMinusOriginalObservedCoefficientPhaseDeg":phase(complex(r["zeroOriginReal"],r["zeroOriginImag"])*np.conj(z)),
        "comparisonMeaning":"Different actual load histories/feedback conditions; clock correction only, no fitted phase or causal transfer function."})
csvwrite("new_component_vs_original_coupled_endpoint_bins.csv",comparison)

def band(domain,group,axis,name):
    return [next(r["rms"] for r in band_rows if r["domain"]==domain and r["group"]==group and r["component"]==axis and r["band"]==name and r["cycle"]==c) for c in range(1,13)]
def binvalue(side,axis,f,c):return next(r["binRms"] for r in bin_rows if r["side"]==side and r["component"]==axis and r["frequencyHz"]==f and r["cycle"]==c)
aero_all_decay=all(band("aerodynamics",g,axis,"4_to_8kHz_inclusive")[11] < band("aerodynamics",g,axis,"4_to_8kHz_inclusive")[2] for g in GROUPS for axis in AXES)
assert aero_all_decay

plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10})
fig,axes=plt.subplots(2,2,figsize=(12,8),layout="constrained")
for axis,col,scale,label in (("tip_displacement_z_m","#1B73A8",1e6,"Tip Z (µm)"),("tip_velocity_z_mps","#C85C35",1000,"Tip velocity (mm/s)"),("tip_acceleration_z_mps2","#297C65",1,"Tip acceleration (m/s²)")):
    ax=axes.flat[STRUCT.index(axis)]
    for frequency,ls in ((8300,"-"),(23700,"--"),(24300,":")):
        values=[binvalue("left",axis,frequency,c)*scale for c in range(3,13)]
        ax.semilogy(range(3,13),values,ls,label=f"{frequency} Hz",color=col)
    ax.set(xlabel="Complete cycle",ylabel=label+" bin RMS",title="Native64kHz clock; unfiltered FFT")
    ax.grid(alpha=.2);ax.legend()
ax=axes[1,1]
for axis,color in (("Fx_N","#1B73A8"),("Fz_N","#C85C35"),("My_Nm","#297C65")):
    vals=band("aerodynamics","total",axis,"4_to_8kHz_inclusive")
    ax.semilogy(range(3,13),[v/vals[2] for v in vals[2:]],label=axis,color=color)
ax.set(xlabel="Complete cycle",ylabel="Band RMS / cycle3",title="Fresh aero-only4–8kHz; actual components")
ax.grid(alpha=.2);ax.legend()
fig.suptitle("Closed640 component isolation: decaying8.3kHz branch and finite-window tails\nAll original signed spectra retained; no general stability or unique-cause claim",fontsize=12)
fig.savefig(HERE/"independent_component_frequency_review.png",dpi=170)
fig.savefig(HERE/"independent_component_frequency_review.svg")
plt.close(fig)

lines=["# Independent closed640 component spectral review", "",
"The actual new640 component recordings completed. All18 aerodynamic4–8kHz RMS values are lower at cycle12 than cycle3. The structural64kHz recording resolves an8.3kHz branch that decays in the fresh open-loop replay. It also has nonmonotonic upper-frequency tails; neither component completion nor selected-band decay establishes general coupled stability.", "",
"Only small closed derived NPZ/FFTCSVgz/JSON files were used. All161568 signed complex FFT rows were independently recomputed from the derived histories; actual first-sample offsets were checked. No native/archive/source edits or native launches occurred.", "",
"## All18 aerodynamic observations", "",
"|Group|Component|C3 upper-band RMS|C12 upper-band RMS|C12/C3|Unit|", "|---|---|---:|---:|---:|---|"]
for g in GROUPS:
    for j,axis in enumerate(AXES):
        v=band("aerodynamics",g,axis,"4_to_8kHz_inclusive")
        lines.append(f"|{g}|{axis}|{v[2]:.9g}|{v[11]:.9g}|{v[11]/v[2]:.7g}|{'N' if j<3 else 'N m'}|")
lines += ["", "This is a cycle3-to12 comparison, not strict monotonic decay. By approximately cycle6 the major aerodynamic channels settle near small repeating values. Tiny total Fy/Mx/Mz are cancelling opposite-wing residuals: their absolute magnitudes accompany ratios and do not quantify the per-wing response.", "",
"## Actual native-quarter frequencies", "",
"Leading local tip peaks above500Hz occur near575,3350 and8300Hz. These are observed FFT peaks in an effective-beam replay, not measured material eigenfrequencies. The8300Hz bin values below use the original64kHz samples (Nyquist32kHz):", "",
"|Side|Channel|C3|C6|C8|C10|C12|C12/C3|", "|---|---|---:|---:|---:|---:|---:|---:|"]
for side in SIDES:
    for axis,scale in zip(STRUCT,(1e6,1000,1)):
        vals=[binvalue(side,axis,8300,c)*scale for c in SELECTED]
        numbers="|".join(f"{v:.8g}" for v in vals)
        lines.append(f"|{side}|{axis} ({'µm' if axis==STRUCT[0] else 'mm/s' if axis==STRUCT[1] else 'm/s²'})|{numbers}|{vals[-1]/vals[0]:.7g}|")
lines += ["", "The8250–8350Hz neighborhood also decreases from cycle3 to12: left native velocity1.2033887→0.5522923mm/s and acceleration64.89251→31.80967m/s². This is evidence of decay for this open-loop branch over this horizon, not unconditional structural stability. Full-resolution displacement/velocity/acceleration spectra through32kHz remain preserved.", "",
"##23.7/24.3kHz tails are retained", "",
"Their cycle3-to12 velocity-bin ratios are approximately1.98/1.97 and acceleration ratios1.82/3.19, so 'every native spectral bin decays' is false. They are not leading local peaks and fluctuate strongly: the23–25kHz velocity-band RMS is0.112066,0.00107284,0.204495,0.0347960,0.221413mm/s at cycles3,6,8,10,12. This pattern cannot be presented as monotonic exponential modal growth.", "",
"The unmodified finite-cycle DFT was decomposed by an exact first-difference identity: X_k=[D_interior,k+(x_first−x_last)/N]/[1−exp(−iθ_k)]. At cycle12 the23.7/24.3kHz velocity coefficients have boundary-term magnitude/original approximately1.00543/1.00546; the remaining complex interior-difference term is0.02506/0.02326 of the original. This supports finite-cycle nonperiodicity/leakage as a major contribution to those tails. It does not erase the original tail, apply a window/filter, or prove that no high-frequency response exists. All complex terms and exact identity residuals are retained inCSV.", "",
"## Alias and clock evidence", "",
"The new structural FFT starts ath_s=1/64000. Its actual16kHz endpoint decimation selects quarter indices3,7,... and therefore starts ath=1/16000. Coefficients were separately corrected to the zero time origin with their recorded offsets, never a fitted shift. For an apparent7700Hz endpoint coefficient the exact signed quarter branches are+7700,+23700,−24300,−8300Hz. Analogous8300±25Hz branches alias to7700∓25Hz. The four complex contributions exactly reproduce the actual decimated endpoint coefficient to floating precision; positive-frequency magnitudes alone cannot be added.", "",
"`new_component_vs_original_coupled_endpoint_bins.csv` compares that clock-corrected new decimation with the previously extracted original coupled endpoint coefficients at7675/7700/7725Hz. The original coupled record has only16kHz endpoint samples: its specific above8kHz branch remains unresolved, despite this concrete demonstration of how a decaying8.3kHz component appears near7.7kHz after sampling. New open-loop and old coupled load histories differ and were not force-matched. Their phase difference is an observation, not a transfer-function estimate or proof of unique cause.", "",
"## Practical next step", "",
"These data support testing a controlled geometry-velocity-contract candidate: the zero-feedback native aero branch settles, the dominant resolved8.3kHz open-loop branch decays, while the original loop's near7.7kHz force/native-derivative response grows. The current coarse endpoint BDF2 geometry derivative has a large near-Nyquist phase discrepancy from actual native motion; an above-Nyquist fold is demonstrated in the new replay. Together this is a justified diagnostic hypothesis, not a completed fix.", "",
"Before admitting that candidate, source/mock verification must show its vertex velocity is the derivative of the actual mapG(q_z,m): native beam-Z velocity plus prescribed camber/root/flap/feathering motion and correct body/material-frame transforms, with zero/rigid cases recovering the existing kinematics. Do not substitute raw native nodal velocity for complete vertex velocity or edit a force sign. Preserve Gamma/unsteady-force derivative and aerodynamic kernels unless separately identified as changed; declare each changed movement-velocity site. Use the same initial native state, all six signed loads, four quarters, physical/inertial/gravity settings, panel/wake/time resolutions and fixed coupling policy. Prospectively record actual structural-quarter clocks/arrays and actual aerodynamic movement velocities at every accepted endpoint in fresh paired baseline/candidate diagnostics. Judge mean, waveform and the full resolved spectra separately, including upper branches; no damping/material retuning or new threshold should hide growth.", "",
"Alternative explanation checks remain open: mode participation, native integration dispersion, finite-window transient leakage, load interpolation and nonlinear geometry/load coupling can all affect these observations. No physical PI/carbon-rod qualification, native positive convergence certificate, energy balance or universal FSI stability is established."]
(HERE/"INDEPENDENT_COMPONENT_MECHANISM_REVIEW.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
receipt=dict(schema="independent-closed640-component-frequency-and-alias-review-1",createdUtc=datetime.now(timezone.utc).isoformat(),
    inputs=inputs,source=bind(Path(__file__)),allStoredSignedFftRowsRecomputed=row_count,
    maximumStoredComplexDifference=max_complex_difference,maximumStoredPowerRelativeDifference=max_power_relative_difference,
    maximumExactQuarterDecimationAliasDifference=max_alias_error,all18AeroC12LessThanC3=aero_all_decay,
    newOrOldNativeRawArchiveRead=False,nativeEngineImportedOrLaunched=False,runtimeSourceEdited=False,
    universalStabilityOrUniqueCauseEstablished=False,newAcceptanceThresholdAdded=False,
    outputs={p.name:bind(p) for p in HERE.iterdir() if p.is_file() and p.name!="review_receipt.json"})
with (HERE/"review_receipt.json").open("x",encoding="utf-8") as f:json.dump(receipt,f,indent=2,allow_nan=False);f.write("\n")
print(json.dumps(dict(output=str(HERE),all18AeroC12LessThanC3=aero_all_decay,
    maximumAliasIdentityError=max_alias_error,review=bind(HERE/"INDEPENDENT_COMPONENT_MECHANISM_REVIEW.md"),
    receipt=bind(HERE/"review_receipt.json")),indent=2))
