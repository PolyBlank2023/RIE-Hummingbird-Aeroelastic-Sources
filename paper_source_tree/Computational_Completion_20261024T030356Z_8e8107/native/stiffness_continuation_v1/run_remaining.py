"""Fresh half/double cases only. Dry by default; original sources never edited."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import traceback
import uuid
from continuation_common import (ROOT, FROZEN, NOMINAL, NATIVE_PYTHON, BUDGET,
    original, frozen_driver, bound, read, write_new, write_atomic, utc,
    verify_bindings, verify_ready, collect_nominal_reference, qualified_remaining_prefix, validate_concurrency, require)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('prefix', 'full'), default='prefix')
    parser.add_argument('--prefix-campaign', type=Path)
    parser.add_argument('--campaign-output', type=Path)
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args(argv)
    if args.phase == 'full' and args.prefix_campaign is None:
        parser.error('Full variants require the closed continuation prefix')
    reference = collect_nominal_reference()
    budget = dict(reference['inheritedAdditionalWorkerBudget'])
    prior = prefix_binding = None
    if args.prefix_campaign:
        prior, prefix_binding = qualified_remaining_prefix(args.prefix_campaign)
        budget = {key: max(budget[key], prior['effectiveAdditionalWorkerBudget'][key]) for key in BUDGET}
    plan = dict(schema='effective-stiffness-continuation-plan-v1', nativeLaunched=False,
        phase=args.phase, freshCases=['half', 'double'], referencedNominal=reference,
        referencedNominalOnly=True, newNominalRecordingProduced=False,
        maximumWorkers=2, numbaThreads=8, blasAndOpenMPThreads=1,
        additionalWorkerBudget=budget,
        resourceFloors=dict(physicalGiB=8., commitGiB=6., DfreeGiB=50.),
        prefixIntervals=32, fullVariantIntervals=1920,
        fullRequiresActualPrefixSupervisorExitZero=True,
        originalNumericalWorker=str(FROZEN / 'run_worker.py'), numericalSourceOrPhysicsChanged=False)
    if not args.launch:
        print(json.dumps(plan, indent=2)); return 0
    require(Path(sys.executable).resolve() == NATIVE_PYTHON.resolve(), 'Use the exact pinned Native Python')
    ready, confirmed_reference = verify_ready()
    require(reference == confirmed_reference, 'The nominal proof changed during admission')
    ops, support = original.operations(), original.support()
    ops.fluent_absent(); support.native_inventory()
    require(not [str(p) for p in (*support.LOCKS, *support.FOREIGN_LOCKS) if p.exists()], 'Existing ownership must be preserved')
    support.admit(2)
    # Keep the original conservative pair reservation before any new launch.
    reservation = ops.probe_pair_reservation(ops.resources(), budget)
    require(reservation['passed'], 'Unchanged two-worker peak reservation unavailable: ' + json.dumps(reservation))
    campaign = args.campaign_output.resolve() if args.campaign_output else ROOT / 'runs' / ('r_' + uuid.uuid4().hex[:8])
    require(campaign.parent == (ROOT / 'runs').resolve() and campaign.name.startswith('r_') and len(campaign.name) == 10,
            'Use a fresh short UUID campaign inside this continuation packet')
    campaign.mkdir(parents=True, exist_ok=False)
    # This frozen worker deliberately retains its existing strict path boundary.
    # A new UUID subtree is additive; old results are neither copied nor resumed.
    numeric_root = FROZEN / 'runs' / ('s_' + uuid.uuid4().hex[:8])
    numeric_root.mkdir(exist_ok=False)
    token = 'stiff_resume_' + uuid.uuid4().hex
    sources = original.verify_ready()['sourceBindings']
    owner_path = campaign / 'campaign_owner.json'
    nominal_gate = {key: reference['nominalEvidence'][key] for key in ('actualParentExit', 'assessment', 'workerResult')}
    owner = dict(schema='effective-stiffness-campaign-owner-v1', campaignToken=token,
        coordinatorIdentity=original.process_identity(os.getpid()), status='running',
        sourceBindings=sources, operationalSourceBindings=ready['operationalSourceBindings'],
        phase=args.phase, grants={}, numbaThreads=8, maximumWorkers=2,
        nominalPrefixEvidence=nominal_gate, referencedNominalOnly=True)
    if prefix_binding:
        owner['prefixEvidence'] = prefix_binding
    receipt = dict(schema='owned-effective-stiffness-continuation-v1', phase=args.phase,
        campaignToken=token, campaign=str(campaign), coordinatorIdentity=owner['coordinatorIdentity'],
        numericalOutputRoot=str(numeric_root), startedUtc=utc(), status='running', nativeLaunched=False,
        numericalSourceBindings=sources, operationalSourceBindings=ready['operationalSourceBindings'],
        sourceReadiness=bound(ROOT / 'SOURCE_READY.json'),
        referencedNominal=reference, referencedNominalOnly=True, newNominalRecordingProduced=False,
        originalAggregateExitCodePreserved=1, completed={}, grants=owner['grants'],
        maximumWorkers=2, numbaThreads=8, blasAndOpenMPThreads=1,
        pairReservation=reservation, effectiveAdditionalWorkerBudget=dict(budget),
        concurrentNativeObservation=[], privateCacheIsolationPassed=False,
        prefixEvidence=prefix_binding, fullNominalReference=original.baseline_reference())
    write_atomic(owner_path, owner); write_new(campaign / 'execution_receipt.json', receipt)
    active, acquired, safe, code = {}, [], True, 1

    def persist():
        write_atomic(owner_path, owner); write_atomic(campaign / 'execution_receipt.json', receipt)

    def collect(worker_token):
        nonlocal safe
        item = active[worker_token]
        actual = item['process'].wait()  # retains actual process until terminal, including error drain
        for stream in item['streams']:
            stream.close()
        item['output'].mkdir(parents=True, exist_ok=True)
        write_new(item['output'] / 'actual_retained_child_exit.json',
            dict(schema='actual-retained-effective-stiffness-child-exit-v1',
                 actualRetainedPopenWaitReturned=True, actualExitCode=actual,
                 actualPopenPid=item['process'].pid, campaignToken=token,
                 workerToken=worker_token, output=str(item['output']), command=item['command'], endedUtc=utc()))
        grant = item['grant']; grant['actualExitCode'] = actual
        try:
            closed = frozen_driver.closed_child(item['output'], actual, grant, worker_token, sources)
            grant['status'] = 'completed'; receipt['completed'][grant['label']] = closed
            # This drop includes an overlapping peer and unrelated host use.
            # Record it honestly, without doubling a combined observation into
            # fictitious per-worker peaks. The inherited reviewed budget is
            # preserved exactly; no observed value can lower it.
            grant['observedSharedHostHeadroomDropGiB'] = {
                key: max(0., item['startResources'][resource_key] - item['minimumResources'][resource_key])
                for key, resource_key in (('physicalGiB', 'availablePhysicalGiB'), ('commitGiB', 'commitHeadroomGiB'))}
            grant['sharedHostDropIsNotAttributedPerWorkerPeak'] = True
        finally:
            result_path = item['output'] / 'worker_result.json'
            safe &= bool(read(result_path).get('ownershipReleased')) if result_path.exists() else False
            del active[worker_token]
            persist()

    try:
        acquired = support.acquire(token)
        ops.fluent_absent(); support.native_inventory()
        pending = ['half', 'double']
        while pending or active:
            verify_bindings(sources); verify_bindings(ready['operationalSourceBindings'])
            if pending:
                allowed, startup = ops.exact_owned_containers(active)
                if not startup:
                    ops.container_inventory(allowed)
                    admission = ops.admission(ops.resources(), len(active), budget, maximum=2)
                    if admission['passed']:
                        ops.fluent_absent()
                        label = pending.pop(0); worker_token = uuid.uuid4().hex
                        output = numeric_root / ('c_' + uuid.uuid4().hex[:8])
                        require(len(str(output / 'actual_retained_child_exit.json')) <= 240, 'Native output path exceeds the original path budget')
                        grant = dict(campaignToken=token, workerToken=worker_token, label=label,
                            phase=args.phase, output=str(output), status='reserved',
                            stiffnessScaleFactor=original.FACTORS[label], resourceAdmission=admission)
                        owner['grants'][worker_token] = grant; persist()
                        command = [str(NATIVE_PYTHON), '-B', str(FROZEN / 'run_worker.py'),
                            '--campaign-owner', str(owner_path), '--worker-token', worker_token,
                            '--label', label, '--phase', args.phase, '--output', str(output), '--launch']
                        streams = [(campaign / (output.name + suffix)).open('w', encoding='utf-8') for suffix in ('.stdout.log', '.stderr.log')]
                        environment = dict(os.environ, OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
                            OMP_NUM_THREADS='1', NUMBA_NUM_THREADS='8', PYTHONDONTWRITEBYTECODE='1')
                        try:
                            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=streams[0], stderr=streams[1],
                                env=environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                        except BaseException:
                            for stream in streams: stream.close()
                            raise
                        grant.update(status='running', actualPopenPid=process.pid)
                        active[worker_token] = dict(process=process, output=output, grant=grant,
                            command=command, streams=streams, startResources=admission['actual'], minimumResources=dict(admission['actual']))
                        receipt['nativeLaunched'] = True; persist()
                        print(json.dumps(dict(phase='case_started', label=label, output=str(output), campaign=str(campaign))), flush=True)
            allowed, startup = ops.exact_owned_containers(active)
            if len(active) == 2 and not startup and not receipt['concurrentNativeObservation']:
                observed = ops.container_inventory(allowed)
                if len(observed['actualNativeContainers']) == len(allowed) == 2:
                    receipt['concurrentNativeObservation'].append(observed); persist()
            if not active:
                require(not pending, 'Resources blocked before the next case; no completed recording is duplicated')
                break
            resources = ops.resources(); receipt['lastResources'] = resources
            for item in active.values():
                for key in ('availablePhysicalGiB', 'commitHeadroomGiB', 'DfreeGiB'):
                    item['minimumResources'][key] = min(item['minimumResources'][key], resources[key])
                item['grant']['minimumObservedResources'] = dict(item['minimumResources'])
            for worker_token in list(active):
                try: active[worker_token]['process'].wait(timeout=15)
                except subprocess.TimeoutExpired: continue
                collect(worker_token)
        require(set(receipt['completed']) == {'half', 'double'} and len(receipt['completed']) == 2, 'Fresh variant set is incomplete')
        frozen_driver.private_caches([read(Path(item['output']) / 'worker_result.json') for item in receipt['completed'].values()])
        require(bool(receipt['concurrentNativeObservation']), 'No actual concurrent two-container observation; no isolation claim')
        validate_concurrency(receipt['concurrentNativeObservation'],
            [read(Path(item['output']) / 'worker_ownership.json') for item in receipt['completed'].values()])
        receipt.update(privateCacheIsolationPassed=True, allThreePrefixesActuallyPassed=args.phase == 'prefix',
            allTwoFullVariantsActuallyPassed=args.phase == 'full',
            qualifiedPrefixCount=3 if args.phase == 'prefix' else None,
            newlyRecordedPrefixCount=2 if args.phase == 'prefix' else 0,
            referencedNominalPrefixCount=1, status='completed')
        code = 0
    except BaseException as error:
        receipt.update(status='failed_preserving_evidence', failure=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        # Retain and naturally drain every already-owned solver. No termination.
        for worker_token in list(active):
            try: collect(worker_token)
            except BaseException as error:
                receipt.setdefault('drainErrors', []).append(str(error)); code = 1
        try:
            verify_bindings(sources); verify_bindings(ready['operationalSourceBindings']); support.native_inventory()
        except BaseException as error:
            safe = False; receipt['finalClosureError'] = str(error); code = 1
        if safe:
            support.release(acquired, token)
        else:
            receipt['retainedOwnershipLocks'] = [str(p) for p in acquired]
        owner['status'] = 'completed' if code == 0 else 'failed'
        receipt.update(endedUtc=utc(), actualDriverExitCode=code, ownershipReleased=safe)
        persist()
    print(json.dumps(dict(campaign=str(campaign), actualDriverExitCode=code, ownershipReleased=safe)), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
