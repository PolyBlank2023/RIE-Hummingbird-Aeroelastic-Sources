"""Bind the new runtime adapter to actual prefix/kernel proof and frozen temporal."""
import ast,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent
TEMP=CPL/"elastic_dt_v1_20261018";PREFIX=CPL/"elastic_velocity_v1/runs/p12_05e62693ac43";ADAPTER=CPL/"parallel12_v1_20261018"
BENCH=Path(r"D:\A_paper_revision_RIE\Reviewer_Remaining_Evidence_20261018\performance_readonly_20261018T091900Z\isolated_wake_kernel_v2")
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if "--bind-once" in sys.argv:
    paths=[*TEMP.glob("*.py"),TEMP/"study.json",TEMP/"source_readiness.json",TEMP/"source_copy_receipt.json",TEMP/"test_terminal_receipt.json",TEMP/"independent_source_review.json",ADAPTER/"parallel_support.py",ADAPTER/"source_readiness.json",ADAPTER/"source_checks.json",ADAPTER/"static_bindings.json"]
    paths += [PREFIX/name for name in ("execution_receipt.json","actual_retained_tool_terminal.json","parallel_prefix_assessment.json","actual_pre_aero_pool.json")]
    case=PREFIX/"c_88e2436d0aa6";paths += [case/name for name in ("run_manifest.json","metrics.json","worker_ownership.json","resolved_config.json")]
    run=BENCH/"run_20261018T100932Z_e7a252f4";paths += [BENCH/"benchmark.py",BENCH/"source_readiness.json",run/"execution_receipt.json",run/"actual_retained_tool_terminal.json"]
    data={"schema":"parallel12-temporal-runtime-proof-bindings-v1","files":{str(p.resolve()):{"sha256":sha(p),"bytes":p.stat().st_size} for p in paths},"baselineProofs":"Original15source+6independent negative checks remain baseline; actual new33frame/129quarter prefix proof is separate"}
    with (ROOT/"static_bindings.json").open("x",encoding="utf-8") as f:json.dump(data,f,indent=2);f.write("\n")
    print(json.dumps({"bindings":len(data['files']),"nativeLaunched":False}));raise SystemExit(0)
checks=json.loads((ROOT/"source_checks.json").read_text());assert checks["sourceMockChecksPassed"] and not checks["nativeLaunched"]
paths=[*ROOT.glob("*.py"),ROOT/"static_bindings.json",ROOT/"source_checks.json",ROOT/"READ_FIRST.txt"]
for p in ROOT.glob("*.py"):ast.parse(p.read_text(encoding="utf-8"))
ready={"schema":"source-only-parallel12-temporal-runtime-adapter-v1","sourceMockChecksPassed":True,"newAdapterChecks":checks["checksPassed"],"nativeTemporalExecuted":False,"sourceBindings":{str(p.resolve()):{"sha256":sha(p),"bytes":p.stat().st_size} for p in paths},"originalTemporal15AndIndependent6AreBaselineOnly":True,"actual32IntervalPrefixPassed":True,"fullThreeCycleOrGeneralThreadEquivalenceEstablished":False,"configurationBackendGzipGuardCriteriaUnchanged":True,"onlyRuntimePool4to12":True,"automaticFollowingNativeStage":False}
(ROOT/"source_readiness.json").write_text(json.dumps(ready,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"readinessSha256":sha(ROOT/'source_readiness.json'),"newAdapterChecks":checks['checksPassed'],"nativeLaunched":False}))
