"""Explicit real Windows tests ONLY on NEW owned TEST_ONLY D: files; dry default."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,ctypes,hashlib,json,shutil,sys,time,uuid
sys.dont_write_bytecode=True
import fresh_capture as f


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--test-owned-temp',action='store_true');args=parser.parse_args()
    if not args.test_owned_temp:
        print(json.dumps(dict(dry=True,nativeFileHandleOpened=False,engineLaunched=False,temporaryFileWritten=False)));return
    base=(f.Q/'analysis').resolve();root=(base/('TEST_ONLY_v9_native_handles_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8])).resolve()
    f.require(root.parent==base and root.name.startswith('TEST_ONLY_v9_native_handles_') and not root.exists(),'Confined new TEST_ONLY analysis directory required')
    evidence=f.HERE/'evidence'/('actual_owned_temp_handles_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);evidence.mkdir(parents=True)
    def confined(path):
        path=Path(path).resolve();f.require(path.is_relative_to(root) and path!=root,'Native Temp test path escaped owned directory');return path
    runtime=root/'TEST_ONLY_runtime';archive=root/'TEST_ONLY_preserved';held=[];backend=None;records=[];denials=[];errors=[];after=[]
    root.mkdir();runtime.mkdir();archive.mkdir()
    try:
        before={};sources=[]
        for index in range(32):
            source=confined(runtime/f'TEST_ONLY_{index:02d}.csv');source.write_bytes(('TEST_ONLY_DATA_'+str(index)+'\n').encode());before[source.name]=dict(binding=f.binding(source),preMoveId=source.stat().st_ino);sources.append(source)
        for source in sources:source.rename(confined(archive/source.name))
        f.require(not any(source.exists() for source in sources),'Every original test source must be absent after preservation')
        backend=f.Win32ReadBackend();archives={}
        for source in sources:
            target=confined(archive/source.name);h=f.HeldReadFile(target,backend);held.append(h);archives[source.name]=h
            f.require(h.initial_hash==before[source.name]['binding']['sha256'],'TEST_ONLY archive bytes changed')
            records.append(dict(name=source.name,preMoveId=before[source.name]['preMoveId'],postMoveHeldIdentity=h.initial,sha256=h.initial_hash))
        requested=time.time_ns();f.require(not any(source.exists() for source in sources),'All32 TEST_ONLY source paths absent immediately before fixture generation')
        for source in sources:source.write_bytes(('TEST_ONLY_DATA_'+str(sources.index(source))+'\n').encode())
        fresh={}
        for source in sources:
            h=f.HeldReadFile(confined(source),backend);held.append(h);fresh[source.name]=h
            f.require(h.key not in {x.key for x in archives.values()},'TEST_ONLY fresh object aliases a held archive')
            f.require(h.initial['lastWriteNs']>=requested-2000000000,'Original two-second write tolerance failed on TEST_ONLY files')
        akeys={h.key for h in archives.values()};fkeys={h.key for h in fresh.values()}
        f.require(len(akeys)==len(fkeys)==32 and not (akeys&fkeys),'All64 TEST_ONLY live objects must have distinct current identities')
        target=confined(archive/sources[0].name);same_dir=confined(archive/'TEST_ONLY_RENAMED_WHILE_HELD.csv')
        def denied(name,operation):
            caught=None
            try:operation()
            except OSError as error:caught=error
            f.require(caught is not None,'Conflicting TEST_ONLY '+name+' unexpectedly succeeded')
            denials.append(dict(operation=name,type=type(caught).__name__,winerror=getattr(caught,'winerror',None)))
        denied('write_bytes',lambda:target.write_bytes(b'TEST_ONLY_CONFLICTING_WRITE'))
        denied('delete',lambda:target.unlink())
        denied('rename',lambda:target.rename(same_dir))
        def conflicting_open(access):
            api=backend.api;handle=api.CreateFileW(str(target),access,0x7,None,3,0x80,None)
            if handle in (None,ctypes.c_void_p(-1).value):raise ctypes.WinError(ctypes.get_last_error())
            api.CloseHandle(handle);raise AssertionError('Conflicting TEST_ONLY native open unexpectedly succeeded')
        denied('GENERIC_WRITE_open',lambda:conflicting_open(0x40000000))
        denied('DELETE_access_open',lambda:conflicting_open(0x00010000))
        for h in held:h.unchanged()
        f.require(not same_dir.exists(),'Denied rename created an unexpected test target')
        for source in sources:
            a=archives[source.name];n=fresh[source.name]
            records[sources.index(source)].update(freshHeldIdentity=n.initial,freshSha256=n.initial_hash,historicalSameNamePreIdReused=n.initial['fileIndex']==before[source.name]['preMoveId'])
    except BaseException as error:
        errors.append(dict(type=type(error).__name__,message=str(error)))
    finally:
        for h in reversed(held):
            try:h.close()
            except BaseException as error:errors.append(dict(type=type(error).__name__,message=str(error)))
    if not errors:
        try:
            target=confined(archive/sources[0].name);target.write_bytes(b'TEST_ONLY_AFTER_RELEASE_WRITE');after.append('write_after_release')
            renamed=confined(archive/'TEST_ONLY_AFTER_RELEASE_RENAME.csv');target.rename(renamed);after.append('rename_after_release')
            renamed.unlink();after.append('delete_after_release')
            f.require(backend.open_count==backend.close_count==64,'All actual64 TEST_ONLY read-only handles must close')
        except BaseException as error:errors.append(dict(type=type(error).__name__,message=str(error)))
    cleanup_verified=False
    try:
        f.require(root.resolve().parent==base and root.name.startswith('TEST_ONLY_v9_native_handles_'),'Re-verified cleanup confinement required')
        for path in root.rglob('*'):
            f.require(path.resolve().is_relative_to(root) and not path.is_symlink()
                and not (path.stat(follow_symlinks=False).st_file_attributes&0x400),'No cleanup target may be reparse/outside owned TEST_ONLY directory')
        cleanup_verified=True;shutil.rmtree(root)
    except BaseException as error:errors.append(dict(type=type(error).__name__,message=str(error)))
    value=dict(schema='actual-v9-owned-temp-windows-handle-lifecycle-checks-v1',source=f.binding(__file__),backendSource=f.binding(f.__file__),
        createdUtc=datetime.now(timezone.utc).isoformat(),TEST_ONLY=True,ownedTemporaryRoot=str(root),realRunRuntimeOrProtectedPathAccessed=False,
        all64CurrentIdentityAndShareTestsPassed=not errors,actualExitCode=0 if not errors else 1,actualDeniedOperations=denials,afterReleaseOperations=after,
        actualOpenCount=backend.open_count if backend else 0,actualCloseCount=backend.close_count if backend else 0,actualObjectObservations=records,
        cleanupResolvedConfinementVerified=cleanup_verified,ownedTemporaryDirectoryRemoved=not root.exists(),errors=errors,
        actualCaptureUDFExecuted=False,engineLaunched=False,processOrVMOrVolumeAuditPerformed=False,currentOwnedFileVolumeInformationQueried=True,scientificResultClaimed=False)
    receipt=evidence/'ACTUAL_OWNED_TEMP_HANDLE_CHECKS.json';receipt.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print(json.dumps(dict(receipt=f.binding(receipt),actualExitCode=value['actualExitCode'],engineLaunched=False)));raise SystemExit(value['actualExitCode'])


if __name__=='__main__':main()
