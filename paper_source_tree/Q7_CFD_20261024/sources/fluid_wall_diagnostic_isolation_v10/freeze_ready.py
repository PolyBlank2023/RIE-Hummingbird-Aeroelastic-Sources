"""Source-only V10 freeze after blocked CPU fixtures and guarded staged defaults."""
from pathlib import Path
from datetime import datetime,timezone
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch
import argparse,ctypes,io,json,socket,subprocess,sys,unittest,uuid
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
import wall_diagnostic_isolation as f
import wall_isolated_fluid_runner as driver


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--freeze',action='store_true');args=p.parse_args()
    if not args.freeze:print(json.dumps(dict(dry=True,readinessWritten=False,engineLaunched=False)));return
    f.require(not f.READY.exists(),'Distinct source readiness already exists; preserve it')
    f.capture9.verify_ready();f.validate_prior_failure()
    folder=HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True)
    names=['wall_diagnostic_isolation.py','wall_isolated_fluid_runner.py','test_wall_isolation.py','README.txt','ROOT_COMMANDS.txt','freeze_ready.py']
    before=[f.binding(HERE/n)for n in names]
    deps=[f.capture9.READY,f.Q/'analysis/independent_v9_source_review_20261025_v1/SOURCE_REVIEW.json',f.FAILURE,f.FAILED_OWNER,f.PARTIAL_HISTORY,f.ASSESSMENT,f.SOURCE_TRACE,
          Path(f.original.__file__),Path(f.ORIGINAL_PHYSICAL.__file__),Path(f.ORIGINAL_WALL.__file__),f.producer8.r.PROFILE,
          HERE/'evidence/initial_cpu_fixture_failure_8df108/test_wall_isolation_INITIAL.py',HERE/'evidence/initial_cpu_fixture_failure_8df108/FAILURE.json']
    dependencies=[f.binding(x)for x in deps]
    log=io.StringIO();calls=[]
    def blocked(*a,**kw):calls.append('blocked operational API');raise AssertionError('Real operational API forbidden in V10 source checks')
    class NoNative:
        def __getattr__(self,name):return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
         patch.object(subprocess,'call',side_effect=blocked),patch.object(subprocess,'check_call',side_effect=blocked),patch.object(subprocess,'check_output',side_effect=blocked), \
         patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',NoNative()),patch.object(ctypes,'CDLL',side_effect=blocked), \
         patch.object(socket,'socket',side_effect=blocked),patch.object(socket,'create_connection',side_effect=blocked),patch.object(socket,'gethostname',side_effect=blocked), \
         redirect_stdout(log),redirect_stderr(log):
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.discover(str(HERE),pattern='test_wall_isolation.py'))
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf-8')
    test=dict(schema='actual-v10-blocked-cpu-source-checks-v1',testsRun=result.testsRun,passed=result.wasSuccessful()and not calls,
        actualExitCode=0 if result.wasSuccessful()and not calls else 1,failures=len(result.failures),errors=len(result.errors),blockedOperationalAPICallCount=len(calls),
        log=f.binding(folder/'tests.txt'),fullOriginal100StepCodeAnd105GuardsAndFiveOmissionsFixture=True,productionOrCandidateRunAccessed=False,
        engineLaunched=False,operationalExecutionPerformed=False)
    f.save(folder/'test_receipt.json',test);f.require(test['passed'],'No readiness after failed CPU fixtures')
    ready=dict(schema='q7-wall-diagnostic-isolation-source-readiness-v10',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=before,immutableDependencies=dependencies,sourceFixtureChecks=f.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,
        originalExecuteFluidCodeDefaultsAndClosureReused=True,privateExecuteFluidGlobalSubstitutions=f.PRIVATE_GLOBAL_SUBSTITUTIONS,
        originalPhysicalSettingsMatchBodyAndExactComparisonFullyExecuted=True,independentReferenceReadbacksNotExactGetterInterception=True,
        optionalNativeWallDiagnosticsOmitted=True,omittedWallAdapterMakesNoScalarAPICalls=True,referenceSnapshotsRequiredBeforeAndAfterOptionalWallAdapter=True,
        exactOriginalReferenceEqualityRetained=True,noReferenceValuesResetOrExclusion=True,originalV9HeldCaptureReused=True,
        qualifiedV8MeshReusedWithoutSerialRepeat=True,failedTwentyStepsAreNotNumericalControl=True,failedFourStepsAreNotNumericalControl=True,
        nativeWallOrYplusResultsProduced=False,wallScalarGettersCauseProven=False,actualFailedReferenceLeafKnown=False,
        engineLaunched=False,actualFluidRetryExecuted=False,newCompilerOrMesherExecuted=False,physicalAccuracyQualified=False,fullCycleAdmitted=False)
    # Validate default dispatch against an equivalent staged source manifest;
    # write final SOURCE_READY only after this no-op gate succeeds as well.
    staged=folder/'SOURCE_READY_CANDIDATE.json';f.save(staged,ready);real_ready=f.READY;stdout=io.StringIO();calls.clear()
    try:
        f.READY=staged
        with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
             patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',NoNative()),patch.object(socket,'socket',side_effect=blocked), \
             patch.object(socket,'create_connection',side_effect=blocked),patch.object(socket,'gethostname',side_effect=blocked), \
             patch.object(sys,'argv',[str(HERE/'wall_isolated_fluid_runner.py')]),redirect_stdout(stdout):driver.main()
    finally:f.READY=real_ready
    default=json.loads(stdout.getvalue());f.require(default.get('engineLaunched')is False and default.get('nativeFileHandleOpened')is False
        and default.get('optionalScalarAPICalled')is False and not calls,'Guarded default must remain source-only')
    f.save(folder/'guarded_default.json',dict(schema='actual-v10-guarded-staged-default-v1',passed=True,result=default,
        equivalentStagedSourceManifest=f.binding(staged),blockedOperationalAPICallCount=len(calls),engineLaunched=False,actualFluidRetryExecuted=False))
    f.require(before==[f.binding(HERE/n)for n in names] and dependencies==[f.binding(x)for x in deps],'Source/dependencies changed during freeze')
    ready['actualGuardedDefault']=f.binding(folder/'guarded_default.json');ready['guardedDefaultPassedBeforeFinalReadiness']=True
    f.save(real_ready,ready)
    print(json.dumps(dict(sourceReadiness=f.binding(real_ready),testsRun=result.testsRun,actualExitCode=0,engineLaunched=False,actualFluidRetryExecuted=False)))


if __name__=='__main__':main()
