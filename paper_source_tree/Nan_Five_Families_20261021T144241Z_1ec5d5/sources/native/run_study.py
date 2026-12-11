"""Fresh five-family geometry/camber native cases, sequential and incrementally admitted.

Dry by default. --launch starts a retained sequence, control first. Existing
completed source-bound case registries may be referenced with --completed-campaign;
no PID, native state, partial case or old recording is resumed.
"""
from __future__ import annotations
import argparse,importlib.util,json,os,sys,traceback,uuid
from pathlib import Path
from contextlib import redirect_stdout,redirect_stderr
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
NATIVE_PYTHON=Path(r"D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe")
sys.path.insert(0,str(HERE));sys.dont_write_bytecode=True
import family_support as support
from family_support import load,write,sha,utc

OUTPUT_BINDINGS=("run_manifest.json","resolved_config.json","history.csv","accepted_quarters.csv","sensitivity_assessment.json","raw_outputs/accepted_frames.jsonl.gz")

def backend_module():
    p=HERE/"coupled_backend_families.py";name="nan_families_controlled_backend"
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);sys.modules[name]=m;s.loader.exec_module(m)
    expected={"elastic_aero":support.EV/"elastic_aero.py", "fixed_rig_interface":support.CPL/"v3/structural_interface/fixed_rig_interface.py", "transactional_aero":support.CPL/"v3/transactional_aero/transactional_aero.py", "implicit_interval":support.CPL/"v3/coupling_controller/implicit_interval.py", "guarded_session":support.CPL/"v1/structure_component/guarded_session.py"}
    for key,path in expected.items():
        if Path(sys.modules[key].__file__).resolve()!=path.resolve():raise ValueError("Frozen numerical import mismatch: "+key)
    return m

