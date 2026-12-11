"""One-time NEW V8 source-only freeze; dry unless --freeze."""
from pathlib import Path
from datetime import datetime,timezone
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch
import argparse,ctypes,io,json,socket,subprocess,sys,unittest,uuid
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
import routes_recovery as p


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if not args.freeze:print(json.dumps(dict(dry=True,engineLaunched=False,readinessWritten=False)));return
    p.require(not p.READY.exists(),'Never overwrite V8 source readiness')
    folder=HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True)
    log=io.StringIO();calls=[]
    def blocked(*a,**k):calls.append('blocked API');raise AssertionError('No process/kernel/network API allowed in source checks')
    class NoWindll:
        def __getattr__(self,name):return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
            patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',NoWindll()), \
            patch.object(socket,'socket',side_effect=blocked),patch.object(socket,'create_connection',side_effect=blocked),redirect_stdout(log),redirect_stderr(log):
        suite=unittest.TestSuite([unittest.defaultTestLoader.discover(str(HERE),pattern='test_routes_v8.py'),
            unittest.defaultTestLoader.loadTestsFromName('test_baseline_v7'),unittest.defaultTestLoader.loadTestsFromName('test_diag_v2'),
            unittest.defaultTestLoader.loadTestsFromName('test_diagnostic'),unittest.defaultTestLoader.loadTestsFromName('test_namespace'),
            unittest.defaultTestLoader.loadTestsFromName('test_owner_loss')])
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf8')
    receipt=dict(schema='actual-q7-post-initialization-routes-source-checks-v8',checkedUtc=datetime.now(timezone.utc).isoformat(),testsRun=result.testsRun,
        passed=result.wasSuccessful() and not calls,actualExitCode=0 if result.wasSuccessful() and not calls else 1,
        failures=len(result.failures),errors=len(result.errors),blockedAPICallCount=len(calls),testLog=p.binding(folder/'tests.txt'),
        savedActualRedistributionFixturesUsedReadOnly=True,originalCaptureGeometryFunctionExecutedInTemporaryFixture=True,
        staleFullMembershipRejectedAndFreshFullMembershipAnd1e12Passed=True,finalSaveAndFluidPrivateRuntimeChecked=True,
        autospecOriginalEngineSignaturesUsed=True,processKernelNetworkAPIsBlocked=True,engineLaunched=False,actualQualificationExecuted=False)
    p.recovery.save(folder/'test_receipt.json',receipt);p.require(receipt['passed'],'No readiness after failed source checks')
    names=['routes_recovery.py','register_routes_recovery.py','routes_fluid_runner.py','test_routes_v8.py','READ_FIRST.txt','freeze_ready.py']
    deps=[p.v7.READY,p.FAILURE,p.SERIAL_OWNER,p.PARALLEL_OWNER,p.DIAGNOSIS,p.ASSESSMENT,
        p.Q/'analysis/independent_baseline_v7_review_20261025T102037Z_03b7376e/SOURCE_REVIEW.json']
    p.validate_failure()
    value=dict(schema='q7-post-initialization-routes-source-readiness-v8',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[p.binding(HERE/name) for name in names],immutableDependencies=[p.binding(path) for path in deps],
        sourceFixtureChecks=p.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,expectedTests=result.testsRun,
        engineLaunched=False,compilerLaunched=False,actualNewPreparationClaimed=False,actualNewFluidClaimed=False,
        exactWholeV2CodeObjectUnchanged=True,V7BaselineCaptureFunctionReused=True,originalRuntimePreviewFunctionUnchanged=True,
        originalRuntimeRestoreFunctionObjectInvoked=True,privateRuntimeOverrideNames=['register16','restore_T0','save_T0'],
        privateCopiedBuiltinsExactImportOnly=True,originalGlobalRuntimeModuleUnmodified=True,postSaveFullRouteAndGeometryProofRequired=True,
        bothPrePreviewAndFinalPreparedSavesCovered=True,futureFluidPrivateRuntimeUsed=True,originalV2FluidBodyUnchanged=True,
        allScientificGatesUnchanged=True,priorV7RootExit1AndParallelSuccessFalsePreserved=True,priorV7SerialSuccessNormal0Preserved=True,
        oldToolAndOwnerExitsUnknown=True,oldAttemptIncomplete=True,noLockOrOperationalEvidenceMutation=True)
    p.recovery.save(p.READY,value)
    print(json.dumps(dict(sourceReadiness=p.binding(p.READY),testsRun=result.testsRun,actualSourceCheckExitCode=0,engineLaunched=False)))


if __name__=='__main__':main()
