"""Default source/input dry validation only. Explicit --launch: isolated kernel timing.

No full solver, structural engine, state restoration, flight or CFD is run.
Fresh parent ownership/resource admission is mandatory after native closure.
"""
import argparse, ast, datetime as dt, gzip, hashlib, importlib.util, json, os
from pathlib import Path, PureWindowsPath
import statistics, subprocess, sys, time, uuid

HERE=Path(__file__).resolve().parent
DONOR=Path(r"D:\A_paper_revision_RIE\Simulation_Refinement_20261015\experimental_bdf2\v4\runtime_revision\01_sources\donor_native")
NATIVE=DONOR/"experiments/ptera_mujoco"
FRAME=Path(r"D:\A_paper_revision_RIE\RINENG_Rev22_Working_20261018_000121Z_92549b\figure_current_reproduction\states\frame_007200.json.gz")
PYTHON=Path(r"D:\RIE_runtime_20261014_235156\native_venv\Scripts\python.exe")
HELPER=Path(r"D:\A_paper_revision_RIE\Reviewer_Remaining_Evidence_20261018\current_baffle_probe_worker_20261018T004155Z_a7d53e\bounded_probe.py")
POOLS=(4,8,12)
TIMEOUT=180
REPEATS=3
CAMPAIGN=Path(r"D:\A_paper_revision_RIE\Simulation_Refinement_20261015\coupling_refinement\camber_p_v1_20261018\runs\s_a79f2078df7b")

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):
    p=Path(p);tmp=p.with_suffix(p.suffix+".pending");tmp.write_text(json.dumps(v,indent=2)+"\n",encoding="utf-8");os.replace(tmp,p)
def verify():
    b=json.loads((HERE/"bindings.json").read_text(encoding="utf-8"))
    for row in b["files"]:
        if sha(row["path"])!=row["sha256"]:raise ValueError("Immutable input/source mismatch: "+row["path"])
    return b