def completed_registry(campaigns,study):
    result={};extra={};allowed={x["name"]:x for x in study["caseMatrix"]}
    for campaign in campaigns:
        campaign=Path(campaign).resolve()
        if not campaign.is_relative_to((ROOT/"runs").resolve()):raise ValueError("Completed registry must belong to this new study")
        p=campaign/"execution_receipt.json";t=campaign/"actual_retained_tool_terminal.json"
        receipt=load(p);terminal=load(t)
        if not(receipt.get("schema")=="owned-nan-five-family-native-study-v1" and receipt.get("status") in ("completed","stopped_resource") and receipt.get("actualDriverExitCode")==0 and receipt.get("ownershipReleased") is True and terminal.get("exit_code")==0 and terminal.get("session_id") is None):raise ValueError("Registry requires actual terminal0 andreleasedownership, not anoldPID orrunning receipt")
        support.frozen.verify_bindings(receipt["sourceBindings"])
        for item in receipt["cases"]:
            if item.get("status")!="completed":continue
            row=item["studyCase"];name=row["name"]
            if name not in allowed or row!=allowed[name]:raise ValueError("Registry case differs from declaredmatrix")
            path=Path(item["output"]).resolve()
            if not path.is_relative_to(campaign):raise ValueError("Registry output escaped campaign")
            support.frozen.verify_bindings(item["outputBindings"])
            m=load(path/"run_manifest.json");own=load(path/"worker_ownership.json");a=load(path/"sensitivity_assessment.json")
            if not(m.get("status")=="completed" and m.get("studyCase")==row and m["metrics"].get("acceptedPhysicalIntervals")==1920 and own.get("nativeClosed") is True and own.get("actualDockerClientExitCode")==0 and a.get("admitNextCase") is True):raise ValueError("Actual closed qualifiedrecording absent")
            if name in result and result[name]["output"]!=str(path):raise ValueError("Duplicate scientificcase references needexplicitreview")
            result[name]={"output":str(path),"studyCase":row,"referencedOnly":True}
        extra[str(p)]={"sha256":sha(p),"bytes":p.stat().st_size};extra[str(t)]={"sha256":sha(t),"bytes":t.stat().st_size}
    if result and support.CONTROL_NAME not in result:raise ValueError("A source-equivalentactualcontrol must be referenced before othercases")
    return result,extra

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launch",action="store_true")
    parser.add_argument("--fluent-closure",type=Path,default=ROOT/"analysis/current_fluent_drivers_actual_closure.json")
    parser.add_argument("--only-control",action="store_true")
    parser.add_argument("--case",choices=[x["name"] for x in load(ROOT/"study.json")["caseMatrix"]])
    parser.add_argument("--completed-campaign",action="append",type=Path,default=[])
    args=parser.parse_args(argv)
    if args.only_control and args.case:parser.error("Choose only-control or case")
    if args.launch and Path(sys.executable).resolve()!=NATIVE_PYTHON.resolve():raise ValueError("Use the exact pinned native Python runtime")
    sealed=(HERE/"SOURCE_READY.json").exists()
    if args.launch and not sealed:raise ValueError("Source readiness not sealed; launch forbidden")
    baseline=support.baseline_closed();sources=support.source_bindings(include_readiness=sealed);study=load(ROOT/"study.json")
    if sealed:
        ready=load(HERE/"SOURCE_READY.json")
        if (ready.get("sourceChecksPassed") is not True or ready.get("nativeExecuted") is not False
                or ready.get("sourceMockGeometryChecksPassed") is not True
                or ready.get("nativeStudyExecuted") is not False):raise ValueError("Source-only readiness absent")
        support.frozen.verify_bindings(ready["sourceBindings"])
    done,extra=completed_registry(args.completed_campaign,study);sources.update(extra)
    rows=[x for x in study["caseMatrix"] if x["name"] not in done]
    if args.only_control:rows=[x for x in rows if x["control"]]
    if args.case:
        if args.case!=support.CONTROL_NAME and support.CONTROL_NAME not in done:raise ValueError("Aselectednoncontrol requires actualcompletedcontrol registry")
        rows=[x for x in rows if x["name"]==args.case]
    existing=[str(p) for p in (*support.LOCKS,*support.FOREIGN_LOCKS) if p.exists()]
    resources=None;policy=study["resources"]
    plan={"schema":"owned-nan-five-family-native-study-v1","nativeLaunched":False,"sourceReadinessSealed":sealed,"baseline":baseline,"study":study,"plannedCases":rows,"referencedCompletedCases":done,"sourceBindings":sources,"existingOwnershipLocks":existing,"resources":resources,"requiredResourceFloors":policy,"resourceAndProcessQueriesPerformed":False,"expectedRemainingWithReserveGiB":len(rows)*policy["forecastExpectedPerCaseGiB"]+policy["reserveGiB"]+policy["transientCacheAllowanceGiB"],"worstIterationRemainingWithReserveGiB":len(rows)*policy["forecastPerCaseGiB"]+policy["reserveGiB"]+policy["transientCacheAllowanceGiB"],"incrementalAdmissionFloorGiB":50.,"liveAbortReserveGiB":16.,"conditionalContinuation":"actual freshcontrol allphysicalfields equivalentbeforeanynewgeometry/frequencycase","automaticLongExtension":False}
    plan["actualPythonRuntime"]={"executable":sys.executable,"version":sys.version,"requiredNativeExecutable":str(NATIVE_PYTHON)}
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    if existing:raise RuntimeError("Existingnativeowner; neveroverlap orresume")
    if not rows:print(json.dumps({"noNewNativeCases":True,"referencedCompletedCases":done}));return 0
    closed=support.fluent_closed(args.fluent_closure);sources.update(closed["sourceBindings"])
    admitted=support.admit(len(rows));inventory=support.native_inventory();backend=None
    identity="nan5_"+uuid.uuid4().hex;output=ROOT/"runs"/("s_"+uuid.uuid4().hex[:12]);output.mkdir(parents=True,exist_ok=False)
    receipt={**plan,"identity":identity,"output":str(output),"driverPid":os.getpid(),"status":"admitting","startedUtc":utc(),"resourceAdmission":admitted,"nativeInventory":inventory,"fluentCampaignClosure":closed,"cases":[]}
    write(output/"execution_receipt.json",receipt)
    owned=[];safe=True;code=1;control=Path(done[support.CONTROL_NAME]["output"]) if support.CONTROL_NAME in done else None
    try:
        owned=support.acquire(identity)
        support.fluent_closed(args.fluent_closure)
        for i,row in enumerate(rows):
            try:admission=support.admit(len(rows)-i)
            except RuntimeError as exc:
                receipt.update(status="stopped_resource",resourceStop={"beforeCase":row["name"],"reason":str(exc)},remainingCases=rows[i:]);code=0;break
            support.fluent_closed(args.fluent_closure);support.native_inventory();support.frozen.verify_bindings(sources)
            destination=output/("c_"+uuid.uuid4().hex[:12])
            environment=support.fresh_environment(identity+"/"+row["name"],destination,sources)
            if backend is None:backend=backend_module()
            backend.validate_generated_output_paths(destination)
            receipt.update(status="running",nativeLaunched=True,currentCase=row);write(output/"execution_receipt.json",receipt)
            print(json.dumps({"phase":"case_started","studyCase":row,"output":str(destination),"resourceAdmission":admission}),flush=True)
            with (output/(destination.name+".stdout.log")).open("w",encoding="utf-8") as out,(output/(destination.name+".stderr.log")).open("w",encoding="utf-8") as err,redirect_stdout(out),redirect_stderr(err):
                result=backend.run(destination,steps_per_cycle=640,cycles=3,interval_limit=None,policy_path=support.CPL/"v3/coupling_policy.json",wall_budget_s=study["wallBudgetPerCaseS"],study_case=row)
            item={"studyCase":row,"output":str(destination),"result":result,"environmentOverrides":environment,"status":"native_returned"};receipt["cases"].append(item);write(output/"execution_receipt.json",receipt)
            support.frozen.verify_bindings(sources)
            if result.get("status")!="completed":raise RuntimeError("Nativecasefailed; preservefailure andstop")
            own=load(destination/"worker_ownership.json")
            if not(own.get("nativeClosed") is True and own.get("actualDockerClientExitCode")==0 and support.frozen.absent(own["containerName"])["confirmedAbsent"]):raise RuntimeError("Workerclosureunconfirmed")
            from analyze_families import analyze
            assessment=analyze(destination,support.BASELINE if row["control"] else control,control=row["control"])
            if not assessment["admitNextCase"]:raise RuntimeError("Actualfreshbaselinecontrolnot equivalent; alteredcasesforbidden")
            item["outputBindings"]={str(destination/x):{"sha256":sha(destination/x),"bytes":(destination/x).stat().st_size} for x in OUTPUT_BINDINGS}
            item["status"]="completed";write(output/"execution_receipt.json",receipt)
            if row["control"]:control=destination
            print(json.dumps({"phase":"case_closed_and_analyzed","name":row["name"],"output":str(destination),"periodicityOrPhysicalOptimumClaimed":False}),flush=True)
        else:receipt["status"]="completed";code=0
    except Exception as exc:receipt.update(status="failed",failure={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    finally:
        try:support.frozen.verify_bindings(sources)
        except Exception as exc:receipt.update(status="failed",sourceChangeError=str(exc));code=1
        for p in output.glob("*/worker_ownership.json"):
            try:
                own=load(p);safe &= bool(own.get("nativeClosed") and support.frozen.absent(own["containerName"])["confirmedAbsent"])
            except Exception as exc:safe=False;receipt["ownershipClosureError"]=str(exc)
        try:support.native_inventory()
        except Exception as exc:safe=False;receipt["finalNativeInventoryError"]=str(exc)
        if safe:support.release(owned,identity)
        else:receipt["retainedOwnershipLocks"]=[str(p) for p in owned];code=1;receipt["status"]="failed"
        receipt.update(endedUtc=utc(),actualDriverExitCode=code,ownershipReleased=safe,resourcesAtExit=support.resources());write(output/"execution_receipt.json",receipt)
    print(json.dumps({"status":receipt["status"],"actualDriverExitCode":code,"ownershipReleased":safe,"output":str(output)}),flush=True);return code
if __name__=="__main__":raise SystemExit(main())
