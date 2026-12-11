"""Fresh per-case claims and OS-locked admission for the current CFD campaign.

Existing solvers are never stopped or restarted. A canonical wrapper can wait
for a trailing case executed by the extra coordinator, without a duplicate
Fluent launch or a second publication of its recording.
"""
from pathlib import Path
from contextlib import contextmanager,ExitStack
from ctypes import wintypes as w
from datetime import datetime,timezone
import ctypes as c,json,msvcrt,os,subprocess,sys,time,uuid
from owned_fluent import ROOT,Owner,resources,bind,save,utc

K=c.WinDLL('kernel32',use_last_error=True)
K.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];K.OpenProcess.restype=w.HANDLE
K.CloseHandle.argtypes=[w.HANDLE];K.CloseHandle.restype=w.BOOL
K.GetProcessTimes.argtypes=[w.HANDLE,c.POINTER(w.FILETIME),c.POINTER(w.FILETIME),c.POINTER(w.FILETIME),c.POINTER(w.FILETIME)];K.GetProcessTimes.restype=w.BOOL
K.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,c.POINTER(w.DWORD)];K.QueryFullProcessImageNameW.restype=w.BOOL
K.GetProcessAffinityMask.argtypes=[w.HANDLE,c.POINTER(c.c_size_t),c.POINTER(c.c_size_t)];K.GetProcessAffinityMask.restype=w.BOOL
K.SetProcessAffinityMask.argtypes=[w.HANDLE,c.c_size_t];K.SetProcessAffinityMask.restype=w.BOOL
K.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];K.WaitForSingleObject.restype=w.DWORD
CLAIMS=ROOT/'case_start_decisions'

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def ft(t):return(t.dwHighDateTime<<32)|t.dwLowDateTime
def snapshot(pid,change=False):
    h=K.OpenProcess(0x100000|0x1400|(0x200 if change else 0),False,int(pid))
    if not h:return None,None
    try:
        a,b,k,u=[w.FILETIME()for _ in range(4)]
        assert K.GetProcessTimes(h,c.byref(a),c.byref(b),c.byref(k),c.byref(u))
        text=c.create_unicode_buffer(32768);n=w.DWORD(len(text));assert K.QueryFullProcessImageNameW(h,0,text,c.byref(n))
        mask,system=c.c_size_t(),c.c_size_t();assert K.GetProcessAffinityMask(h,c.byref(mask),c.byref(system))
        raw=ft(a);stamp=(raw-116444736000000000)/1e7
        d=dict(pid=int(pid),rawCreationFILETIME=raw,creationUtc=datetime.fromtimestamp(stamp,timezone.utc).isoformat(),creationUnix=stamp,image=text.value,mask=int(mask.value),live=K.WaitForSingleObject(h,0)==258)
        return h,d
    except BaseException:K.CloseHandle(h);raise
def identity(pid):
    h,d=snapshot(pid)
    if h:K.CloseHandle(h)
    return d
def same_live(d):
    x=identity(d['pid'])
    return bool(x and x['live']and x['rawCreationFILETIME']==d['rawCreationFILETIME']and x['image'].lower()==d['image'].lower())

@contextmanager
def byte_lock(path):
    path=Path(path);path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('a+b')as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        while True:
            f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
            except OSError:time.sleep(.2)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def decision_path(case):return CLAIMS/(case+'.json')
def case_lock(case):return CLAIMS/(case+'.lock')
def validate_motion(case,decision):
    assert decision['case']==case and decision['campaign']==str(ROOT)
    assert decision['motionExport']==bind(ROOT/'motion'/case/'export_manifest.json')
    assert decision['method']in ('canonical','external')

def reserve_external(case,coordinator):
    with byte_lock(case_lock(case)):
        path=decision_path(case)
        if path.exists():return None
        # Preserve any actual completed/native attempt; never create a second.
        assert not(ROOT/'analysis'/(case+'_latest.json')).exists()
        old=[p for p in (ROOT/'runs').glob(case+'_*')if p.is_dir()]
        assert not old,('Case already has a native attempt',case)
        d=dict(schema='fresh-current-grid-case-decision-v1',case=case,campaign=str(ROOT),method='external',token=uuid.uuid4().hex,phase='reserved',createdUtc=utc(),coordinator=coordinator,motionExport=bind(ROOT/'motion'/case/'export_manifest.json'))
        save(path,d);return d

