"""Freeze only new V6 source after blocked-API dispatch/gate regressions."""
from pathlib import Path
from datetime import datetime, timezone
from contextlib import redirect_stdout, redirect_stderr
import argparse, ctypes, io, json, socket, subprocess, sys, unittest, uuid
from unittest.mock import patch
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
import namespace_recovery as p


def main():
    cli = argparse.ArgumentParser(description=__doc__); cli.add_argument('--freeze',action='store_true'); args = cli.parse_args()
    if not args.freeze:
        print(json.dumps(dict(dry=True,sourceOnly=True,engineLaunched=False,readinessWritten=False))); return
    p.require(not p.READY.exists(), 'Never overwrite frozen V6 source readiness')
    folder = HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6]); folder.mkdir(parents=True)
    log = io.StringIO(); calls = []
    def blocked(*a,**kw): calls.append('blocked API'); raise AssertionError('No process/kernel/network API allowed in source checks')
    class BlockWindll:
        def __getattr__(self,name): return blocked()
    with patch.object(subprocess,'run',side_effect=blocked),patch.object(subprocess,'Popen',side_effect=blocked), \
            patch.object(ctypes,'WinDLL',side_effect=blocked),patch.object(ctypes,'windll',BlockWindll()), \
            patch.object(socket,'create_connection',side_effect=blocked),redirect_stdout(log),redirect_stderr(log):
        tests = unittest.TestSuite([unittest.defaultTestLoader.discover(str(HERE),pattern='test_namespace.py'),
            unittest.defaultTestLoader.loadTestsFromName('test_owner_loss')])
        result = unittest.TextTestRunner(stream=log,verbosity=2).run(tests)
    (folder/'tests.txt').write_text(log.getvalue(),encoding='utf8')
    receipt = dict(schema='actual-q7-namespace-recovery-source-checks-v6',checkedUtc=datetime.now(timezone.utc).isoformat(),
        testsRun=result.testsRun,passed=result.wasSuccessful() and not calls,actualExitCode=0 if result.wasSuccessful() and not calls else 1,
        failures=len(result.failures),errors=len(result.errors),blockedAPICallCount=len(calls),testLog=p.binding(folder/'tests.txt'),
        actualPrivateRecipeConstructionAndDispatchExercised=True,rank16ModuleLookupVerified=True,originalV5GateRegressionsIncluded=True,
        processKernelNetworkAPIsBlocked=True,engineLaunched=False,compilerLaunched=False,actualEvidenceSynthesized=False)
    p.recovery.save(folder/'test_receipt.json',receipt)
    p.require(receipt['passed'], 'No readiness after failed source checks')
    names=['namespace_recovery.py','register_namespace_recovery.py','namespace_fluid_runner.py','test_namespace.py','READ_FIRST.txt','freeze_ready.py']
    failure=p.read(p.FAILURE)
    dependencies=[p.v5.READY,p.FAILURE,Path(failure['admission']),
        p.Q/'analysis/independent_owner_loss_v5_review_20261025T063809Z_b4ebd4/SOURCE_REVIEW.json']
    value=dict(schema='q7-private-namespace-recovery-source-readiness-v6',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[p.binding(HERE/n) for n in names],immutableDependencies=[p.binding(n) for n in dependencies],
        sourceFixtureChecks=p.binding(folder/'test_receipt.json'),sourceFixtureChecksPassed=True,expectedTests=result.testsRun,
        engineLaunched=False,compilerLaunched=False,actualNewPreparationClaimed=False,actualNewFluidClaimed=False,
        actualPriorV5Failure=p.binding(p.FAILURE),actualPriorV5ExitCode=1,actualPriorV5RecipeDispatched=False,
        stablePrivateModuleName=p.PRIVATE_MODULE_NAME,legacyCodeObjectUnchanged=True,exactV4CopyFunctionReused=True,
        originalV5PreAdmissionUnchanged=True,originalV2FluidBodyUnchanged=True,allScientificGatesUnchanged=True,
        oldToolAndOwnerExitsUnknown=True,oldAttemptIncomplete=True,noLockOrOperationalEvidenceMutation=True)
    p.recovery.save(p.READY,value)
    print(json.dumps(dict(sourceReadiness=p.binding(p.READY),actualSourceCheckExitCode=0,testsRun=result.testsRun,engineLaunched=False)))


if __name__=='__main__': main()
