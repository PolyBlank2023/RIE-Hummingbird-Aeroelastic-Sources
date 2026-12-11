"""Held current-object capture freshness; no kernel API is loaded by import."""
from pathlib import Path
import ast,copy,ctypes,ctypes.wintypes as w,hashlib,json,stat,sys,time,types
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
Q=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'mesh_recovery_routes_v8'))
import routes_recovery as pc8
import routes_fluid_runner as producer8
v5,v6,v7,v4=pc8.v5,pc8.v6,pc8.v7,pc8.v4
recovery,legacy,encoding_compat=pc8.recovery,pc8.legacy,pc8.encoding_compat
binding,read,verified,require=pc8.binding,pc8.read,pc8.verified,pc8.require
READY=HERE/'SOURCE_READY.json'
FAILURE=Q/'analysis/actual_V8_fluid_capture_freshness_failure_20261025.json'
FAILED_OWNER=Q/'runs/p_02e33de45fe8/actual_owner_exit.json'
PARTIAL_HISTORY=Q/'runs/p_02e33de45fe8/pilot_history.jsonl'
DIAGNOSIS=Q/'analysis/v8_capture_file_identity_diagnosis_20261025_v1/ACTUAL_DIAGNOSIS.json'
ASSESSMENT=Q/'analysis/independent_v8_fluid_freshness_failure_20261025T114618Z_3df90ab4/ACTUAL_FAILURE_ASSESSMENT.json'
DESIGN=Q/'analysis/independent_v9_held_file_contract_20261025T115734Z_117c2365/DESIGN_REVIEW.json'
SUPPORT_FS={'exFAT','NTFS'}


class FileInfo(ctypes.Structure):
    _fields_=[('attributes',w.DWORD),('creation',w.FILETIME),('access',w.FILETIME),('write',w.FILETIME),
        ('volume',w.DWORD),('size_high',w.DWORD),('size_low',w.DWORD),('links',w.DWORD),('index_high',w.DWORD),('index_low',w.DWORD)]


def filetime_ns(value):return (((int(value.dwHighDateTime)<<32)|int(value.dwLowDateTime))-116444736000000000)*100


def normalize_handle_path(value):
    prefix=chr(92)*2+'?'+chr(92)
    if value.startswith(prefix):value=value[len(prefix):]
    if value.startswith('UNC'+chr(92)):value=chr(92)*2+value[4:]
    return str(Path(value).resolve())


class Win32ReadBackend:
    """Lazy native read-only handles; only admitted capture or owned Temp tests."""
    def __init__(self):
        self.api=ctypes.WinDLL('kernel32',use_last_error=True)
        self.api.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE];self.api.CreateFileW.restype=w.HANDLE
        self.api.GetFileInformationByHandle.argtypes=[w.HANDLE,ctypes.POINTER(FileInfo)];self.api.GetFileInformationByHandle.restype=w.BOOL
        self.api.GetFinalPathNameByHandleW.argtypes=[w.HANDLE,w.LPWSTR,w.DWORD,w.DWORD];self.api.GetFinalPathNameByHandleW.restype=w.DWORD
        self.api.GetVolumeInformationByHandleW.argtypes=[w.HANDLE,w.LPWSTR,w.DWORD,ctypes.POINTER(w.DWORD),ctypes.POINTER(w.DWORD),ctypes.POINTER(w.DWORD),w.LPWSTR,w.DWORD]
        self.api.GetVolumeInformationByHandleW.restype=w.BOOL
        self.api.CloseHandle.argtypes=[w.HANDLE];self.api.CloseHandle.restype=w.BOOL
        self.open_count=0;self.close_count=0
    def open(self,path):
        # GENERIC_READ, FILE_SHARE_READ only, OPEN_EXISTING; no write/delete
        # sharing. OPEN_REPARSE_POINT permits explicit rejection, not following.
        handle=self.api.CreateFileW(str(path),0x80000000,0x1,None,3,0x80|0x00200000,None)
        if handle in (None,ctypes.c_void_p(-1).value):raise ctypes.WinError(ctypes.get_last_error())
        self.open_count+=1;return handle
    def info(self,handle):
        info=FileInfo()
        if not self.api.GetFileInformationByHandle(handle,ctypes.byref(info)):raise ctypes.WinError(ctypes.get_last_error())
        n=self.api.GetFinalPathNameByHandleW(handle,None,0,0)
        require(0<n<32768,'Valid current final handle path required');buffer=ctypes.create_unicode_buffer(n+1)
        used=self.api.GetFinalPathNameByHandleW(handle,buffer,n+1,0)
        require(0<used<n+1,'Complete current final handle path required')
        volume_name=ctypes.create_unicode_buffer(256);fs=ctypes.create_unicode_buffer(64);serial=w.DWORD();maximum=w.DWORD();flags=w.DWORD()
        if not self.api.GetVolumeInformationByHandleW(handle,volume_name,256,ctypes.byref(serial),ctypes.byref(maximum),ctypes.byref(flags),fs,64):
            raise ctypes.WinError(ctypes.get_last_error())
        require(fs.value in SUPPORT_FS and int(serial.value)==int(info.volume),'Supported exFAT/NTFS current handle volume required')
        return dict(volumeSerial=int(info.volume),fileIndex=(int(info.index_high)<<32)|int(info.index_low),fileSystem=fs.value,
            finalPath=normalize_handle_path(buffer.value),size=(int(info.size_high)<<32)|int(info.size_low),lastWriteNs=filetime_ns(info.write),
            creationNs=filetime_ns(info.creation),attributes=int(info.attributes),links=int(info.links),
            desiredAccess='GENERIC_READ',shareMode='FILE_SHARE_READ_ONLY',creationDisposition='OPEN_EXISTING',openedWithoutFollowingReparsePoint=True)
    def close(self,handle):
        if not self.api.CloseHandle(handle):raise ctypes.WinError(ctypes.get_last_error())
        self.close_count+=1


