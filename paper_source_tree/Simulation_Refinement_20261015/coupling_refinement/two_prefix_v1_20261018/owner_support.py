"""One new owner; two explicitly delegated fresh processes, no backend edits."""
from __future__ import annotations
import importlib.util,json,os,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent
sys.path.insert(0,str(CPL/"parallel12_v1_20261018"))
import parallel_support as baseline
load,write,sha,utc=baseline.load,baseline.write,baseline.sha,baseline.utc
PYTHON=Path(r"D:\RIE_runtime_20261014_235156\native_venv\Scripts\python.exe")
LOCKS=tuple(dict.fromkeys((*baseline.LOCKS,CPL/"parallel12_temporal_v1_20261018/.native_parallel12_temporal.lock",ROOT/".native_pair.lock")))
SCHEMA="two-owned-elastic32prefix-v1"
CHILD_SCHEMA="parallel12-unchanged-elastic-prefix-v1"
LIMITS={"availablePhysicalGiB":24.,"commitHeadroomGiB":20.,"DfreeGiB":50.}

def write(path,value):
    path=Path(path);temporary=path.with_name(path.name+".writing_"+str(os.getpid()))
    baseline.write(temporary,value);os.replace(temporary,path)

def resource_admission(r=None):
    r=baseline.frozen.resources() if r is None else r
    if any(r[k]<v for k,v in LIMITS.items()):raise RuntimeError("Combined two-prefix resource admission failed: "+json.dumps(r))
    return {"observed":r,"minimum":LIMITS,"allocationBasis":"Preserves original20/18/50 global gate; aggregate2x8physical/2x6commit plus8GiBhost cushion =>24/20; both live-D guards remain16GiB","perChildNumbaPool":12,"perChildKernelDispatchCeiling":9,"maximumConcurrentKernelWorkers":18,"sharpyThreadsPerChild":1}

def acquire(identity):
    owned=[]
    try:
        if any(p.exists() for p in baseline.FOREIGN_LOCKS):raise RuntimeError("Foreign native lease present")
        for path in LOCKS:
            with path.open("x",encoding="utf-8") as f:json.dump({"identity":identity,"pid":os.getpid(),"createdUtc":utc(),"purpose":"One parent; only two allowlisted fresh32prefix subprocesses"},f)
            owned.append(path)
        return owned
    except BaseException:baseline.release(owned,identity);raise

def parent_owned(ticket):
    for path in LOCKS:
        row=load(path)
        if row.get("identity")!=ticket["identity"] or row.get("pid")!=ticket["parentPid"]:raise RuntimeError("Parent no longer owns all original global leases")
    if any(p.exists() for p in baseline.FOREIGN_LOCKS):raise RuntimeError("Foreign lease appeared")

def authorize_child(ticket,slot,token,retained_pid,pid=None,ppid=None):
    pid=os.getpid() if pid is None else pid;ppid=os.getppid() if ppid is None else ppid
    if ticket.get("schema")!=SCHEMA or slot not in ticket["allowlist"]:raise ValueError("Not an explicit parent slot")
    row=ticket["allowlist"][slot]
    if token!=row["token"] or retained_pid is None or pid!=retained_pid and ppid!=retained_pid:raise ValueError("Fresh retained child lineage/token mismatch")
    if Path(row["campaign"]).parent!=baseline.EV/"runs" or not Path(row["campaign"]).name.startswith("p12_"):raise ValueError("Child output escaped frozen backend namespace")
    if Path(row["case"]).parent!=Path(row["campaign"]):raise ValueError("Child case escaped")
    return row

