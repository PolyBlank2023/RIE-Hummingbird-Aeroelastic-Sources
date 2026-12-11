"""One retained sequential3cycle native study, control first; import/dry plan never launch.

Default --launch runs p=.85 then only after actual closed all-field equivalence
passes, fresh p=.75 then p=.95. Use --only-control to stop after the control.
There is no automatic12cycle extension or physical validation claim.
"""
from __future__ import annotations
import argparse,importlib.util,json,os,sys,traceback,uuid
from pathlib import Path
from contextlib import redirect_stdout,redirect_stderr
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));sys.dont_write_bytecode=True
import camber_support as support
from camber_support import load,write,sha,utc

def backend_module():
    p=ROOT/"coupled_backend_camber.py";name="camber_controlled_backend"
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m);return m

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launch",action="store_true")
    parser.add_argument("--only-control",action="store_true")
    args=parser.parse_args(argv)
    baseline=support.baseline_closed();sources=support.source_bindings();study=load(ROOT/"study.json")
    ready=load(ROOT/"source_readiness.json")
    if ready.get("sourceMockGeometryChecksPassed") is not True or ready.get("nativeStudyExecuted") is not False:raise ValueError("Source-only readiness missing")
    support.frozen.verify_bindings(ready["sourceBindings"])
    existing=[str(p) for p in (*support.LOCKS,*support.FOREIGN_LOCKS) if p.exists()]
    exponents=[.85] if args.only_control else [.85,.75,.95]
    plan={"schema":"owned-camber-startup-sensitivity-v1","nativeLaunched":False,"baseline":baseline,"study":study,"plannedExponents":exponents,"sourceBindings":sources,"existingOwnershipLocks":existing,"resources":support.resources(),"conditionalContinuation":"perturbations require actual0.85 control all physical fields/endpoints/quarters equivalent to closed identical3cycle source","automaticLongExtension":False}
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    if existing:raise RuntimeError("Another native owner exists; no concurrent/resumed native study")
    admitted=support.admit();inventory=support.native_inventory();backend=backend_module()
    identity="camberp1_"+uuid.uuid4().hex;output=ROOT/"runs"/("s_"+uuid.uuid4().hex[:12]);output.mkdir(parents=True,exist_ok=False)
    receipt={**plan,"identity":identity,"output":str(output),"driverPid":os.getpid(),"status":"admitting","startedUtc":utc(),"resourceAdmission":admitted,"nativeInventory":inventory,"cases":[]}
    write(output/"execution_receipt.json",receipt)
    owned=[];safe=True;code=1;control=None
    try:
        owned=support.acquire(identity)
        for exponent in exponents:
            support.admit();support.native_inventory();support.frozen.verify_bindings(sources)
            destination=output/("p"+str(round(exponent*100))+"_"+uuid.uuid4().hex[:8]);backend.validate_generated_output_paths(destination)
            environment=support.fresh_environment(identity+"/"+str(exponent),destination,sources)
            receipt.update(status="running",nativeLaunched=True,currentExponent=exponent);write(output/"execution_receipt.json",receipt)
            print(json.dumps({"phase":"case_started","exponent":exponent,"output":str(destination),"meaning":"native startup sensitivity, no physical qualification"}),flush=True)
            with (output/(destination.name+".stdout.log")).open("w",encoding="utf-8") as out,(output/(destination.name+".stderr.log")).open("w",encoding="utf-8") as err,redirect_stdout(out),redirect_stderr(err):
                result=backend.run(destination,steps_per_cycle=640,cycles=3,interval_limit=None,policy_path=support.CPL/"v3/coupling_policy.json",wall_budget_s=study["wallBudgetPerCaseS"],camber_exponent=exponent)
            receipt["cases"].append({"exponent":exponent,"output":str(destination),"result":result,"environmentOverrides":environment});write(output/"execution_receipt.json",receipt)
            support.frozen.verify_bindings(sources)
            if result.get("status")!="completed":raise RuntimeError("Native case failed; preserve evidence and stop")
            own=load(destination/"worker_ownership.json")
            if not(own.get("nativeClosed") is True and own.get("actualDockerClientExitCode")==0 and support.frozen.absent(own["containerName"])["confirmedAbsent"]):raise RuntimeError("Actual native worker closure unconfirmed")
            from analyze_sensitivity import analyze
            assessment=analyze(destination,support.BASELINE if exponent==.85 else control,control=exponent==.85)
            receipt["cases"][-1]["assessment"]={"path":str(destination/"sensitivity_assessment.json"),"sha256":sha(destination/"sensitivity_assessment.json"),"admitNextCase":assessment["admitNextCase"]}
            write(output/"execution_receipt.json",receipt)
            if not assessment["admitNextCase"]:raise RuntimeError("Fresh0.85 all-field control equivalence failed; perturbations forbidden")
            if exponent==.85:control=destination
            print(json.dumps({"phase":"case_closed_and_analyzed","exponent":exponent,"output":str(destination),"admitNextCase":True,"periodicityOrPhysicalStabilityClaimed":False}),flush=True)
        receipt["status"]="completed";code=0
    except Exception as exc:
        receipt.update(status="failed",failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    finally:
        try:support.frozen.verify_bindings(sources)
        except Exception as exc:receipt.update(status="failed",sourceChangeError=str(exc));code=1
        for p in output.glob("*/worker_ownership.json"):
            try:
                own=load(p);safe &= bool(own.get("nativeClosed") and support.frozen.absent(own["containerName"])["confirmedAbsent"])
            except Exception as exc:safe=False;receipt["ownershipClosureError"]=str(exc)
        if safe:support.release(owned,identity)
        else:receipt["retainedOwnershipLocks"]=[str(p) for p in owned];code=1;receipt["status"]="failed"
        receipt.update(endedUtc=utc(),actualDriverExitCode=code,ownershipReleased=safe,resourcesAtExit=support.resources());write(output/"execution_receipt.json",receipt)
    print(json.dumps({"status":receipt["status"],"actualDriverExitCode":code,"ownershipReleased":safe,"output":str(output)}),flush=True)
    return code
if __name__=="__main__":raise SystemExit(main())