class HeldReadFile:
    def __init__(self,path,backend):
        self.path=Path(path).resolve();self.backend=backend;self.handle=None
        try:
            self.handle=backend.open(self.path);self.initial=self.snapshot();self.initial_hash=self.hash()
        except BaseException:
            self.close();raise
    def snapshot(self):
        info=self.backend.info(self.handle);s=self.path.stat(follow_symlinks=False)
        require(info['fileSystem'] in SUPPORT_FS and type(info['volumeSerial']) is int and info['volumeSerial']>0
            and type(info['fileIndex']) is int and info['fileIndex']>0,'Supported positive current volume/file identity required')
        require(Path(info['finalPath']).resolve()==self.path and stat.S_ISREG(s.st_mode)
            and not (info['attributes']&0x410) and info['links']==1,'Exact regular non-reparse single-link handle path required')
        require(int(s.st_dev)==info['volumeSerial'] and int(s.st_ino)==info['fileIndex'] and int(s.st_size)==info['size']
            and int(s.st_mtime_ns)==info['lastWriteNs'] and int(s.st_file_attributes)==info['attributes'],
            'Current handle and path stat identity/size/write-time/attributes must match')
        return info
    @property
    def key(self):return self.initial['volumeSerial'],self.initial['fileIndex']
    def stable(self):
        current=self.snapshot()
        for key in ('volumeSerial','fileIndex','fileSystem','finalPath','size','lastWriteNs','attributes','links'):
            require(current[key]==self.initial[key],'Held object metadata changed: '+key)
        return current
    def hash(self):
        self.stable() if hasattr(self,'initial') else self.snapshot()
        value=hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.stable() if hasattr(self,'initial') else self.snapshot()
        return value
    def unchanged(self):
        self.stable();require(self.hash()==self.initial_hash,'Held object bytes changed');return self.initial
    def close(self):
        if self.handle is not None:
            handle=self.handle;self.handle=None;self.backend.close(handle)


