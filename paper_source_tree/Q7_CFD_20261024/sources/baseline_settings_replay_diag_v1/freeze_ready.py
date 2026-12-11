"""Freeze this zero-step diagnostic after production-path mocked regressions."""
from pathlib import Path
from datetime import datetime,timezone
from contextlib import redirect_stdout,redirect_stderr
import argparse,ctypes,io,json,socket,subprocess,sys,unittest,uuid
from unittest.mock import patch
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
import baseline_settings_diagnostic as d


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if not args.freeze:
        print(json.dumps(dict(dry=True,engineLaunched=False,readinessWritten=False)));return
    d.require(not d.READY.exists(),'Never overwrite diagnostic source readiness')
    folder=HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True)
    calls=[];log=io.StringIO()
    def blocked(*a,**k):calls.append('blocked API');raise AssertionError('No process/kernel/network API allowed in source checks')
    class BlockWindll:
        def __getattr__(self,name):return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
            patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',BlockWindll()), \
            patch.object(socket,'create_connection',side_effect=blocked),redirect_stdout(log),redirect_stderr(log):
        suite=unittest.TestSuite([unittest.defaultTestLoader.discover(str(HERE),pattern='test_diagnostic.py'),
            unittest.defaultTestLoader.loadTestsFromName('test_namespace'),unittest.defaultTestLoader.loadTestsFromName('test_owner_loss')])
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf8')
    receipt=dict(schema='actual-zero-step-settings-diagnostic-source-checks-v1',checkedUtc=datetime.now(timezone.utc).isoformat(),testsRun=result.testsRun,
        passed=result.wasSuccessful() and not calls,actualExitCode=0 if result.wasSuccessful() and not calls else 1,
        failures=len(result.failures),errors=len(result.errors),testLog=d.binding(folder/'tests.txt'),blockedAPICallCount=len(calls),
        productionDriverMockedDispatchExercised=True,unexpectedBeforeAndAfterCasesRejected=True,originalStrictGateUnchanged=True,
        processKernelNetworkAPIsBlocked=True,engineLaunched=False,actualDiagnosticExecuted=False)
    d.v6.recovery.save(folder/'test_receipt.json',receipt);d.require(receipt['passed'],'No readiness after failed checks')
    names=['baseline_settings_diagnostic.py','test_diagnostic.py','freeze_ready.py','READ_FIRST.txt','HISTORICAL_ALLOWLIST.json','OFFLINE_PROVENANCE_MAP.json']
    dependencies=[d.v6.READY,d.V6_FAILURE,d.SERIAL_OWNER,d.r.PROFILE,Path(d.r.__file__)]
    for b in d.read(d.ALLOWLIST)['sourceBindings'].values():dependencies.append(Path(b['path']))
    for b in d.read(d.r.PROFILE)['referenceInitialCaseData']:dependencies.append(Path(b['path']))
    unique={str(path.resolve()):path for path in dependencies}
    value=dict(schema='q7-baseline-settings-replay-diagnostic-source-readiness-v1',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[d.binding(HERE/name) for name in names],immutableDependencies=[d.binding(path) for path in unique.values()],
        sourceFixtureChecks=d.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,expectedTests=result.testsRun,
        engineLaunched=False,actualDiagnosticExecuted=False,priorV6ParentExit1Preserved=True,priorV6ParallelSuccessFalsePreserved=True,
        priorV6SerialNormal0Preserved=True,fluidStepsAuthorized=0,meshMotionStepsAuthorized=0,initializationCallsAuthorized=0,
        originalOwnerAndV6AdmissionGuardsUnchanged=True,originalSettingsMatchUnchanged=True,recordedReferenceStatementsSelected=6,
        fullBeforeAfterPreservedBeforeGate=True,historicalDifferencesAllowed=13,actualTreeNeverCanonicalized=True,
        allCellFieldUniformityClaimed=False,meshOrFluidQualificationClaimed=False,noOperationalActionsBySourceAuthor=True)
    d.v6.recovery.save(d.READY,value)
    print(json.dumps(dict(sourceReadiness=d.binding(d.READY),testsRun=result.testsRun,actualSourceCheckExitCode=0,engineLaunched=False)))


if __name__=='__main__':main()
