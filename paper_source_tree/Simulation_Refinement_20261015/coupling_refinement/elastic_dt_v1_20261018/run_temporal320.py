"""One fresh320x12 run through exactfrozenelastic-ratebackend; drybydefault.

Retain thiscommand untilactualexit. Thenrecorditsactualterminalandrunoffline
analyze_temporal.py. No640rerun,automaticfollowingnativecaseoroldPIDresume.
"""
from __future__ import annotations
import argparse,json,os,sys,traceback,uuid
from pathlib import Path
from contextlib import redirect_stdout,redirect_stderr
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT));sys.dont_write_bytecode=True
import temporal_support as support
from temporal_support import load,write,sha,utc,EV
from evidence_io_guard import ScopedGzipProxy

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--launch",action="store_true");args=parser.parse_args(argv)
    contract=support.configuration_contract();sources=support.source_bindings();ready=load(ROOT/"source_readiness.json");study=load(ROOT/"study.json")
    if ready.get("sourceMockGeometryChecksPassed") is not True or ready.get("nativeCoarseExecuted") is not False:raise ValueError("Source-onlyreadinessabsent")
    support.frozen.verify_bindings(ready["sourceBindings"])
    existing=[str(p) for p in (*support.LOCKS,*support.FOREIGN_LOCKS) if p.exists()]
    plan={"schema":"owned-elastic-rate-temporal320-v1","nativeLaunched":False,"configurationContract":contract,"sourceBindings":sources,"study":study,"resourceSnapshot":support.resources(),"existingOwnershipLocks":existing,"automaticFollowingNativeStage":False,"fineReferenceRerun":False,"operationalEvidenceGuard":study["operationalEvidenceGuard"]}
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    if existing:raise RuntimeError("Existingnativeowner;donotoverlaporresume")
    admitted=support.admit();inventory=support.native_inventory();backend=support.frozen.load_backend()
    identity="elasticdt320_"+uuid.uuid4().hex;campaign=EV/"runs"/("t_"+uuid.uuid4().hex[:12]);case=campaign/("c_"+uuid.uuid4().hex[:12]);backend.validate_generated_output_paths(case)
    campaign.mkdir(parents=True,exist_ok=False)
    receipt={**plan,"identity":identity,"output":str(campaign),"wrapperRoot":str(ROOT),"nativeBackendRoot":str(EV),"driverPid":os.getpid(),"status":"admitting","startedUtc":utc(),"resourceAdmission":admitted,"nativeInventory":inventory,"cases":[]}
    write(campaign/"execution_receipt.json",receipt);owned=[];safe=True;code=1;proxy=None;original_gzip=backend.gzip
    try:
        owned=support.acquire(identity);support.frozen.verify_bindings(sources)
        environment=support.frozen.fresh_environment(identity,case,sources)
        proxy=ScopedGzipProxy(original_gzip,case,study["liveDreserveGiB"]);backend.gzip=proxy
        receipt.update(status="running",nativeLaunched=True,environmentOverrides=environment);write(campaign/"execution_receipt.json",receipt)
        print(json.dumps({"phase":"case_started","identity":identity,"output":str(case),"stepsPerCycle":320,"cycles":12,"fineReferenceRerun":False}),flush=True)
        with (campaign/"case.stdout.log").open("w",encoding="utf-8") as out,(campaign/"case.stderr.log").open("w",encoding="utf-8") as err,redirect_stdout(out),redirect_stderr(err):
            result=backend.run(case,steps_per_cycle=320,cycles=12,interval_limit=None,policy_path=support.CPL/"v3/coupling_policy.json",wall_budget_s=study["wallBudgetS"])
        receipt["cases"].append({"label":"elastic320_twelve_cycles","result":result,"caseIdentity":case.name})
        support.frozen.verify_bindings(sources)
        if result.get("status")!="completed":raise RuntimeError("Fresh320casefailed/incomplete;preserveactualevidenceandstop")
        receipt["status"]="completed";code=0
    except Exception as exc:receipt.update(status="failed",failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    finally:
        # Restoreonlyourmoduleattribute;neverstdlibgzip.open.
        backend.gzip=original_gzip
        try:support.frozen.verify_bindings(sources)
        except Exception as exc:receipt.update(status="failed",sourceChangeError=str(exc));code=1
        if (case/"worker_ownership.json").exists():
            try:
                own=load(case/"worker_ownership.json");safe=bool(own.get("nativeClosed") and support.frozen.absent(own["containerName"])["confirmedAbsent"])
            except Exception as exc:safe=False;receipt["ownershipClosureError"]=str(exc)
        elif receipt.get("nativeLaunched"):
            safe=False;receipt["ownershipClosureError"]="Attemptedcasehasnoworkerclosurereceipt;absenceunproven,retainfreshownershipforinspection"
        if safe:support.release(owned,identity)
        else:receipt.update(status="failed",retainedOwnershipLocks=[str(p) for p in owned]);code=1
        receipt.update(endedUtc=utc(),actualDriverExitCode=code,ownershipReleased=safe,resourcesAtExit=support.resources(),operationalEvidenceReserveChecks=proxy.checks if proxy else 0);write(campaign/"execution_receipt.json",receipt)
    print(json.dumps({"status":receipt["status"],"actualDriverExitCode":code,"ownershipReleased":safe,"campaign":str(campaign),"case":str(case),"next":"Onlyafteractualterminalexit0:analyze_temporal.py--case<case>"}),flush=True);return code
if __name__=="__main__":raise SystemExit(main())
