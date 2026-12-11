"""Read-only provenance and exclusive admission helpers; import never launches native engines."""
from __future__ import annotations
import importlib.util, json, sys, hashlib, os, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CPL=ROOT.parent
EV=CPL/"elastic_velocity_v1"
PATH=EV/"run_candidate.py"
EXPECTED="41532e84b0c81f459a135bb45d6987be6212ad0f789eae3bc7b1e0c01f2e41f2"
if hashlib.sha256(PATH.read_bytes()).hexdigest()!=EXPECTED: raise ValueError("Frozen admission source changed")
_name="arf_frozen_admission"
if _name not in sys.modules:
    _spec=importlib.util.spec_from_file_location(_name,PATH)
    frozen=importlib.util.module_from_spec(_spec);sys.modules[_name]=frozen;_spec.loader.exec_module(frozen)
else:frozen=sys.modules[_name]
sha,load,utc,write=frozen.sha,frozen.load,frozen.utc,frozen.write
LOCKS=(*frozen.LOCKS,CPL/"elastic_long_v1/.native_long.lock",CPL/"camber_p_v1_20261018/.native_study.lock",ROOT/".native_study.lock")
FOREIGN_LOCKS=frozen.FOREIGN_LOCKS
BASELINE=EV/"runs/g_11513e3f9b054440/c_1925fc0c77fe4237"
BASELINE_CAMPAIGN=BASELINE.parent
CRITERIA=frozen.V4/"03_cases/verification_criteria_frozen.json"

def source_bindings():
    values=frozen.source_bindings()
    paths=[*sorted(ROOT.glob("*.py")),ROOT/"study.json",ROOT/"source_copy_receipt.json",*sorted((ROOT/"inputs").glob("*/case.dat")),CRITERIA,
           BASELINE_CAMPAIGN/"execution_receipt.json",BASELINE_CAMPAIGN/"actual_retained_tool_terminal.json",
           BASELINE/"run_manifest.json",BASELINE/"resolved_config.json",BASELINE/"history.csv",BASELINE/"accepted_quarters.csv"]
    values.update({str(p.resolve()):{"sha256":sha(p),"bytes":p.stat().st_size} for p in paths})
    for p,item in load(ROOT/"source_copy_receipt.json")["originals"].items():
        if sha(p)!=item["sha256"]:raise ValueError("Protected donor/backend changed: "+p)
    frozen.verify_bindings(values)
    return values

def baseline_closed():
    receipt=load(BASELINE_CAMPAIGN/"execution_receipt.json")
    terminal=load(BASELINE_CAMPAIGN/"actual_retained_tool_terminal.json")
    manifest=load(BASELINE/"run_manifest.json")
    own=load(BASELINE/"worker_ownership.json")
    if not(receipt.get("status")=="completed" and receipt.get("actualDriverExitCode")==0
        and receipt.get("ownershipReleased") is True and terminal.get("exit_code")==0
        and terminal.get("session_id") is None and manifest.get("status")=="completed"
        and manifest["metrics"].get("acceptedPhysicalIntervals")==1920 and own.get("nativeClosed") is True
        and own.get("actualDockerClientExitCode")==0):raise ValueError("Exact closed3cycle baseline incomplete")
    frozen.verify_bindings(receipt["sourceBindings"])
    # All resolved inputs must equal the closed candidate except same output provenance.
    config=load(frozen.V4/"03_cases/configs/bdf2_time_320_12cycles_bounded.json")
    config.update(steps_per_cycle=640,cycle_count=3)
    if config!=load(BASELINE/"case.json"):raise ValueError("Frozen3cycle source-equivalent physical inputs changed")
    return {"case":str(BASELINE),"campaign":str(BASELINE_CAMPAIGN),"actualExit":0,"allPhysicalInputsIdentical":True}

def resources():return frozen.resources()
def admit(remaining_cases):
    values=resources();p=load(ROOT/"study.json")["resources"]
    needed=p["minimumDfreeFloorGiB"]
    if values["availablePhysicalGiB"]<p["minimumAvailablePhysicalGiB"] or values["commitHeadroomGiB"]<p["minimumCommitHeadroomGiB"] or values["DfreeGiB"]<needed:
        raise RuntimeError("Prospective AR-frequency resource/storage admission failed: "+json.dumps({"actual":values,"remainingCases":remaining_cases,"DfreeRequiredGiB":needed}))
    return {**values,"remainingCases":remaining_cases,"DfreeRequiredGiB":needed,
            "expectedRemainingWithReserveGiB":remaining_cases*p["forecastExpectedPerCaseGiB"]+p["reserveGiB"]+p["transientCacheAllowanceGiB"],
            "worstIterationRemainingWithReserveGiB":remaining_cases*p["forecastPerCaseGiB"]+p["reserveGiB"]+p["transientCacheAllowanceGiB"]}

def acquire(identity):
    owned=[]
    try:
        for path in LOCKS:
            with path.open("x",encoding="utf-8") as stream:json.dump({"identity":identity,"pid":os.getpid(),"createdUtc":utc(),"purpose":"one fresh sequential fixed-area AR-frequency study"},stream)
            owned.append(path)
        return owned
    except BaseException:
        release(owned,identity);raise

def release(paths,identity):
    for p in reversed(paths):
        if p.exists() and load(p).get("identity")==identity:p.unlink()

def fresh_environment(identity,destination,sources):
    # Exact guarded short-D cache policy, allocated fresh for every native case.
    return frozen.fresh_environment(identity,destination,sources)


def native_inventory():
    """Fresh Docker observation; never terminate/resume an archived or foreign owner."""
    cmd=["docker","ps","--format","{{.Names}}\t{{.Image}}"]
    p=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",timeout=30,
                     creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if p.returncode!=0:raise RuntimeError("Fresh native ownership inventory unavailable: "+p.stderr)
    active=[]
    for line in p.stdout.splitlines():
        name,_,image=line.partition("\t")
        if name.startswith("v5-coupling-guard-") or "sharpy" in image.lower():active.append({"containerName":name,"image":image})
    if active:raise RuntimeError("Existing running native SHARPy/coupling owner; preserve it and do not overlap: "+json.dumps(active))
    return {"command":cmd,"exitCode":p.returncode,"activeNativeOwners":active,"freshObservation":True}