def helper():
    spec=importlib.util.spec_from_file_location("owned_cleanup_helper",HELPER);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def closed_native_guard():
    receipt=CAMPAIGN/"execution_receipt.json";terminal=CAMPAIGN/"actual_retained_tool_terminal.json"
    actual=json.loads(receipt.read_text(encoding="utf-8"));tool=json.loads(terminal.read_text(encoding="utf-8"))
    if (actual.get("status")!="completed" or actual.get("actualDriverExitCode")!=0 or actual.get("ownershipReleased") is not True
            or tool.get("exit_code")!=0 or tool.get("session_id") is not None):
        raise ValueError("Retained91747 has no actual successful terminal/ownership closure")
    cpl=CAMPAIGN.parents[2]
    locks=[cpl/"camber_p_v1_20261018/.native_study.lock",cpl/"elastic_dt_v1_20261018/.native_temporal.lock",cpl/"elastic_velocity_v1/.native_candidate.lock",cpl/"elastic_long_v1/.native_long.lock"]
    present=[str(p) for p in locks if p.exists()]
    if present:raise ValueError("Existing native ownership markers require parent resolution: "+json.dumps(present))
    observed=subprocess.run(["docker","ps","--format","{{.Names}}\t{{.Image}}"],capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if observed.returncode:raise RuntimeError("Fresh Docker ownership inventory unavailable")
    active=[line for line in observed.stdout.splitlines() if "sharpy" in line.lower() or line.startswith("v5-coupling-guard-")]
    if active:raise ValueError("Actual native owner remains active: "+json.dumps(active))
    return {"campaignReceiptSha256":sha(receipt),"actualTerminalSha256":sha(terminal),"freshDockerNativeOwners":active,"checkedLocks":list(map(str,locks))}

def arrays():
    """Read ONE existing sampled actual frame; no full-record scan or kernel call."""
    import numpy as np
    frame=json.loads(gzip.decompress(FRAME.read_bytes()))
    if frame["step"]!=7200 or frame["timestampS"]!=.45:raise ValueError("Wrong selected native state")
    advance=frame["wakeConvectionPolicy"]["lastAdvance"]
    if advance["sourceNativeStep"]!=7199 or advance.get("nativeRingGammaCoreCommitPassed") is not True:
        raise ValueError("Current initial cores lack preceding native shedding/commit proof")
    points=[];corners=[];gamma=[];ages=[]
    for side in ("left","right"):
        wake=frame["wings"][side]["wake"]
        if not wake["geometryExported"] or wake["rows"]!=1280:raise ValueError("No full mature native wake")
        w=np.asarray(wake["verticesWorldM"],dtype=float)
        g=np.asarray(wake["circulationPteraOrientationM2ps"],dtype=float)
        a=np.asarray(wake["ageS"],dtype=float)
        if w.shape!=(25600,4,3) or g.shape!=(25600,) or a.shape!=(25600,):raise ValueError("Actual wake topology differs")
        # Exact WORLD->Ptera polar reflection from frames.py; preserve native ring order.
        corners.append(w*np.array([-1.,1.,1.]));gamma.append(g);ages.append(a)
        raw=np.asarray(frame["meshesWorldM"][side],dtype=float)*np.array([-1.,1.,1.])
        if raw.shape!=(21,9,3):raise ValueError("Actual wing topology differs")
        if side=="left":raw=raw[::-1]
        # Exact _panel.Cpp arithmetic, order and external mesh panel winding.
        for c in range(8):
            for s in range(20):
                fr,fl,bl,br=raw[s+1,c],raw[s,c],raw[s,c+1],raw[s+1,c+1]
                right=br+.25*(fr-br);left=fl+.75*(bl-fl)
                points.append(right+.5*(left-right))
    w=np.concatenate(corners);g=np.concatenate(gamma);a=np.concatenate(ages)
    cores=np.asarray(advance["committedNextWakeInitialCorePerRingM"],dtype=float)
    if cores.shape!=(51200,) or not np.all(cores>0):raise ValueError("No exact current native committed initial-core array")
    # Upstream collapse repeats one initial radius per ring over its four legs.
    r=np.repeat(cores[:,None],4,axis=1)
    direct=frame.get("boundCoreModel",{}).get("actualWakeInitialCoreArrayM")
    if direct is not None and not np.array_equal(r,np.asarray(direct,dtype=float)):
        raise ValueError("Committed current cores differ from directly recorded current core array")
    op=ast.parse((NATIVE/"upstream/pterasoftware/operating_point.py").read_text(encoding="utf-8"))
    cls=next(n for n in op.body if isinstance(n,ast.ClassDef) and n.name=="OperatingPoint")
    init=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=="__init__")
    defaults=dict(zip([arg.arg for arg in init.args.args][-len(init.args.defaults):],init.args.defaults))
    nu=float(ast.literal_eval(defaults["nu"]))
    if nu!=15.06e-6:raise ValueError("Frozen ambient viscosity default changed")
    # Native stackCpp and four separate wake corner buffers are default C-order
    # np.zeros arrays (including lazy bounded allocations), not w[:,i] views.
    values={"points":np.ascontiguousarray(points,dtype=float),"corners":np.ascontiguousarray(w),
            "gamma":np.ascontiguousarray(g),"ages":np.ascontiguousarray(a),"r_c0s":np.ascontiguousarray(r)}
    values.update({name:np.ascontiguousarray(w[:,index]) for index,name in enumerate(("Fr","Fl","Bl","Br"))})
    if not all(np.isfinite(v).all() for v in values.values()) or not np.any(g):raise ValueError("Nonfinite or zero-substitute actual arrays")
    if not all(v.flags.c_contiguous and v.flags.writeable for v in values.values()):raise ValueError("Kernel input layout/mutability differs from native owned buffers")
    return values,{"frameStep":7200,"timeS":.45,"points":320,"wakeRings":51200,"wakeRowsEachWing":1280,
        "nuM2ps":nu,"actualGammaNonzero":int(np.count_nonzero(g)),"nativeCoreSource":"preceding sourceNativeStep7199 committedNextWakeInitialCorePerRingM -> native current repeated four legs",
        "directCurrentCoreArrayAlsoPresent":direct is not None,
        "arraySha256":{k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in values.items()},
        "arrayLayout":{k:{"shape":list(v.shape),"stridesBytes":list(v.strides),"dtype":str(v.dtype),"CContiguous":bool(v.flags.c_contiguous),"writeable":bool(v.flags.writeable)} for k,v in values.items()},
        "queryMapping":"Frozen external bridge panel order left/right, chord/span; _panel.Cpp three-quarter-chord midpoint in reflected WORLD inertial coordinates"}

