"""Exclusive retained native experiment: transaction proof, short FSI, refinement family."""
import argparse
from contextlib import redirect_stdout,redirect_stderr
from datetime import datetime,timezone
import gc
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback
import uuid

ROOT=Path(__file__).resolve().parent
V1=ROOT.parent/'v1'
sys.path.insert(0,str(V1))
sys.path[:0]=[str(ROOT/name) for name in ('transactional_aero','structural_interface','coupling_controller')]
from common import V4,LOCKS as COMPONENT_LOCKS,admit,resources,sha,load,write as common_write,utc,verify_bindings,absent
from implicit_interval import json_ready
LOCKS=(*COMPONENT_LOCKS,ROOT/'.native_experiment.lock')

def write(path,value):
    # Backend failures may carry actual MeshFrame/NumPy evidence. Preserve it
    # before handing every driver/lease/receipt write to the common JSON writer.
    return common_write(path,json_ready(value))

def mod(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m

def bindings():
    paths=[V4/'branch_manifest.json',V4/'01_sources/donor_native/snapshot_manifest.json',
        V4/'03_cases/configs/bdf2_time_320_12cycles_bounded.json',ROOT/'coupling_policy.json']
    paths+=sorted(ROOT.glob('*.py'))
    for component in ('transactional_aero','structural_interface','coupling_controller'):
        paths+=sorted((ROOT/component).glob('*.py'))
    paths+=[V1/'structure_component'/name for name in ('guard_utils.py','guarded_worker.py','guarded_session.py')]
    return {str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in paths}

def acquire(identity):
    owned=[]
    try:
        for p in LOCKS:
            with p.open('x',encoding='utf-8') as f:json.dump(dict(identity=identity,pid=os.getpid(),folder=str(ROOT),createdUtc=utc(),purpose='independent same-time coupling native experiment'),f)
            owned.append(p)
        return owned
    except BaseException:
        release(owned,identity);raise

def release(paths,identity):
    for p in reversed(paths):
        if p.exists() and load(p).get('identity')==identity:p.unlink()

def fresh_environment(identity,output,source_bindings):
    directory=Path('D:/RIE_cpl_v3')/('run_'+uuid.uuid4().hex[:12]);directory.mkdir(parents=True,exist_ok=False)
    for name in ('temp','numba','mpl'):(directory/name).mkdir()
    env=dict(TEMP=str(directory/'temp'),TMP=str(directory/'temp'),NUMBA_CACHE_DIR=str(directory/'numba'),MPLCONFIGDIR=str(directory/'mpl'),
        PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',NUMBA_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
    os.environ.update(env);sys.dont_write_bytecode=True
    write(directory/'lease.json',dict(identity=identity,output=str(output),sourceBindings=source_bindings,createdUtc=utc(),environmentOverrides=env,staleCacheReused=False))
    return env

def require_closed(path):
    r=load(path/'execution_receipt.json');t=load(path/'actual_retained_tool_terminal.json')
    if r.get('actualDriverExitCode')!=0 or not r.get('ownershipReleased') or not r.get('endedUtc'):
        raise ValueError('Prerequisite campaign did not complete and release ownership')
    if t.get('exit_code')!=0 or t.get('session_id') is not None:
        raise ValueError('Actual retained prerequisite command exit0 has not been observed')
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--component-sequence',required=True,type=Path)
    p.add_argument('--stage',choices=('proof','family'),default='proof')
    p.add_argument('--proof-campaign',type=Path)
    p.add_argument('--launch',action='store_true');a=p.parse_args()
    component=a.component_sequence.resolve()
    source=bindings()
    existing=[str(x) for x in LOCKS if x.exists()]
    plan=dict(schema='same-time-coupling-native-experiment-v3-canonical-clock',stage=a.stage,nativeLaunched=False,sourceBindings=source,
        resourceAdmission=resources(),existingOwnershipLocks=existing,componentPrerequisite=str(component),
        prospectivePolicySha256=sha(ROOT/'coupling_policy.json'),algorithmAccepted=False,physicalValidationEstablished=False)
    if not a.launch:print(json.dumps(plan,indent=2));return 0
    require_closed(component)
    for name in ('aero_only_320','structure_full_drive_320'):
        if load(component/name/'run_manifest.json')['status']!='completed':raise ValueError('Component failure needs diagnosis before a new coupled method')
    if a.stage=='family':
        if a.proof_campaign is None:raise ValueError('An actual closed successful proof campaign is required')
        require_closed(a.proof_campaign.resolve())
    if existing:raise RuntimeError('Native ownership exists; no overlapping or resumed native action')
    plan['resourceAdmission']=admit()
    identity='cplv3_'+a.stage+'_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex
    output=ROOT/'runs'/identity;output.mkdir(parents=True,exist_ok=False)
    receipt={**plan,'identity':identity,'output':str(output),'status':'admitting','startedUtc':utc(),'driverPid':os.getpid(),'cases':[]}
    write(output/'execution_receipt.json',receipt)
    owned=[];safe=True;code=1
    try:
        owned=acquire(identity);receipt.update(nativeLaunched=True,status='running');write(output/'execution_receipt.json',receipt)
        if a.stage=='proof':
            probe=mod(ROOT/'transactional_aero/run_native_probe.py','fresh_transaction_native_probe')
            queue=[('transaction_identity_641',lambda dest:probe.run(dest,component/'aero_only_320',endpoint_count=641))]
        else:queue=[]
        backend=mod(ROOT/'coupled_backend.py','fresh_same_time_coupled_backend')
        requested=[('coupled320_prefix7',320,12,6),('coupled320_three_cycles',320,3,None)] if a.stage=='proof' else [
            ('coupled160_twelve_cycles',160,12,None),('coupled320_twelve_cycles',320,12,None),('coupled640_twelve_cycles',640,12,None)]
        for label,steps,cycles,limit in requested:
            queue.append((label,lambda dest,s=steps,c=cycles,n=limit:backend.run(dest,steps_per_cycle=s,cycles=c,interval_limit=n,policy_path=ROOT/'coupling_policy.json')))
        for label,call in queue:
            gc.collect();r=admit();verify_bindings(source)
            caseid=label+'_'+uuid.uuid4().hex;dest=output/caseid
            env=fresh_environment(identity+'/'+caseid,dest,source)
            print(json.dumps(dict(identity=identity,phase='case_started',label=label,output=str(dest),resources=r)),flush=True)
            with (output/(caseid+'.stdout.log')).open('w',encoding='utf-8') as out,(output/(caseid+'.stderr.log')).open('w',encoding='utf-8') as err,redirect_stdout(out),redirect_stderr(err):
                result=call(dest)
            verify_bindings(source)
            receipt['cases'].append(dict(label=label,caseIdentity=caseid,environmentOverrides=env,result=result))
            write(output/'execution_receipt.json',receipt)
            print(json.dumps(dict(phase='case_exited',label=label,status=result.get('status'),output=str(dest))),flush=True)
            worker=dest/'worker_ownership.json'
            if worker.exists():
                own=load(worker);check=absent(own['containerName'])
                if not check['confirmedAbsent'] or not own.get('nativeClosed'):
                    safe=False;raise RuntimeError('Fresh worker not confirmed closed; no subsequent native case')
            if result.get('status')!='completed':raise RuntimeError('Native gate failed: '+label+'; preserved failure must be diagnosed before another controller/method change')
        receipt['status']='completed';code=0
    except Exception as exc:
        receipt.update(status='failed',failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
    finally:
        for worker in output.glob('*/worker_ownership.json'):
            own=load(worker);check=absent(own['containerName']);safe=safe and own.get('nativeClosed',False) and check['confirmedAbsent']
        if safe:release(owned,identity)
        else:receipt['retainedOwnershipLocks']=[str(x) for x in owned]
        receipt.update(endedUtc=utc(),actualDriverExitCode=code,ownershipReleased=safe,resourcesAtExit=resources(),algorithmAccepted=False)
        write(output/'execution_receipt.json',receipt)
    print(json.dumps(dict(identity=identity,status=receipt['status'],actualDriverExitCode=code,ownershipReleased=safe,output=str(output))),flush=True)
    return code

if __name__=='__main__':raise SystemExit(main())
