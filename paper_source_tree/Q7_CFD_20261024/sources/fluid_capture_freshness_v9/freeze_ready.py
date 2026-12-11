"""Freeze NEW V9 only after blocked CPU checks and matching real owned-Temp evidence."""
from pathlib import Path
from datetime import datetime,timezone
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch
import argparse,ctypes,io,json,socket,subprocess,sys,unittest,uuid
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
import fresh_capture as f


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--freeze',action='store_true');parser.add_argument('--native-receipt',type=Path);args=parser.parse_args()
    if not args.freeze:print(json.dumps(dict(dry=True,engineLaunched=False,nativeFileHandleOpened=False,readinessWritten=False)));return
    f.require(not f.READY.exists() and args.native_receipt is not None,'New readiness and exact real owned-Temp receipt required')
    native=f.read(args.native_receipt)
    f.require(native.get('schema')=='actual-v9-owned-temp-windows-handle-lifecycle-checks-v1' and native.get('all64CurrentIdentityAndShareTestsPassed') is True
        and native.get('actualExitCode')==0 and native.get('source')==f.binding(HERE/'check_owned_temp_handles.py') and native.get('backendSource')==f.binding(f.__file__)
        and native.get('actualOpenCount')==native.get('actualCloseCount')==64 and native.get('realRunRuntimeOrProtectedPathAccessed') is False
        and native.get('cleanupResolvedConfinementVerified') is True and native.get('ownedTemporaryDirectoryRemoved') is True
        and native.get('engineLaunched') is False and native.get('actualCaptureUDFExecuted') is False,'Exact FINAL-source real owned-Temp handle evidence required')
    f.require({x['operation'] for x in native['actualDeniedOperations']}=={'write_bytes','delete','rename','GENERIC_WRITE_open','DELETE_access_open'}
        and native['afterReleaseOperations']==['write_after_release','rename_after_release','delete_after_release'],'Actual sharing lifecycle assertions required')
    folder=HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True)
    log=io.StringIO();calls=[]
    def blocked(*a,**kw):calls.append('blocked API');raise AssertionError('No native/process/socket API in blocked CPU suite')
    class NoWindll:
        def __getattr__(self,name):return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
            patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',NoWindll()), \
            patch.object(socket,'socket',side_effect=blocked),patch.object(socket,'create_connection',side_effect=blocked),redirect_stdout(log),redirect_stderr(log):
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.discover(str(HERE),pattern='test_freshness.py'))
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf8')
    receipt=dict(schema='actual-v9-blocked-cpu-source-checks-v1',checkedUtc=datetime.now(timezone.utc).isoformat(),testsRun=result.testsRun,
        passed=result.wasSuccessful() and not calls,actualExitCode=0 if result.wasSuccessful() and not calls else 1,
        failures=len(result.failures),errors=len(result.errors),blockedAPICallCount=len(calls),testLog=f.binding(folder/'tests.txt'),
        exactOriginalScientificASTVerified=True,exactOriginalExecuteFluidCodeVerified=True,simulatedHistoricalPreIdReuseExercised=True,
        failureCleanupAndAllPriorAdmissionGuardsChecked=True,engineLaunched=False,nativeFileHandleOpened=False)
    f.recovery.save(folder/'test_receipt.json',receipt);f.require(receipt['passed'],'No readiness after failed CPU checks')
    names=['fresh_capture.py','freshness_fluid_runner.py','check_owned_temp_handles.py','test_freshness.py','READ_FIRST.txt','V9READ_FIRST.txt','ROOT_COMMANDS.txt','freeze_ready.py']
    deps=[f.pc8.READY,f.FAILURE,f.FAILED_OWNER,f.PARTIAL_HISTORY,f.DIAGNOSIS,f.ASSESSMENT,f.DESIGN,args.native_receipt,
        f.Q/'analysis/independent_routes_v8_review_20261025T105327Z_5f6e3778/SOURCE_REVIEW.json',
        f.Q/'analysis/independent_actual_v8_qualification_20261025_v1/ACTUAL_QUALIFICATION_ASSESSMENT.json']
    f.validate_prior_failure()
    value=dict(schema='q7-held-file-freshness-source-readiness-v9',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[f.binding(HERE/name) for name in names],immutableDependencies=[f.binding(path) for path in deps],
        sourceFixtureChecks=f.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,expectedTests=result.testsRun,
        actualOwnedTempWindowsHandleChecks=f.binding(args.native_receipt),actualOwnedTempWindowsHandleChecksPassed=True,
        originalScientificCaptureASTUnchangedAfterExplicitFreshnessDeltaReversal=True,originalExecuteFluidCodeObjectReused=True,
        privateRunnerOnlyCaptureGeometryOverridden=True,captureFreshnessPrimitiveExplicitlyChanged=True,historicalPreMoveIdsRecordedAsHistoryOnly=True,
        heldCurrentArchiveAndFreshObjectsRequired=True,originalTimestampCompleteMembershipAnd1e12GatesRetained=True,
        allOriginalPhysicsResidualResourceOwnershipGatesRetained=True,qualifiedV8MeshReusedWithoutSerialRepeat=True,
        prior50767Exit1OwnerFailureAndFourContinuityMissesPreserved=True,partialHistoryAdmittedAsControl=False,
        engineLaunched=False,actualFluidRetryExecuted=False,newCompilerOrMesherExecuted=False,oldHistoricalClosureClaimed=False,
        overallCFDGoalComplete=False,physicalAccuracyQualified=False)
    f.recovery.save(f.READY,value);print(json.dumps(dict(sourceReadiness=f.binding(f.READY),testsRun=result.testsRun,actualSourceCheckExitCode=0,engineLaunched=False)))


if __name__=='__main__':main()
