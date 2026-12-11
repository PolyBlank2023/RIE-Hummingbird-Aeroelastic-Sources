"""Closed-record physical-field comparisons; no simulation or invented replication."""
from __future__ import annotations
import csv,gzip,json,math
from pathlib import Path
import numpy as np
from family_support import load,write,sha,CRITERIA,BASELINE

FIELDS=("forceWorldN","momentAboutCgWorldNm","meshesWorldM","cgWorldM","wings",
        "actualNativeForceAssemblyParts","liveStructuralStates","loadTransfer")
SKIP={"structuralGuard"}

def numeric(value):
    """All numeric physical data including complete panels/wakes and native state arrays."""
    if value is None or isinstance(value,(str,bool)):return []
    if isinstance(value,(int,float)):
        if not math.isfinite(float(value)):raise ValueError("Nonfinite recorded physical scalar")
        return [float(value)]
    if isinstance(value,dict):
        out=[]
        for k in sorted(value):
            if k not in SKIP:out.extend(numeric(value[k]))
        return out
    if isinstance(value,list):
        # Nested rectangular numeric arrays avoid per-element Python recursion.
        try:
            a=np.asarray(value,dtype=float)
            if np.isfinite(a).all():return a.ravel().tolist()
            raise ValueError("Nonfinite recorded physical array")
        except (TypeError,ValueError):
            out=[]
            for item in value:out.extend(numeric(item))
            return out
    raise TypeError(type(value).__name__)

def frame_fields(j):
    result={k:j[k] for k in FIELDS}
    for k in ("elasticMeshWorldM","elasticRateWorldMps"):
        result["elasticMotionInput/"+k]=j["elasticMotionInput"][k]
    # Actual apparent-velocity and circulation-rate inputs, not merely forces.
    for k in ("actualMovementReturnValuesPteraMps","actualGammaDerivativeNumeratorM2ps"):
        result["experimentalTemporalDiagnostics/"+k]=j["experimentalTemporalDiagnostics"][k]
    result["elasticVelocityEvidence/actualPerPointReturn"]=j["elasticVelocityEvidence"]["actualPerPointReturn"]
    return result

def compare_frames(case,reference,*,require_equivalence):
    policy=load(CRITERIA)["sourceEquivalence"]
    atol,rtol=policy["absoluteTolerance"],policy["relativeTolerance"]
    aggregates={};count=0;passed=True;residuals=[]
    with gzip.open(Path(case)/"raw_outputs/accepted_frames.jsonl.gz","rt",encoding="utf-8") as a, gzip.open(Path(reference)/"raw_outputs/accepted_frames.jsonl.gz","rt",encoding="utf-8") as b:
        while True:
            la,lb=a.readline(),b.readline()
            if not la and not lb:break
            if not la or not lb:raise ValueError("Actual accepted frame counts differ")
            ja,jb=json.loads(la),json.loads(lb)
            if ja["step"]!=count or jb["step"]!=count:raise ValueError("Index mismatch")
            if require_equivalence and ja["timestampS"]!=jb["timestampS"]:raise ValueError("Control clock mismatch")
            if not math.isclose(ja["unwrappedPhaseRad"],jb["unwrappedPhaseRad"],rel_tol=0.,abs_tol=1e-12):raise ValueError("Phase-aligned study records mismatch")
            if count:
                c=ja["sameTimeCoupling"];last=c["iterations"][-1]
                if not(c["converged"] and last["generalizedLoadGate"]["passed"] and last["actualFullMeshChangeGate"]["passed"]):raise ValueError("Recorded committed endpoint lacks unchanged residual gates")
                residuals.append({"step":count,"time_s":ja["timestampS"],"iterations":c["completedIterations"],"loadResidualN":last["generalizedLoadGate"]["maxAbsoluteResidual"],"meshChangeM":last["actualFullMeshChangeGate"]["maxAbsoluteResidual"],"loadToleranceRatio":last["generalizedLoadGate"]["maxComponentwiseToleranceRatio"],"meshToleranceRatio":last["actualFullMeshChangeGate"]["maxComponentwiseToleranceRatio"]})
            af,bf=frame_fields(ja),frame_fields(jb)
            for k in af:
                x,y=np.asarray(numeric(af[k])),np.asarray(numeric(bf[k]))
                if x.shape!=y.shape:raise ValueError("Full-field numeric topology differs: "+k)
                d=x-y;limit=atol+rtol*np.abs(y)
                row=aggregates.setdefault(k,{"scalarComparisons":0,"maximumAbsDifference":0.,"sumSquaredDifference":0.,"withinFrozenSourceEquivalence":True})
                row["scalarComparisons"]+=len(x)
                row["maximumAbsDifference"]=max(row["maximumAbsDifference"],float(np.max(np.abs(d),initial=0.)))
                row["sumSquaredDifference"]+=float(np.dot(d,d))
                row["withinFrozenSourceEquivalence"] &= bool(np.all(np.abs(d)<=limit))
                passed &= row["withinFrozenSourceEquivalence"]
            count+=1
    if count!=1921:raise ValueError("Require exactly1921accepted frames")
    with (Path(case)/"coupling_residuals_vs_time.csv").open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(residuals[0]));w.writeheader();w.writerows(residuals)
    for row in aggregates.values():row["rmsDifference"]=math.sqrt(row.pop("sumSquaredDifference")/max(1,row["scalarComparisons"]))
    return {"comparedAcceptedFrames":count,"allPhysicalNumericFields":aggregates,
        "absoluteTolerance":atol,"relativeTolerance":rtol,"criteriaPath":str(CRITERIA),"criteriaSha256":sha(CRITERIA),
        "sourceEquivalenceRequired":require_equivalence,"alignment":"actualsamephase indices; eachphysicalclock retained; control additionally exactsameclock","allFieldsWithinFrozenSourceEquivalence":passed,
        "exclusion":"Only nonnumeric metadata and structuralGuard diagnostic capture bytes are excluded; complete recorded physical state/panels/wake/elastic input fields are compared."}

