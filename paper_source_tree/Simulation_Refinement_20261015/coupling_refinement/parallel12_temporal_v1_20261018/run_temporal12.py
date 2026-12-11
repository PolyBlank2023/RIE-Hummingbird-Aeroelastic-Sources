"""Runtime-only pool12 adapter over the unchanged existing temporal320 runner.

Default: exact temporal dry/source plan only. --launch is one fresh320x12 run,
after the actual closed pool12 prefix passed. No automatic following stage.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,io,json,sys
from contextlib import redirect_stdout
from pathlib import Path

ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent
PREFIX_ADAPTER=CPL/"parallel12_v1_20261018"
TEMPORAL=CPL/"elastic_dt_v1_20261018"
PREFIX=CPL/"elastic_velocity_v1/runs/p12_05e62693ac43"
sys.path.insert(0,str(PREFIX_ADAPTER))
import parallel_support as parallel
load,write,sha=parallel.load,parallel.write,parallel.sha


def prefix_admission():
    receipt=load(PREFIX/"execution_receipt.json");terminal=load(PREFIX/"actual_retained_tool_terminal.json")
    review=load(PREFIX/"parallel_prefix_assessment.json");pool=load(PREFIX/"actual_pre_aero_pool.json")
    if not(receipt.get("status")=="completed" and receipt.get("actualDriverExitCode")==0 and receipt.get("ownershipReleased") is True and terminal.get("exit_code")==0 and terminal.get("session_id") is None):raise ValueError("Actual fresh pool12 prefix closure absent")
    if not(review.get("admitFutureTemporal320Parallel12") is True and review.get("comparedAcceptedFrames")==33 and review.get("comparedNativeQuarters")==129 and review.get("absoluteTolerance")==1e-12 and review.get("relativeTolerance")==1e-10):raise ValueError("Actual frozen-threshold prefix comparison did not pass")
    if review["campaignReceiptSha256"]!=sha(PREFIX/"execution_receipt.json") or review["actualTerminalSha256"]!=sha(PREFIX/"actual_retained_tool_terminal.json"):raise ValueError("Prefix assessment no longer binds actual terminal/driver")
    if pool.get("actualNumbaPoolBeforeAeroKernelImport")!=12 or pool.get("aeroKernelImportedAtObservation") is not False:raise ValueError("Actual prefix pool proof absent")
    own=load(Path(receipt["case"])/"worker_ownership.json")
    if own.get("nativeClosed") is not True or own.get("actualDockerClientExitCode")!=0:raise ValueError("Actual prefix native worker exit absent")
    return {"campaign":str(PREFIX),"assessmentSha256":sha(PREFIX/"parallel_prefix_assessment.json"),"acceptedFramesCompared":33,"quartersCompared":129,"fullThreeCycleOrGeneralThreadEquivalenceEstablished":False}


def own_bindings():
    static=load(ROOT/"static_bindings.json")["files"];parallel.frozen.verify_bindings(static)
    ready=load(ROOT/"source_readiness.json")
    if ready.get("sourceMockChecksPassed") is not True or ready.get("nativeTemporalExecuted") is not False:raise ValueError("Source-only temporal pool12 readiness absent")
    parallel.frozen.verify_bindings(ready["sourceBindings"])
    return {**static,**ready["sourceBindings"],str(ROOT/"source_readiness.json"):parallel.frozen.binding(ROOT/"source_readiness.json")}


def original_module():
    spec=importlib.util.spec_from_file_location("prospective_pool12_original_temporal_runner",TEMPORAL/"run_temporal320.py")
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    if Path(module.support.__file__).resolve()!=TEMPORAL/"temporal_support.py":raise ValueError("Temporal support resolved outside frozen source")
    return module


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--launch",action="store_true");args=parser.parse_args(argv)
    admission=prefix_admission();bindings=own_bindings();ast_proof=parallel.environment_ast_proof();parallel.benchmark_proof()
    module=original_module();support=module.support
    baseline_source_bindings=support.source_bindings
    baseline_environment=support.frozen.fresh_environment
    baseline_locks=support.LOCKS
    actual={}

    def extended_bindings():
        values=baseline_source_bindings();values.update(bindings)
        support.frozen.verify_bindings(values);return values

    def observed_environment(identity,destination,sources):
        # Exact previously proved copied function: ONLY NUMBA4->12 changes.
        env=parallel.fresh_environment(identity,destination,sources)
        proof=parallel.actual_pool_before_aero()
        if env.get("NUMBA_NUM_THREADS")!="12":raise RuntimeError("Prospective environment was silently reset")
        proof.update(runtimeAdapterRoot=str(ROOT),sourceReadinessSha256=sha(ROOT/"source_readiness.json"),prefixAssessmentSha256=admission["assessmentSha256"],environmentOverrides=env)
        path=Path(destination).parent/"actual_pre_aero_pool.json";write(path,proof)
        actual.update(destination=Path(destination),environment=env,poolProof=proof,poolProofPath=path)
        return env

    support.source_bindings=extended_bindings
    support.frozen.fresh_environment=observed_environment
    support.LOCKS=tuple(dict.fromkeys((*baseline_locks,PREFIX_ADAPTER/".native_parallel12.lock",ROOT/".native_parallel12_temporal.lock")))
    adapter={"sourceRoot":str(ROOT),"onlyRuntimeChange":"Numba pool4->12 through AST-proved environment function; frozen kernels/backend/temporal logic unchanged","prefixAdmission":admission,"environmentAstProof":ast_proof,"original15And6ChecksAreBaselineOnly":True,"automaticFollowingNativeStage":False,"fullThreeCycleOrGeneralThreadEquivalenceEstablished":False}
    code=1
    try:
        if not args.launch:
            output=io.StringIO()
            with redirect_stdout(output):code=module.main([])
            plan=json.loads(output.getvalue());plan["runtimeParallelismAdapter"]=adapter
            print(json.dumps(plan,indent=2));return code
        if Path(sys.executable).resolve()!=Path(r"D:\RIE_runtime_20261014_235156\native_venv\Scripts\python.exe").resolve():raise RuntimeError("Use native interpreter in a fresh process")
        print(json.dumps({"phase":"prospective_pool12_temporal_admission","runtimeAdapter":adapter}),flush=True)
        code=module.main(["--launch"])
        return code
    finally:
        # Only this process's module attributes were changed; frozen files stay intact.
        support.source_bindings=baseline_source_bindings
        support.frozen.fresh_environment=baseline_environment
        support.LOCKS=baseline_locks
        if actual:
            destination=actual["destination"];campaign=destination.parent
            receipt=load(campaign/"execution_receipt.json")
            lease=load(Path(actual["environment"]["NUMBA_CACHE_DIR"]).parent/"lease.json")
            matches=bool(receipt.get("environmentOverrides",{}).get("NUMBA_NUM_THREADS")=="12" and lease.get("environmentOverrides",{}).get("NUMBA_NUM_THREADS")=="12")
            record={**adapter,"actualDriverReturnCode":code,"recordedLeaseAndDriverPool12Match":matches,"actualPreAeroPool":actual["poolProof"],"actualPoolProofSha256":sha(actual["poolProofPath"]),"actualNumbaPoolAfterRun":int(sys.modules["numba"].config.NUMBA_NUM_THREADS),"originalCampaignReceiptSha256":sha(campaign/"execution_receipt.json"),"originalNativeStatus":receipt.get("status"),"ownershipReleased":receipt.get("ownershipReleased"),"nativeOrPhysicalValidationEstablished":False}
            write(campaign/"parallel_runtime_receipt.json",record)
            if destination.exists():write(destination/"runtime_parallelism_receipt.json",record)
            if not matches:raise RuntimeError("Actual lease/driver runtime pool metadata mismatch; preserve evidence and reject admission")

if __name__=="__main__":raise SystemExit(main())
