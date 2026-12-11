"""Focused source/mock admission only; no native engine or Numba kernel call."""
import ast,json,sys,types
from pathlib import Path
import parallel_support as support
import analyze_prefix as analysis
ROOT=Path(__file__).resolve().parent
cases=[]
assert support.environment_ast_proof()["astMatchExcludingOneConstant"]
cases.append("copied fresh_environment AST identical except pool string4->12")
assert "pterasoftware._aerodynamics_functions" not in sys.modules and "numba" not in sys.modules
cases.append("source imports initialize no Numba or Ptera aerodynamic kernel")
for pool,accepted in [(12,True),(4,False)]:
    sys.modules["numba"]=types.SimpleNamespace(config=types.SimpleNamespace(NUMBA_NUM_THREADS=pool))
    try:
        observed=support.actual_pool_before_aero()
        assert accepted and observed["actualNumbaPoolBeforeAeroKernelImport"]==12
    except RuntimeError:
        assert not accepted
    finally:sys.modules.pop("numba",None)
    cases.append("synthetic actual pre-aero pool"+str(pool)+(": accepted" if accepted else ": rejected"))
sys.modules["pterasoftware._aerodynamics_functions"]=types.SimpleNamespace()
try:support.actual_pool_before_aero()
except RuntimeError:cases.append("reject already imported aero kernel before pool observation")
else:raise AssertionError("premature kernel accepted")
finally:sys.modules.pop("pterasoftware._aerodynamics_functions",None)
tree=ast.parse((ROOT/"run_prefix.py").read_text(encoding="utf-8"))
call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=="backend" and n.func.attr=="run")
kw={x.arg:ast.literal_eval(x.value) for x in call.keywords if isinstance(x.value,ast.Constant)}
assert kw=={"steps_per_cycle":640,"cycles":3,"interval_limit":32}
assert "load_backend" in (ROOT/"run_prefix.py").read_text() and "wall_budget_s=args.wall_budget_s" in (ROOT/"run_prefix.py").read_text()
cases.append("native call retains exact backend640x3 configuration with explicit32interval prefix")
baseline={"forceWorldN":[1.,2.,3.],"momentAboutCgWorldNm":[4.,5.,6.],"native":{"position":[.1,.2,.3]},"structuralGuard":{"captureOffset":123},"elapsedWallS":1.}
same={**baseline,"structuralGuard":{"captureOffset":999},"elapsedWallS":999.}
rows={};analysis.compare(same,baseline,"mock",rows,1e-12,1e-10);assert all(x["passed"] for x in rows.values())
cases.append("physical mock equal while allowed historical capture/wall metadata differs")
for field in ("forceWorldN","momentAboutCgWorldNm"):
    changed={**same,field:[-x for x in baseline[field]]};rows={};analysis.compare(changed,baseline,"mock",rows,1e-12,1e-10)
    assert not all(x["passed"] for x in rows.values());cases.append("all signed "+field+" components protected from false equivalence")
try:analysis.compare({"guard":False},{"guard":True},"mock",{},1e-12,1e-10)
except ValueError:cases.append("failed accepted-interface boolean cannot pass comparison")
else:raise AssertionError("failed guard accepted")
pending=support.load(ROOT/"temporal_parallel12_pending.json")
assert not pending["implementedOrAdmitted"] and not pending["automaticNativeContinuation"]
cases.append("long temporal adapter remains blocked until actual fresh prefix passes")
result={"sourceMockChecksPassed":True,"checksPassed":len(cases),"cases":cases,"NumbaOrPteraKernelImported":False,"nativeLaunched":False,"original15And6ProofsAreBaselineOnly":True}
support.write(ROOT/"source_checks.json",result)
print(json.dumps({"checksPassed":len(cases),"nativeLaunched":False}))
