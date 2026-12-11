"""Operational continuation only; the reviewed numerical worker is imported unchanged."""
from pathlib import Path
import importlib.util
import json
import math
import sys

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / 'stiffness_v1'
PRIOR = FROZEN / 'runs/s_22c0e442'
NOMINAL = PRIOR / 'c_800c2c84'
_prior_import_path = list(sys.path)
try:
    sys.path.insert(0, str(FROZEN))
    import study_common as original
    import run_stiffness as frozen_driver
finally:
    # Do not shadow this packet's same-named supervisor with the old launcher.
    sys.path[:] = _prior_import_path
    if str(FROZEN) not in sys.path:
        sys.path.append(str(FROZEN))  # frozen closed_child defers importing assess_stiffness

read = original.read
binding = original.binding
verify_bindings = original.verify_bindings
write_new = original.write_new
write_atomic = original.write_atomic
utc = original.utc
NATIVE_PYTHON = original.NATIVE_PYTHON
BUDGET = original.BUDGET


def bound(path):
    return {'path': str(Path(path).resolve()), **binding(path)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_nominal_documents(receipt, terminal, child, worker, assessment, sources):
    """Pure checks against actual historical schemas; never turn parent1 into0."""
    require(receipt.get('schema') == 'effective-stiffness-plan-v1', 'Unexpected prior aggregate schema')
    require(receipt.get('phase') == 'prefix' and receipt.get('status') == 'failed_preserving_evidence'
            and receipt.get('actualDriverExitCode') == 1 and receipt.get('ownershipReleased') is True,
            'The original resource-stop aggregate1/release must be preserved')
    require(set(receipt.get('completed', {})) == {'nominal'} and len(receipt.get('grants', {})) == 1,
            'Only the actual single prior nominal may be referenced')
    require(not receipt.get('drainErrors') and not receipt.get('finalClosureError') and not receipt.get('retainedOwnershipLocks'),
            'Prior resource release has unresolved errors')
    reservations = receipt.get('pairReservations', [])
    require(len(reservations) == 1 and reservations[0].get('passed') is False
            and receipt.get('failure', {}).get('type') == 'RuntimeError'
            and receipt['failure'].get('message', '').startswith('Unchanged two-worker peak reservation unavailable:'),
            'Reference is not the known pre-variant resource-only stop')
    require(terminal.get('schema') == 'retained-effective-stiffness-supervisor-v1'
            and terminal.get('actualRetainedPopenWaitReturned') is True and terminal.get('actualExitCode') == 1
            and terminal.get('campaignToken') == receipt.get('campaignToken')
            and Path(terminal.get('campaign', '')).resolve() == PRIOR.resolve(),
            'The actual historical aggregate supervisor1 is missing')
    item = receipt['completed']['nominal']
    require(Path(item.get('output', '')).resolve() == NOMINAL.resolve(), 'Wrong prior nominal output')
    token = item.get('workerToken'); grant = receipt['grants'].get(token, {})
    require(grant.get('status') == 'completed' and grant.get('actualExitCode') == 0
            and grant.get('label') == 'nominal' and grant.get('phase') == 'prefix'
            and Path(grant.get('output', '')).resolve() == NOMINAL.resolve(), 'Prior nominal grant not actually closed')
    require(child.get('actualRetainedPopenWaitReturned') is True and child.get('actualExitCode') == 0
            and child.get('workerToken') == token and child.get('campaignToken') == receipt.get('campaignToken'),
            'Actual nominal retained child0 is missing')
    require(worker.get('schema') == 'one-use-effective-stiffness-worker-claim-v1'
            and worker.get('status') == 'completed' and worker.get('actualDriverExitCode') == 0
            and worker.get('ownershipReleased') is True and worker.get('nativeLaunched') is True
            and worker.get('assessmentPassed') is True and worker.get('actualNumbaThreads') == 8
            and worker.get('workerToken') == token and worker.get('campaignToken') == receipt.get('campaignToken'),
            'Actual eight-thread nominal worker completion is missing')
    require(receipt.get('numbaThreads') == 8 and receipt.get('sourceBindings') == worker.get('adapterSourceBindings') == sources,
            'Prior numerical source envelope or thread setting differs')
    require(assessment.get('label') == 'nominal' and assessment.get('phase') == 'prefix'
            and assessment.get('admitContinuation') is True
            and assessment.get('allPhysicalFieldsAndTelemetrySourceEquivalent') is True
            and (assessment.get('actualIntervals'), assessment.get('actualFrames'), assessment.get('actualQuarterRows')) == (32, 33, 129),
            'The referenced nominal32 equivalence gate is not complete')
    return grant


def inherited_budget(receipt):
    measured = receipt.get('effectiveAdditionalWorkerBudget', {})
    require(set(measured) == set(BUDGET), 'Prior measured budget is missing')
    require(all(not isinstance(measured[k], bool) and math.isfinite(measured[k]) and measured[k] >= BUDGET[k] for k in BUDGET),
            'Prior measured budgets cannot be nonfinite or lower than the reviewed budgets')
    return {key: max(value, measured[key]) for key, value in BUDGET.items()}


def collect_nominal_reference():
    ready = original.verify_ready()
    receipt = read(PRIOR / 'execution_receipt.json')
    terminal = read(PRIOR / 'actual_retained_driver_exit.json')
    worker = read(NOMINAL / 'worker_result.json')
    child = read(NOMINAL / 'actual_retained_child_exit.json')
    assessment = read(NOMINAL / 'stiffness_assessment.json')
    grant = validate_nominal_documents(receipt, terminal, child, worker, assessment, ready['sourceBindings'])
    # Reuse the exact reviewed closed-child gate, including all output hashes,
    # counts, source envelope, finite fields, and recorded Docker0/absence.
    closed = frozen_driver.closed_child(NOMINAL, 0, grant, worker['workerToken'], ready['sourceBindings'])
    closed['referencedOnly'] = True
    paths = [PRIOR / 'execution_receipt.json', PRIOR / 'actual_retained_driver_exit.json',
             PRIOR / 'campaign_owner.json', NOMINAL / 'worker_result.json',
             NOMINAL / 'actual_retained_child_exit.json', NOMINAL / 'stiffness_assessment.json']
    return dict(schema='verified-referenced-effective-stiffness-nominal-prefix-v1',
        originalAggregateExitCode=1, originalAggregateRemainsFailedResourceStop=True,
        actualReferencedNominalExitCode=0, referencedOnly=True, newNominalRecordingProduced=False,
        nominalOutput=str(NOMINAL.resolve()), originalCampaign=str(PRIOR.resolve()),
        numbaThreads=8, nominalEvidence=closed, inheritedAdditionalWorkerBudget=inherited_budget(receipt),
        sourceReadiness=bound(FROZEN / 'SOURCE_READY.json'),
        referenceDocumentBindings={str(p.resolve()): binding(p) for p in paths},
        numericalSourceEnvelopeSha256=binding(FROZEN / 'SOURCE_READY.json')['sha256'])


def operational_sources():
    paths = [*ROOT.glob('*.py'), *ROOT.glob('*.md'), *ROOT.glob('tests/*.py'), ROOT / 'trusted_nominal_prefix_reference.json']
    return {str(p.resolve()): binding(p) for p in paths}


def verify_ready():
    ready = read(ROOT / 'SOURCE_READY.json')
    require(ready.get('schema') == 'effective-stiffness-continuation-source-readiness-v1'
            and ready.get('sourceChecksPassed') is True and ready.get('nativeExecuted') is False,
            'Continuation source readiness is missing')
    verify_bindings(ready['operationalSourceBindings'])
    require(ready['operationalSourceBindings'] == operational_sources(), 'Continuation source envelope changed')
    reference = read(ROOT / 'trusted_nominal_prefix_reference.json')
    verify_bindings(reference['referenceDocumentBindings'])
    require(reference == collect_nominal_reference(), 'Referenced nominal proof no longer matches its closed evidence')
    return ready, reference


def validate_prefix_documents(receipt, terminal, path, reference, operational, numerical):
    require(receipt.get('schema') == 'owned-effective-stiffness-continuation-v1'
            and receipt.get('phase') == 'prefix' and receipt.get('status') == 'completed'
            and receipt.get('actualDriverExitCode') == 0 and receipt.get('ownershipReleased') is True
            and receipt.get('allThreePrefixesActuallyPassed') is True
            and receipt.get('referencedNominalOnly') is True
            and receipt.get('newNominalRecordingProduced') is False
            and receipt.get('originalAggregateExitCodePreserved') == 1
            and receipt.get('qualifiedPrefixCount') == 3 and receipt.get('newlyRecordedPrefixCount') == 2
            and receipt.get('referencedNominalPrefixCount') == 1
            and set(receipt.get('completed', {})) == {'half', 'double'}
            and len(receipt.get('grants', {})) == 2
            and terminal.get('actualRetainedPopenWaitReturned') is True and terminal.get('actualExitCode') == 0
            and terminal.get('campaignToken') == receipt.get('campaignToken')
            and Path(terminal.get('campaign', '')).resolve() == Path(path).resolve(),
            'Require actual continuation prefix parent0 and both fresh variants')
    require(receipt.get('numbaThreads') == 8 and receipt.get('maximumWorkers') == 2
            and receipt.get('blasAndOpenMPThreads') == 1,
            'Continuation thread/worker policy changed')
    require(receipt.get('operationalSourceBindings') == operational
            and receipt.get('numericalSourceBindings') == numerical, 'Prefix source envelope changed')
    require(receipt.get('referencedNominal') == reference, 'Prefix changed its referenced nominal')
    inherited = reference['inheritedAdditionalWorkerBudget']
    effective = receipt.get('effectiveAdditionalWorkerBudget', {})
    require(set(effective) == set(BUDGET)
            and all(not isinstance(effective[k], bool) and math.isfinite(effective[k]) and effective[k] >= inherited[k] for k in BUDGET),
            'A qualified prefix cannot lower or invalidate the inherited budgets')
    require(bool(receipt.get('concurrentNativeObservation')) and receipt.get('privateCacheIsolationPassed') is True,
            'Actual concurrent private prefix isolation is missing')
    seen = set()
    for label, item in receipt['completed'].items():
        output = Path(item['output']).resolve()
        require(output.is_relative_to((FROZEN / 'runs').resolve()) and output != NOMINAL.resolve()
                and str(output).casefold() not in seen, 'Duplicate, historical or out-of-bound variant output')
        seen.add(str(output).casefold())
        grant = receipt['grants'].get(item.get('workerToken'), {})
        require(grant.get('label') == label and grant.get('phase') == 'prefix'
                and grant.get('campaignToken') == receipt.get('campaignToken')
                and grant.get('status') == 'completed' and grant.get('actualExitCode') == 0,
                'Variant evidence is not actually completed in this prefix campaign')


def validate_concurrency(observations, ownerships):
    require(len(ownerships) == 2, 'Require exactly two closed ownership receipts')
    names = [item.get('containerName') for item in ownerships]
    require(all(isinstance(name, str) and name.startswith('v5-coupling-guard-') for name in names)
            and len(set(names)) == 2, 'Variant containers are missing or duplicate')
    require(all(item.get('createdByThisFreshBackend') is True and item.get('nativeClosed') is True
                and item.get('actualDockerClientExitCode') == 0
                and item.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True for item in ownerships),
            'Observed containers lack their own actual closed0/absent receipts')
    require(len(observations) == 1, 'Require the exact recorded simultaneous two-container observation')
    observation = observations[0]
    actual = [row.get('containerName') for row in observation.get('actualNativeContainers', [])]
    allowed = observation.get('exactAllowedNames', [])
    require(observation.get('exitCode') == 0 and len(actual) == len(set(actual)) == 2
            and len(allowed) == len(set(allowed)) == 2 and set(actual) == set(allowed) == set(names),
            'Actual simultaneous inventory does not match both closed current worker containers')


def qualified_remaining_prefix(path):
    path = Path(path).resolve()
    require(path.parent == (ROOT / 'runs').resolve(), 'Prefix is outside this continuation packet')
    receipt = read(path / 'execution_receipt.json')
    terminal = read(path / 'actual_retained_driver_exit.json')
    verify_bindings(receipt['operationalSourceBindings'])
    reference = collect_nominal_reference()
    validate_prefix_documents(receipt, terminal, path, reference, operational_sources(), original.verify_ready()['sourceBindings'])
    verify_bindings(receipt['numericalSourceBindings'])
    seen = set()
    for label, item in receipt['completed'].items():
        require(item['output'] not in seen and Path(item['output']).resolve() != NOMINAL.resolve(), 'Duplicate or reused numerical output')
        seen.add(item['output'])
        for key in ('actualParentExit', 'assessment', 'workerResult'):
            entry = item[key]; verify_bindings({entry['path']: entry})
        grant = receipt['grants'][item['workerToken']]
        require(grant['label'] == label and grant['phase'] == 'prefix' and grant['campaignToken'] == receipt['campaignToken'],
                'Variant evidence is not from this actual prefix campaign')
        frozen_driver.closed_child(item['output'], 0, grant, item['workerToken'], receipt['numericalSourceBindings'])
    outputs = [Path(item['output']) for item in receipt['completed'].values()]
    validate_concurrency(receipt['concurrentNativeObservation'], [read(p / 'worker_ownership.json') for p in outputs])
    frozen_driver.private_caches([read(p / 'worker_result.json') for p in outputs])
    return receipt, {**bound(path / 'execution_receipt.json'), 'actualRetainedDriverExit': bound(path / 'actual_retained_driver_exit.json')}
