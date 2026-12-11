"""Retain actual current CFD driver handles, then launch this one native study.

No CFD session is attached, restarted or terminated. Scientific closure failures
remain failures; this witness proves only that those drivers released resources.
"""
from pathlib import Path
from ctypes import wintypes as w
from datetime import datetime,timezone
import ctypes as c,hashlib,json,os,shutil,subprocess,sys,time,traceback

ROOT=Path(__file__).resolve().parents[1]
CFD=Path('D:/A_paper_revision_RIE/Fluent_Extension_20261021T110615Z_e79eee')
PY=Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')
sys.path.insert(0,str(CFD/'sources'))
from parallel_capacity import K,snapshot,live_owners
from owned_fluent import resources
K.GetExitCodeProcess.argtypes=[w.HANDLE,c.POINTER(w.DWORD)];K.GetExitCodeProcess.restype=w.BOOL

def utc():return datetime.now(timezone.utc).isoformat()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def bind(p):return dict(path=str(p),bytes=Path(p).stat().st_size,sha256=hashlib.sha256(Path(p).read_bytes()).hexdigest())
def write(p,d):
    q=p.with_suffix(p.suffix+'.pending');q.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n',encoding='utf-8');os.replace(q,p)
def verify(binding):assert bind(binding['path'])==binding

def status(phase,**extra):
    write(ROOT/'queue_status.json',dict(updatedUtc=utc(),phase=phase,**extra))

def current_driver_specs():
    reg=read(CFD/'analysis/actual_current_driver_wait_registration.json')
    rows=[dict(label=x['label'],pid=x['currentPid'],rawCreationFILETIME=x['rawCreationFILETIME'],image=x['currentImage'],sourceReceipt=bind(CFD/'analysis/actual_current_driver_wait_registration.json'))for x in reg['drivers']]
    extra=read(CFD/'resource_boost_owner.json')['coordinator']
    rows.append(dict(label='extra_case_coordinator',pid=extra['pid'],rawCreationFILETIME=extra['rawCreationFILETIME'],image=extra['image'],sourceReceipt=bind(CFD/'resource_boost_owner.json')))
    return rows

def prior_exit(row):
    if row['label']=='extra_case_coordinator':
        raise RuntimeError('Register extra coordinator while it is still live; absent PID alone is not an exit receipt')
    p=CFD/'logs'/('actual_'+row['label']+'_driver_exit.json');d=read(p);ev=d['retainedWindowsDriver']
    assert d['exitReadFromRetainedProcessHandle']and ev['currentPid']==row['pid']and ev['rawCreationFILETIME']==row['rawCreationFILETIME']
    return dict(**row,actualExitCode=d['actualExitCode'],exitReadFromRetainedProcessHandle=True,preexistingActualReceipt=bind(p))

