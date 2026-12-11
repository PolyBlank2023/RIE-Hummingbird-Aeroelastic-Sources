"""Use spare capacity for two trailing cases, preserving the original batch.

Each real child has a fresh native owner and a retained Popen. The original
batch later waits/reuses its one recording via the per-case decision guard.
No running process is suspended, terminated, reattached or restarted.
"""
from pathlib import Path
from pathlib import Path
import json,os,subprocess,time,traceback
from owned_fluent import ROOT,ANSYS,bind,save,utc
from parallel_capacity import identity,read,byte_lock,case_lock,decision_path,reserve_external

PY=ANSYS/'commonfiles/CPython/3_10/winx64/Release/python/python.exe'
CASES=['r080_f30','r080_f25']
LOG=ROOT/'logs/resource_boost'

def main():
    LOG.mkdir(exist_ok=True)
    own=identity(os.getpid());assert own and own['live']
    owner_path=ROOT/'resource_boost_owner.json';assert not owner_path.exists()
    original=ROOT/'.remaining_grid_owner.json'
    state=dict(schema='fresh-extra-case-coordinator-v1',createdUtc=utc(),coordinator=own,source=bind(__file__),originalBatchOwner=read(original),requestedCases=CASES,maximumActuallyLiveCFDCases=4,ranksPerCFDCase=4,normalMemoryAdmissionFloorsUnchanged=True,existingCFDStoppedOrRestarted=False)
    save(owner_path,state)
    claims={};active={};finished=[];failed=[];preparing=None
    for case in CASES:
        m=ROOT/'motion'/case;verify=read(m/'readback_verification.json')
        assert verify['verificationPassed']and verify['fullCompressedRawHashVerifiedDuringExtraction']
        assert verify['manifest']['sha256']==bind(m/'export_manifest.json')['sha256']
        assert (m/'initial_mesh.json').exists(),'Prepared R80 T0 mesh required'
        claim=reserve_external(case,own)
        if claim:claims[case]=claim
    print(json.dumps(dict(event='trailing_cases_reserved',cases=list(claims),maximumLiveCFDCases=4)),flush=True)
    try:
        for case,d in claims.items():
            motion=ROOT/'motion'/case
            if not(motion/'compiled_motion.json').exists():
                cmd=[str(PY),'-B',str(ROOT/'sources/build_case_motion.py'),case,'--external-claim-token',d['token']]
                a=LOG/(case+'_compile.stdout.log');b=LOG/(case+'_compile.stderr.log')
                with a.open('xb')as out,b.open('xb')as err:
                    p=subprocess.Popen(cmd,stdout=out,stderr=err,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW);preparing=p;code=p.wait();preparing=None
                save(LOG/(case+'_compile_execution.json'),dict(command=cmd,actualExitCode=code,completedUtc=utc(),stdout=bind(a),stderr=bind(b)))
                if code:
                    with byte_lock(case_lock(case)):
                        current=read(decision_path(case));current.update(phase='preparation_failed',actualCompileExitCode=code);save(decision_path(case),current)
                    failed.append(case);continue
            command=[str(PY),'-B',str(ROOT/'sources/run_case.py'),case,'--external-claim-token',d['token']]
            stdout=(LOG/(case+'_flow.stdout.log')).open('xb');stderr=(LOG/(case+'_flow.stderr.log')).open('xb')
            # The child cannot pass dispatch before its exact identity is stored.
            with byte_lock(case_lock(case)):
                p=subprocess.Popen(command,stdout=stdout,stderr=stderr,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
                active[case]=(p,stdout,stderr,command,None)
                driver=identity(p.pid);assert driver and driver['live']
                active[case]=(p,stdout,stderr,command,driver)
                current=read(decision_path(case));assert current['token']==d['token']
                current.update(phase='driver-started',driver=driver,command=command,actualDriverStartedUtc=utc());save(decision_path(case),current)
            active[case]=(p,stdout,stderr,command,driver)
            print(json.dumps(dict(event='extra_driver_started',case=case,actualDriverPid=p.pid,admission='OS-locked maximum4 and unchanged12GiB physical/10GiB commit prelaunch floors')),flush=True)
        while active:
            for case,item in list(active.items()):
                p,out,err,command,driver=item
                if p.poll()is None:continue
                code=p.wait();out.close();err.close()
                receipt=dict(case=case,claimToken=claims[case]['token'],command=command,driver=driver,actualExitCode=code,completedUtc=utc(),actualRetainedPopenWaitReturned=True)
                if code==0:
                    loc=read(ROOT/'analysis'/(case+'_latest.json'));result=Path(loc['output']);owner=read(result/'owner.json')
                    assert owner['parentPid']==driver['pid']and owner['label']==case
                    assert owner['ownershipReleased']and owner['actualLauncherExitCode']==0 and owner.get('sdkExitReturned')is True and 'ownedTreeStopExitCode'not in owner
                    receipt.update(output=str(result),summary=bind(result/'summary.json'),owner=bind(result/'owner.json'))
                with byte_lock(case_lock(case)):
                    current=read(decision_path(case));current.update(phase='completed'if code==0 else'failed',actualDriverExitCode=code,actualCompletedUtc=utc());save(decision_path(case),current)
                    receipt['claim']=bind(decision_path(case))
                    save(LOG/(case+'_actual_flow_execution.json'),receipt)
                (finished if code==0 else failed).append(case);del active[case]
                print(json.dumps(dict(event='extra_actual_driver_returned',case=case,actualExitCode=code)),flush=True)
            save(ROOT/'resource_boost_status.json',dict(updatedUtc=utc(),claimedCases=list(claims),activeExtraDrivers=list(active),completed=finished,failed=failed,maximumActuallyLiveCFDCases=4,noExistingCFDInterrupted=True))
            if active:time.sleep(5)
        state.update(completedUtc=utc(),completedCases=finished,failedCases=failed,actualAllChildrenReaped=True)
        save(ROOT/'resource_boost_returned.json',state)
        return 0 if not failed else 2
    except BaseException as e:
        # Reap every already-created child before any fallible recovery I/O.
        if preparing is not None:preparing.wait()
        for item in list(active.values()):item[0].wait()
        attention=dict(failedUtc=utc(),error=str(e),traceback=traceback.format_exc(),retainedChildren=[dict(case=k,pid=v[0].pid)for k,v in active.items()],existingRecordingsPreserved=True,waitingForAllActualChildrenBeforeExit=True)
        try:save(ROOT/'resource_boost_attention.json',attention)
        except Exception as logging_error:print('Recovery logging failed after all actual children were reaped: '+str(logging_error),flush=True)
        if preparing is not None:
            attention['actualPreparingChildExitCode']=preparing.wait()
        # Keep this retained job alive until every real child exits. Never let
        # an orchestration error trigger job cleanup on a healthy CFD child.
        for case,item in list(active.items()):
            p,out,err,command,driver=item;code=p.wait();out.close();err.close()
            receipt=dict(case=case,claimToken=claims[case]['token'],command=command,driver=driver,actualExitCode=code,completedUtc=utc(),actualRetainedPopenWaitReturned=True,coordinatorRecoveryAfterError=True)
            local_error=None
            if code==0:
                try:
                    loc=read(ROOT/'analysis'/(case+'_latest.json'));result=Path(loc['output']);owner=read(result/'owner.json')
                    assert driver and owner['parentPid']==driver['pid']and owner['label']==case
                    assert owner['ownershipReleased']and owner['actualLauncherExitCode']==0 and owner.get('sdkExitReturned')is True and 'ownedTreeStopExitCode'not in owner
                    receipt.update(output=str(result),summary=bind(result/'summary.json'),owner=bind(result/'owner.json'))
                except BaseException as local:
                    local_error=str(local);receipt['verificationError']=local_error
            with byte_lock(case_lock(case)):
                current=read(decision_path(case));current.update(phase='completed'if code==0 and local_error is None else'failed',actualDriverExitCode=code,actualCompletedUtc=utc());save(decision_path(case),current)
                receipt['claim']=bind(decision_path(case));save(LOG/(case+'_actual_flow_execution.json'),receipt)
            del active[case]
        attention.update(allActuallyStartedChildrenReaped=True,completedUtc=utc());save(ROOT/'resource_boost_attention.json',attention)
        raise
    finally:
        # This also runs if any error-reporting/binding write above fails.
        if preparing is not None:preparing.wait()
        for item in list(active.values()):item[0].wait()
if __name__=='__main__':raise SystemExit(main())
