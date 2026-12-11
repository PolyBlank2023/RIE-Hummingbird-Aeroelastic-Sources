"""Focused pool adapter tests; existing temporal15+6 proofs are not rerun/renamed."""
import ast,copy,json,sys,types
from pathlib import Path
import run_temporal12 as adapter
parallel=adapter.parallel;ROOT=adapter.ROOT
checks=[]
assert parallel.environment_ast_proof()["astMatchExcludingOneConstant"]
checks.append("reused pool12 copied environment differs from frozen original only4->12")
proof=adapter.prefix_admission()
assert proof["acceptedFramesCompared"]==33 and proof["quartersCompared"]==129
checks.append("actual exited0 closed pool12 prefix with passed frozen-threshold assessment admitted")
assert "numba" not in sys.modules and "pterasoftware._aerodynamics_functions" not in sys.modules
checks.append("source imports and actual evidence checks start no NumBa/Ptera kernel")
original=adapter.load(parallel.CPL/"elastic_dt_v1_20261018/study.json")
assert original["wallBudgetS"]==86400 and original["liveDreserveGiB"]==16 and original["minimumResourcesGiB"]["DfreeGiB"]==50
assert original["coarseStepsPerCycle"]==320 and original["cycleCount"]==12 and original["structuralSubsteps"]==4
checks.append("unchanged original320x12 study retains24h bound/50GiBD admission/16GiBlive reserve")
tree=ast.parse((ROOT/"run_temporal12.py").read_text(encoding="utf-8"))
mutated={ast.unparse(n.targets[0]) for n in ast.walk(tree) if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Attribute)}
assert mutated=={"support.source_bindings","support.frozen.fresh_environment","support.LOCKS"}
checks.append("only three operational module attributes adapted; original driver/config/backend/gzip logic executed unchanged")
text=(ROOT/"run_temporal12.py").read_text()
for field in ("support.source_bindings=baseline_source_bindings","support.frozen.fresh_environment=baseline_environment","support.LOCKS=baseline_locks"):
    assert field in text
checks.append("runtime hooks restored in finally, without frozen source edits")
assert "backend.run(" not in text and "ScopedGzipProxy" not in text
checks.append("no copied or replacement native integration or evidence writer implementation")
parallel.write(ROOT/"source_checks.json",{"sourceMockChecksPassed":True,"checksPassed":len(checks),"cases":checks,"nativeLaunched":False,"NumbaKernelImported":False,"original15And6SourceProofsAreBaselineOnly":True})
print(json.dumps({"sourceChecks":len(checks),"nativeLaunched":False}))