class CaptureGuard:
    """Only this owner/label's archive and fresh files; close all on every exit."""
    backend_factory=Win32ReadBackend
    def __init__(self,o,dest):
        self.o=o;self.dest=Path(dest).resolve();self.runtime=Path(o.runtime).resolve();self.backend=None;self.archives={};self.fresh={};self.before={};self.request=None;self.returned_ns=None;self.closed=False
        require(self.dest.is_relative_to(Path(o.out).resolve()) and self.dest!=Path(o.out).resolve(),'New capture folder must belong to this owner')
    def _backend(self):
        if self.backend is None:self.backend=self.backend_factory()
        return self.backend
    def hold_archive(self,name,path,before):
        path=Path(path).resolve();require(path.parent==self.dest/'preexisting_runtime_captures' and path.name==name and name not in self.archives,'Exact newly preserved archive path required')
        held=HeldReadFile(path,self._backend());self.archives[name]=held;self.before[name]=before
        require(held.initial_hash==before['sha256'] and held.initial['size']==before['bytes'],'Archived original bytes differ')
        keys=[h.key for h in self.archives.values()];require(len(set(keys))==len(keys),'Archived live objects must be distinct')
    def before_capture(self,paths,start_ns):
        require(len(paths)==32 and len(self.archives)==32 and not any(Path(p).exists() for p in paths),'All32 original runtime paths must be absent before exact UDF call')
        require({Path(p).name for p in paths}==set(self.archives),'Exact32 archived/fresh names required')
        for h in self.archives.values():h.unchanged()
        self.request=dict(schema='actual-v9-capture-request-current-object-proof-v1',requestedAtNs=start_ns,
            all32RuntimePathsObservedAbsent=True,expectedPaths=[str(Path(p).resolve()) for p in paths],
            archivedCurrentHeldObjects={n:h.initial for n,h in self.archives.items()},historicalPreMoveIdentitiesAreNotCurrentObjectIdentity=True,
            source=binding(__file__))
        self._save('actual_capture_request_before_UDF.json',self.request)
    def returned(self):
        self.returned_ns=time.time_ns();require(self.request is not None and self.returned_ns>=self.request['requestedAtNs'],'Exact UDF return chronology required')
    def hold_fresh(self,path):
        path=Path(path).resolve();require(self.request is not None and self.returned_ns is not None and path.parent==self.runtime and path.name in self.archives and path.name not in self.fresh,'Exact fresh runtime path required')
        held=HeldReadFile(path,self._backend());self.fresh[path.name]=held
        require(held.key not in {h.key for h in self.archives.values()},'Fresh object aliases a simultaneously held archive object')
        require(len({h.key for h in self.fresh.values()})==len(self.fresh),'Fresh held objects must be distinct')
        require(held.initial['lastWriteNs']>=self.request['requestedAtNs']-2000000000,'Original two-second fresh-write tolerance failed')
    def all_current(self):
        require(len(self.archives)==len(self.fresh)==32,'All32 archived and32 fresh held objects required')
        archives={h.key for h in self.archives.values()};fresh={h.key for h in self.fresh.values()}
        require(len(archives)==len(fresh)==32 and not (archives&fresh),'Unique contemporaneous disjoint64-object identity required')
        for h in list(self.archives.values())+list(self.fresh.values()):h.unchanged()
    def after_copy(self):
        self.all_current()
        for name,h in self.fresh.items():
            copied=self.dest/name
            require(copied.is_file() and binding(copied)['sha256']==h.initial_hash,'Immutable capture copy differs from held fresh source')
    def finish(self):
        self.after_copy()
        value=dict(schema='actual-v9-held-current-object-capture-freshness-v1',source=binding(__file__),sourceReadiness=binding(READY),
            actualBeforeUDFRequest=binding(self.dest/'actual_capture_request_before_UDF.json'),all32PathsAbsentBeforeUDF=True,
            exactUDFCallReturnedAtNs=self.returned_ns,
            archivedHeldObjects={n:dict(identity=h.initial,bytes=binding(h.path)) for n,h in self.archives.items()},
            freshHeldObjects={n:dict(identity=h.initial,sha256=h.initial_hash,immutableCopy=binding(self.dest/n)) for n,h in self.fresh.items()},
            all64ContemporaryObjectsUnique=True,allFreshObjectsDisjointFromAllCurrentArchives=True,allHeldPathHashAndMetadataRechecked=True,
            shareReadPreventsConflictingWriteAndDeleteOpens=True,sharingAloneDoesNotFreezeAllAttributes=True,
            originalTwoSecondWriteToleranceRetained=True,ctimeNotUsedForFreshness=True,historicalPreMoveIDEqualityDoesNotIdentifyLiveArchivedObject=True)
        return self._save('actual_held_current_object_freshness_proof.json',value)
    def _save(self,name,value):
        path=self.dest/name;require(not path.exists(),'Never overwrite held freshness evidence');path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf8');return binding(path)
    def close(self):
        if self.closed:return
        self.closed=True
        errors=[]
        for h in reversed(list(self.archives.values())+list(self.fresh.values())):
            try:h.close()
            except BaseException as error:errors.append(error)
        opened=self.backend.open_count if self.backend is not None else 0;closed=self.backend.close_count if self.backend is not None else 0
        self._save('actual_held_file_cleanup.json',dict(schema='actual-v9-held-file-cleanup-v1',openedHandles=opened,closedHandles=closed,
            allAcquiredHandlesClosed=opened==closed and not errors,closeErrors=[dict(type=type(e).__name__,message=str(e)) for e in errors]))
        if errors:raise errors[0]
        require(opened==closed,'Every acquired read-only file handle must close')


