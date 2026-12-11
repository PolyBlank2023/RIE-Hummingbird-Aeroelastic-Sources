"""Post-actual-exit source-bound comparison of only32 coupled native intervals."""
from __future__ import annotations
import argparse,csv,gzip,json,math
from pathlib import Path
import numpy as np
import parallel_support as support
from parallel_support import load,write,sha,REFERENCE,REFERENCE_CAMPAIGN

SKIP={"structuralGuard","elapsedWallS","elapsedAeroStepWallS"}

def compare(a,b,path,summary,atol,rtol):
    if isinstance(a,dict):
        if not isinstance(b,dict) or set(a)-SKIP!=set(b)-SKIP:raise ValueError("Recorded key topology differs: "+path)
        for key in sorted(set(a)-SKIP):compare(a[key],b[key],path+"/"+key,summary,atol,rtol)
    elif isinstance(a,list):
        if not isinstance(b,list):raise ValueError("Recorded list topology differs: "+path)
        try:
            x=np.asarray(a,dtype=float);y=np.asarray(b,dtype=float)
        except (TypeError,ValueError):
            if len(a)!=len(b):raise ValueError("Recorded list lengths differ: "+path)
            for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+"/"+str(i),summary,atol,rtol)
            return
        assess(x,y,path,summary,atol,rtol)
    elif isinstance(a,bool):
        if a!=b:raise ValueError("Recorded boolean/interface guard differs: "+path)
    elif isinstance(a,(int,float)):
        assess(np.asarray([a],dtype=float),np.asarray([b],dtype=float),path,summary,atol,rtol)
    elif a is None:
        if b is not None:raise ValueError("Recorded nullable topology differs: "+path)
    elif not isinstance(a,str):raise TypeError(path+": "+type(a).__name__)

def assess(x,y,path,summary,atol,rtol):
    if x.shape!=y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError("Nonfinite/changed numeric topology: "+path)
    error=np.abs(x-y);limits=atol+rtol*np.abs(y)
    row=summary.setdefault(path,{"scalarComparisons":0,"maxAbsDifference":0.,"maximumToleranceRatio":0.,"passed":True})
    row["scalarComparisons"]+=int(x.size)
    row["maxAbsDifference"]=max(row["maxAbsDifference"],float(error.max(initial=0.)))
    row["maximumToleranceRatio"]=max(row["maximumToleranceRatio"],float((error/limits).max(initial=0.)))
    row["passed"] &= bool(np.all(error<=limits))

def table(path):
    with Path(path).open(newline="",encoding="utf-8") as stream:
        reader=csv.DictReader(stream);rows=list(reader)
        return {name:np.array([float(row[name]) for row in rows]) for name in reader.fieldnames}

def analyze(campaign):
    campaign=Path(campaign).resolve()
    if campaign.parent!=support.EV/"runs" or not campaign.name.startswith("p12_"):raise ValueError("Use this fresh prospective prefix campaign")
    receipt,sources=support.frozen.closed_campaign(campaign,"parallel12-unchanged-elastic-prefix-v1")
    case=Path(receipt["case"]).resolve()
    if case.parent!=campaign:raise ValueError("Case escaped its campaign")
    manifest,more=support.frozen.closed_case(case,"native-elastic-velocity-coupled-v1");sources.update(more)
    ref,more=support.frozen.closed_case(REFERENCE,"native-elastic-velocity-coupled-v1");sources.update(more)
    support.frozen.closed_campaign(REFERENCE_CAMPAIGN,support.frozen.SCHEMA)
    if manifest["resolvedConfig"]!=ref["resolvedConfig"]:raise ValueError("Physical/resolved numerical inputs changed")
    m=manifest["metrics"]
    if not(m.get("acceptedPhysicalIntervals")==32 and m.get("acceptedRecordedFrames")==33 and m.get("acceptedRecordedNativeQuarterRows")==129 and m.get("successfulFourQuarterReplayProbeIndices")==[0] and m.get("successfulElasticRateReplayEndpoints")==[1,2] and m.get("completeRequestedExecutedHorizon") is True):raise ValueError("Prefix count/replay completion contract failed")
    pool=load(campaign/"actual_pre_aero_pool.json")
    if pool.get("actualNumbaPoolBeforeAeroKernelImport")!=12 or pool.get("aeroKernelImportedAtObservation") is not False:raise ValueError("Actual pre-aero pool proof absent")
    criteria=support.frozen.V4/"03_cases/verification_criteria_frozen.json";policy=load(criteria)["sourceEquivalence"]
    atol,rtol=policy["absoluteTolerance"],policy["relativeTolerance"]
    if (atol,rtol)!=(1e-12,1e-10):raise ValueError("Frozen source-equivalence thresholds changed")
    fields={};count=0
    with gzip.open(case/"raw_outputs/accepted_frames.jsonl.gz","rt",encoding="utf-8") as a,gzip.open(REFERENCE/"raw_outputs/accepted_frames.jsonl.gz","rt",encoding="utf-8") as b:
        for index in range(33):
            la,lb=a.readline(),b.readline()
            if not la or not lb:raise ValueError("Missing accepted prefix frame")
            ja,jb=json.loads(la),json.loads(lb)
            if ja["step"]!=index or jb["step"]!=index or ja["timestampS"]!=jb["timestampS"]:raise ValueError("Actual accepted clock differs")
            if index:
                gate=ja["sameTimeCoupling"]
                if not(gate.get("converged") and gate["iterations"][-1]["generalizedLoadGate"]["passed"] and gate["iterations"][-1]["actualFullMeshChangeGate"]["passed"]):raise ValueError("Unchanged accepted interface gates failed")
            compare(ja,jb,"frame",fields,atol,rtol);count+=1
        if a.readline() or b.readline():raise ValueError("Expected exactly33frames in both prefix records")
    tables={}
    for name,n in (("history.csv",33),("accepted_quarters.csv",129)):
        a,b=table(case/name),table(REFERENCE/name)
        if a.keys()!=b.keys() or any(len(x)!=n for x in (*a.values(),*b.values())):raise ValueError("Endpoint/quarter table topology differs")
        for key in a:assess(a[key],b[key],name+"/"+key,tables,atol,rtol)
    passed=all(row["passed"] for row in (*fields.values(),*tables.values()))
    result={"schema":"closed-parallel12-prefix-equivalence-v1","campaign":str(campaign),"case":str(case),"reference":str(REFERENCE),"comparedAcceptedFrames":count,"comparedNativeQuarters":129,"absoluteTolerance":atol,"relativeTolerance":rtol,"criteriaSha256":sha(criteria),"campaignReceiptSha256":sha(campaign/"execution_receipt.json"),"actualTerminalSha256":sha(campaign/"actual_retained_tool_terminal.json"),"allRecordedNumericPhysicalFields":fields,"endpointAndQuarterFields":tables,"excludedKeys":sorted(SKIP),"strings":"Source/provenance labels are not numeric physical comparison data; source identities/configuration/closure are separately checked","admitFutureTemporal320Parallel12":passed,"nativePositiveStructuralConvergenceEstablished":False,"generalThreadEquivalenceEstablished":False,"fullThreeCycleEquivalenceEstablished":False,"physicalValidationEstablished":False}
    write(campaign/"parallel_prefix_assessment.json",result)
    print(json.dumps({"campaign":str(campaign),"passed":passed,"scope":"Only accepted32intervals/33frames/129quarters","automaticFollowingStage":False}));return 0 if passed else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--campaign",required=True,type=Path);args=parser.parse_args();raise SystemExit(analyze(args.campaign))
