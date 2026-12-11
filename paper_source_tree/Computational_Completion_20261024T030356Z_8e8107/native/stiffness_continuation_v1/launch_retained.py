"""One retained prefix -> full continuation; full is conditional on actual prefix0."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import traceback
import uuid
from continuation_common import (ROOT, FROZEN, NATIVE_PYTHON, read, bound, write_new,
    utc, require, original, collect_nominal_reference, verify_ready, qualified_remaining_prefix)


def execute_phase(phase, output, evidence, prefix=None):
    command = [str(NATIVE_PYTHON), '-B', str(ROOT / 'run_remaining.py'),
        '--phase', phase, '--campaign-output', str(output), '--launch']
    if prefix is not None:
        # This reads the actual retained supervisor witness, not just worker0.
        qualified_remaining_prefix(prefix)
        command += ['--prefix-campaign', str(prefix)]
    record = dict(schema='retained-effective-stiffness-continuation-supervisor-v1',
        phase=phase, campaign=str(output), startedUtc=utc(), command=command,
        actualRetainedPopenWaitReturned=False, actualExitCode=None,
        supervisorIdentity=original.process_identity(os.getpid()),
        supervisorSourceBinding=bound(__file__))
    write_new(evidence / (phase + '_registration.json'), record)
    environment = dict(os.environ, OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
        OMP_NUM_THREADS='1', NUMBA_NUM_THREADS='8', PYTHONDONTWRITEBYTECODE='1')
    with (evidence / (phase + '_stdout.log')).open('w', encoding='utf-8') as out, \
         (evidence / (phase + '_stderr.log')).open('w', encoding='utf-8') as err:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            env=environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        record['actualPopenPid'] = process.pid
        recording_error = None
        try:
            record['actualPopenIdentity'] = original.process_identity(process.pid)
            write_new(evidence / (phase + '_spawned.json'), record)
        except BaseException as error:
            # A registration error cannot detach an already-launched process.
            recording_error = error
            record['postSpawnRegistrationError'] = dict(type=type(error).__name__, message=str(error))
        while True:
            try:
                actual = process.wait(timeout=50)
                break
            except subprocess.TimeoutExpired:
                pass
    record.update(actualRetainedPopenWaitReturned=True, actualExitCode=actual, endedUtc=utc())
    if (output / 'campaign_owner.json').exists():
        owner = read(output / 'campaign_owner.json')
        record.update(campaignToken=owner['campaignToken'], coordinatorIdentity=owner['coordinatorIdentity'])
    write_new(evidence / (phase + '_actual_exit.json'), record)
    if output.exists():
        write_new(output / 'actual_retained_driver_exit.json', record)
    if recording_error is not None:
        raise recording_error
    return actual


def execute_sequence(evidence, prefix=None, phase='sequence'):
    if phase in ('prefix', 'sequence'):
        prefix = ROOT / 'runs' / ('r_' + uuid.uuid4().hex[:8])
        actual = execute_phase('prefix', prefix, evidence)
        # A failed resource gate cannot launch full, and never repeats nominal.
        if actual != 0 or phase == 'prefix':
            return actual, prefix, None
    require(prefix is not None, 'Full requires an actual closed continuation prefix')
    qualified_remaining_prefix(prefix)
    full = ROOT / 'runs' / ('r_' + uuid.uuid4().hex[:8])
    actual = execute_phase('full', full, evidence, prefix)
    return actual, prefix, full


def sequence_closure(evidence, phase, return_code, error=None):
    witnesses = []
    for name in ('prefix', 'full'):
        p = evidence / (name + '_actual_exit.json')
        if p.exists():
            value = read(p)
            witnesses.append(dict(phase=name, binding=bound(p),
                actualRetainedPopenWaitReturned=value.get('actualRetainedPopenWaitReturned'),
                actualExitCode=value.get('actualExitCode'), campaign=value.get('campaign')))
    spawned = [name for name in ('prefix', 'full') if (evidence / (name + '_spawned.json')).exists()]
    return dict(schema='actual-retained-effective-stiffness-sequence-v1', endedUtc=utc(),
        supervisorIdentity=original.process_identity(os.getpid()), inProcessSupervisorReturnCode=return_code,
        supervisorProcessActualExitStillRequiresExternalWitness=True,
        phase=phase, phaseActualExitWitnesses=witnesses, durablyRegisteredLaunchedPhases=spawned,
        allDurablyRegisteredPhaseProcessesActuallyWaited=all(
            any(row['phase'] == name and row['actualRetainedPopenWaitReturned'] is True for row in witnesses) for name in spawned),
        completedAllRequestedPhases=(error is None and return_code == 0),
        operationalException=error, referencedNominalOnly=True, oldAggregateExitCodePreserved=1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('sequence', 'prefix', 'full'), default='sequence')
    parser.add_argument('--prefix-campaign', type=Path)
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args(argv)
    if args.phase == 'full' and args.prefix_campaign is None:
        parser.error('Full requires --prefix-campaign with actual retained prefix0')
    if args.prefix_campaign and args.phase != 'full':
        parser.error('--prefix-campaign is only valid for full; never launch the same prefix twice')
    if not args.launch:
        print(json.dumps(dict(nativeLaunched=False, phase=args.phase,
            referenceNominalOnly=str(FROZEN / 'runs/s_22c0e442/c_800c2c84'),
            freshVariants=['half', 'double'], numbaThreads=8, maximumWorkers=2,
            fullConditionalOnActualRetainedPrefixExitZero=True,
            commandIfExplicitlyLaunched=[str(NATIVE_PYTHON), '-B', str(Path(__file__).resolve()),
                '--phase', args.phase, *(['--prefix-campaign', str(args.prefix_campaign)] if args.prefix_campaign else []), '--launch']), indent=2))
        return 0
    require(Path(sys.executable).resolve() == NATIVE_PYTHON.resolve(), 'Use the exact pinned Native Python')
    verify_ready()
    evidence = ROOT / 'evidence' / ('supervisor_' + uuid.uuid4().hex[:12])
    evidence.mkdir(parents=True, exist_ok=False)
    actual, prefix, full, error = 1, args.prefix_campaign, None, None
    try:
        actual, prefix, full = execute_sequence(evidence, args.prefix_campaign, args.phase)
    except BaseException as failure:
        error = dict(type=type(failure).__name__, message=str(failure), traceback=traceback.format_exc())
    finally:
        write_new(evidence / 'sequence_actual_exit.json', sequence_closure(evidence, args.phase, actual, error))
    print(json.dumps(dict(actualExitCode=actual, prefix=str(prefix), full=str(full) if full else None, evidence=str(evidence))), flush=True)
    return actual


if __name__ == '__main__':
    raise SystemExit(main())
