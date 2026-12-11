"""Explicit fresh max-two-worker coupled confirmation; default is a dry plan."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import traceback
import uuid

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import aerodynamic_replay as core
import run_witness_v2 as operational

LEASE=HERE/'.owned_coupled_confirmation.lock'
READY=HERE/'readiness.json'
AERO_LEASE=HERE.parent/'.current_aero_batch.lock'
CASES=[{'label':'baseline80','overrides':{}},
       {'label':'fixture_ry90_80','overrides':{'quaternion_body_to_world':[math.sqrt(.5),0.,math.sqrt(.5),0.]}}]


def resources(stage,admission=False):
    r=operational.memory();physical=10. if admission else 8.;commit=8. if admission else 6.
    if r['availablePhysicalGiB']<physical or r['commitHeadroomGiB']<commit or r['DfreeGiB']<8:
        raise RuntimeError('Coupled resource guard failed at '+stage+': '+json.dumps(r))
    return r


def blockers():
    return operational.old_locks()+[str(p) for p in (AERO_LEASE,operational.LEASE) if p.exists()]


def backend():
    spec=importlib.util.spec_from_file_location('controlled_preserved_coupled_backend',HERE/'backend_preserved.py')
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module


def private_environment(label):
    root=Path('D:/RIE_CN_e923ef')/('c_'+label[:8]+'_'+uuid.uuid4().hex[:8])
    for variable,name in [('TEMP','tmp'),('TMP','tmp'),('NUMBA_CACHE_DIR','nb'),('MPLCONFIGDIR','mpl')]:
        path=root/name;path.mkdir(parents=True,exist_ok=True);os.environ[variable]=str(path)
    for variable in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS'):
        os.environ[variable]='1'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    return str(root)


def closure_evidence(campaign):
    """Read only own worker receipts and actual Docker absence; never signal PIDs."""
    evidence={'workerEvidence':[],'allSavedWorkerClosuresConfirmed':True,'safeToReleaseOwnLease':False}
    for row in CASES:
        path=campaign/row['label']/'worker_ownership.json'
        item={'label':row['label'],'path':str(path),'exists':path.exists()}
        if path.exists():
            try:
                actual=json.loads(path.read_text())
                exit_code=actual.get('actualDockerClientExitCode')
                closed=(actual.get('nativeClosed') is True and type(exit_code) is int
                    and actual.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is True)
                item.update(actual=actual,closureConfirmed=closed)
                if not closed:evidence['allSavedWorkerClosuresConfirmed']=False
            except Exception as exc:
                item.update(closureConfirmed=False,error=str(exc));evidence['allSavedWorkerClosuresConfirmed']=False
        else:
            item['scope']='No saved worker receipt; require fresh global native-container absence after retained child returns.'
        evidence['workerEvidence'].append(item)
    try:
        check=subprocess.run(['docker','ps','--format','{{.Names}}'],capture_output=True,text=True,
            timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        names=check.stdout.splitlines()
        active=[name for name in names if name.startswith('v5-')]
        evidence['freshDockerAbsence']={'exitCode':check.returncode,'names':names,
            'nativeContainersRemaining':active,'confirmedAbsent':check.returncode==0 and not active,
            'stderr':check.stderr}
    except Exception as exc:
        evidence['freshDockerAbsence']={'confirmedAbsent':False,'error':str(exc)}
    evidence['safeToReleaseOwnLease']=(evidence['allSavedWorkerClosuresConfirmed']
        and evidence['freshDockerAbsence']['confirmedAbsent'])
    return evidence


def child(campaign,label):
    campaign=Path(campaign);protocol=json.loads((campaign/'PROTOCOL_BEFORE_COUPLED.json').read_text())
    row=next(x for x in protocol['cases'] if x['label']==label);expected=protocol['owner']
    environment=private_environment(label);core.verify_bindings(protocol['sourceBindings'])
    def guard(stage):
        if json.loads(LEASE.read_text())!=expected:raise RuntimeError('Fresh coupled ownership changed')
        if blockers():raise RuntimeError('Other native ownership appeared')
        resources(stage)
    result={'label':label,'privateShortCache':environment,'status':'failed'}
    code=1
    try:
        guard('before-backend-import');module=backend()
        actual=module.run(campaign/label,steps_per_cycle=80,cycles=4,wall_budget_s=3600.,
                          config_overrides=row['overrides'],owner_guard=guard)
        core.verify_bindings(protocol['sourceBindings']);guard('after-owned-backend-return')
        result.update(status=actual['status'],actual=actual)
        code=0 if actual['status']=='completed' else 1
    except Exception as exc:
        result['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result['actualChildReturnCode']=code;core.write(campaign/(label+'_child_result.json'),result)
    print(json.dumps({'label':label,'status':result['status'],'returnCode':code}),flush=True)
    return code


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launch',action='store_true');parser.add_argument('--workers',type=int,choices=[1,2],default=2)
    parser.add_argument('--child');parser.add_argument('--campaign',type=Path)
    args=parser.parse_args();sys.dont_write_bytecode=True
    if args.child:return child(args.campaign,args.child)
    ready=json.loads(READY.read_text());core.verify_bindings(ready['bindings'])
    if not ready['sourceChecksPassed']:raise RuntimeError('Source checks absent')
    plan={'schema':'controlled-coupled-confirmation80x4-v1','cases':CASES,'workers':args.workers,
        'stepsPerCycle':80,'cycles':4,'nativeIntervals':320,'durationS':.16,
        'structuralQuartersPerInterval':4,'sourceBindings':ready['bindings'],
        'resources':resources('planning'),'existingOtherOwnership':blockers(),
        'pinnedSHARPyImage':ready['pinnedSHARPyImage'],'nativeLaunched':False,
        'scope':'Fresh coarse same-time coupled confirmation; actual loads redrive native beam. No old-source reconstruction, numerical convergence or physical validation.'}
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    resources('two-job-admission',admission=True)
    if blockers():raise RuntimeError('Other native ownership must close first')
    inventory=subprocess.run(['docker','ps','--format','{{.Names}}'],capture_output=True,text=True,timeout=20,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if inventory.returncode!=0:raise RuntimeError('Cannot establish fresh Docker ownership inventory')
    if any(line.startswith('v5-') for line in inventory.stdout.splitlines()):
        raise RuntimeError('Existing native SHARPy worker; do not adopt or stop it')
    image=subprocess.run(['docker','image','inspect','--format','{{.Id}}',ready['pinnedSHARPyImage']],
        capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if image.returncode!=0 or not image.stdout.strip().startswith('sha256:'):
        raise RuntimeError('Pinned SHARPy image is not locally resolvable')
    owner={'identity':'coupled_confirmation_'+uuid.uuid4().hex,'pid':os.getpid(),'createdUtc':core.utc()}
    campaign=HERE/'runs'/('c_'+uuid.uuid4().hex[:8]);campaign.mkdir(parents=True,exist_ok=False)
    with LEASE.open('x',encoding='utf-8') as handle:json.dump(owner,handle)
    protocol={**plan,'owner':owner,'createdUtc':core.utc(),'dockerInventoryBeforeLaunch':inventory.stdout.splitlines(),
              'actualPinnedLocalImageId':image.stdout.strip(),'wallBudgetPerCaseS':3600.,
              'retainedResourceFloorGiB':{'physical':8.,'commit':6.,'D':8.},
              'twoJobInitialResourceFloorGiB':{'physical':10.,'commit':8.,'D':8.}}
    receipt={**plan,'owner':owner,'campaign':str(campaign),'startedUtc':core.utc(),
             'status':'running','nativeLaunched':True,'ownershipReleased':False,'cases':[]}
    receipt_path=campaign/'execution_receipt.json'
    def execute(row):
        resources('before-child-'+row['label'])
        command=[sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),'--child',row['label'],'--campaign',str(campaign)]
        with (campaign/(row['label']+'.stdout.log')).open('w',encoding='utf-8') as stdout,\
             (campaign/(row['label']+'.stderr.log')).open('w',encoding='utf-8') as stderr:
            process=subprocess.run(command,stdout=stdout,stderr=stderr)
        return {'label':row['label'],'actualChildExitCode':process.returncode,'command':command,
                'output':str(campaign/row['label']),'resultFile':str(campaign/(row['label']+'_child_result.json'))}
    code=1
    try:
        core.write(campaign/'PROTOCOL_BEFORE_COUPLED.json',protocol)
        core.write(receipt_path,receipt)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(execute,row) for row in CASES]
            for future in as_completed(futures):
                item=future.result();receipt['cases'].append(item);core.write(receipt_path,receipt)
                print(json.dumps({'closedCase':item['label'],'actualChildExitCode':item['actualChildExitCode']}),flush=True)
        core.verify_bindings(ready['bindings'])
        code=0 if len(receipt['cases'])==len(CASES) and all(x['actualChildExitCode']==0 for x in receipt['cases']) else 1
        receipt['status']='completed' if code==0 else 'failed'
    except Exception as exc:
        receipt.update(status='failed',failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
    finally:
        closure=closure_evidence(campaign);receipt['actualOwnedClosureEvidence']=closure
        if closure['safeToReleaseOwnLease'] and LEASE.exists() and json.loads(LEASE.read_text())==owner:
            LEASE.unlink();receipt['ownershipReleased']=True
        if not receipt['ownershipReleased']:
            code=1;receipt['status']='failed';receipt['operationalCleanupUnresolved']=True
        receipt.update(finishedUtc=core.utc(),driverReturnCode=code,parentActualRetainedTerminalRequired=True)
        core.write(receipt_path,receipt)
    print(json.dumps({'status':receipt['status'],'campaign':str(campaign),'returnCode':code,
                      'ownershipReleased':receipt['ownershipReleased']}),flush=True)
    return code


if __name__=='__main__':raise SystemExit(main())
