"""Bind this source-only pair proof; no native or kernel imports."""
import ast,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent
def binding(p):return {"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bytes":p.stat().st_size}
def write(p,v):p.write_text(json.dumps(v,indent=2)+"\n",encoding="utf-8")
donor=CPL.parents[1]/"experimental_bdf2/v4/runtime_revision/01_sources/donor_native"
if "--bind-once" in sys.argv:
    donor=CPL.parent/"experimental_bdf2/v4/runtime_revision/01_sources/donor_native"
    prefix=CPL/"elastic_velocity_v1/runs/p12_05e62693ac43"
    paths=[CPL/"parallel12_v1_20261018"/n for n in ("parallel_support.py","analyze_prefix.py","source_readiness.json","static_bindings.json","source_checks.json")]
    paths += [prefix/n for n in ("execution_receipt.json","actual_retained_tool_terminal.json","parallel_prefix_assessment.json","actual_pre_aero_pool.json")]
    paths += [CPL/"v1/common.py",CPL/"v1/structure_component/guarded_session.py",CPL/"v1/structure_component/guarded_worker.py",donor/"v5_app/sharpy_bridge.py",donor/"v5_app/sharpy_worker.py",donor/"AGENTS.md",donor/".cursor/rules/flapping-wing-physics.mdc",donor/"README.md",CPL/"ar_f_v1_20261018/run_study.py",CPL/"ar_f_v1_20261018/ar_support.py",CPL/"ar_f_v1_20261018/study.json",CPL/"ar_f_v1_20261018/coupled_backend_ar.py"]
    payload={"schema":"two-prefix-static-prerequisite-bindings-v1","files":{str(p.resolve()):binding(p) for p in paths},"protectedSourcesEdited":False}
    with (ROOT/"static_bindings.json").open("x",encoding="utf-8") as f:json.dump(payload,f,indent=2);f.write("\n")
    print(json.dumps({"bound":len(paths),"nativeLaunched":False}));raise SystemExit(0)
checks=json.loads((ROOT/"source_checks.json").read_text());assert checks["sourceMockChecksPassed"] and checks["nativeLaunched"] is False and checks["realSubprocessLaunched"] is False and checks["numbaImported"] is False
for p in ROOT.glob("*.py"):ast.parse(p.read_text())
paths=[*ROOT.glob("*.py"),ROOT/"README.md",ROOT/"source_checks.json",ROOT/"source_checks_actual_terminal.json",ROOT/"static_bindings.json",ROOT/"concurrency_report.json",ROOT/"provenance_before_root_peer_correction/preserved_manifest.json",ROOT/"provenance_before_engine_parent_guard_correction/preserved_manifest.json"]
ready={"schema":"source-only-one-parent-two-prefix-readiness-v1","sourceMockChecksPassed":True,"sourceMockChecks":checks["checksRun"],"nativeExecuted":False,"kernelImported":False,"sourceBindings":{str(p.resolve()):binding(p) for p in paths},"scientificBackendPolicyCriteriaChanged":False,"parentGlobalOwnershipDelegation":"Fresh parent owns original global locks; only two explicitly token/lineage/cache/output-allowlisted fresh child processes pass pre-engine barrier","parentToolTerminalRequiredBeforeAnalysis":True,"childTerminalProvenance":"Actual retained subprocess.Popen.wait, not unified-tool terminals","prospectiveParentLiveDGuard":"Observe every wait iteration, nominal0.5s+read; failbelow16GiB; post-write observation, not hardpreallocation/before-every-write","backendCallOverlapRequired":True,"simultaneousSharpySolveEstablished":False,"rootPeerCorrections":"Closure-reader error cannot skip retained process cleanup; Cortex inventory; actualEV lacks own liveDguard; backend-call overlap scope","maximumConcurrentNumbaKernelWorkers":18,"separateSharpyContainers":2,"fullThreeCycleEquivalenceEstablished":False,"ARProductionAdmissionEstablished":False,"fullStudyThroughputEstablished":False,"automaticFollowingStage":False}
write(ROOT/"source_readiness.json",ready);print(json.dumps({"readiness":str(ROOT/"source_readiness.json"),"sha256":binding(ROOT/"source_readiness.json")["sha256"],"checks":checks["checksRun"],"nativeExecuted":False}))