def table(path):
    with Path(path).open(newline="",encoding="utf-8") as f:
        reader=csv.DictReader(f);return {k:np.asarray([float(x[k]) for x in rows]) for k in reader.fieldnames} if (rows:=list(reader)) else {}

def compare_tables(case,reference):
    out={};ok=True;p=load(CRITERIA)["sourceEquivalence"]
    for name,expected in (("history.csv",1921),("accepted_quarters.csv",7681)):
        a,b=table(Path(case)/name),table(Path(reference)/name)
        if a.keys()!=b.keys():raise ValueError("Actual telemetry columns changed")
        result={}
        for k,x in a.items():
            y=b[k]
            if len(x)!=expected or x.shape!=y.shape or not np.isfinite(x).all():raise ValueError("Telemetry finite/count contract failed")
            passed=bool(np.all(np.abs(x-y)<=p["absoluteTolerance"]+p["relativeTolerance"]*np.abs(y)))
            result[k]={"maxAbsDifference":float(np.max(np.abs(x-y))),"withinFrozenSourceEquivalence":passed};ok &= passed
        out[name]=result
    return {"fields":out,"allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence":ok}

def summarize(case):
    path=Path(case);h=table(path/"history.csv");q=table(path/"accepted_quarters.csv")
    if len(h["time_s"])!=1921 or len(q["time_s"])!=7681:raise ValueError("Incomplete3cycle histories")
    if not all(np.isfinite(x).all() for x in (*h.values(),*q.values())):raise ValueError("Nonfinite actual telemetry")
    cycles=[]
    for i in range(3):
        sl=slice(i*640,(i+1)*640+1);t=h["time_s"][sl]
        mean=float(np.trapezoid(h["Fz_N"][sl],t)/(t[-1]-t[0]))
        motion={}
        for side in ("left","right"):
            for field in ("tip_z_m","tip_velocity_z_mps","tip_acceleration_z_mps2"):
                v=q[side+"_"+field][i*2560:(i+1)*2560]
                motion[side+"/"+field]={"min":float(v.min()),"max":float(v.max()),"rms":float(np.sqrt(np.mean(v*v)))}
        cycles.append({"cycle":i+1,"startS":float(t[0]),"endS":float(t[-1]),"signedMeanLiftN":mean,"signedLiftMinN":float(h["Fz_N"][sl].min()),"signedLiftMaxN":float(h["Fz_N"][sl].max()),"actualQuarterMotion":motion})
    return {"cycles":cycles,"meanOverLastCycleN":cycles[-1]["signedMeanLiftN"],"finiteRecordingPassed":True,
        "interpretation":"Bounded3cycle startup sensitivity only. Cycles are dependent deterministic samples, not replicate experiments; no CI or statistical significance claimed.","periodicityOrStabilityEstablished":False}

def analyze(case,reference,*,control):
    case=Path(case);manifest=load(case/"run_manifest.json");metrics=load(case/"metrics.json");own=load(case/"worker_ownership.json")
    if not(manifest.get("status")=="completed" and metrics.get("acceptedPhysicalIntervals")==1920 and metrics.get("acceptedRecordedFrames")==1921 and metrics.get("acceptedRecordedNativeQuarterRows")==7681 and own.get("nativeClosed") is True and own.get("actualDockerClientExitCode")==0):raise ValueError("Case completion and actual worker closure not proven")
    frames=compare_frames(case,reference,require_equivalence=control)
    tables=compare_tables(case,reference)
    result={"schema":"closed-nan-five-family-startup-analysis-v1","case":str(case),"reference":str(reference),"control":control,"studyCase":manifest["studyCase"],"comparison":frames,"telemetryComparison":tables,"summary":summarize(case),"interfaceStoppingCriteriaUnchanged":True,"nativePositiveStructuralConvergenceAvailable":False,"physicalValidationEstablished":False}
    result["admitNextCase"]=not control or (frames["allFieldsWithinFrozenSourceEquivalence"] and tables["allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence"])
    write(case/"sensitivity_assessment.json",result)
    return result