def build_capture_geometry():
    """Exact frozen scientific AST with explicit held-freshness-only deltas."""
    source=Path(producer8.r.__file__);tree=ast.parse(source.read_text())
    node=copy.deepcopy(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='capture_geometry'))
    old_identity=ast.dump(ast.parse('assert source.is_file() and source.stat().st_ino != old_ids[source.name]').body[0],include_attributes=False)
    changes=dict(rename_hold=0,identity=0,TUI_bracket=0,all_current=0,copy_recheck=0,result_proof=0)
    call=lambda text:ast.parse(text).body
    class Transform(ast.NodeTransformer):
        def visit_Assert(self,n):
            if ast.dump(n,include_attributes=False)==old_identity:
                changes['identity']+=1;return call('_v9_guard.hold_fresh(source)')[0]
            if isinstance(n.test,ast.BoolOp) and 'set(coordinates)' in ast.unparse(n.test) and 'set(bindings)' in ast.unparse(n.test):
                changes['copy_recheck']+=1;return call('_v9_guard.after_copy()')+[n]
            return n
        def visit_Expr(self,n):
            if isinstance(n.value,ast.Call):
                text=ast.unparse(n.value.func)
                if text=='source.rename':
                    changes['rename_hold']+=1;return [n]+call('_v9_guard.hold_archive(source.name,target,before)')
                if text=='s.execute_tui':
                    changes['TUI_bracket']+=1;return call('_v9_guard.before_capture(expected_paths,start_ns)')+[n]+call('_v9_guard.returned()')
                if text=='save' and any(isinstance(x,ast.Constant) and x.value=='fresh_capture_file_identity.json' for x in ast.walk(n.value.args[0])):
                    changes['all_current']+=1;value=n.value.args[1]
                    require(isinstance(value,ast.Call) and isinstance(value.func,ast.Name) and value.func.id=='dict','Original freshness receipt shape changed')
                    value.keywords+=ast.parse("dict(identityComparisonScope='CURRENT_HELD_ARCHIVE_AND_FRESH_OBJECTS',historicalPreMoveIDsRecordedButNotCompared=True)").body[0].value.keywords
                    return call('_v9_guard.all_current()')+[n]
            return self.generic_visit(n)
        def visit_Assign(self,n):
            if any(isinstance(t,ast.Name) and t.id=='result' for t in n.targets):
                require(isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='dict','Original geometry result shape changed')
                n.value.keywords+=ast.parse('dict(heldCurrentObjectFreshnessProof=_v9_guard.finish())').body[0].value.keywords;changes['result_proof']+=1
            return self.generic_visit(n)
    node=Transform().visit(node)
    require(changes==dict(rename_hold=1,identity=1,TUI_bracket=1,all_current=1,copy_recheck=1,result_proof=1),'Only exact capture freshness seams may change')
    split=next(i for i,n in enumerate(node.body) if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=='dest.mkdir')+1
    node.body=node.body[:split]+call('_v9_guard=_v9_CaptureGuard(o,dest)')+[ast.Try(body=node.body[split:],handlers=[],orelse=[],finalbody=call('_v9_guard.close()'))]
    namespace=dict(producer8.r.capture_geometry.__globals__,_v9_CaptureGuard=CaptureGuard)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(__file__),'exec'),namespace)
    return namespace['capture_geometry'],changes,node


