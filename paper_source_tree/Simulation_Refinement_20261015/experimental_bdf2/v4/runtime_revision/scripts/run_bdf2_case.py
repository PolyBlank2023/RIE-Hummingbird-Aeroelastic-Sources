"""Independent BDF2 admission/retained launcher. Defaults to source-bound dry plan."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[1]
FRESH=ROOT.parents[2]
BASE=Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156')
PORT=ROOT/'02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native'
LOCKS=(FRESH/'native_campaigns/.campaign.lock',BASE/'04_runs/.native_run.lock',ROOT/'04_runs/.native_run.lock')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
utc=lambda:datetime.now(timezone.utc).isoformat()
write=lambda p,v:Path(p).write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def resources():
    class Mem(ctypes.Structure):
        _fields_=[('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in ('totalPhysical','availablePhysical','totalPageFile','availablePageFile','totalVirtual','availableVirtual','availableExtendedVirtual')]
    class Perf(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('commitTotal','commitLimit','commitPeak','physicalTotal','physicalAvailable','systemCache','kernelTotal','kernelPaged','kernelNonpaged','pageSize')]+[(n,wintypes.DWORD) for n in ('handleCount','processCount','threadCount')]
    m=Mem();m.length=ctypes.sizeof(m);p=Perf();p.cb=ctypes.sizeof(p)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):raise ctypes.WinError()
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(p),p.cb):raise ctypes.WinError()
    return {'availablePhysicalGiB':m.availablePhysical/2**30,'commitHeadroomGiB':(p.commitLimit-p.commitTotal)*p.pageSize/2**30,'DfreeGiB':shutil.disk_usage(ROOT).free/2**30}

def acquire_locks(paths,identity):
    owned=[]
    try:
        for path in paths:
            with path.open('x',encoding='utf-8') as stream:
                json.dump({'identity':identity,'pid':os.getpid(),'createdUtc':utc(),'folder':str(ROOT),
                           'purpose':'independent experimental BDF2 native qualification'},stream)
            owned.append(path)
        return owned
    except Exception:
        release_locks(owned,identity)
        raise

def release_locks(paths,identity):
    for path in reversed(paths):
        if path.exists() and load(path).get('identity')==identity:path.unlink()

def own_container_absent(name):
    if not name.startswith('v5-experimental-bounded-') or len(name.split('-')[-1])!=12:
        raise ValueError('Unexpected fresh worker name; no arbitrary container query')
    p=subprocess.run(['docker','inspect','--format','{{json .State}}',name],capture_output=True,text=True,
                     encoding='utf-8',timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    absence=p.returncode==1 and ('no such object: '+name in p.stderr.lower() or 'no such container: '+name in p.stderr.lower())
    return absence,{'command':['docker','inspect','--format','{{json .State}}',name],
                    'exitCode':p.returncode,'stdout':p.stdout,'stderr':p.stderr,'confirmedAbsent':absence}

def plan(config_path):
    branch=load(ROOT/'branch_manifest.json')
    for rel,binding in branch['runtimeSourceBindings'].items():
        path=(ROOT/rel).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=binding['sha256']:
            raise ValueError('Independent BDF2 runtime source changed: '+rel)
    for source,binding in branch['frozenBaseBindings'].items():
        if sha(source)!=binding['sha256']:raise ValueError('Frozen source/reference was changed: '+source)
    sys.path.insert(0,str(PORT))
    from runtime_paths import verify_cache_admission
    cache_admission=verify_cache_admission()
    spec=importlib.util.spec_from_file_location('prepared_bdf2_backend',PORT/'backend.py')
    backend=importlib.util.module_from_spec(spec);spec.loader.exec_module(backend)
    resolved=backend.FixedWingConfig.from_dict(load(config_path)).resolved()
    fingerprint,bindings=backend.fingerprint(resolved,backend.verify_snapshot())
    if resolved['storage_branch']=='donor_eager_native' and resolved['num_frames']>81:
        raise ValueError('This launcher only prepares eager native storage qualification prefixes up to81frames; larger eager resource estimates require separate admission')
    return {'schema':'experimental-bdf2-native-plan-3','nativeLaunched':False,'mode':'dry_plan',
            'actualCpuOnlyNumbaPathAdmission':cache_admission,
            'modelFingerprint':fingerprint,'sourceBindings':bindings,'branchManifestSha256':sha(ROOT/'branch_manifest.json'),
            'config':str(config_path),'resolved':resolved,'resourceAdmission':resources(),
            'minimumAdmission':{'availablePhysicalGiB':8,'commitHeadroomGiB':6,'DfreeGiB':8},
            'runtimePathPolicy':{'shortOwnedRoot':'D:/RIE_bdf2_v4_runtime','freshPerRunLease':True,'staleCacheReuse':False},
            'existingOwnershipLocks':[{'path':str(p),'content':load(p)} for p in LOCKS if p.exists()],
            'qualification':'Own BDF2 startup/cache/wake/force and eager-bounded identity, then own resolution family. No unchanged-first-order-port or full-FSI second-order claim.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',required=True,type=Path)
    p.add_argument('--label',default='qualification')
    p.add_argument('--launch',action='store_true')
    args=p.parse_args();config=args.config.resolve()
    if not config.is_relative_to(ROOT/'03_cases/configs'):raise ValueError('Use an independent revision-owned BDF2 config')
    if not args.label or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.label):raise ValueError('Unsafe fresh run label')
    prepared=plan(config)
    if not args.launch:
        print(json.dumps(prepared,indent=2,allow_nan=False));return 0
    if prepared['existingOwnershipLocks']:raise RuntimeError('Existing ownership must be resolved by its owner; BDF2 launch refused: '+json.dumps(prepared['existingOwnershipLocks']))
    r=prepared['resourceAdmission']
    if r['availablePhysicalGiB']<8 or r['commitHeadroomGiB']<6 or r['DfreeGiB']<8:raise RuntimeError('Native BDF2 resource admission failed: '+json.dumps(r))
    identity='bdf2v4_'+args.label+'_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex
    output=ROOT/'04_runs'/identity
    log=ROOT/'logs'/identity;log.mkdir(parents=True,exist_ok=False)
    receipt_path=log/'execution_receipt.json'
    command=[sys.executable,'-B',str(PORT/'backend.py'),'run','--config',str(config),'--output',str(output),'--native-authorized']
    env=os.environ.copy()
    overrides={'TEMP':str(ROOT/'scratch/temp'),'TMP':str(ROOT/'scratch/temp'),
        'NUMBA_CACHE_DIR':str(ROOT/'scratch/numba_cache'),'PYTHONDONTWRITEBYTECODE':'1','NUMBA_NUM_THREADS':'4',
        'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONUNBUFFERED':'1','PYTHONUTF8':'1'}
    env.update(overrides)
    receipt={**prepared,'identity':identity,'startedUtc':utc(),'output':str(output),'command':command,
             'environmentOverrides':overrides,'status':'admitting','launcherSha256':sha(__file__),'nativeLaunched':False}
    write(receipt_path,receipt)
    owned=[];process=None;ownership_safe=True
    try:
        owned=acquire_locks(LOCKS,identity)
        sys.path.insert(0,str(PORT))
        from runtime_paths import allocate_storage_lease
        lease=allocate_storage_lease(identity,prepared['modelFingerprint'],prepared['branchManifestSha256'],sha(__file__))
        overrides.update(TEMP=lease['tempDir'],TMP=lease['tempDir'],NUMBA_CACHE_DIR=lease['numbaCacheDir'],
                         MPLCONFIGDIR=lease['mplCacheDir'],BDF2_RUNTIME_LEASE=lease['leaseFile'])
        env.update(overrides)
        receipt['externalRuntimeStorageLease']=lease
        with (log/'stdout.log').open('wb') as stdout,(log/'stderr.log').open('wb') as stderr:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=stdout,stderr=stderr,
                                     creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            receipt.update(status='running',nativeLaunched=True,ownedBackendPid=process.pid);write(receipt_path,receipt)
            print(json.dumps({'identity':identity,'output':str(output),'receipt':str(receipt_path),'ownedBackendPid':process.pid}),flush=True)
            code=process.wait()
        receipt.update(actualBackendExitCode=code,status='exited')
        worker=load(output/'worker_ownership.json') if (output/'worker_ownership.json').exists() else None
        if worker:
            ownership_safe,check=own_container_absent(worker['containerName'])
            receipt['ownedWorkerFinalCheck']=check
            ownership_safe=ownership_safe and worker['nativeClosed'] and worker['actualDockerClientExitCode'] is not None
        else:
            # An admitted child lacking an ownership record cannot be assumed clean.
            ownership_safe=False
        m=load(output/'run_manifest.json') if (output/'run_manifest.json').exists() else {}
        q=load(output/'quality_checks.json') if (output/'quality_checks.json').exists() else {}
        receipt['completedRecording']=(code==0 and m.get('status')=='completed' and q.get('completeRequestedNativeHorizon') is True and m.get('modelFingerprint')==prepared['modelFingerprint'])
        receipt['nativeAlgorithmAccepted']=False
    except Exception as exc:
        receipt.update(status='failed',failure=repr(exc),completedRecording=False,nativeAlgorithmAccepted=False)
        if process is not None:ownership_safe=False
    finally:
        if ownership_safe:release_locks(owned,identity)
        else:
            receipt['status']='ownership_unresolved'
            receipt['ownershipLocksRetainedForInspection']=[str(path) for path in owned]
        receipt.update(endedUtc=utc(),resourcesAtExit=resources(),ownershipReleased=ownership_safe)
        receipt['logHashes']={p.name:sha(p) for p in log.glob('*.log')}
        write(receipt_path,receipt)
        if output.exists():write(output/'execution_receipt.json',receipt)
    print(json.dumps({'identity':identity,'completedRecording':receipt.get('completedRecording'),
                      'actualBackendExitCode':receipt.get('actualBackendExitCode'),'ownershipReleased':ownership_safe,
                      'output':str(output),'nativeAlgorithmAccepted':False}),flush=True)
    return 0 if receipt.get('completedRecording') and ownership_safe else 1

if __name__=='__main__':raise SystemExit(main())
