"""Default dry plan; explicit future one-owner two-child32prefix proof only."""
from __future__ import annotations
import argparse,json,os,subprocess,sys,time,traceback,uuid
from pathlib import Path
import owner_support as s

def child(ticket_path,slot):
    ticket=s.load(ticket_path);s.isolation_ticket(ticket);row=None;campaign=None;native_attempted=False;receipt=None;code=1
    deadline=time.monotonic()+90
    registration=Path(ticket["output"])/"child_registration.json"
    while not registration.exists():
        if time.monotonic()>deadline:raise TimeoutError("Retained-Popen registration missing; no engine")
        time.sleep(.1)
    reg=s.load(registration);row=s.authorize_child(ticket,slot,os.environ.get("RIE_PAIR_TOKEN"),reg[slot]["retainedPopenPid"])
    s.parent_owned(ticket);s.baseline.frozen.verify_bindings(ticket["sourceBindings"])
    campaign=Path(row["campaign"]);case=Path(row["case"])
    environment=row["environment"]
    if any(os.environ.get(k)!=v for k,v in environment.items()):raise RuntimeError("Child environment differs from private parent lease")
    lease=s.load(Path(environment["NUMBA_CACHE_DIR"]).parent/"lease.json")
    if lease.get("identity")!=ticket["identity"]+":"+slot or lease.get("output")!=str(case) or lease.get("staleCacheReused") is not False or lease.get("sourceBindings")!=ticket["sourceBindings"]:raise RuntimeError("Wrong fresh private cache/source lease")
    pool=s.baseline.actual_pool_before_aero();s.write(campaign/"actual_pre_aero_pool.json",pool)
    backend=s.baseline.frozen.load_backend();backend.validate_generated_output_paths(case)
    s.write(campaign/"child_ready.json",{"slot":slot,"actualChildPid":os.getpid(),"actualParentPid":os.getppid(),"preparedUtc":s.utc(),"ticketSha256":s.sha(ticket_path),"pool":pool,"engineLaunched":False})
    gate=Path(ticket["output"])/"release_start.json"
    while not gate.exists():
        s.parent_owned(ticket)
        if time.monotonic()>deadline:raise TimeoutError("Parent readiness barrier expired; no engine")
        time.sleep(.1)
    release=s.load(gate)
    if release.get("ticketSha256")!=s.sha(ticket_path) or release.get("identity")!=ticket["identity"]:raise RuntimeError("Incorrect parent start barrier")
    receipt={"schema":s.CHILD_SCHEMA,"identity":ticket["identity"]+":"+slot,"output":str(campaign),"case":str(case),"driverPid":os.getpid(),"sourceBindings":ticket["sourceBindings"],"status":"running","startedUtc":s.utc(),"nativeLaunched":True,"actualDriverExitCode":None,"ownershipReleased":False,"delegatedParentTicket":str(ticket_path),"parentTicketSha256":s.sha(ticket_path),"environmentOverrides":environment,"actualPreAeroPool":pool,"cases":[]}
    s.write(campaign/"execution_receipt.json",receipt);start=time.perf_counter();cpu=time.process_time();native_attempted=True
    try:
        s.parent_owned(ticket)
        result=backend.run(case,steps_per_cycle=640,cycles=3,interval_limit=32,policy_path=s.CPL/"v3/coupling_policy.json",wall_budget_s=600.)
        receipt["cases"].append({"label":"parent_owned_pair_prefix_"+slot,"result":result});s.baseline.frozen.verify_bindings(ticket["sourceBindings"])
        if result.get("status")!="completed":raise RuntimeError("Actual prefix failed; preserve outputs")
        code=0;receipt["status"]="completed"
    except BaseException as error:receipt.update(status="failed",failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
    finally:
        try:closure=s.native_closure(case)
        except Exception as error:closure={"proven":False,"error":str(error)}
        if not closure["proven"]:code=1;receipt["status"]="failed"
        receipt.update(endedUtc=s.utc(),actualDriverExitCode=code,ownershipReleased=closure["proven"],delegatedGlobalOwnershipReleasedByChild=False,nativeClosure=closure,elapsedBackendWallS=time.perf_counter()-start,driverCpuS=time.process_time()-cpu)
        s.write(campaign/"execution_receipt.json",receipt)
    return code

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--launch",action="store_true");p.add_argument("--child-ticket",type=Path);p.add_argument("--slot",choices=("a","b"));args=p.parse_args(argv)
    if args.child_ticket:
        if args.launch or not args.slot:raise ValueError("Private child accepts only parent ticket+slot")
        return child(args.child_ticket,args.slot)
    info,extra=s.baseline.prerequisites();sources=s.bindings(extra);ready=s.load(s.ROOT/"source_readiness.json")
    if ready.get("sourceMockChecksPassed") is not True or ready.get("nativeExecuted") is not False:raise ValueError("Source-only readiness absent")
    plan={"schema":s.SCHEMA,"nativeLaunched":False,"prerequisites":info,"sourceBindings":sources,"existingOwnershipLocks":[str(x) for x in (*s.LOCKS,*s.baseline.FOREIGN_LOCKS) if x.exists()],"observedResources":s.baseline.frozen.resources(),"combinedMinimumResources":s.LIMITS,"children":2,"perChildPool":12,"perChildMaximumKernelWorkers":9,"aggregateMaximumKernelWorkers":18,"perChildSharpyThreads":1,"perChildAcceptedIntervals":32,"perChildAcceptedFrames":33,"perChildAcceptedQuarterRows":129,"perChildBackendWallBudgetS":600,"parentExecutionWallBoundS":900,"ownedCleanupMaxAdditionalS":200,"barrierWallBoundS":90,"fullThreeCycleEquivalenceEstablished":False,"fullStudyThroughputEstablished":False,"ARProductionAdmissionEstablished":False,"automaticFollowingStage":False}
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    if Path(sys.executable).resolve()!=s.PYTHON.resolve():raise RuntimeError("Use exact native interpreter")
    if plan["existingOwnershipLocks"]:raise RuntimeError("Existing native ownership; pair cannot launch")
    identity="pair32_"+uuid.uuid4().hex;output=s.ROOT/"runs"/("pair_"+uuid.uuid4().hex[:12]);output.mkdir(parents=True,exist_ok=False)
    receipt={**plan,"identity":identity,"output":str(output),"parentPid":os.getpid(),"startedUtc":s.utc(),"status":"admitting","actualDriverExitCode":None,"ownershipReleased":False,"children":[]};s.write(output/"execution_receipt.json",receipt)
    owned=[];workers=[];files=[];safe=True;code=1;launch_attempts=0;start=time.monotonic();ticket_path=output/"parent_ticket.json"
    try:
        owned=s.acquire(identity);s.baseline.frozen.verify_bindings(sources);receipt["resourceAdmission"]=s.resource_admission()
        inv=s.inventory();s.reject_foreign(inv,{os.getpid(),os.getppid()});receipt["inventoryBeforeChildren"]=inv
        if (os.cpu_count() or 0)<24:raise RuntimeError("This proof requires at least24 logical CPUs for18kernel+2SHARPy workers and host allowance")
        allowed={}
        for slot in ("a","b"):
            campaign=s.baseline.EV/"runs"/("p12_"+uuid.uuid4().hex[:12]);case=campaign/("c_"+uuid.uuid4().hex[:12]);campaign.mkdir(parents=True,exist_ok=False)
            environment=s.baseline.fresh_environment(identity+":"+slot,case,sources)
            allowed[slot]={"token":uuid.uuid4().hex,"campaign":str(campaign),"case":str(case),"environment":environment}
        ticket={"schema":s.SCHEMA,"identity":identity,"output":str(output),"parentPid":os.getpid(),"createdUtc":s.utc(),"allowlist":allowed,"sourceBindings":sources};s.isolation_ticket(ticket);s.write(ticket_path,ticket)
        registration={}
        for slot,row in allowed.items():
            out=(Path(row["campaign"])/"case.stdout.log").open("w",encoding="utf-8");err=(Path(row["campaign"])/"case.stderr.log").open("w",encoding="utf-8");files.extend([out,err])
            env={**os.environ,**row["environment"],"RIE_PAIR_TOKEN":row["token"]}
            command=[str(s.PYTHON),"-B",str(Path(__file__).resolve()),"--child-ticket",str(ticket_path),"--slot",slot]
            launch_attempts+=1
            process=subprocess.Popen(command,env=env,stdout=out,stderr=err,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0));workers.append((slot,process,row));registration[slot]={"retainedPopenPid":process.pid,"command":command,"startedUtc":s.utc()}
        s.write(output/"child_registration.json",registration);receipt["retainedChildren"]=registration;s.write(output/"execution_receipt.json",receipt)
        deadline=time.monotonic()+90
        while not all((Path(row["campaign"])/"child_ready.json").exists() for _,_,row in workers):
            if any(proc.poll() is not None for _,proc,_ in workers):raise RuntimeError("Child exited before no-engine readiness barrier")
            if time.monotonic()>deadline:raise TimeoutError("Two-child no-engine readiness barrier expired")
            time.sleep(.25)
        s.parent_owned(ticket);receipt["resourceAtBarrier"]=s.resource_admission();inv=s.inventory();s.reject_foreign(inv,{os.getpid(),os.getppid(),*(proc.pid for _,proc,_ in workers)});receipt["inventoryBeforeRelease"]=inv
        s.write(output/"release_start.json",{"identity":identity,"ticketSha256":s.sha(ticket_path),"releasedUtc":s.utc(),"bothReady":True,"nativeOwnersAtBarrier":[]})
        receipt.update(status="running",nativeLaunched=True);s.write(output/"execution_receipt.json",receipt)
        print(json.dumps({"phase":"two_prefix_started","output":str(output),"cases":[r["case"] for _,_,r in workers]}),flush=True)
        while any(proc.poll() is None for _,proc,_ in workers):
            if time.monotonic()-start>900:raise TimeoutError("Whole retained pair900s bound exceeded")
            time.sleep(.5)
        for slot,proc,row in workers:
            actual=proc.wait(timeout=1);closure=s.native_closure(row["case"]);childreceipt=s.load(Path(row["campaign"])/"execution_receipt.json")
            observation={"schema":"actual-retained-subprocess-observation-v1","provenance":"Actual fresh parent subprocess.Popen.wait; not a unified-tool terminal","parentIdentity":identity,"slot":slot,"retainedPid":proc.pid,"exit_code":actual,"observedUtc":s.utc(),"case":row["case"],"nativeClosure":closure}
            s.write(Path(row["campaign"])/"actual_subprocess_exit.json",observation);receipt["children"].append(observation)
            if actual!=0 or not closure["proven"] or childreceipt.get("status")!="completed":raise RuntimeError("Actual child exit/native closure/prefix completion failed")
        names=[r["nativeClosure"]["ownership"]["containerName"] for r in receipt["children"]]
        if len(set(names))!=2:raise RuntimeError("SHARPy container identities aliased")
        receipt["actualDistinctContainerNames"]=names;receipt["privateEvidenceMountsFromFrozenLifecycle"]=[str(Path(r["case"])/"native_diagnostics") for _,_,r in workers]
        s.baseline.frozen.verify_bindings(sources);receipt["status"]="completed";code=0
    except BaseException as error:receipt.update(status="failed",failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
    finally:
        cleanup=[]
        if launch_attempts!=len(workers):
            safe=False;receipt["unprovenLaunchClosure"]={"launchAttempts":launch_attempts,"retainedHandles":len(workers),"requiredAction":"Fresh actual process inventory; a raising launcher without a returned handle never proves closure. Do not kill an unowned PID."}
        for slot,proc,row in workers:
            try:
                closure=s.native_closure(row["case"])
                if proc.poll() is None or not closure["proven"]:
                    # Before the release barrier no child can create an engine.
                    no_engine=not (output/"release_start.json").exists()
                    result=s.owned_cleanup(proc,row["case"],receipt["startedUtc"])
                    if no_engine and proc.poll() is not None:result["closureProven"]=True;result["noEngineStartBarrierReleased"]=True
                    cleanup.append({"slot":slot,**result});safe &= result["closureProven"]
                else:safe &= proc.poll() is not None
            except BaseException as error:safe=False;cleanup.append({"slot":slot,"closureProven":False,"error":str(error)})
            observation=Path(row["campaign"])/"actual_subprocess_exit.json"
            if proc.poll() is not None and not observation.exists():
                actual=proc.wait(timeout=1)
                try:closure=s.native_closure(row["case"])
                except Exception as error:closure={"proven":False,"error":str(error)}
                s.write(observation,{"schema":"actual-retained-subprocess-observation-v1","provenance":"Actual fresh parent subprocess.Popen.wait; not a unified-tool terminal","parentIdentity":identity,"slot":slot,"retainedPid":proc.pid,"exit_code":actual,"observedUtc":s.utc(),"case":row["case"],"nativeClosure":closure,"failureCleanupObservation":True})
        receipt["ownedCleanup"]=cleanup
        try:s.baseline.frozen.verify_bindings(sources)
        except Exception as error:safe=False;receipt["sourceClosureError"]=str(error)
        if safe:s.baseline.release(owned,identity)
        else:receipt.update(status="failed",retainedOwnershipLocks=list(map(str,owned)));code=1
        for stream in files:stream.close()
        receipt.update(endedUtc=s.utc(),actualDriverExitCode=code,ownershipReleased=bool(safe),elapsedPairWallS=time.monotonic()-start,postActualExitComparisonRequired=True)
        s.write(output/"execution_receipt.json",receipt)
    print(json.dumps({"output":str(output),"status":receipt["status"],"actualDriverExitCode":code,"ownershipReleased":safe,"comparisonNotYetRun":True}),flush=True);return code

if __name__=="__main__":raise SystemExit(main())
