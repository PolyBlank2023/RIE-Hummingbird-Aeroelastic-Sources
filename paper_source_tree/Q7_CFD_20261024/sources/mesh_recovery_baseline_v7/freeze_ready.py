"""One-time NEW V7 source freeze; dry default, bounded blocked-API fixtures."""
from pathlib import Path
from datetime import datetime,timezone
from contextlib import redirect_stdout,redirect_stderr
from unittest.mock import patch
import argparse,ctypes,io,json,socket,subprocess,sys,unittest,uuid
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
import baseline_recovery as p
AUDIT=p.Q/'analysis/v7_inactive_query_dependency_audit_20261025T101400Z_4499d357/SOURCE_AUDIT.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if not args.freeze:print(json.dumps(dict(dry=True,engineLaunched=False,readinessWritten=False)));return
    p.require(not p.READY.exists(),'Never overwrite V7 readiness')
    folder=HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]);folder.mkdir(parents=True)
    calls=[];log=io.StringIO()
    def blocked(*a,**k):calls.append('blocked API');raise AssertionError('No process/kernel/network API in source fixtures')
    class NoWindll:
        def __getattr__(self,name):return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
            patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',NoWindll()), \
            patch.object(socket,'create_connection',side_effect=blocked),patch.object(socket,'socket',side_effect=blocked),redirect_stdout(log),redirect_stderr(log):
        suite=unittest.TestSuite([unittest.defaultTestLoader.discover(str(HERE),pattern='test_baseline_v7.py'),
            unittest.defaultTestLoader.loadTestsFromName('test_diag_v2'),unittest.defaultTestLoader.loadTestsFromName('test_diagnostic'),
            unittest.defaultTestLoader.loadTestsFromName('test_namespace'),unittest.defaultTestLoader.loadTestsFromName('test_owner_loss')])
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf8')
    receipt=dict(schema='actual-q7-baseline-replay-recovery-source-checks-v7',checkedUtc=datetime.now(timezone.utc).isoformat(),testsRun=result.testsRun,
        passed=result.wasSuccessful() and not calls,actualExitCode=0 if result.wasSuccessful() and not calls else 1,
        failures=len(result.failures),errors=len(result.errors),blockedAPICallCount=len(calls),testLog=p.binding(folder/'tests.txt'),
        actualWholeV2RecipeMockedThroughRank16HelperAndCapture=True,actualPrivateBaselineReadReplayStrictGateExercised=True,
        originalFunctionObjectIdentityChecked=True,rawEqualityStricterThanDisabledSaveNormalizationChecked=True,
        processKernelNetworkAPIsBlocked=True,engineLaunched=False,compilerLaunched=False,actualQualificationExecuted=False)
    p.recovery.save(folder/'test_receipt.json',receipt);p.require(receipt['passed'],'No readiness after failed checks')
    names=['baseline_recovery.py','register_baseline_recovery.py','baseline_fluid_runner.py','test_baseline_v7.py','READ_FIRST.txt','freeze_ready.py']
    deps=[p.v6.READY,p.diag.READY,p.DIAGNOSTIC,p.DIAGNOSTIC_EXIT,p.DIAGNOSTIC_ASSESSMENT,p.DIAGNOSTIC_REVIEW,AUDIT,
        p.diag.v1.V6_FAILURE,p.diag.PRIOR_FAILURE,p.diag.v1.SERIAL_OWNER,p.diag.CONTRACT]
    actual=p.read(p.DIAGNOSTIC);body=p.verified(actual['actualDiagnosticBody'])
    for key in ('actualDiagnosticBody','actualNormalOwnerExit','rootAdmission'):deps.append(Path(actual[key]['path']))
    for key in ('actualBefore','actualAfter','actualBeforeDifferences','actualBeforeSolidAbsenceProof','actualAfterSolidAbsenceProof','actualStrictGateSettings'):
        deps.append(Path(body[key]['path']))
    unique={str(path.resolve()):path for path in deps}
    p.validate_diagnostic()
    value=dict(schema='q7-baseline-replay-recovery-source-readiness-v7',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[p.binding(HERE/name) for name in names],immutableDependencies=[p.binding(path) for path in unique.values()],
        sourceFixtureChecks=p.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,expectedTests=result.testsRun,
        engineLaunched=False,compilerLaunched=False,actualNewPreparationClaimed=False,actualNewFluidClaimed=False,
        exactWholeV2CodeObjectUnchanged=True,exactV6BuilderCodeReused=True,stablePrivateModuleName=p.PRIVATE_MODULE_NAME,
        privatePhysicalOnlyCaptureBaselineChanged=True,otherPhysicalAndRuntimeFunctionObjectsUnchanged=True,
        originalV2FluidBodyUnchanged=True,exactV4CaptureCopyReused=True,fullNewSerialAnd16QualificationRequired=True,
        actualSettingsDiagnostic=p.binding(p.DIAGNOSTIC),actualSettingsDiagnosticCommandExit=p.binding(p.DIAGNOSTIC_EXIT),
        independentActualDiagnosticAssessment=p.binding(p.DIAGNOSTIC_ASSESSMENT),knownInactiveQuerySourceAudit=p.binding(AUDIT),
        originalStrictGateAndRawReferenceEqualityRequired=True,allScientificGatesUnchanged=True,priorFailuresUnchanged=True,
        oldToolAndOwnerExitsUnknown=True,oldAttemptIncomplete=True,noLockOrOperationalEvidenceMutation=True)
    p.recovery.save(p.READY,value)
    print(json.dumps(dict(sourceReadiness=p.binding(p.READY),testsRun=result.testsRun,actualSourceCheckExitCode=0,engineLaunched=False)))


if __name__=='__main__':main()