def process_memory():
    import ctypes
    from ctypes import wintypes
    class COUNTERS(ctypes.Structure):
        _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)]+[(name,ctypes.c_size_t) for name in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage","QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage","PrivateUsage")]
    counters=COUNTERS();counters.cb=ctypes.sizeof(counters)
    ctypes.windll.kernel32.GetCurrentProcess.restype=wintypes.HANDLE
    ctypes.windll.psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD]
    ctypes.windll.psapi.GetProcessMemoryInfo.restype=wintypes.BOOL
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(counters),counters.cb):raise ctypes.WinError()
    return {"workingSetBytes":int(counters.WorkingSetSize),"peakWorkingSetBytes":int(counters.PeakWorkingSetSize),"privateBytes":int(counters.PrivateUsage)}

def run_worker(pool,output):
    output=Path(output).resolve();auth=json.loads((output/"authorization.json").read_text(encoding="utf-8"))
    if output.parent.parent!=HERE or auth["pool"]!=pool or os.environ.get("HB_KERNEL_TOKEN")!=auth["token"]:raise ValueError("Use owned benchmark supervisor")
    verify()
    required={"NUMBA_NUM_THREADS":str(pool),"OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1"}
    if any(os.environ.get(k)!=v for k,v in required.items()):raise ValueError("Pre-import thread environment differs")
    state={"pool":pool,"success":False,"kernelOnly":True,"fullSolverSpeedClaimAllowed":False,"output":str(output)}
    try:
        import numpy as np
        data,info=arrays();sys.path.insert(0,str(NATIVE/"upstream"))
        import numba
        from pterasoftware import _aerodynamics_functions as aero
        from pterasoftware import _functions
        if Path(aero.__file__).resolve()!=NATIVE/"upstream/pterasoftware/_aerodynamics_functions.py":raise ValueError("Wrong native kernel imported")
        if numba.config.NUMBA_NUM_THREADS!=pool:raise ValueError("Numba initialized before selected pool")
        def call():
            counts=np.zeros(3,dtype=np.int64)
            result=aero.collapsed_velocities_from_ring_vortices(
                stackP_GP1_CgP1=data["points"],stackBrrvp_GP1_CgP1=data["Br"],stackFrrvp_GP1_CgP1=data["Fr"],
                stackFlrvp_GP1_CgP1=data["Fl"],stackBlrvp_GP1_CgP1=data["Bl"],strengths=data["gamma"],
                r_c0s=data["r_c0s"],singularity_counts=counts,ages=data["ages"],nu=info["nuM2ps"])
            return result,counts
        with _functions.solve_loop_thread_limits(320):
            t=time.perf_counter();c=time.process_time();reference,reference_counts=call()
            state["firstCallIncludingJitS"]=time.perf_counter()-t;state["firstCallCPUSeconds"]=time.process_time()-c
            timings=[]
            for repeat in range(REPEATS):
                t=time.perf_counter();c=time.process_time();value,counts=call()
                timings.append({"wallS":time.perf_counter()-t,"CPUSeconds":time.process_time()-c})
                if not np.array_equal(reference,value) or not np.array_equal(reference_counts,counts):raise ValueError("Repeated native kernel changed output")
        if not np.isfinite(reference).all():raise ValueError("Nonfinite kernel output")
        if {k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in data.items()}!=info["arraySha256"]:
            raise ValueError("Native kernel mutated source-derived input arrays")
        np.save(output/"velocity.npy",reference);np.save(output/"singularity_counts.npy",reference_counts)
        state.update(success=True,input=info,timings=timings,warmMedianWallS=statistics.median(x["wallS"] for x in timings),
            actualPoolWidth=int(numba.config.NUMBA_NUM_THREADS),kernelThreadCeiling=int(aero._ceiling()),
            actualThreadingLayer=numba.threading_layer(),memory=process_memory(),selectedPreImportEnvironment=required)
    except BaseException as error:state["error"]={"type":type(error).__name__,"message":str(error)}
    finally:save(output/"worker_receipt.json",state)
    return 0 if state["success"] else 1