def verify_external_result(case,d):
    validate_motion(case,d);assert d['method']=='external'
    execution=ROOT/'logs/resource_boost'/(case+'_actual_flow_execution.json')
    e=read(execution);assert e['case']==case and e['claimToken']==d['token']and e['actualExitCode']==0 and not e.get('verificationError')
    assert e['driver']['rawCreationFILETIME']==d['driver']['rawCreationFILETIME']and e['driver']['pid']==d['driver']['pid']
    location=read(ROOT/'analysis'/(case+'_latest.json'));out=Path(location['output'])
    summary=read(out/'summary.json');owner=read(out/'owner.json')
    assert summary['completed']and summary['case']==case
    assert owner['label']==case and owner['parentPid']==d['driver']['pid']
    assert owner['ownershipReleased']and owner['actualLauncherExitCode']==0 and owner.get('sdkExitReturned')is True and 'ownedTreeStopExitCode'not in owner
    assert e['output']==str(out)and e['summary']==bind(out/'summary.json')and e['owner']==bind(out/'owner.json')
    return dict(case=case,output=str(out),externalExecution=bind(execution),claim=bind(decision_path(case)),summary=bind(out/'summary.json'),owner=bind(out/'owner.json'),newFluentLaunchedByCanonicalWrapper=False,recordingPublishedAgain=False)

def wait_external(case):
    while True:
        d=read(decision_path(case));validate_motion(case,d)
        execution=ROOT/'logs/resource_boost'/(case+'_actual_flow_execution.json')
        if execution.exists():
            result=verify_external_result(case,d)
            save(ROOT/'logs/resource_boost'/(case+'_canonical_wait_receipt.json'),result)
            print(json.dumps(dict(event='existing_fresh_external_case_returned',**result)),flush=True)
            return result
        assert d['phase']not in ('failed','preparation_failed'),('Preserved external failure; do not duplicate run',case,d)
        assert same_live(d['coordinator']),('Extra coordinator ended before verified actual exit receipt',case)
        time.sleep(5)

def dispatch(case,external_token=None):
    """Return True only for this invocation's fresh native solve."""
    with byte_lock(case_lock(case)):
        path=decision_path(case)
        if path.exists():
            d=read(path);validate_motion(case,d)
            if external_token:
                assert d['method']=='external'and external_token==d['token']
                assert d['driver']['pid']==os.getpid()and same_live(d['driver'])
                assert same_live(d['coordinator'])
                d['phase']='running';d['actualDriverEnteredUtc']=utc();save(path,d)
                return True
            if d['method']=='canonical':
                assert d['phase']=='canonical-prepared'and not d.get('driver'),'Canonical native ownership already reserved; refuse duplicate'
                assert d['compiledMotion']==bind(ROOT/'motion'/case/'compiled_motion.json')
                d.update(phase='running',driver=identity(os.getpid()),actualDriverEnteredUtc=utc());save(path,d);return True
        else:
            assert external_token is None
            d=dict(schema='fresh-current-grid-case-decision-v1',case=case,campaign=str(ROOT),method='canonical',token=uuid.uuid4().hex,phase='running',createdUtc=utc(),driver=identity(os.getpid()),motionExport=bind(ROOT/'motion'/case/'export_manifest.json'))
            save(path,d);return True
    # Crucially hold neither a per-case lock nor an admission slot while waiting.
    wait_external(case);return False

def compile_dispatch(case,external_token=None):
    path=decision_path(case)
    if not path.exists():return True
    d=read(path);validate_motion(case,d)
    if d['method']!='external':return True
    if external_token:
        assert external_token==d['token']and same_live(d['coordinator']);return True
    receipt=ROOT/'motion'/case/'compiled_motion.json'
    while not receipt.exists():
        d=read(path)
        assert d['phase']not in ('failed','preparation_failed')and same_live(d['coordinator'])
        time.sleep(2)
    compiled=read(receipt);assert compiled['actualExitCode']==0 and compiled['motionExport']==d['motionExport']
    return False

