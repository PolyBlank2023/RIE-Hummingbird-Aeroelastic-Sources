"""Seal prospective source/proof references; never starts native integration."""
import ast,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent;EV=CPL/"elastic_velocity_v1"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
BENCH=Path(r"D:\A_paper_revision_RIE\Reviewer_Remaining_Evidence_20261018\performance_readonly_20261018T091900Z\isolated_wake_kernel_v2")
REF=EV/"runs/p_0d318fbd83e745b8/c_4648cbc1c8824d46"
if "--bind-once" in sys.argv:
    paths=[EV/"run_candidate.py",EV/"coupled_backend_elastic.py",CPL/"elastic_dt_v1_20261018/source_readiness.json",CPL/"elastic_dt_v1_20261018/run_temporal320.py",CPL/"elastic_dt_v1_20261018/test_terminal_receipt.json",BENCH/"benchmark.py",BENCH/"source_readiness.json"]
    run=BENCH/"run_20261018T100932Z_e7a252f4"
    paths += [run/"execution_receipt.json",run/"actual_retained_tool_terminal.json"]
    for pool in (4,8,12):paths += [run/("pool"+str(pool))/name for name in ("worker_receipt.json","velocity.npy","singularity_counts.npy")]
    paths += [REF/name for name in ("run_manifest.json","resolved_config.json","history.csv","accepted_quarters.csv","raw_outputs/accepted_frames.jsonl.gz","endpoint_replay_000001.json","endpoint_replay_000002.json","four_quarter_checkpoint_replay_000000.json","worker_ownership.json")]
    paths += [REF.parent/"execution_receipt.json",REF.parent/"actual_retained_tool_terminal.json"]
    data={"schema":"prospective-parallel12-static-proof-bindings-v1","files":{str(p.resolve()):{"sha256":sha(p),"bytes":p.stat().st_size} for p in paths},"reference":"Exact original closed32prefix, not a truncated or resumed runtime"}
    with (ROOT/"static_bindings.json").open("x",encoding="utf-8") as stream:json.dump(data,stream,indent=2);stream.write("\n")
    print(json.dumps({"bindings":len(paths),"nativeLaunched":False}));raise SystemExit(0)
checks=json.loads((ROOT/"source_checks.json").read_text());assert checks["sourceMockChecksPassed"] and checks["nativeLaunched"] is False
for p in ROOT.glob("*.py"):ast.parse(p.read_text(encoding="utf-8"))
paths=[*ROOT.glob("*.py"),ROOT/"static_bindings.json",ROOT/"source_checks.json",ROOT/"temporal_parallel12_pending.json"]
ready={"schema":"source-only-parallel12-exact-elastic32prefix-readiness-v1","sourceMockChecksPassed":True,"sourceMockChecks":checks["checksPassed"],"nativePrefixExecuted":False,"sourceBindings":{str(p.resolve()):{"sha256":sha(p),"bytes":p.stat().st_size} for p in paths},"onlyRuntimeChange":"Copied fresh_environment AST changes NUMBA_NUM_THREADS string4->12; pre-import observation verifies actual12 before frozen aero kernel","scientificKernelBackendPolicyChanged":False,"fullThreeCycleThreadEquivalenceEstablished":False,"temporalParallel12Admitted":False,"automaticFollowingNativeStage":False}
(ROOT/"source_readiness.json").write_text(json.dumps(ready,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"readinessSha256":sha(ROOT/"source_readiness.json"),"sourceMockChecks":checks["checksPassed"],"nativeLaunched":False}))
