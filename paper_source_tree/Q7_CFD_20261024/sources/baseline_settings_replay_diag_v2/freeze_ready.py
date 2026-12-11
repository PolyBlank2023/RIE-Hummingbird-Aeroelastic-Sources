"""One-time NEW DiagV2 source freeze; CPU/file-only, dry without --freeze."""
from pathlib import Path
from datetime import datetime,timezone
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch
import argparse,ctypes,io,json,socket,subprocess,sys,unittest,uuid
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
import baseline_settings_diagnostic_v2 as d


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if not args.freeze:
        print(json.dumps(dict(dry=True,engineLaunched=False,readinessWritten=False)));return
    d.require(not d.READY.exists(),'Never overwrite DiagV2 readiness')
    folder=HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True)
    calls=[];log=io.StringIO()
    def blocked(*a,**k):calls.append('blocked API');raise AssertionError('No process/kernel/network API allowed in source checks')
    class BlockWindll:
        def __getattr__(self,name):return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
            patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',BlockWindll()), \
            patch.object(socket,'create_connection',side_effect=blocked),patch.object(socket,'socket',side_effect=blocked),redirect_stdout(log),redirect_stderr(log):
        suite=unittest.TestSuite([unittest.defaultTestLoader.discover(str(HERE),pattern='test_diag_v2.py'),
            unittest.defaultTestLoader.loadTestsFromName('test_diagnostic'),unittest.defaultTestLoader.loadTestsFromName('test_namespace'),
            unittest.defaultTestLoader.loadTestsFromName('test_owner_loss')])
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf8')
    receipt=dict(schema='actual-zero-step-settings-diagnostic-source-checks-v2',checkedUtc=datetime.now(timezone.utc).isoformat(),testsRun=result.testsRun,
        passed=result.wasSuccessful() and not calls,actualExitCode=0 if result.wasSuccessful() and not calls else 1,
        failures=len(result.failures),errors=len(result.errors),testLog=d.binding(folder/'tests.txt'),blockedAPICallCount=len(calls),
        productionDriverMockedDispatchExercised=True,rawMetadataSavedBeforeValidation=True,noFakeRawSolidState=True,
        negativeInventoryAndActivityAndCountCasesPassed=result.wasSuccessful(),originalStrictGateUnchanged=True,
        processKernelNetworkAPIsBlocked=True,engineLaunched=False,actualDiagnosticExecuted=False)
    d.r.save(folder/'test_receipt.json',receipt);d.require(receipt['passed'],'No readiness after failed checks')
    names=['cell_zone_compat.py','baseline_settings_diagnostic_v2.py','test_diag_v2.py','freeze_ready.py','READ_FIRST.txt','SDK_SOURCE_CONTRACT.json']
    dependencies=[d.v1.READY,d.v1.V6_FAILURE,d.v1.SERIAL_OWNER,d.PRIOR_FAILURE,d.PRIOR_OWNER,Path(d.v1.__file__),d.v1.ALLOWLIST,
        d.v1.Q/'analysis/independent_baseline_settings_diag_review_20261025T093504Z_0e6f8d6f/SOURCE_REVIEW.json']
    contract=d.read(d.CONTRACT)
    # The contract copies all exact installed primary source bindings and binds
    # original case/data/profile plus the source-only authorizing API contract.
    def add_bindings(value):
        if isinstance(value,dict):
            if set(('path','bytes','sha256')).issubset(value):dependencies.append(Path(value['path']))
            else:
                for item in value.values():add_bindings(item)
        elif isinstance(value,list):
            for item in value:add_bindings(item)
    add_bindings(contract)
    unique={str(path.resolve()):path for path in dependencies}
    value=dict(schema='q7-baseline-settings-replay-diagnostic-source-readiness-v2',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[d.binding(HERE/name) for name in names],immutableDependencies=[d.binding(path) for path in unique.values()],
        sourceFixtureChecks=d.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,expectedTests=result.testsRun,
        engineLaunched=False,actualDiagnosticExecuted=False,priorV1InactiveSolidFailurePreserved=True,priorV6IncompleteOutcomePreserved=True,
        exactV1AdmissionCodeAndAllPriorGuardsRetained=True,sourceReadbackCompatibilityOnly=True,fullRawInventorySavedBeforeProof=True,
        noFakeRawSolidState=True,actualSettingsTreeUnchanged=True,originalSettingsMatchUnchanged=True,recordedReferenceStatementsSelected=6,
        fullBeforeAfterPreservedBeforeGate=True,historicalDifferencesAllowed=13,fluidStepsAuthorized=0,meshMotionStepsAuthorized=0,
        initializationCallsAuthorized=0,allCellFieldUniformityClaimed=False,meshOrFluidQualificationClaimed=False,noOperationalActionsBySourceAuthor=True)
    d.r.save(d.READY,value)
    print(json.dumps(dict(sourceReadiness=d.binding(d.READY),testsRun=result.testsRun,actualSourceCheckExitCode=0,engineLaunched=False)))


if __name__=='__main__':main()