def main():
    own=ROOT/'queue_owner.json';assert not own.exists(),'This one-time retained queue already has an owner'
    h,me=snapshot(os.getpid());assert h and me['live'];K.CloseHandle(h)
    write(own,dict(schema='one-retained-nan-native-queue-owner-v1',createdUtc=utc(),driverIdentity=me,source=bind(Path(__file__)),CFDSessionAttached=False,existingProcessStoppedOrRestarted=False))
    handles={};closed={};proc=None;streams=[]
    specs=current_driver_specs()
    try:
        for row in specs:
            h,actual=snapshot(row['pid'])
            if h:
                assert actual['rawCreationFILETIME']==row['rawCreationFILETIME']and actual['image'].lower()==row['image'].lower()
                handles[row['label']]=(h,row)
            else:closed[row['label']]=prior_exit(row)
        write(ROOT/'analysis/current_fluent_wait_registration.json',dict(registeredUtc=utc(),source=bind(Path(__file__)),aggregateDrivers=specs,handlesRetainedUntilActualExit=True,observationOnly=True))
        print(json.dumps(dict(event='actual_CFD_resource_wait_registered',drivers=[r['label']for r in specs],newNativeLaunched=False)),flush=True)
        previous=None
        while len(closed)<len(specs):
            for label,(h,row)in handles.items():
                if label in closed:continue
                result=K.WaitForSingleObject(h,0)
                if result==258:continue
                assert result==0
                code=w.DWORD();assert K.GetExitCodeProcess(h,c.byref(code))
                closed[label]=dict(**row,actualExitCode=int(code.value),observedExitedUtc=utc(),exitReadFromRetainedProcessHandle=True)
            waiting=tuple(r['label']for r in specs if r['label']not in closed)
            status('waiting_current_fluent_actual_exits',waiting=list(waiting),returned={k:v['actualExitCode']for k,v in closed.items()},newNativeLaunched=False)
            if waiting!=previous:
                print(json.dumps(dict(event='CFD_resource_wait_changed',waiting=list(waiting),returned={k:v['actualExitCode']for k,v in closed.items()})),flush=True);previous=waiting
            if waiting:time.sleep(30)
        active,uncertain=live_owners();assert not active and not uncertain
        owners=[]
        for p in(CFD/'runs').glob('*/owner.json'):
            d=read(p)
            if not d.get('solverLaunched'):continue
            assert d['ownershipReleased'],'CFD owner has not closed: '+str(p)
            owners.append(dict(binding=bind(p),label=d['label'],actualLauncherExitCode=d.get('actualLauncherExitCode'),forcedCleanupRecorded='ownedTreeStopExitCode'in d))
        proof=ROOT/'analysis/current_fluent_drivers_actual_closure.json'
        write(proof,dict(schema='actual-current-fluent-driver-resource-closure-v1',completedUtc=utc(),campaignRoot=str(CFD),newStudyRoot=str(ROOT),allAggregateDriversActuallyExited=True,aggregateDrivers=list(closed.values()),actualSolverOwnerCount=len(owners),allLaunchedSolverOwnersOwnershipReleased=True,solverOwnerReceipts=owners,resourceClosureOnly=True,noCFDScientificGatePromoted=True,sourceBinding=bind(Path(__file__)),registration=bind(ROOT/'analysis/current_fluent_wait_registration.json')))
        print(json.dumps(dict(event='current_CFD_resources_actually_closed',proof=str(proof),scientificPassClaimed=False)),flush=True)
        ready=ROOT/'sources/native/SOURCE_READY.json'
        while not ready.exists():status('waiting_native_source_readiness',closureProof=bind(proof),nativeLaunched=False);time.sleep(30)
        readiness=read(ready);assert readiness['sourceChecksPassed']and readiness['nativeExecuted']is False
        for p,b in readiness['sourceBindings'].items():
            actual=bind(p);assert actual['sha256']==b['sha256']and actual['bytes']==b['bytes']
        while True:
            r=resources();space=shutil.disk_usage('D:/').free/1024**3
            if r['availablePhysicalGiB']>=8 and r['availableCommitGiB']>=6 and space>=50:break
            status('waiting_native_memory_or_storage',resources=r,DfreeGiB=space,physicalFloorGiB=8,commitFloorGiB=6,DfreeFloorGiB=50,nativeLaunched=False);time.sleep(30)
        command=[str(PY),'-B',str(ROOT/'sources/native/run_study.py'),'--launch']
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        paths=[ROOT/'logs/native_sequence.stdout.log',ROOT/'logs/native_sequence.stderr.log']
        streams=[p.open('xb')for p in paths]
        proc=subprocess.Popen(command,stdout=streams[0],stderr=streams[1],stdin=subprocess.DEVNULL,env=env,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
        status('native_sequence_started',actualChildPid=proc.pid,command=command,closureProof=bind(proof),sourceReadiness=bind(ready))
        print(json.dumps(dict(event='actual_native_study_started',actualChildPid=proc.pid,command=command)),flush=True)
        code=proc.wait()
        for f in streams:f.close()
        write(ROOT/'analysis/actual_native_retained_child_exit.json',dict(completedUtc=utc(),command=command,actualChildPid=proc.pid,actualExitCode=code,actualRetainedPopenWaitReturned=True,stdout=bind(paths[0]),stderr=bind(paths[1]),scientificResultsRequireIndependentAssessment=True))
        status('native_sequence_returned',actualExitCode=code,actualRetainedPopenWaitReturned=True)
        return code
    except BaseException as e:
        if proc is not None:proc.wait()
        write(ROOT/'queue_attention.json',dict(failedUtc=utc(),errorType=type(e).__name__,error=str(e),traceback=traceback.format_exc(),existingCFDUntouched=True,nativeChildReaped=proc is None or proc.poll()is not None))
        raise
    finally:
        if proc is not None:proc.wait()
        for f in streams:
            if not f.closed:f.close()
        for h,row in handles.values():K.CloseHandle(h)

if __name__=='__main__':raise SystemExit(main())
