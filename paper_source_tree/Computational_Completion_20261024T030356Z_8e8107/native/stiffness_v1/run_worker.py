"""One freshly granted effective-stiffness case; no import-time Native work."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys
import traceback
from study_common import (ROOT, FACTORS, NATIVE_PYTHON, support, operations, read, binding,
    verify_bindings, write_new, utc, process_identity, check_grant, original_row,
    load_backend, baseline_reference)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign-owner', type=Path, required=True)
    parser.add_argument('--worker-token', required=True)
    parser.add_argument('--label', choices=tuple(FACTORS), required=True)
    parser.add_argument('--phase', choices=('prefix', 'full'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args(argv)
    owner, grant = check_grant(args.campaign_owner, args.worker_token, args.label, args.output, args.phase)
    if not args.launch:
        print(json.dumps({'nativeLaunched': False, 'grantVerified': True, 'grant': grant})); return 0
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise ValueError('Use the exact Native Python runtime')
    if owner['numbaThreads'] not in (4, 8):
        raise ValueError('Only explicitly declared4/8 Numba threads are supported')
    if args.label != 'nominal':
        gate = owner['nominalPrefixEvidence']
        verify_bindings({entry['path']: entry for entry in gate.values()})
        assessment = read(gate['assessment']['path'])
        parent = read(gate['actualParentExit']['path'])
        if not (assessment.get('label') == 'nominal' and assessment.get('phase') == 'prefix'
                and assessment.get('actualIntervals') == 32
                and assessment.get('allPhysicalFieldsAndTelemetrySourceEquivalent') is True
                and parent.get('actualRetainedPopenWaitReturned') is True
                and parent.get('actualExitCode') == 0):
            raise ValueError('Actual fresh nominal prefix equivalence/retained exit is missing')
    if args.phase == 'full':
        verify_bindings({owner['prefixEvidence']['path']: owner['prefixEvidence']})
        terminal_binding = owner['prefixEvidence']['actualRetainedDriverExit']
        verify_bindings({terminal_binding['path']: terminal_binding})
        terminal = read(terminal_binding['path'])
        prior = read(owner['prefixEvidence']['path'])
        if not (prior.get('allThreePrefixesActuallyPassed') is True
                and terminal.get('actualRetainedPopenWaitReturned') is True
                and terminal.get('actualExitCode') == 0
                and terminal.get('campaignToken') == prior.get('campaignToken')):
            raise ValueError('All actual pilot gates must pass before full variants')
    claim = {'schema': 'one-use-effective-stiffness-worker-claim-v1', 'campaignToken': owner['campaignToken'],
             'workerToken': args.worker_token, 'label': args.label, 'phase': args.phase,
             'output': str(args.output.resolve()), 'processIdentity': process_identity(os.getpid()), 'createdUtc': utc()}
    write_new(args.campaign_owner.parent / 'worker_claims' / (args.worker_token + '.json'), claim)
    result = {'schema': 'effective-stiffness-worker-result-v1', **claim, 'status': 'failed',
              'actualDriverExitCode': 1, 'ownershipReleased': False, 'nativeLaunched': False,
              'adapterSourceBindings': owner['sourceBindings'], 'stiffnessScaleFactor': FACTORS[args.label]}
    code = 1
    try:
        result['fluentProcessAbsence'] = operations().fluent_absent()
        result['resourceAdmission'] = support().admit(1)
        reference = baseline_reference()
        result['nominalReference'] = reference
        environment = support().fresh_environment(owner['campaignToken'] + '/' + args.worker_token,
                                                  args.output, owner['sourceBindings'])
        for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
            os.environ[key] = '1'; environment[key] = '1'
        os.environ['NUMBA_NUM_THREADS'] = str(owner['numbaThreads'])
        environment['NUMBA_NUM_THREADS'] = str(owner['numbaThreads'])
        result['environmentOverrides'] = environment
        import numba
        result['actualNumbaThreads'] = numba.get_num_threads()
        if result['actualNumbaThreads'] != owner['numbaThreads']:
            raise ValueError('Actual Numba threadpool differs from the declared operational setting')
        backend = load_backend(FACTORS[args.label], owner['sourceBindings'])
        backend.validate_generated_output_paths(args.output)
        verify_bindings(owner['sourceBindings'])
        row = dict(original_row(), originalNanCaseName=original_row()['name'],
                   name='effective_stiffness_' + args.label, control=args.label == 'nominal',
                   stiffnessScaleFactor=FACTORS[args.label],
                   sensitivityScope='One uniform empirical beam-stiffness scalar; all other physics fixed')
        result['nativeLaunched'] = True
        result['nativeResult'] = backend.run(args.output, steps_per_cycle=640, cycles=3,
            interval_limit=32 if args.phase == 'prefix' else None,
            policy_path=support().CPL / 'v3/coupling_policy.json',
            wall_budget_s=3600. if args.phase == 'prefix' else 43200., study_case=row)
        verify_bindings(owner['sourceBindings'])
        from assess_stiffness import assess
        assessment = assess(args.output, reference['path'], args.label, args.phase)
        own = read(args.output / 'worker_ownership.json')
        result['ownershipReleased'] = bool(own.get('nativeClosed')
            and own.get('actualDockerClientExitCode') == 0
            and support().frozen.absent(own['containerName'])['confirmedAbsent'])
        if not result['ownershipReleased']:
            raise RuntimeError('Actual owned Native resource closure is unconfirmed')
        names = ('run_manifest.json', 'resolved_config.json', 'metrics.json', 'history.csv',
                 'accepted_quarters.csv', 'stiffness_assessment.json', 'coupling_residuals_vs_time.csv',
                 'worker_ownership.json', 'raw_outputs/accepted_frames.jsonl.gz')
        result['outputBindings'] = {str(args.output / name): binding(args.output / name) for name in names}
        result.update(status='completed', actualDriverExitCode=0,
                      assessmentPassed=assessment['admitContinuation'])
        code = 0
    except BaseException as error:
        result['failure'] = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
        p = args.output / 'worker_ownership.json'
        if p.exists():
            own = read(p)
            result['ownershipReleased'] = bool(own.get('nativeClosed')
                and own.get('actualDockerClientExitCode') == 0
                and own.get('ownedContainerFinalCheck', {}).get('confirmedAbsent'))
        elif not result['nativeLaunched']:
            result['ownershipReleased'] = True
    finally:
        result['endedUtc'] = utc()
        write_new(args.output / 'worker_result.json', result)
    print(json.dumps({'phase': 'actual_worker_returned', 'label': args.label, 'output': str(args.output),
                      'actualDriverExitCode': code, 'ownershipReleased': result['ownershipReleased']}), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
