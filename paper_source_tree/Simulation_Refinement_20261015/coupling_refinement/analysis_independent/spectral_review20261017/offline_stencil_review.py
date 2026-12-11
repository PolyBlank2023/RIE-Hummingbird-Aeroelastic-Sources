"""Analytical diagnostics only; reads frozen formulas and closed initialize request."""
from pathlib import Path
import cmath
import csv
from datetime import datetime, timezone
import hashlib
import json
import math

HERE=Path(__file__).resolve().parent
CPL=HERE.parents[1]
DONOR=CPL.parent/"experimental_bdf2/v4/runtime_revision/01_sources/donor_native"
assessment=json.loads((CPL/"family_ops_v1/runs/f_810927821fe14190/analysis_closed_family/closed_family_assessment.json").read_text())
init_path=Path(assessment["cases"]["640"]["inputBindings"]["initialize_request.json"]["path"])
init=json.loads(init_path.read_text())
expected=assessment["cases"]["640"]["inputBindings"]["initialize_request.json"]["sha256"]
assert hashlib.sha256(init_path.read_bytes()).hexdigest()==expected
h=4*init["right"]["dtS"]
assert h==1/16000 and init["left"]["dtS"]==h/4
rows=[]
for f in (25,500,3000,3500,4000,7675,7700,7725,8000):
    theta=2*math.pi*f*h
    symbol=(3-4*cmath.exp(-1j*theta)+cmath.exp(-2j*theta))/(2*h)
    ratio=symbol/(1j*2*math.pi*f)
    entry=dict(frequencyHz=f,nativeSamplesPerPeriod=1/(f*h),quarterSamplesPerPeriod=4/(f*h),
        nativeAngleRad=theta,bdf2DerivativeMagnitudeOverIdeal=abs(ratio),
        bdf2DerivativePhaseErrorDeg=math.degrees(cmath.phase(ratio)),
        oneNativeStepPhaseDeg=math.degrees(theta))
    for j in range(1,5):
        # Exact OPS interpolation of a hypothetical harmonic endpoint load;
        # this is not claimed to be the actual measured native load history.
        harmonic=(1-j/4)+(j/4)*cmath.exp(1j*theta)
        ideal=cmath.exp(1j*theta*j/4)
        entry[f"quarter{j}InterpolatedAmplitudeOverUnitEndpoint"]=abs(harmonic)
        entry[f"quarter{j}PhaseErrorVsIdealHarmonicDeg"]=math.degrees(cmath.phase(harmonic/ideal))
    rows.append(entry)
with (HERE/"640_exact_stencil_and_quarter_ramp_symbols.csv").open("x",newline="",encoding="utf-8") as stream:
    writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

selected=[r for r in rows if r["frequencyHz"] in (7675,7700,7725)]
lines=["# Offline checks before attributing the growing response", "",
"These calculations use only the closed640 initialization and frozen source formulas. They do not execute SHARPy/Ptera, recover a physical mode, or identify a unique cause.", "",
"The native clock is16kHz and the structural-quarter clock64kHz. The growing7675/7700/7725Hz neighborhood therefore has only about2.07 native samples per period, while the structural solve has about8.3. Resolving a component below Nyquist does not imply a small temporal discretization error.", "",
"For the actual causal BDF2 derivative, D_h=(3−4e^(−iθ)+e^(−2iθ))/(2h). The table compares it with iω. Native motion uses the negative of this derivative; relative phase/magnitude error is the same when compared with −iω. The OPS structural input uses the exact endpoint ramp Q_(n+j/4)=(1−j/4)Q_n+(j/4)Q_(n+1). For a hypothetical unit harmonic endpoint sequence the table also evaluates the exact quarter ramp. It does not substitute a sinusoid for actual recorded loads.", "",
"|Frequency Hz|Native samples/period|Quarter samples/period|BDF2 magnitude/ideal|BDF2 phase error deg|Quarter ramp amplitudes j1/j2/j3/j4|", "|---:|---:|---:|---:|---:|---|"]
for r in selected:
    amps=" / ".join(f"{r[f'quarter{j}InterpolatedAmplitudeOverUnitEndpoint']:.6f}" for j in range(1,5))
    lines.append(f"|{r['frequencyHz']}|{r['nativeSamplesPerPeriod']:.6f}|{r['quarterSamplesPerPeriod']:.6f}|{r['bdf2DerivativeMagnitudeOverIdeal']:.6f}|{r['bdf2DerivativePhaseErrorDeg']:.6f}|{amps}|")
