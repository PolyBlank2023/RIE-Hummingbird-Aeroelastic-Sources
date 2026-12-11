"""Prospective runtime-only pool12 adapter; frozen numerical sources untouched."""
from __future__ import annotations
import ast,copy,importlib.util,json,os,subprocess,sys,uuid
from pathlib import Path

# Set in this fresh CLI process before importing the frozen NumPy/Numba path.
if "numba" in sys.modules or "pterasoftware._aerodynamics_functions" in sys.modules:
    raise RuntimeError("Use a fresh process; thread width cannot be retrofitted")
os.environ.update(NUMBA_NUM_THREADS="12",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",OMP_NUM_THREADS="1")
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent;EV=CPL/"elastic_velocity_v1"
RUNNER=EV/"run_candidate.py"
EXPECTED="41532e84b0c81f459a135bb45d6987be6212ad0f789eae3bc7b1e0c01f2e41f2"
import hashlib
if hashlib.sha256(RUNNER.read_bytes()).hexdigest()!=EXPECTED:raise ValueError("Frozen EV runner differs")
spec=importlib.util.spec_from_file_location("parallel12_frozen_admission",RUNNER)
frozen=importlib.util.module_from_spec(spec);sys.modules[spec.name]=frozen;spec.loader.exec_module(frozen)
load,sha,write,utc=frozen.load,frozen.sha,frozen.write,frozen.utc
REFERENCE_CAMPAIGN=EV/"runs/p_0d318fbd83e745b8"
REFERENCE=REFERENCE_CAMPAIGN/"c_4648cbc1c8824d46"
FAMILY=CPL/"family_ops_v1/runs/f_810927821fe14190"
COMPONENTS=CPL/"components640_v1/runs/s_e311cb4dec62484b"
BENCH=Path(r"D:\A_paper_revision_RIE\Reviewer_Remaining_Evidence_20261018\performance_readonly_20261018T091900Z\isolated_wake_kernel_v2\run_20261018T100932Z_e7a252f4")
LOCKS=tuple(dict.fromkeys((*frozen.LOCKS,CPL/"elastic_long_v1/.native_long.lock",CPL/"camber_p_v1_20261018/.native_study.lock",CPL/"ar_f_v1_20261018/.native_study.lock",CPL/"elastic_dt_v1_20261018/.native_temporal.lock",ROOT/".native_parallel12.lock")))
FOREIGN_LOCKS=frozen.FOREIGN_LOCKS


def fresh_environment(identity, destination, sources):
    path = Path("D:/RIE_elastic_velocity_v1") / ("e_" + uuid.uuid4().hex[:12])
    path.mkdir(parents=True, exist_ok=False)
    for name in ("temp", "numba", "mpl"):
        (path / name).mkdir()
    env = dict(TEMP=str(path/"temp"), TMP=str(path/"temp"), NUMBA_CACHE_DIR=str(path/"numba"),
               MPLCONFIGDIR=str(path/"mpl"), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONUNBUFFERED="1",
               NUMBA_NUM_THREADS="12", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    os.environ.update(env)
    write(path / "lease.json", {"identity": identity, "output": str(destination), "sourceBindings": sources,
          "createdUtc": utc(), "environmentOverrides": env, "staleCacheReused": False})
    return env


def environment_ast_proof():
    original=next(n for n in ast.parse(RUNNER.read_text(encoding="utf-8")).body if isinstance(n,ast.FunctionDef) and n.name=="fresh_environment")
    candidate=next(n for n in ast.parse(Path(__file__).read_text(encoding="utf-8")).body if isinstance(n,ast.FunctionDef) and n.name=="fresh_environment")
    class ReplaceOnlyPool(ast.NodeTransformer):
        def visit_keyword(self,node):
            if node.arg=="NUMBA_NUM_THREADS":
                if not isinstance(node.value,ast.Constant) or node.value.value!="4":raise ValueError("Unexpected baseline pool declaration")
                node.value=ast.Constant(value="12")
            return node
    expected=ReplaceOnlyPool().visit(copy.deepcopy(original))
    if ast.dump(expected,include_attributes=False)!=ast.dump(candidate,include_attributes=False):raise ValueError("Environment function differs beyond pool4->12")
    return {"onlyChange":"NUMBA_NUM_THREADS string4->12","originalSha256":sha(RUNNER),"astMatchExcludingOneConstant":True}


def native_inventory():
    command=["docker","ps","--format","{{.Names}}\t{{.Image}}"]
    p=subprocess.run(command,capture_output=True,text=True,timeout=30,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if p.returncode:raise RuntimeError("Fresh native inventory unavailable: "+p.stderr)
    active=[line for line in p.stdout.splitlines() if "sharpy" in line.lower() or line.startswith("v5-coupling-guard-")]
    if active:raise RuntimeError("Live native owner exists: "+json.dumps(active))
    return {"command":command,"exitCode":0,"activeNativeOwners":active}


def acquire(identity):
    owned=[]
    try:
        for p in LOCKS:
            with p.open("x",encoding="utf-8") as stream:json.dump({"identity":identity,"pid":os.getpid(),"createdUtc":utc(),"purpose":"fresh pool12 unchangedEV32prefix or admitted temporal320"},stream)
            owned.append(p)
        return owned
    except BaseException:release(owned,identity);raise


def release(paths,identity):
    for p in reversed(paths):
        if p.exists() and load(p).get("identity")==identity:p.unlink()


def benchmark_proof():
    actual=load(BENCH/"execution_receipt.json");terminal=load(BENCH/"actual_retained_tool_terminal.json")
    if not(actual.get("success") is True and actual.get("ownedBenchmarkLockReleased") is True and terminal.get("exit_code")==0 and terminal.get("session_id") is None):raise ValueError("Actual closed successful kernel benchmark absent")
    if [row["pool"] for row in actual["comparisons"]]!=[4,8,12] or not all(row["allOutputsEquivalent"] and row["maxAbsoluteDifference"]==0 for row in actual["comparisons"]):raise ValueError("Exact all-output kernel comparison absent")
    if any(row.get("exitCode")!=0 or row.get("workerExited") is not True for row in actual["workers"]):raise ValueError("Benchmark worker closure absent")
    return {"campaign":str(BENCH),"kernelOnly":True,"exactNativeOutputComparisons":960,"pool12WarmKernelRatio":actual["warmKernelSpeedRatios"]["12"],"wholeSolverSpeedupEstablished":False}


def prerequisites():
    info,extra=frozen.prerequisites(FAMILY,COMPONENTS)
    ref,more=frozen.closed_campaign(REFERENCE_CAMPAIGN,frozen.SCHEMA);extra.update(more)
    manifest,more=frozen.closed_case(REFERENCE,"native-elastic-velocity-coupled-v1");extra.update(more)
    if ref.get("stage")!="prefix" or manifest["metrics"].get("acceptedPhysicalIntervals")!=32 or manifest["metrics"].get("acceptedRecordedFrames")!=33:raise ValueError("Exact original32prefix reference absent")
    return {**info,"exactClosedReference":str(REFERENCE),"benchmark":benchmark_proof(),"environmentAstProof":environment_ast_proof()},extra


def extra_bindings():
    data=load(ROOT/"static_bindings.json")
    frozen.verify_bindings(data["files"])
    return data["files"]


def source_bindings(extra=None):
    sources=frozen.source_bindings(extra);sources.update(extra_bindings())
    for p in [*ROOT.glob("*.py"),ROOT/"static_bindings.json",ROOT/"source_readiness.json"]:
        sources[str(p.resolve())]=frozen.binding(p)
    frozen.verify_bindings(sources);return sources


def actual_pool_before_aero():
    if "pterasoftware._aerodynamics_functions" in sys.modules:raise RuntimeError("Aerodynamic kernel imported before pool observation")
    import numba
    actual=int(numba.config.NUMBA_NUM_THREADS)
    if actual!=12 or os.environ.get("NUMBA_NUM_THREADS")!="12":raise RuntimeError("Actual pre-aero Numba pool is not12")
    return {"actualNumbaPoolBeforeAeroKernelImport":actual,"aeroKernelImportedAtObservation":False,"expectedKernelDispatchCeiling":9,"environmentNUMBA_NUM_THREADS":os.environ["NUMBA_NUM_THREADS"]}