def isolation_ticket(ticket):
    rows=[ticket["allowlist"][slot] for slot in ("a","b")]
    if set(ticket["allowlist"])!={"a","b"}:raise ValueError("Exactly two child slots required")
    for field in ("token","campaign","case"):
        if rows[0][field]==rows[1][field]:raise ValueError("Child "+field+" aliases")
    for field in ("TEMP","TMP","NUMBA_CACHE_DIR","MPLCONFIGDIR"):
        paths=[Path(r["environment"][field]).resolve() for r in rows]
        if paths[0]==paths[1] or any(p.drive.lower()!="d:" for p in paths):raise ValueError("Private fresh D cache required")
    for row in rows:
        if row["environment"].get("NUMBA_NUM_THREADS")!="12" or any(row["environment"].get(k)!="1" for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS")):raise ValueError("Exact pool12/BLAS1 environment required")
    return True

def inventory():
    docker=baseline.native_inventory()
    # Read-only host observation. Exact children are not present at first admission;
    # before barrier no engine is permitted and only these fresh children are allowed.
    ps="$ErrorActionPreference='Stop'; @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python|fluent|cortex|prime|mapdl' } | Select-Object ProcessId,ParentProcessId,Name,CommandLine) | ConvertTo-Json -Depth 3 -Compress"
    p=subprocess.run(["powershell","-NoProfile","-Command",ps],capture_output=True,text=True,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if p.returncode:raise RuntimeError("Current host process inventory unavailable: "+p.stderr)
    rows=json.loads(p.stdout or "[]");rows=[rows] if isinstance(rows,dict) else rows
    return {"observedUtc":utc(),"docker":docker,"hostProcesses":rows}

def reject_foreign(inv,allowed_pids):
    allowed=set(allowed_pids);relevant=[]
    for row in inv["hostProcesses"]:
        pid=row.get("ProcessId");ppid=row.get("ParentProcessId");cmd=(row.get("CommandLine") or "").lower();name=(row.get("Name") or "").lower()
        is_engine=any(x in name for x in ("fluent","cortex","prime","mapdl"))
        native_driver=any(x in cmd for x in ("coupling_refinement", "run_native_phase", "modern_external_streaming"))
        # This proof owns no host engine. The PID/PPID exemption is only for
        # fresh Python parent/venv-child lineage, never Fluent/Prime/Cortex.
        if is_engine or native_driver and pid not in allowed and ppid not in allowed:relevant.append(row)
    if relevant:raise RuntimeError("Foreign current native/mesher driver present: "+json.dumps(relevant))

def bindings(extra=None):
    sources=baseline.source_bindings(extra)
    static=load(ROOT/"static_bindings.json")["files"];baseline.frozen.verify_bindings(static);sources.update(static)
    ready=load(ROOT/"source_readiness.json");baseline.frozen.verify_bindings(ready["sourceBindings"]);sources.update(ready["sourceBindings"])
    for path in [*ROOT.glob("*.py"),ROOT/"README.md",ROOT/"static_bindings.json",ROOT/"source_checks.json",ROOT/"source_readiness.json"]:sources[str(path.resolve())]=baseline.frozen.binding(path)
    baseline.frozen.verify_bindings(sources);return sources

def native_closure(case):
    path=Path(case)/"worker_ownership.json"
    if not path.exists():return {"proven":False,"reason":"No actual worker ownership receipt; launch may have failed after engine creation"}
    own=load(path)
    absent=baseline.frozen.absent(own["containerName"])
    proven=own.get("createdByThisFreshBackend") is True and own.get("nativeClosed") is True and own.get("actualDockerClientExitCode")==0 and absent["confirmedAbsent"]
    return {"proven":bool(proven),"ownership":own,"freshContainerAbsence":absent}

def live_d_guard(observed=None):
    observed=baseline.frozen.resources() if observed is None else observed
    if observed["DfreeGiB"]<16.:raise RuntimeError("Parent post-write live-D observation below16GiB; preserve incomplete outputs and stop only owned children: "+json.dumps(observed))
    return observed

def cleanup_child(proc,case,started_utc,barrier_released):
    """A closure-reader error must never skip retained process-tree cleanup."""
    try:closure=native_closure(case)
    except BaseException as error:closure={"proven":False,"queryError":{"type":type(error).__name__,"message":str(error)}}
    if proc.poll() is not None and closure["proven"]:return {"closureProven":True,"normalNativeClosure":closure,"actualRetainedExitCode":proc.returncode}
    result=owned_cleanup(proc,case,started_utc);result["precedingClosureQuery"]=closure
    if not barrier_released and proc.poll() is not None:
        result["closureProven"]=True;result["noEngineStartBarrierReleased"]=True
    return result

def owned_cleanup(proc,case,started_utc):
    """Only this retained process tree and an independently bound own container."""
    result={"retainedPid":proc.pid,"processTreeStopAttempted":False,"containerRemovalAttempted":False,"closureProven":False}
    ownpath=Path(case)/"worker_ownership.json"
    try:
        if ownpath.exists():
            own=load(ownpath);name=own.get("containerName","")
            if not own.get("createdByThisFreshBackend") or not name.startswith("v5-coupling-guard-"):raise RuntimeError("Cannot authorize container cleanup")
            inspect=subprocess.run(["docker","inspect",name],capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            result["dockerInspectExitCode"]=inspect.returncode
            if inspect.returncode==0:
                detail=json.loads(inspect.stdout)[0]
                from datetime import datetime
                created=datetime.fromisoformat(detail["Created"].replace("Z","+00:00"));started=datetime.fromisoformat(started_utc)
                mounts=[m for m in detail.get("Mounts",[]) if m.get("Destination")=="/evidence"]
                target=str((Path(case)/"native_diagnostics").resolve()).replace("\\","/").lower()
                source=(mounts[0].get("Source","") if len(mounts)==1 else "").replace("\\","/").lower()
                if created<started or source!=target:raise RuntimeError("Actual container creation/mount does not prove this fresh case ownership")
                result["containerRemovalAttempted"]=True
                rm=subprocess.run(["docker","rm","-f",name],capture_output=True,text=True,timeout=25,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                result["containerRemovalExitCode"]=rm.returncode
            result["freshContainerAbsence"]=baseline.frozen.absent(name)
    except Exception as error:result["error"]={"type":type(error).__name__,"message":str(error)}
    try:
        # A failed container-ownership proof forbids removing that container;
        # it does not remove our authority over the retained child process.
        if proc.poll() is None:
            result["processTreeStopAttempted"]=True
            p=subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0));result["taskkillExitCode"]=p.returncode
        proc.wait(timeout=15);result["actualRetainedExitCode"]=proc.returncode
        result["closureProven"]=bool(ownpath.exists() and result.get("freshContainerAbsence",{}).get("confirmedAbsent") is True and proc.poll() is not None)
    except Exception as error:result["processCleanupError"]={"type":type(error).__name__,"message":str(error)}
    return result

def load_analyzer():
    path=CPL/"parallel12_v1_20261018/analyze_prefix.py";spec=importlib.util.spec_from_file_location("immutable_parallel_prefix_analyzer",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