lines += ["", "This makes matched load interpolation essential: replacing the ramp with a held endpoint, or recomputing a fresh force mapping separately at each quarter, changes the forcing substantially in this frequency range. It would confound a component-isolation comparison. The symbol alone is not a stability proof; feedback includes aerodynamic influence, loads, structural integration and geometry transfer.", "",
"Useful offline follow-ups, without another time integration:", "",
"1. Fit or directly sum the closed signed complex FFT coefficients in the7675/7700/7725Hz neighborhood, retaining left/right signs and phases. Compare complete-cycle3–12 envelopes and report amplitude/phase, rather than ratios of cancelling total Fy/Mx/Mz. This review already provides exact-bin and4–8kHz RMS; it does not infer a pole from ten points.",
"2. Check near-Nyquist alias alternatives explicitly: under16kHz native sampling,8325Hz aliases to7675Hz,8300Hz to7700Hz and8275Hz to7725Hz. Native endpoints alone cannot select one. Structural-quarter displacement/velocity/acceleration recorded prospectively by the matched isolation can distinguish these alternatives; no causal assertion follows from the alias arithmetic.",
"3. Assemble the actual pinned beam's small-signal mass/stiffness/gyro matrices using the unchanged closed initialization, and examine eigenpairs/participation for beam-Z, not a material-data replacement. Root-fixed/free-tip conditions, three-node elements, shear stiffness, rotary inertia, moving-frame velocity/acceleration and integrator defaults matter. A scalar Euler–Bernoulli estimate or an assumed film modulus is not the native mode. An exact matrix export/eigensolve is a separate explicitly authorized read-only diagnostic; no such native export was run here.",
"4. Audit the actual native mass/stiffness law directly: uniform empirical density1200, thickness1mm, chord15.1mm, span70mm and stiffnessScale4.285714 give m'=0.01812kg/m; torsion/bending coefficients are generated by the frozen beam law, with rotary inertia and shear terms preserved. The25µm PI film is not the law used here. This is model provenance, not a new physical qualification.",
"5. Compare coupled force/beam motion cross-spectra only if actual signed structural tip/node histories exist in the small closed history. If not, record them in the new isolation and preserve all six load components plus node velocities/accelerations. Do not silently treat force-only spectra as measured structural modes.", "",
"No stencil, damping, stiffness, geometry, force sign, limit or acceptance threshold was changed. These checks explain what evidence is needed before selecting an optimization."]
(HERE/"OFFLINE_STENCIL_AND_MODE_DIAGNOSTICS.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
def bind(p):
    return {"path":str(p),"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bytes":p.stat().st_size}
receipt={"schema":"offline-analytical-stencil-diagnostics-1","createdUtc":datetime.now(timezone.utc).isoformat(),
    "nativeTimeIntegrationExecuted":False,"nativeMatrixOrModeExportExecuted":False,"uniqueCauseInferred":False,
    "inputs":[bind(init_path),bind(DONOR/"v5_app/sharpy_worker.py"),
              bind(DONOR/"experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py"),
              bind(CPL/"v3/structural_interface/fixed_rig_interface.py")],"source":bind(Path(__file__)),
    "outputs":[bind(HERE/"640_exact_stencil_and_quarter_ramp_symbols.csv"),bind(HERE/"OFFLINE_STENCIL_AND_MODE_DIAGNOSTICS.md")]}
with (HERE/"offline_stencil_receipt.json").open("x",encoding="utf-8") as f:json.dump(receipt,f,indent=2);f.write("\n")
print(json.dumps({"rows":selected,"receipt":bind(HERE/"offline_stencil_receipt.json")},indent=2))