def launch(admission_path):
    import numpy as np
    h=helper();admission=h.admission_check(admission_path);closure=closed_native_guard();resources=h.resource_check()
    root=HERE/("run_"+dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"_"+uuid.uuid4().hex[:8]);root.mkdir(exist_ok=False)
    result={"success":False,"scope":"one recorded mature-wake kernel only","fullSolverSpeedClaimAllowed":False,
        "parentAdmission":admission,"nativeClosure":closure,"resources":resources,"workers":[],"output":str(root)}
    active=None;lock=HERE/".kernel_benchmark.lock";lock_token=uuid.uuid4().hex;lock_owned=False
    try:
        with lock.open("x",encoding="utf-8") as stream:
            json.dump({"identity":lock_token,"freshSupervisorPid":os.getpid(),"output":str(root),"createdUtc":dt.datetime.now(dt.timezone.utc).isoformat()},stream)
        lock_owned=True
        runtime_root=Path("D:/RIEpf")/("k"+uuid.uuid4().hex[:8]);runtime_root.mkdir(parents=True,exist_ok=False)
        result["freshShortRuntimeRoot"]=str(runtime_root)
        result["cachePathBudget"]=short_cache_budget(runtime_root)
        for pool in POOLS:
            output=root/("pool"+str(pool));output.mkdir();token=uuid.uuid4().hex
            runtime=runtime_root/("p"+str(pool));runtime.mkdir(exist_ok=False)
            env=os.environ.copy();env.update({"NUMBA_NUM_THREADS":str(pool),"OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","OMP_NUM_THREADS":"1","PYTHONDONTWRITEBYTECODE":"1","HB_KERNEL_TOKEN":token})
            for name in ("temp","cache","mpl"):(runtime/name).mkdir()
            env.update({"TEMP":str(runtime/"temp"),"TMP":str(runtime/"temp"),"NUMBA_CACHE_DIR":str(runtime/"cache"),"MPLCONFIGDIR":str(runtime/"mpl")})
            save(output/"authorization.json",{"pool":pool,"token":token})
            state={"pool":pool,"wholeWorkerDeadlineS":TIMEOUT,"workerExited":False,"freshShortRuntime":str(runtime),"runtimeDirectories":{k:env[k] for k in ("TEMP","TMP","NUMBA_CACHE_DIR","MPLCONFIGDIR")}}
            with (output/"stdout.log").open("wb") as stdout,(output/"stderr.log").open("wb") as stderr:
                active=subprocess.Popen([str(PYTHON),"-B",str(Path(__file__).resolve()),"--worker",str(pool),"--worker-output",str(output)],cwd=output,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,creationflags=getattr(subprocess,"CREATE_NEW_PROCESS_GROUP",0))
                state["freshOwnedPid"]=active.pid;result["workers"].append(state);save(root/"execution_receipt.json",result)
                try:state["exitCode"]=active.wait(timeout=TIMEOUT);state["workerExited"]=True
                except subprocess.TimeoutExpired:
                    state["timedOut"]=True;state["cleanup"]=h.stop_owned_tree(active);raise RuntimeError("Isolated kernel worker deadline exceeded")
            receipt=output/"worker_receipt.json"
            if state["exitCode"]!=0 or not receipt.exists():raise RuntimeError("Worker did not exit successfully with a terminal receipt")
            actual=json.loads(receipt.read_text(encoding="utf-8"));state["receipt"]=actual
            if actual.get("success") is not True:raise RuntimeError("Kernel worker failed")
            active=None
        baseline=np.load(root/"pool4/velocity.npy");counts=np.load(root/"pool4/singularity_counts.npy")
        comparisons=[]
        for pool in POOLS:
            value=np.load(root/("pool"+str(pool))/"velocity.npy");other=np.load(root/("pool"+str(pool))/"singularity_counts.npy")
            error=np.abs(value-baseline);tolerance=1e-12+1e-10*np.abs(baseline)
            equal=bool(np.all(error<=tolerance) and np.array_equal(counts,other))
            comparisons.append({"pool":pool,"allOutputsEquivalent":equal,"maxAbsoluteDifference":float(error.max()),"maxToleranceRatio":float((error/tolerance).max())})
        result["comparisons"]=comparisons
        if not all(row["allOutputsEquivalent"] for row in comparisons):raise RuntimeError("Numerical equivalence failed; no speedup result admitted")
        base=result["workers"][0]["receipt"]["warmMedianWallS"]
        result["warmKernelSpeedRatios"]={str(row["pool"]):base/row["receipt"]["warmMedianWallS"] for row in result["workers"]}
        result["success"]=True
    except BaseException as error:result["error"]={"type":type(error).__name__,"message":str(error)}
    finally:
        if active is not None and active.poll() is None:
            try:result["finalOwnedCleanup"]=h.stop_owned_tree(active)
            except BaseException as error:result["cleanupError"]={"type":type(error).__name__,"message":str(error)};result["success"]=False
        closed=active is None or active.poll() is not None
        if lock_owned and closed and json.loads(lock.read_text(encoding="utf-8")).get("identity")==lock_token:
            lock.unlink();result["ownedBenchmarkLockReleased"]=True
        elif lock_owned:
            result["ownedBenchmarkLockReleased"]=False;result["success"]=False
        save(root/"execution_receipt.json",result)
    print(json.dumps({"output":str(root),"success":result["success"],"fullSolverSpeedClaimAllowed":False}))
    return 0 if result["success"] else 1

