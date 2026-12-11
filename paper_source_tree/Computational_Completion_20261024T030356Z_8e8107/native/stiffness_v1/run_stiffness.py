"""Dry by default. Prefix: nominal32 first, then two isolated stiffness32 pilots.

Full: explicitly reference the closed qualified prefix campaign, then run only
two fresh1920-interval stiffness variants. The admitted full nominal is reused.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import uuid
from study_common import (ROOT, FACTORS, NATIVE_PYTHON, BUDGET, support, operations,
    read, binding, verify_bindings, write_new, write_atomic, utc, process_identity,
    source_bindings, verify_ready, baseline_reference, original_row, parameter_class)


def bound(path):
    return {'path': str(Path(path).resolve()), **binding(path)}


def closed_child(case, process_code, grant, token, expected_sources=None):
    case = Path(case)
    result = read(case / 'worker_result.json')
    witness = read(case / 'actual_retained_child_exit.json')
    assessment = read(case / 'stiffness_assessment.json')
    if not (process_code == 0 and witness.get('actualRetainedPopenWaitReturned') is True
            and witness.get('actualExitCode') == 0 and witness.get('workerToken') == token
            and result.get('workerToken') == token and result.get('campaignToken') == grant['campaignToken']
            and result.get('status') == 'completed' and result.get('actualDriverExitCode') == 0
            and result.get('nativeLaunched') is True
            and result.get('ownershipReleased') is True and result.get('assessmentPassed') is True
            and assessment.get('phase') == grant['phase'] and assessment.get('label') == grant['label']
            and assessment.get('admitContinuation') is True):
        raise ValueError('Actual retained child/Native assessment gate failed')
    if expected_sources is not None and result.get('adapterSourceBindings') != expected_sources:
        raise ValueError('The worker did not bind the exact parent source envelope')
    required_outputs = ('run_manifest.json', 'resolved_config.json', 'metrics.json', 'history.csv',
        'accepted_quarters.csv', 'stiffness_assessment.json', 'coupling_residuals_vs_time.csv',
        'worker_ownership.json', 'raw_outputs/accepted_frames.jsonl.gz')
    if set(result.get('outputBindings', {})) != {str(case / name) for name in required_outputs}:
        raise ValueError('The closed worker omitted or added a required output binding')
    verify_bindings(result['outputBindings'])
    from assess_stiffness import validate_completion
    expected = 32 if grant['phase'] == 'prefix' else 1920
    validate_completion(case, expected)
    if (assessment.get('actualIntervals'), assessment.get('actualFrames'), assessment.get('actualQuarterRows')) != (expected, expected+1, 4*expected+1):
        raise ValueError('Actual pilot/full counts differ')
    if grant['label'] == 'nominal' and not assessment.get('allPhysicalFieldsAndTelemetrySourceEquivalent'):
        raise ValueError('Fresh nominal is not equivalent to the closed full reference')
    return {'label': grant['label'], 'phase': grant['phase'], 'output': str(case),
            'workerToken': token, 'actualParentExit': bound(case / 'actual_retained_child_exit.json'),
            'assessment': bound(case / 'stiffness_assessment.json'),
            'workerResult': bound(case / 'worker_result.json'), 'referencedOnly': False}


def qualified_prefix(path):
    path = Path(path).resolve()
    if not path.is_relative_to((ROOT / 'runs').resolve()):
        raise ValueError('Prefix evidence must belong to this fresh study')
    receipt = read(path / 'execution_receipt.json')
    terminal = read(path / 'actual_retained_driver_exit.json')
    if not (receipt.get('phase') == 'prefix' and receipt.get('status') == 'completed'
            and receipt.get('actualDriverExitCode') == 0 and receipt.get('ownershipReleased') is True
            and receipt.get('allThreePrefixesActuallyPassed') is True
            and terminal.get('actualRetainedPopenWaitReturned') is True
            and terminal.get('actualExitCode') == 0
            and Path(terminal.get('campaign', '')).resolve() == path
            and terminal.get('campaignToken') == receipt.get('campaignToken')):
        raise ValueError('A genuinely completed prefix campaign is required')
    if set(receipt['completed']) != set(FACTORS) or len(receipt['completed']) != 3:
        raise ValueError('Require the three unique predeclared prefix identities')
    verify_bindings(receipt['sourceBindings'])
    outputs = set()
    for label, item in receipt['completed'].items():
        if item['output'] in outputs:
            raise ValueError('Duplicate pilot recording')
        outputs.add(item['output'])
        for key in ('actualParentExit', 'assessment', 'workerResult'):
            entry = item[key]; verify_bindings({entry['path']: entry})
        grant = receipt['grants'][item['workerToken']]
        closed_child(item['output'], 0, grant, item['workerToken'], receipt['sourceBindings'])
    return receipt, {**bound(path / 'execution_receipt.json'),
                     'actualRetainedDriverExit': bound(path / 'actual_retained_driver_exit.json')}


def private_caches(results):
    for key in ('TEMP', 'TMP', 'NUMBA_CACHE_DIR', 'MPLCONFIGDIR'):
        values = [row['environmentOverrides'].get(key) for row in results]
        if not all(isinstance(x, str) and x for x in values) or len({str(Path(x).resolve()).casefold() for x in values}) != len(values):
            raise ValueError('Worker-private cache proof is missing/colliding: ' + key)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('prefix', 'full'), default='prefix')
    parser.add_argument('--prefix-campaign', type=Path)
    parser.add_argument('--numba-threads', type=int, choices=(4, 8), default=8)
    parser.add_argument('--campaign-output', type=Path, help='Fresh retained-supervisor output; never an existing campaign')
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args(argv)
    if args.phase == 'full' and args.prefix_campaign is None:
        parser.error('Full variants require the actual closed prefix campaign')
    reference = baseline_reference()
    nominal = read(Path(reference['path']) / 'case.json')
    resolved = {label: parameter_class(factor).from_dict(nominal).resolved() for label, factor in FACTORS.items()}
    if resolved['nominal'] != read(Path(reference['path']) / 'resolved_config.json'):
        raise ValueError('Default resolved config is not identical to the admitted nominal')
    ready = verify_ready() if args.launch else None
    prefix = prefix_binding = None
    if args.prefix_campaign:
        prefix, prefix_binding = qualified_prefix(args.prefix_campaign)
        if prefix['numbaThreads'] != args.numba_threads:
            raise ValueError('Full operational thread count must match its actual passing pilots')
    plan = {'schema': 'effective-stiffness-plan-v1', 'nativeLaunched': False,
        'phase': args.phase, 'nominalReference': reference['path'], 'nominalFullRerun': False,
        'declaredFactors': FACTORS, 'resolvedConfigurations': resolved,
        'numbaThreads': args.numba_threads, 'priorNumbaThreads': 4,
        'blasAndOpenMPThreads': 1, 'maximumWorkers': 2,
        'firstNominalPrefixMustPassAllPhysicalFields': True,
        'prefixIntervals': 32, 'fullVariantIntervals': 1920,
        'resourceFloors': {'physicalGiB': 8., 'commitGiB': 6., 'DfreeGiB': 50.},
        'additionalWorkerBudget': BUDGET, 'unchangedOriginalCouplingCriteria': True,
        'nativeNewtonResidualsAvailable': False, 'physicalValidationEstablished': False,
        'expectedOutputs': ['history.csv', 'accepted_quarters.csv', 'stiffness_assessment.json',
                            'coupling_residuals_vs_time.csv', 'actual_retained_child_exit.json'],
        'remainingHardwareRequirements': ['Measured film/rod/joint/damping/pretension properties',
            'Calibrated synchronized wing shape and force measurements'],
        'parallelFullVariantConditional': 'Explicit full command after all three actual pilots pass'}
    if not args.launch:
        print(json.dumps(plan, indent=2)); return 0
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise ValueError('Use the exact pinned Native Python runtime')
    ops, original = operations(), support()
    ops.fluent_absent(); original.native_inventory()
    locks = [str(path) for path in (*original.LOCKS, *original.FOREIGN_LOCKS) if path.exists()]
    if locks:
        raise RuntimeError('Existing Native ownership must be preserved: ' + json.dumps(locks))
    original.admit(3 if args.phase == 'prefix' else 2)
    campaign = args.campaign_output.resolve() if args.campaign_output else ROOT / 'runs' / ('s_' + uuid.uuid4().hex[:8])
    if campaign.parent != (ROOT / 'runs').resolve() or not campaign.name.startswith('s_') or len(campaign.name) != 10:
        raise ValueError('A new short UUID campaign directly within this packet/runs is required')
    campaign.mkdir(parents=True, exist_ok=False)
    token = 'stiff_' + uuid.uuid4().hex
    owner_path = campaign / 'campaign_owner.json'
    owner = {'schema': 'effective-stiffness-campaign-owner-v1', 'campaignToken': token,
        'coordinatorIdentity': process_identity(os.getpid()), 'status': 'running',
        'sourceBindings': ready['sourceBindings'], 'phase': args.phase, 'grants': {},
        'numbaThreads': args.numba_threads, 'maximumWorkers': 2}
    if prefix:
        owner['nominalPrefixEvidence'] = {key: prefix['completed']['nominal'][key]
                                         for key in ('actualParentExit', 'assessment', 'workerResult')}
        owner['prefixEvidence'] = prefix_binding
    receipt = {'schema': 'owned-effective-stiffness-study-v1', **plan, 'nativeLaunched': False,
        'campaignToken': token, 'campaign': str(campaign), 'coordinatorIdentity': owner['coordinatorIdentity'],
        'startedUtc': utc(), 'status': 'running', 'sourceBindings': ready['sourceBindings'],
        'completed': {}, 'grants': owner['grants'], 'concurrentNativeObservation': [],
        'fullNominalReference': reference, 'prefixEvidence': prefix_binding}
    write_atomic(owner_path, owner)
    write_new(campaign / 'execution_receipt.json', receipt)
    acquired, active, code, safe = [], {}, 1, True
    effective_budget = dict(BUDGET)
    if prefix:
        for key in ('physicalGiB', 'commitGiB', 'diskGiB'):
            effective_budget[key] = max(effective_budget[key], prefix['effectiveAdditionalWorkerBudget'][key])

    def persist():
        write_atomic(owner_path, owner); write_atomic(campaign / 'execution_receipt.json', receipt)

    def collect(token):
        nonlocal safe
        item = active[token]
        actual_code = item['process'].wait()  # only after terminal poll or finally drain
        for stream in item['streams']: stream.close()
        item['output'].mkdir(parents=True, exist_ok=True)
        witness = {'schema': 'actual-retained-effective-stiffness-child-exit-v1',
            'actualRetainedPopenWaitReturned': True, 'actualExitCode': actual_code,
            'actualPopenPid': item['process'].pid, 'campaignToken': owner['campaignToken'],
            'workerToken': token, 'output': str(item['output']), 'command': item['command'], 'endedUtc': utc()}
        write_new(item['output'] / 'actual_retained_child_exit.json', witness)
        grant = item['grant']
        grant['actualExitCode'] = actual_code
        try:
            closed = closed_child(item['output'], actual_code, grant, token, owner['sourceBindings'])
            grant['status'] = 'completed'
            receipt['completed'][grant['label']] = closed
            if grant['label'] == 'nominal':
                owner['nominalPrefixEvidence'] = {key: closed[key] for key in ('actualParentExit', 'assessment', 'workerResult')}
                # A single actual8-thread nominal observation can only raise,
                # never reduce, the prior conservative per-worker budgets.
                for key, resource_key in (('physicalGiB', 'availablePhysicalGiB'), ('commitGiB', 'commitHeadroomGiB')):
                    observed = max(0., item['startResources'][resource_key] - item['minimumResources'][resource_key])
                    effective_budget[key] = max(effective_budget[key], 1.25 * observed + 2.)
                receipt['effectiveAdditionalWorkerBudget'] = dict(effective_budget)
        finally:
            result_path = item['output'] / 'worker_result.json'
            result = read(result_path) if result_path.exists() else {}
            safe &= bool(result.get('ownershipReleased'))
            del active[token]
            persist()

    def group(labels):
        if len(labels) == 2:
            reserve = ops.probe_pair_reservation(ops.resources(), effective_budget)
            receipt.setdefault('pairReservations', []).append(reserve)
            if not reserve['passed']:
                raise RuntimeError('Unchanged two-worker peak reservation unavailable: ' + json.dumps(reserve))
        pending = list(labels)
        while pending or active:
            verify_bindings(owner['sourceBindings'])
            if pending:
                allowed, startup = ops.exact_owned_containers(active)
                if not startup:
                    ops.container_inventory(allowed)
                    admission = ops.admission(ops.resources(), len(active), effective_budget, maximum=2)
                    if admission['passed']:
                        ops.fluent_absent()
                        label = pending.pop(0); worker_token = uuid.uuid4().hex
                        destination = campaign / ('c_' + uuid.uuid4().hex[:8])
                        grant = {'campaignToken': owner['campaignToken'], 'workerToken': worker_token,
                            'label': label, 'phase': args.phase, 'output': str(destination), 'status': 'reserved',
                            'stiffnessScaleFactor': FACTORS[label], 'resourceAdmission': admission}
                        owner['grants'][worker_token] = grant; persist()
                        command = [str(NATIVE_PYTHON), '-B', str(ROOT / 'run_worker.py'),
                            '--campaign-owner', str(owner_path), '--worker-token', worker_token,
                            '--label', label, '--phase', args.phase, '--output', str(destination), '--launch']
                        streams = [(campaign / (destination.name + suffix)).open('w', encoding='utf-8')
                                   for suffix in ('.stdout.log', '.stderr.log')]
                        environment = dict(os.environ, OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
                            OMP_NUM_THREADS='1', NUMBA_NUM_THREADS=str(args.numba_threads), PYTHONDONTWRITEBYTECODE='1')
                        try:
                            process = subprocess.Popen(command, stdout=streams[0], stderr=streams[1],
                                stdin=subprocess.DEVNULL, env=environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                        except BaseException:
                            for stream in streams: stream.close()
                            raise
                        grant.update(status='running', actualPopenPid=process.pid)
                        active[worker_token] = {'process': process, 'output': destination, 'grant': grant,
                            'streams': streams, 'command': command, 'startResources': admission['actual'],
                            'minimumResources': dict(admission['actual'])}
                        receipt['nativeLaunched'] = True; persist()
                        print(json.dumps({'phase': 'case_started', 'label': label, 'output': str(destination), 'campaign': str(campaign)}), flush=True)
            allowed, startup = ops.exact_owned_containers(active)
            if len(active) == 2 and not startup and not receipt['concurrentNativeObservation']:
                observation = ops.container_inventory(allowed)
                if len(observation['actualNativeContainers']) == 2 and len(allowed) == 2:
                    receipt['concurrentNativeObservation'].append(observation); persist()
            if not active:
                if pending:
                    raise RuntimeError('Resource admission is blocked before any next worker')
                break
            actual_resources = ops.resources()
            for item in active.values():
                for key in ('availablePhysicalGiB', 'commitHeadroomGiB', 'DfreeGiB'):
                    item['minimumResources'][key] = min(item['minimumResources'][key], actual_resources[key])
                item['grant']['minimumObservedResources'] = dict(item['minimumResources'])
            receipt['lastResources'] = actual_resources
            for child_token in list(active):
                child = active[child_token]['process']
                try: child.wait(timeout=15)
                except subprocess.TimeoutExpired: continue
                collect(child_token)
            if pending and not active:
                continue

    try:
        acquired = original.acquire(owner['campaignToken'])
        ops.fluent_absent(); original.native_inventory()
        if args.phase == 'prefix': group(['nominal'])
        group(['half', 'double'])
        expected = set(FACTORS) if args.phase == 'prefix' else {'half', 'double'}
        if set(receipt['completed']) != expected:
            raise ValueError('The completed case set differs from this declared experiment')
        private_caches([read(Path(item['output']) / 'worker_result.json') for item in receipt['completed'].values()])
        if not receipt['concurrentNativeObservation']:
            raise ValueError('The two actual private Native containers were not observed simultaneously; no parallel qualification')
        receipt['allThreePrefixesActuallyPassed'] = args.phase == 'prefix'
        receipt['allTwoFullVariantsActuallyPassed'] = args.phase == 'full'
        receipt['status'] = 'completed'; code = 0
    except BaseException as error:
        receipt.update(status='failed_preserving_evidence', failure={'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        # Never kill or detach a solver. On any error retain and naturally drain
        # all already-owned children, even when another child has failed.
        for child_token in list(active):
            try: collect(child_token)
            except BaseException as error:
                receipt.setdefault('drainErrors', []).append(str(error)); code = 1
        try:
            verify_bindings(owner['sourceBindings']); original.native_inventory()
        except BaseException as error:
            safe = False; receipt['finalClosureError'] = str(error); code = 1
        if safe: original.release(acquired, owner['campaignToken'])
        else: receipt['retainedOwnershipLocks'] = [str(path) for path in acquired]
        receipt.update(endedUtc=utc(), actualDriverExitCode=code, ownershipReleased=safe)
        owner['status'] = 'completed' if code == 0 else 'failed'
        persist()
        write_new(campaign / 'actual_in_process_driver_return.json', {'actualDriverMainReturned': True,
            'returnedExitCode': code, 'actualSupervisorPopenExitStillRequired': True, 'endedUtc': utc()})
    print(json.dumps({'phase': 'campaign_returned', 'campaign': str(campaign), 'actualDriverExitCode': code, 'ownershipReleased': safe}), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
