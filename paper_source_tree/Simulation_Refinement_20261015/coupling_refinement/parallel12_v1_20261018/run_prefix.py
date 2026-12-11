"""One fresh unchanged EV640 32-interval prefix with runtime Numba pool12."""
from __future__ import annotations
import argparse,os,sys,traceback,uuid
from pathlib import Path
from contextlib import redirect_stdout,redirect_stderr
import parallel_support as support
from parallel_support import ROOT,EV,CPL,load,write,sha,utc

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--launch",action="store_true");p.add_argument("--wall-budget-s",type=support.frozen.positive_seconds,default=600.)
    args=p.parse_args(argv);info,prereq=support.prerequisites();sources=support.source_bindings(prereq)
    readiness=load(ROOT/"source_readiness.json")
    if readiness.get("sourceMockChecksPassed") is not True or readiness.get("nativePrefixExecuted") is not False:raise ValueError("Source-only parallel adapter readiness absent")
    existing=[str(x) for x in (*support.LOCKS,*support.FOREIGN_LOCKS) if x.exists()]
    plan={"schema":"parallel12-unchanged-elastic-prefix-v1","nativeLaunched":False,"prerequisites":info,"sourceBindings":sources,"existingOwnershipLocks":existing,"resources":support.frozen.resources(),"requestedExecutedIntervals":32,"acceptedFramesExpected":33,"acceptedQuarterRowsExpected":129,"stepsPerCycle":640,"declaredCycles":3,"wallBudgetS":args.wall_budget_s,"onlyRuntimeChange":"Numba pool4->12; frozen dispatch ceiling3->9","automaticFollowingStage":False,"fullThreeCycleEquivalenceEstablished":False}
    if not args.launch:print(__import__("json").dumps(plan,indent=2));return 0
    if Path(sys.executable).resolve()!=Path(r"D:\RIE_runtime_20261014_235156\native_venv\Scripts\python.exe").resolve():raise RuntimeError("Use actual native interpreter")
    if existing:raise RuntimeError("Existing native ownership; no overlap")
    admitted=support.frozen.admit();inventory=support.native_inventory()
    identity="parallel12prefix_"+uuid.uuid4().hex;campaign=EV/"runs"/("p12_"+uuid.uuid4().hex[:12]);case=campaign/("c_"+uuid.uuid4().hex[:12]);campaign.mkdir(parents=True,exist_ok=False)
    receipt={**plan,"identity":identity,"output":str(campaign),"case":str(case),"driverPid":os.getpid(),"startedUtc":utc(),"status":"admitting","resourceAdmission":admitted,"nativeInventory":inventory,"cases":[]}
    write(campaign/"execution_receipt.json",receipt);owned=[];safe=True;code=1
    try:
        owned=support.acquire(identity);support.frozen.verify_bindings(sources)
        environment=support.fresh_environment(identity,case,sources)
        before=support.actual_pool_before_aero();write(campaign/"actual_pre_aero_pool.json",before)
        backend=support.frozen.load_backend();backend.validate_generated_output_paths(case)
        receipt.update(status="running",nativeLaunched=True,environmentOverrides=environment,actualPreAeroPool=before);write(campaign/"execution_receipt.json",receipt)
        print(__import__("json").dumps({"phase":"parallel12_prefix_started","output":str(case),"actualPool":12,"intervals":32}),flush=True)
        with (campaign/"case.stdout.log").open("w",encoding="utf-8") as out,(campaign/"case.stderr.log").open("w",encoding="utf-8") as err,redirect_stdout(out),redirect_stderr(err):
            result=backend.run(case,steps_per_cycle=640,cycles=3,interval_limit=32,policy_path=CPL/"v3/coupling_policy.json",wall_budget_s=args.wall_budget_s)
        receipt["cases"].append({"label":"parallel12_elastic640_prefix","result":result});support.frozen.verify_bindings(sources)
        if result.get("status")!="completed":raise RuntimeError("Native prefix failed; preserve failure")
        receipt["status"]="completed";code=0
    except Exception as error:receipt.update(status="failed",failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
    finally:
        try:
            support.frozen.verify_bindings(sources)
            if receipt["nativeLaunched"]:
                own=load(case/"worker_ownership.json")
                safe=bool(own.get("nativeClosed") and own.get("actualDockerClientExitCode")==0 and support.frozen.absent(own["containerName"])["confirmedAbsent"])
        except Exception as error:safe=False;receipt["ownershipClosureError"]=str(error)
        if safe:support.release(owned,identity)
        else:receipt.update(status="failed",retainedOwnershipLocks=list(map(str,owned)));code=1
        receipt.update(endedUtc=utc(),actualDriverExitCode=code,ownershipReleased=safe,resourcesAtExit=support.frozen.resources());write(campaign/"execution_receipt.json",receipt)
    print(__import__("json").dumps({"output":str(campaign),"status":receipt["status"],"actualDriverExitCode":code,"ownershipReleased":safe}),flush=True);return code
if __name__=="__main__":raise SystemExit(main())