def short_cache_budget(runtime_root=Path("D:/RIEpf/kffffffff")):
    folder="pterasoftware_"+"f"*40
    names=["_aerodynamics_functions._collapsed_velocities_from_line_vortices-770.py313.nbi.tmp."+"f"*16,
           "_aerodynamics_functions._collapsed_velocities_from_line_vortices-770.py313.123.nbc.tmp."+"f"*16]
    paths=[str(PureWindowsPath(runtime_root)/"p12"/"cache"/folder/name) for name in names]
    maximum=max(map(len,paths))
    if PureWindowsPath(runtime_root).drive.upper()!="D:" or maximum>=240:
        raise ValueError("Short project runtime cache path budget failed")
    return {"maximumAnticipatedTemporaryPathCharacters":maximum,"paths":paths,"requiredBelowCharacters":240,
            "scope":"Observed v1 failing Numba line-kernel temporary basename, plus conservative compiled specialization suffix; all runtime directories on D"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--launch",action="store_true");p.add_argument("--parent-admission-json",type=Path)
    p.add_argument("--worker",type=int,choices=POOLS,help=argparse.SUPPRESS);p.add_argument("--worker-output",type=Path,help=argparse.SUPPRESS);a=p.parse_args()
    if a.worker is not None:return run_worker(a.worker,a.worker_output)
    verify();_,info=arrays();cache_budget=short_cache_budget()
    if not a.launch:print(json.dumps({"dryPlan":True,"benchmarkExecuted":False,"pools":POOLS,"effectiveCeilings":[3,6,9],"input":info,"wholeWorkerDeadlineS":TIMEOUT,"fullSolverSpeedClaimAllowed":False,"shortRuntimeCacheBudget":cache_budget},indent=2));return 0
    if a.parent_admission_json is None:raise ValueError("Fresh actual parent ownership/resource admission required")
    return launch(a.parent_admission_json)
if __name__=="__main__":raise SystemExit(main())