@contextmanager
def compilation_slot(case,external_token=None):
    """Serialize the actual build and case decision; waiters release the lock."""
    receipt=ROOT/'motion'/case/'compiled_motion.json'
    wait_external_compile=False
    with byte_lock(case_lock(case)):
        path=decision_path(case)
        if path.exists():
            d=read(path);validate_motion(case,d)
            if d['method']=='external':
                if external_token:
                    assert external_token==d['token']and same_live(d['coordinator'])
                    assert not receipt.exists();build=True
                else:build=False;wait_external_compile=True
            else:
                assert external_token is None
                assert receipt.exists()and d['phase']=='canonical-prepared','Preserve failed or already-owned canonical compile'
                build=False
        else:
            assert external_token is None and not receipt.exists()
            d=dict(schema='fresh-current-grid-case-decision-v1',case=case,campaign=str(ROOT),method='canonical',token=uuid.uuid4().hex,phase='preparing',createdUtc=utc(),compiler=identity(os.getpid()),motionExport=bind(ROOT/'motion'/case/'export_manifest.json'))
            save(path,d);build=True
        if build:
            try:
                yield True
                compiled=read(receipt);assert compiled['actualExitCode']==0 and compiled['motionExport']==d['motionExport']
                d.update(phase='prepared'if d['method']=='external'else'canonical-prepared',compiledMotion=bind(receipt),actualCompileCompletedUtc=utc());save(path,d)
            except BaseException as error:
                d.update(phase='preparation_failed',preparationError=str(error));save(path,d);raise
            return
    if wait_external_compile:
        while not receipt.exists():
            d=read(decision_path(case))
            assert d['phase']not in ('failed','preparation_failed')and same_live(d['coordinator'])
            time.sleep(2)
    compiled=read(receipt);assert compiled['actualExitCode']==0 and compiled['motionExport']==d['motionExport']
    yield False

def live_owners():
    live=[];uncertain=[]
    for p in(ROOT/'runs').glob('*/owner.json'):
        d=read(p)
        if d.get('ownershipReleased')or not d.get('solverLaunched'):continue
        started=datetime.fromisoformat(d['startedUtc']).timestamp()
        parent=identity(d['parentPid']);parent_ok=bool(parent and parent['live']and -60<=parent['creationUnix']-started<=1 and parent['image'].lower().endswith('python.exe'))
        cortex=identity(d['actualCortexPid'])if d.get('actualCortexPid')else None
        cortex_ok=bool(cortex and cortex['live']and 0<=cortex['creationUnix']-started<30 and cortex['image'].lower().endswith('cx2610.exe'))
        if parent_ok or cortex_ok:live.append(dict(path=str(p),owner=d))
        else:uncertain.append(dict(path=str(p),reason='Unreleased owner without proven normal closure; count and block further admission'))
    return live,uncertain

@contextmanager
def admitted_owner(case):
    """Keep original guards and cap at four actually live SDK cases."""
    with ExitStack()as stack:
        while True:
            admitted=None
            with byte_lock(ROOT/'admission.lock'):
                active,uncertain=live_owners();r=resources()
                if not uncertain and len(active)<4 and r['availablePhysicalGiB']>=12 and r['availableCommitGiB']>=10:
                    # Hold the OS lock through session-ready (or launch cleanup).
                    admitted=stack.enter_context(Owner(case))
                    save(admitted.out/'parallel_admission.json',dict(admittedUtc=utc(),actualResourceBeforeLaunch=r,previousLiveCases=[x['owner']['label']for x in active],maximumConcurrentCFDCases=4,mpiRanksPerCase=4,physicalGiBAdmissionFloor=12,commitGiBAdmissionFloor=10,originalOwnerGuardUnchanged=True,existingCFDStoppedOrRestarted=False))
                    from rank_affinity_boost import apply_current
                    save(admitted.out/'optional_CPU_placement.json',apply_current(True))
            if admitted is not None:break
            save(ROOT/'logs'/('admission_wait_'+case+'.json'),dict(checkedUtc=utc(),resources=r,liveCases=[x['owner']['label']for x in active],uncertainOwners=uncertain,maximumConcurrentCFDCases=4))
            time.sleep(10)
        yield admitted
