"""Source-bound originalEV temporal API admission and closed reference validation."""
from __future__ import annotations
import hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent;EV=CPL/"elastic_velocity_v1"
PINS={EV/"run_candidate.py":"41532e84b0c81f459a135bb45d6987be6212ad0f789eae3bc7b1e0c01f2e41f2",EV/"coupled_backend_elastic.py":"a8fd6d9527411bbf744e14a39bedfff18be493325e9e5853b62de13314bcbed9",CPL/"elastic_long_v1/analysis/assess_long.py":"63ccb3684984600ece90da0dabd1e2eab4c233c81f5081d356f65e25d286f6a9",CPL/"family_ops_v1/analysis/analyze_closed_family.py":"3efc2a1da10661e6de8d137e82587bd1353bb842878bde08103bd64a4a0e543e"}
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding="utf-8-sig"))
def pinned(name,path):
    path=Path(path)
    if sha(path)!=PINS[path]:raise ValueError("Protected originalsourcechanged: "+str(path))
    if name not in sys.modules:
        spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m)
    else:m=sys.modules[name]
    return m
frozen=pinned("temporal_frozen_admission",EV/"run_candidate.py")
long=pinned("temporal_frozen_long_analysis",CPL/"elastic_long_v1/analysis/assess_long.py")
shared=pinned("temporal_frozen_canonical_statistics",CPL/"family_ops_v1/analysis/analyze_closed_family.py")
utc,write=frozen.utc,frozen.write
FINE=Path(load(ROOT/"study.json")["fineReferenceCase"])
LOCKS=(*frozen.LOCKS,CPL/"elastic_long_v1/.native_long.lock",CPL/"camber_p_v1_20261018/.native_study.lock",CPL/"ar_f_v1_20261018/.native_study.lock",ROOT/".native_temporal.lock")
FOREIGN_LOCKS=frozen.FOREIGN_LOCKS

def fine_closed():
    manifest,receipt,terminal,replays=long.closed_case(FINE)
    expected=load(ROOT/"study.json")["fineReferenceIdentity"]
    if receipt.get("identity")!=expected:raise ValueError("Referenceidentitydiffers")
    return manifest,receipt,terminal,replays

def resolved(steps):
    # Loading the exact originalbackendimports no nativeengine.
    backend=frozen.load_backend()
    raw=load(frozen.V4/"03_cases/configs/bdf2_time_320_12cycles_bounded.json")
    raw.update(steps_per_cycle=steps,cycle_count=12)
    return raw,backend.FixedWingConfig.from_dict(raw).resolved()

def configuration_contract():
    _,coarse=resolved(320);_,fine=resolved(640);manifest,receipt,_,_=fine_closed()
    if fine!=manifest["resolvedConfig"]:raise ValueError("Actualclosedfineconfigdiffersfromcurrentfrozenresolution")
    allowed={"steps_per_cycle","resolved_native_dt_s","resolved_structural_dt_s","num_intervals","num_frames","max_wake_rows"}
    difference={k:{"coarse":coarse[k],"fine":fine[k]} for k in coarse if coarse[k]!=fine[k]}
    if set(difference)!=allowed:raise ValueError("Unexpected physical/timeconfigurationdifferences: "+str(difference))
    if not(coarse["resolved_duration_s"]==fine["resolved_duration_s"]==.48 and coarse["resolved_wake_horizon_s"]==fine["resolved_wake_horizon_s"]==.08 and coarse["structural_substeps"]==fine["structural_substeps"]==4):raise ValueError("Physicalhorizon/wake/substepsmismatch")
    return {"coarse":coarse,"fine":fine,"differences":difference,"allOtherResolvedInputsIdentical":True,"actualFineIdentity":receipt["identity"]}

def source_bindings():
    values=frozen.source_bindings()
    paths=[*sorted(ROOT.glob("*.py")),ROOT/"study.json",ROOT/"source_copy_receipt.json",shared.CRITERIA_PATH]
    paths += [FINE.parent/"execution_receipt.json",FINE.parent/"actual_retained_tool_terminal.json"]
    paths += [FINE/name for name in ("run_manifest.json","resolved_config.json","history.csv","accepted_quarters.csv","initialize_request.json","metrics.json","worker_ownership.json")]
    paths += list(PINS)
    values.update({str(p.resolve()):{"sha256":sha(p),"bytes":p.stat().st_size} for p in paths})
    for p,item in load(ROOT/"source_copy_receipt.json")["protectedOriginalSources"].items():
        if sha(p)!=item["sha256"]:raise ValueError("Frozenoriginalchanged: "+p)
    frozen.verify_bindings(values);return values

def resources():return frozen.resources()
def admit():
    values=resources();minimum=load(ROOT/"study.json")["minimumResourcesGiB"]
    if any(values[k]<v for k,v in minimum.items()):raise RuntimeError("Freshtemporalresourceadmissionfailed: "+json.dumps(values))
    return values

def acquire(identity):
    owned=[]
    try:
        for p in LOCKS:
            with p.open("x",encoding="utf-8") as f:json.dump({"identity":identity,"pid":os.getpid(),"createdUtc":utc(),"purpose":"onefresh320x12 exactelasticrate temporalcomparison"},f)
            owned.append(p)
        return owned
    except BaseException:release(owned,identity);raise

def release(paths,identity):
    for p in reversed(paths):
        if p.exists() and load(p).get("identity")==identity:p.unlink()

def native_inventory():
    cmd=["docker","ps","--format","{{.Names}}\t{{.Image}}"]
    p=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",timeout=30,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if p.returncode:raise RuntimeError("Nativeownershipinventoryunavailable: "+p.stderr)
    active=[line for line in p.stdout.splitlines() if line.startswith("v5-coupling-guard-") or "sharpy" in line.lower()]
    if active:raise RuntimeError("Existingnativeowner;nooverlap: "+json.dumps(active))
    return {"command":cmd,"exitCode":0,"activeNativeOwners":active}