def private_runner():
    module=types.ModuleType('q7_private_held_capture_runner_v9');module.__dict__.update(vars(producer8.r))
    module.__dict__.update(__name__='q7_private_held_capture_runner_v9',capture_geometry=build_capture_geometry()[0])
    return module


def execute_fluid_function(runner):
    original=producer8.original.execute_fluid
    return types.FunctionType(original.__code__,dict(original.__globals__,r=runner),original.__name__,original.__defaults__,original.__closure__)


def validate_prior_failure():
    f=verified(binding(FAILURE));owner=verified(binding(FAILED_OWNER));diagnosis=verified(binding(DIAGNOSIS))
    require(f.get('schema')=='actual-root-V8-fluid-capture-freshness-failure-v1' and f.get('actualRetainedToolSession')==50767
        and f.get('actualTerminalToolResult',{}).get('exit_code')==1 and f.get('actualRootExitCode')==1
        and f.get('completeFluidResult') is False and f.get('partialHistoryNotAdmitted') is True and f.get('meshQualificationRemainsComplete') is True,'Actual50767 failure remains incomplete')
    require(owner.get('success') is False and owner.get('normalNativeClosurePassed') is True and owner.get('actualLauncherExitCode')==0
        and owner.get('actualRetainedPopenWaitReturned') is True and owner.get('ownershipReleased') is True
        and owner.get('allFreshHostSolversConfirmedAbsent') is True and owner.get('processorCount')==16,'Actual failed fluid owner outcome/normal closure0 required')
    rows=[json.loads(line) for line in PARTIAL_HISTORY.read_text(encoding='utf-8').splitlines() if line.strip()]
    require([x['step'] for x in rows]==list(range(5)) and rows[-1]['timeS']==.0004
        and all(x['strictResidualAndMarkerPassed'] is False and x['actualResidual']['lastResidualRow']['residuals']['continuity']>1e-5 for x in rows[1:]),
        'Retain exactly four returned continuity/strict misses as unadmitted partial provenance')
    require(diagnosis.get('all32IdsChangedOnRename') is True and diagnosis.get('currentFreshArchiveIdSetIntersection')==0
        and diagnosis.get('originalExactRequestTimestampGateRetrospectivelyCertified') is False,'Preserve actual rename diagnosis without retroactive freshness')
    return f


def verify_ready():
    pc8.verify_ready();ready=read(READY)
    require(ready.get('schema')=='q7-held-file-freshness-source-readiness-v9' and ready.get('sourceFixtureChecksPassed') is True
        and ready.get('actualOwnedTempWindowsHandleChecksPassed') is True and ready.get('engineLaunched') is False,'Frozen reviewed V9 with real owned-Temp handle evidence required')
    for b in ready['sourceBindings']+ready['immutableDependencies']:require(binding(b['path'])==b,'V9 source/dependency changed')
    validate_prior_failure();return ready


def pre_admission(a,driver,schema):
    verify_ready()
    for key,path in (('captureFreshnessSourceReadiness',READY),('priorV8FluidFreshnessFailure',FAILURE),('priorV8FailedFluidOwner',FAILED_OWNER),
            ('priorV8PartialFluidHistory',PARTIAL_HISTORY),('actualV8FreshnessDiagnosis',DIAGNOSIS),('independentV8FreshnessFailureAssessment',ASSESSMENT)):
        require(a.get(key)==binding(path),'Exact V9 source/failed50767 provenance required: '+key)
    review=verified(a['captureFreshnessIndependentReview'])
    require(review.get('schema')=='q7-held-file-freshness-source-review-v9' and review.get('passed') is True
        and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False,'Independent V9 source/native-Temp review required')
    require(all(a.get(key) is True for key in ('reuseQualifiedV8PreparationOnly','historicalPreMoveIDsNotStableObjectIDs','heldReadOnlyObjectIdentityRequired',
        'all32CapturePathsAbsentBeforeUDFRequired','fullOriginalGeometryAndResidualGatesRetained','failedFourStepsAreNotNumericalControl'))
        and a.get('captureCompilerOrMesherExecutedNow') is False,'Held current-object semantics; no old partial numerical control or new mesh/compile admitted')
    return pc8.pre_admission(a,driver,schema)
