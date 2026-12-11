"""Freeze only new V5 source and bounded CPU/file-only test evidence."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, contextlib, io, json, subprocess, sys, unittest, uuid
from unittest.mock import patch
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
import owner_loss_capture as p


def main():
    cli = argparse.ArgumentParser(description=__doc__); cli.add_argument('--freeze', action='store_true'); args = cli.parse_args()
    if not args.freeze:
        print(json.dumps(dict(dry=True, engineLaunched=False, processInspection=False, readinessWritten=False))); return
    p.require(not p.READY.exists(), 'Never overwrite a V5 readiness; preserve and use a new namespace for later changes')
    folder = HERE/'evidence'/('source_checks_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6])
    folder.mkdir(parents=True)
    log = io.StringIO()
    def blocked(*args, **kwargs): raise AssertionError('No process API is permitted in source checks')
    with patch.object(subprocess, 'run', side_effect=blocked), patch.object(subprocess, 'Popen', side_effect=blocked), \
            contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        suite = unittest.defaultTestLoader.discover(str(HERE), pattern='test_owner_loss.py')
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    (folder/'tests.txt').write_text(log.getvalue(), encoding='utf8')
    receipt = dict(schema='actual-q7-owner-loss-source-checks-v5', checkedUtc=datetime.now(timezone.utc).isoformat(),
        testsRun=result.testsRun, actualExitCode=0 if result.wasSuccessful() else 1, passed=result.wasSuccessful(),
        failures=len(result.failures), errors=len(result.errors), testLog=p.binding(folder/'tests.txt'),
        processAPIsBlocked=True, engineLaunched=False, compilerLaunched=False, actualEvidenceSynthesized=False)
    p.recovery.save(folder/'test_receipt.json', receipt)
    p.require(result.wasSuccessful(), 'Source tests failed; no readiness is written')
    sources = ['owner_loss_capture.py', 'register_owner_loss.py', 'owner_loss_fluid_runner.py', 'test_owner_loss.py', 'READ_FIRST.txt', 'freeze_ready.py']
    deps = [p.v4.READY, p.recovery.READY, p.recovery.V2/'SOURCE_READY.json', p.OLD_READINESS, p.FIRST_STOP]
    value = dict(schema='q7-owner-loss-operational-recovery-source-readiness-v5', createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceBindings=[p.binding(HERE/x) for x in sources], immutableDependencies=[p.binding(x) for x in deps],
        sourceFixtureChecks=p.binding(folder/'test_receipt.json'), sourceFixtureChecksPassed=True, expectedTests=result.testsRun,
        engineLaunched=False, compilerLaunched=False, oldClosureClaimed=False, actualNewPreparationClaimed=False, actualNewFluidClaimed=False,
        oldExecutionLossOperationalOnly=True, priorExitCodesUnknown=True, originalAttemptIncomplete=True,
        historicalCaptureCompilerActualExits=[0, 0], historicalIntentionalCaptureRuntimeExitCode=1,
        historicalNormalCaptureRuntimeZeroClaimed=False, originalPrimeParentExitCode=1, originalPrimeServerExitCode=3221225786,
        secondCompilerActionAuthorized=False, noLockMutationCode=True, unchangedV2RecipeCodeObjectReused=True,
        exactV4SerialCopyFunctionReused=True, unchangedV2FluidBodyReused=True, allScientificGatesUnchanged=True)
    p.recovery.save(p.READY, value)
    print(json.dumps(dict(sourceReadiness=p.binding(p.READY), actualSourceTestExitCode=0, testsRun=result.testsRun,
        engineLaunched=False, compilerLaunched=False, actualAdmissionWritten=False)))


if __name__ == '__main__': main()
