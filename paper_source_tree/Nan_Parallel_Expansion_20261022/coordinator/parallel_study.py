"""Fresh three-worker Nan continuation; no native execution without --launch.

Numerical work is delegated to the sealed isolated worker adapter. This module
changes scheduling and ownership only. An existing sequential study is never
resumed, attached or silently replaced.
The prior actually closed full control is referenced, never republished. Three
fresh concurrent native probes qualify the continuation before 22 new designs.
Six prior closed designs are referenced honestly; their recordings are not rerun.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone

PACKET = Path(__file__).resolve().parents[1]
ORIGINAL = Path('D:/A_paper_revision_RIE/Nan_Five_Families_20261021T144241Z_1ec5d5')
PRIOR_PACKET = Path('D:/A_paper_revision_RIE/Nan_Parallel_20261022')
RECOVERY_PACKET = Path('D:/A_paper_revision_RIE/Nan_Parallel_Recovery_20261022')
EXPECTED_REFERENCED_CASES = ('nan_w46_beta18_f20', 'nan_w63_beta18_f20',
    'nan_w46_beta5_f20', 'nan_w46_beta22_f20', 'nan_w52_beta18_f20', 'nan_w62_beta18_f20')
MAXIMUM_WORKERS = 3
PROBE_BARRIER_TIMEOUT_SECONDS = 300
PROBE_ABORT_AT_SECONDS = 270
NATIVE_PYTHON = Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')
CONTROL = 'control_native_f5_r070_f25_beta16'
REQUIRED_OUTPUTS = ('run_manifest.json', 'resolved_config.json', 'history.csv',
                    'accepted_quarters.csv', 'sensitivity_assessment.json',
                    'raw_outputs/accepted_frames.jsonl.gz', 'metrics.json',
                    'worker_ownership.json')


def utc():
    return datetime.now(timezone.utc).isoformat()


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.pending')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    os.replace(temporary, path)


def binding(path):
    path = Path(path).resolve()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest.hexdigest()}


def verify_bound(item):
    if binding(item['path']) != item:
        raise ValueError('Bound input or actual receipt changed: ' + item['path'])


def verify_sources(values):
    for name, expected in values.items():
        actual = binding(name)
        if actual['sha256'] != expected['sha256'] or actual['bytes'] != expected['bytes']:
            raise ValueError('Sealed source changed: ' + name)


class WinProcesses:
    """Fresh identity checks only; this coordinator never terminates a process."""
    def __init__(self):
        from ctypes import wintypes as w
        self.w = w
        self.k = ctypes.WinDLL('kernel32', use_last_error=True)
        k = self.k
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.OpenProcess.restype = w.HANDLE
        k.CloseHandle.argtypes = [w.HANDLE]
        k.GetProcessTimes.argtypes = [w.HANDLE, ctypes.POINTER(w.FILETIME), ctypes.POINTER(w.FILETIME), ctypes.POINTER(w.FILETIME), ctypes.POINTER(w.FILETIME)]
        k.GetProcessTimes.restype = w.BOOL
        k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
        k.QueryFullProcessImageNameW.restype = w.BOOL
        k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
        k.WaitForSingleObject.restype = w.DWORD

    def identity(self, pid):
        w, k = self.w, self.k
        handle = k.OpenProcess(0x100000 | 0x1000, False, int(pid))
        if not handle:
            return None
        try:
            a, b, c, d = (w.FILETIME() for _ in range(4))
            if not k.GetProcessTimes(handle, ctypes.byref(a), ctypes.byref(b), ctypes.byref(c), ctypes.byref(d)):
                raise OSError(ctypes.get_last_error())
            name = ctypes.create_unicode_buffer(32768)
            size = w.DWORD(len(name))
            if not k.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
                raise OSError(ctypes.get_last_error())
            return {'pid': int(pid), 'rawCreationFILETIME': (a.dwHighDateTime << 32) | a.dwLowDateTime,
                    'image': name.value, 'live': k.WaitForSingleObject(handle, 0) == 258}
        finally:
            k.CloseHandle(handle)


class Memory(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong),
                ('totalPhysical', ctypes.c_ulonglong), ('availablePhysical', ctypes.c_ulonglong),
                ('totalPage', ctypes.c_ulonglong), ('availablePage', ctypes.c_ulonglong),
                ('totalVirtual', ctypes.c_ulonglong), ('availableVirtual', ctypes.c_ulonglong),
                ('availableExtended', ctypes.c_ulonglong)]


def resources():
    memory = Memory()
    memory.length = ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise OSError('Actual Windows memory observation failed')
    return {'checkedUtc': utc(), 'availablePhysicalGiB': memory.availablePhysical / 1024 ** 3,
            'commitHeadroomGiB': memory.availablePage / 1024 ** 3,
            'DfreeGiB': shutil.disk_usage('D:/').free / 1024 ** 3}


def admission(actual, active_count, budget, maximum=3):
    """Reserve original floors after the next worker's conservative peak budget.

The first/control launch retains the original admission floors. Later concurrent
admission additionally reserves an entire next-worker peak budget. Existing
workers' current allocations are already reflected in the live observation.
"""
    extra = active_count > 0
    required = {'availablePhysicalGiB': 8. + (budget['physicalGiB'] if extra else 0.),
                'commitHeadroomGiB': 6. + (budget['commitGiB'] if extra else 0.),
                'DfreeGiB': 50. + (budget['diskGiB'] if extra else 0.)}
    passed = active_count < maximum and all(actual[k] >= floor for k, floor in required.items())
    return {'passed': passed, 'actual': actual, 'required': required,
            'activeWorkerCount': active_count, 'maximumWorkers': maximum,
            'additionalWorkerBudget': budget, 'originalFloorsUnchanged': True}


def source_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def native_support():
    folder = ORIGINAL / 'sources/native'
    sys.path.insert(0, str(folder))
    return source_module(folder / 'family_support.py', 'parallel_original_family_support')


def fluent_absent():
    command = ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
               "$ErrorActionPreference='Stop'; $rows=@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(fluent|fl[0-9]+|cx[0-9]+|cortex|fl_mpi|fluent_mpi|fluent_meshing).*\\.exe$' } | Select-Object ProcessId,Name); ConvertTo-Json -InputObject $rows -Compress"]
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=30,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise RuntimeError('Cannot observe current Fluent inventory: ' + result.stderr)
    rows = json.loads(result.stdout.strip() or '[]')
    if rows:
        raise RuntimeError('Current Fluent processes remain; no native overlap: ' + json.dumps(rows))
    return {'checkedUtc': utc(), 'command': command, 'exitCode': 0, 'actualProcesses': []}


def container_inventory(allowed):
    command = ['docker', 'ps', '--format', '{{.Names}}\t{{.Image}}']
    result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=30,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise RuntimeError('Cannot observe Docker inventory: ' + result.stderr)
    rows = []
    for line in result.stdout.splitlines():
        name, _, image = line.partition('\t')
        if name.startswith('v5-coupling-guard-') or 'sharpy' in image.lower():
            if name not in allowed:
                raise RuntimeError('Unrelated native owner remains; preserve it: ' + name)
            rows.append({'containerName': name, 'image': image})
    return {'checkedUtc': utc(), 'command': command, 'exitCode': 0, 'actualNativeContainers': rows,
            'exactAllowedNames': sorted(allowed)}


def verify_fluent_closure(path, campaign):
    proof = load(path)
    if (proof.get('schema') != 'parallel-nan-actual-cfd-resource-closure-v1'
            or Path(proof.get('campaignRoot', '')).resolve() != campaign.resolve()
            or Path(proof.get('parallelPacketRoot', '')).resolve() != PRIOR_PACKET.resolve()):
        raise ValueError('Current CFD resource closure provenance differs')
    verify_bound(proof['source'])
    verify_bound(proof['registration'])
    registration = load(proof['registration']['path'])
    for key in ('source', 'originalRegistration', 'extraCoordinator', 'owner'):
        verify_bound(registration[key])
    registered = {x['label']: x for x in registration['drivers']}
    for flag in ('resourceClosureOnly', 'allAggregateDriversActuallyExited',
                 'allLaunchedSolverOwnersOwnershipReleased', 'noCFDScientificGatePromoted'):
        if proof.get(flag) is not True:
            raise ValueError('Actual CFD resource closure flag missing: ' + flag)
    drivers = proof['aggregateDrivers']
    if len(drivers) != 3 or len({x['label'] for x in drivers}) != 3:
        raise ValueError('Require all three actual current CFD driver exits')
    for driver in drivers:
        if (driver.get('exitReadFromRetainedProcessHandle') is not True
                or type(driver.get('actualExitCode')) is not int
                or type(driver.get('rawCreationFILETIME')) is not int):
            raise ValueError('Actual retained driver exit missing')
        ref = registered.get(driver['label'])
        if ref is None or any(driver[key] != ref[key] for key in ('pid', 'rawCreationFILETIME', 'image')):
            raise ValueError('Retained actual driver identity differs from registration')
        if driver.get('priorActualReceipt'):
            verify_bound(driver['priorActualReceipt'])
    declared = set()
    for item in proof['solverOwnerReceipts']:
        bound = item['binding']
        verify_bound(bound)
        owner_path = Path(bound['path']).resolve()
        if not owner_path.is_relative_to((campaign / 'runs').resolve()) or owner_path.name != 'owner.json':
            raise ValueError('CFD owner escaped exact current campaign')
        owner = load(owner_path)
        if owner.get('solverLaunched') and owner.get('ownershipReleased') is not True:
            raise ValueError('CFD solver owner still unreleased')
        declared.add(owner_path)
    actual = {p.resolve() for p in (campaign / 'runs').glob('*/owner.json') if load(p).get('solverLaunched')}
    if declared != actual:
        raise ValueError('Fresh CFD owner set differs from retained closure')
    fluent_absent()
    return binding(path)


def validate_control(assessment):
    return (assessment.get('control') is True and assessment.get('admitNextCase') is True
            and assessment.get('interfaceStoppingCriteriaUnchanged') is True
            and assessment['comparison'].get('comparedAcceptedFrames') == 1921
            and assessment['comparison'].get('allFieldsWithinFrozenSourceEquivalence') is True
            and assessment['telemetryComparison'].get('allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence') is True)


def verify_worker(path, grant, campaign_token, actual_code, expected_sources=None):
    if actual_code != 0:
        raise ValueError('Actual native worker process returned nonzero: ' + str(actual_code))
    path = Path(path).resolve()
    result = load(path / 'worker_result.json')
    probe = grant.get('role') == 'isolation_probe'
    expected = {'schema': 'isolated-nan-worker-result-v1', 'case': grant['case'],
                'workerToken': grant['workerToken'], 'campaignToken': campaign_token,
                'status': 'completed_probe' if probe else 'completed',
                'actualDriverExitCode': 0, 'ownershipReleased': True}
    if any(result.get(k) != v for k, v in expected.items()):
        raise ValueError('Worker result identity, actual exit or closure mismatch')
    if expected_sources is not None and result.get('adapterSourceBindings') != expected_sources:
        raise ValueError('Actual worker source seal differs from its owning coordinator')
    if expected_sources is not None and not result.get('originalSources'):
        raise ValueError('Actual worker original numerical source map is missing')
    verify_sources(result['adapterSourceBindings'])
    verify_sources(result['originalSources'])
    values = result['outputBindings']
    required = tuple(x for x in REQUIRED_OUTPUTS if x != 'sensitivity_assessment.json') + ('probe_assessment.json', 'probe_ready.json') if probe else REQUIRED_OUTPUTS
    for relative in required:
        target = (path / relative).resolve()
        if str(target) not in values:
            raise ValueError('Required actual worker output is not bound: ' + relative)
    for name, expected in values.items():
        target = Path(name).resolve()
        if not target.is_relative_to(path):
            raise ValueError('Worker output binding escaped its grant')
        actual = binding(target)
        if actual['sha256'] != expected['sha256'] or actual['bytes'] != expected['bytes']:
            raise ValueError('Actual worker output changed: ' + name)
    manifest = load(path / 'run_manifest.json')
    metrics = load(path / 'metrics.json')
    ownership = load(path / 'worker_ownership.json')
    assessment_path = path / ('probe_assessment.json' if probe else 'sensitivity_assessment.json')
    assessment = load(assessment_path)
    if not (manifest.get('status') == 'completed' and manifest['studyCase']['name'] == grant['case']
            and metrics.get('acceptedPhysicalIntervals') == (2 if probe else 1920)
            and metrics.get('acceptedRecordedFrames') == (3 if probe else 1921)
            and metrics.get('acceptedRecordedNativeQuarterRows') == (9 if probe else 7681)
            and metrics.get('completeFullResearchHorizon') is (False if probe else True)
            and result.get('nativeLaunched') is True
            and result.get('isolationProbe') is probe
            and ownership.get('nativeClosed') is True
            and ownership.get('actualDockerClientExitCode') == 0
            and ownership.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True):
        raise ValueError('Closed full native recording and unchanged scientific gates absent')
    if probe:
        if not (result.get('isolationProbe') is True and result.get('role') == 'isolation_probe'
                and assessment.get('sourceEquivalencePassed') is True
                and assessment.get('comparedAcceptedFrames') == 3
                and assessment.get('comparedAcceptedQuarterRows') == 9
                and assessment.get('originalPolicyUnchanged') is True):
            raise ValueError('Native concurrent prefix source equivalence failed')
    elif not (assessment.get('admitNextCase') is True and assessment.get('interfaceStoppingCriteriaUnchanged') is True):
        raise ValueError('Original scientific admission gates changed or failed')
    if not probe and grant['case'] == CONTROL and not validate_control(assessment):
        raise ValueError('Fresh full physical-field source-equivalence control failed')
    return {'workerResult': binding(path / 'worker_result.json'), 'assessment': binding(assessment_path),
            'actualDriverExitCode': actual_code, 'outputBindings': values,
            'scientificInterpretation': 'Three-cycle conditional trend; no physical accuracy or settled periodicity implied'}


def exact_owned_containers(active):
    allowed = set()
    startup = False
    for item in active.values():
        path = item['output'] / 'worker_ownership.json'
        if not path.exists():
            ready_path = item['output'] / 'probe_ready.json'
            if item['grant'].get('role') == 'isolation_probe' and ready_path.exists():
                ready = load(ready_path)
                if (ready.get('schema') != 'isolated-nan-probe-ready-v1'
                        or ready.get('workerToken') != item['grant']['workerToken']
                        or ready.get('campaignToken') != item['grant']['campaignToken']):
                    raise ValueError('Probe startup ownership identity mismatch')
                name = ready['containerName']
                if not name.startswith('v5-coupling-guard-'):
                    raise ValueError('Probe container is not an original guarded worker')
                allowed.add(name)
            else:
                startup = True
            continue
        owner = load(path)
        if owner.get('createdByThisFreshBackend') is not True:
            raise ValueError('Current grant does not prove native container ownership')
        name = owner['containerName']
        if not name.startswith('v5-coupling-guard-'):
            raise ValueError('Unexpected current native container name')
        allowed.add(name)
    return allowed, startup


def launch_command(worker_script, grant, owner_path):
    command = [str(NATIVE_PYTHON), '-B', str(worker_script), '--case', grant['case'],
               '--output', grant['output'], '--campaign-owner', str(owner_path),
               '--worker-token', grant['workerToken'], '--launch']
    if grant.get('control'):
        command.extend(['--control', grant['control']])
    if grant.get('role') == 'isolation_probe':
        command.append('--isolation-probe')
    return command


def new_grant(case, output, worker_token, campaign_token, *, probe=False, control=None, trusted_reference=None):
    grant = {'case': case, 'output': str(output), 'workerToken': worker_token,
             'campaignToken': campaign_token, 'status': 'reserved', 'createdUtc': utc(),
             'isolationProbe': bool(probe)}
    if probe:
        grant['role'] = 'isolation_probe'
    if control is not None:
        grant['control'] = str(control)
    if trusted_reference is not None:
        grant['trustedControlReference'] = trusted_reference
    return grant


def probe_pair_reservation(actual, budget):
    required = {'availablePhysicalGiB': 8. + 2*budget['physicalGiB'],
                'commitHeadroomGiB': 6. + 2*budget['commitGiB'],
                'DfreeGiB': 50. + 2*budget['diskGiB']}
    return {'actual': actual, 'required': required, 'twoProbeReservation': True,
            'passed': all(actual[k] >= v for k, v in required.items())}


def verify_probe_caches(environments):
    if len(environments) != MAXIMUM_WORKERS:
        raise ValueError('Three actual probe cache records required')
    for key in ('TEMP', 'TMP', 'NUMBA_CACHE_DIR', 'MPLCONFIGDIR'):
        if not all(key in e and isinstance(e[key], str) and e[key] for e in environments):
            raise ValueError('Probe cache/environment evidence missing: ' + key)
        if len({str(Path(e[key]).resolve()).casefold() for e in environments}) != MAXIMUM_WORKERS:
            raise ValueError('Probe cache/environment collision: ' + key)


def exit_witness_path(output, campaign):
    """An early grant failure may correctly leave no case directory at all."""
    output = Path(output)
    return output / 'actual_retained_child_exit.json' if output.is_dir() else Path(campaign) / (output.name + '_actual_retained_child_exit.json')


def validate_reference_case_names(cases, original_rows):
    expected_rows = {row['name']: row for row in original_rows if not row['control']}
    names = [record.get('studyCase', {}).get('name') for record in cases]
    if len(names) != 6 or len(set(names)) != 6 or set(names) != set(EXPECTED_REFERENCED_CASES):
        raise ValueError('Exactly six unique predeclared prior designs are required')
    for record in cases:
        row = record['studyCase']
        if (row != expected_rows[row['name']] or record.get('status') != 'completed'
                or record.get('actualDriverExitCode') != 0):
            raise ValueError('A prior reference is not an unchanged qualified original design')
    return names


def qualified_names(receipt):
    return [record['studyCase']['name'] for record in
            (*receipt['referencedCases'], *receipt['cases'])
            if record.get('status') == 'completed']


def final_design_set_passes(receipt, rows):
    expected = {row['name'] for row in rows if not row['control']}
    validate_reference_case_names(receipt['referencedCases'], rows)
    fresh = receipt['cases']
    names = qualified_names(receipt)
    if (len(fresh) != 22 or len(names) != 28 or len(set(names)) != 28
            or set(names) != expected or not receipt.get('nativeParallelIsolationPassed')):
        return False
    referenced = set(EXPECTED_REFERENCED_CASES)
    return all(record.get('status') == 'completed' and record.get('actualDriverExitCode') == 0
               and record['studyCase']['name'] not in referenced for record in fresh)


def validate_drain_request(request, owner):
    if (request.get('schema') != 'isolated-nan-supported-drain-request-v1'
            or request.get('campaignToken') != owner['campaignToken']
            or request.get('stopNewAdmissionsOnly') is not True
            or request.get('terminateOwnedChildren') is not False):
        raise ValueError('Supported drain request must match this exact campaign')
    wanted = request.get('coordinatorIdentity', {})
    actual = owner['coordinatorIdentity']
    if any(wanted.get(key) != actual.get(key) for key in ('pid', 'rawCreationFILETIME', 'image')):
        raise ValueError('Supported drain request target identity differs')
    return request


def abort_waiting_probes(campaign, campaign_token, active, reason):
    # This cooperative message affects ONLY new diagnostic sessions that have
    # not crossed the barrier. Their own original close() handles their resources.
    if (campaign / 'probe_barrier_release.json').exists():
        return
    tokens = sorted(token for token, item in active.items()
                    if item['grant'].get('role') == 'isolation_probe')
    target = campaign / 'probe_barrier_abort.json'
    if tokens and not target.exists():
        write(target, {'schema': 'isolated-nan-probe-abort-v1',
                       'campaignToken': campaign_token, 'workerTokens': tokens,
                       'reason': reason, 'createdUtc': utc(), 'designAdmissionPassed': False})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args(argv)
    config = load(args.config)
    if config.get('schema') != 'isolated-nan-three-worker-continuation-config-v1':
        raise ValueError('Explicit coordinator configuration required')
    if config.get('maximumWorkers') != MAXIMUM_WORKERS:
        raise ValueError('Predeclared continuation width must be exactly three')
    if config.get('requiredIsolationWorkers') != MAXIMUM_WORKERS:
        raise ValueError('Actual three-way native isolation is mandatory')
    if config.get('probeBarrierTimeoutSeconds') != PROBE_BARRIER_TIMEOUT_SECONDS:
        raise ValueError('The original 300-second diagnostic barrier timeout is fixed')
    if tuple(config.get('referencedCaseNames', [])) != EXPECTED_REFERENCED_CASES:
        raise ValueError('Exactly the six predeclared prior designs must be referenced')
    budget_keys = {'physicalGiB', 'commitGiB', 'diskGiB'}
    if (set(config['additionalWorkerBudget']) != budget_keys
            or any(not isinstance(v, (int, float)) or v < 6. or v > 128. for v in config['additionalWorkerBudget'].values())):
        raise ValueError('Conservative positive per-worker resource budgets required')
    study = load(ORIGINAL / 'study.json')
    rows = study['caseMatrix']
    if rows[0]['name'] != CONTROL or sum(bool(r['control']) for r in rows) != 1:
        raise ValueError('Exact one control-first original matrix required')
    for key, value in {'stepsPerCycle': 640, 'cycles': 3, 'spanPanels': 20,
                       'chordPanels': 8, 'structuralSubsteps': 4}.items():
        if study.get(key) != value:
            raise ValueError('Original numerical protocol changed')
    if len(rows) != 29:
        raise ValueError('Require original control plus 28 unique designs')
    plan = {'schema': 'isolated-nan-parallel-study-plan-v1', 'nativeExecuted': False,
            'referencedControlOnly': True, 'newFullControlExecuted': False,
            'freshConcurrentIsolationProbesRequired': True, 'designCaseCount': len(rows)-1, 'referencedDesignCount': 6, 'newDesignCount': 22,
            'maximumWorkers': MAXIMUM_WORKERS, 'requiredIsolationWorkers': MAXIMUM_WORKERS, 'config': binding(args.config),
            'originalStudy': binding(ORIGINAL / 'study.json'), 'modelChanged': False,
            'workerScript': config['workerScript'], 'resources': config['additionalWorkerBudget'],
            'rawEvidenceRetained': True}
    if not args.launch:
        print(json.dumps(plan, indent=2))
        return 0
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise ValueError('Exact native Python is required')
    support = native_support()
    ready = load(config['sourceReadiness'])
    if (ready.get('parallelSourceChecksPassed') is not True
            or ready.get('isolationSourceMockChecksPassed') is not True
            or ready.get('nativeScientificPassClaimed') is not False
            or ready.get('maximumWorkers') != MAXIMUM_WORKERS
            or ready.get('requiredIsolationWorkers') != MAXIMUM_WORKERS):
        raise ValueError('Sealed worker/coordinator isolation readiness absent')
    sources = ready['sourceBindings']
    verify_sources(sources)
    if str(Path(__file__).resolve()) not in sources or str(Path(config['workerScript']).resolve()) not in sources:
        raise ValueError('Coordinator and worker must both belong to the sealed packet')
    me = WinProcesses().identity(os.getpid())
    if not me or not me['live']:
        raise ValueError('Fresh coordinator identity unavailable')
    token = 'nanp_' + uuid.uuid4().hex
    campaign = ORIGINAL / 'runs' / ('p_' + uuid.uuid4().hex[:16])
    campaign.mkdir(parents=True, exist_ok=False)
    owner_path = campaign / 'campaign_owner.json'
    owner = {'schema': 'isolated-nan-parallel-campaign-owner-v1', 'campaignToken': token,
             'coordinatorIdentity': me, 'status': 'waiting_resource_closure', 'createdUtc': utc(),
             'sourceBindings': sources, 'sourceReadiness': binding(config['sourceReadiness']),
             'grants': {}, 'globalLeases': [str(p) for p in support.LOCKS],
             'maximumWorkers': MAXIMUM_WORKERS, 'requiredIsolationWorkers': MAXIMUM_WORKERS,
             'probeBarrierTimeoutSeconds': PROBE_BARRIER_TIMEOUT_SECONDS,
             'originalNumericalProtocol': binding(ORIGINAL / 'study.json'),
             'modelChanged': False}
    write(owner_path, owner)
    write(PACKET / 'coordinator_owner.json', {'campaign': str(campaign), 'owner': str(owner_path), 'identity': me, 'createdUtc': utc()})
    lock = PACKET / '.coordinator.lock'
    with lock.open('x', encoding='utf-8') as stream:
        json.dump({'identity': token, 'pid': os.getpid(), 'createdUtc': utc()}, stream)
    active = {}
    acquired = []
    code = 1
    receipt = {'schema': 'isolated-nan-three-worker-continuation-execution-v1', 'campaignToken': token,
               'output': str(campaign), 'startedUtc': utc(), 'sourceBindings': sources,
               'sourceReadiness': binding(config['sourceReadiness']),
               'plan': plan, 'cases': [], 'status': 'waiting_resource_closure',
               'controlPassed': False, 'isolationProbes': [], 'nativeParallelIsolationPassed': False,
               'referencedControlOnly': True, 'newFullControlExecuted': False,
               'referencedCases': [], 'newDesignCount': 22, 'referencedDesignCount': 6,
               'requiredIsolationWorkers': MAXIMUM_WORKERS, 'all28CaseNames': [],
               'actualDriverExitCode': None, 'ownershipReleased': False}
    failure = None
    control = None
    probes_inserted = False
    budget = config['additionalWorkerBudget']
    def status(phase, **extra):
        receipt['status'] = phase
        write(campaign / 'execution_receipt.json', receipt)
        write(PACKET / 'progress.json', {'updatedUtc': utc(), 'phase': phase, 'campaign': str(campaign),
              'completedCases': [x['studyCase']['name'] for x in (*receipt['referencedCases'], *receipt['cases']) if x['status'] == 'completed'],
              'activeCases': [x['grant']['case'] for x in active.values()],
              'remainingCases': [x['name'] for x in pending], 'controlPassed': control is not None,
              'referencedControlOnly': True, 'newFullControlExecuted': False,
              'maximumWorkers': MAXIMUM_WORKERS, 'referencedCaseNames': [x['studyCase']['name'] for x in receipt['referencedCases']], **extra})
    pending = [row for row in rows[1:] if row['name'] not in EXPECTED_REFERENCED_CASES]
    if len(pending) != 22:
        raise ValueError('Continuation must queue exactly22 disjoint new designs')
    drain_requested = None
    probe_started = None
    try:
        # This is a fresh recovery, not a resume of the interrupted orchestrator.
        # No source, old result, old receipt or archived live flag is rewritten.
        while (not Path(config['priorDesignReferences']).exists()
               or not Path(config['trustedControlReference']).exists()
               or not Path(config['fluentClosure']).exists()):
            status('waiting_actual_prior_owner_drain_and_closed_references')
            time.sleep(30)
        references = source_module(PACKET / 'handover/closed_reference_set.py', 'nan_expansion_closed_references')
        prior = references.verify_closed_reference_set(config['priorDesignReferences'], rows)
        validate_reference_case_names(prior['cases'], rows)
        receipt['referencedCases'] = prior['cases']
        owner['priorDesignReferences'] = binding(config['priorDesignReferences'])
        receipt['priorDesignReferences'] = owner['priorDesignReferences']
        common = source_module(Path(config['workerScript']).parent / 'worker_common.py', 'nan_recovery_worker_reference_validation')
        owner['trustedControlReference'] = binding(config['trustedControlReference'])
        reference = load(config['trustedControlReference'])
        control = Path(reference['controlOutput']).resolve()
        old_control_result = common.verify_closed_control(control)
        trusted = common.verify_trusted_control_reference(owner,
            {'trustedControlReference': owner['trustedControlReference']}, control, old_control_result)
        owner['closedControlExecution'] = trusted['actualParentExitBinding']
        owner['referencedControlOnly'] = True
        owner['newFullControlExecuted'] = False
        receipt['referencedControl'] = owner['trustedControlReference']
        receipt['trustedControlReference'] = owner['trustedControlReference']
        receipt['closedControlExecution'] = owner['closedControlExecution']
        receipt['controlPassed'] = True
        cfd = Path(config['fluentCampaign'])
        closure = verify_fluent_closure(config['fluentClosure'], cfd)
        owner.update(fluentResourceClosureVerified=True, fluentClosureProof=closure)
        support.baseline_closed()
        container_inventory(set())
        foreign = [str(p) for p in (*support.LOCKS, *support.FOREIGN_LOCKS) if p.exists()]
        if foreign:
            raise RuntimeError('Existing native lease retained: ' + json.dumps(foreign))
        acquired = support.acquire(token)
        owner['status'] = 'running'
        write(owner_path, owner)
        receipt['fluentClosureProof'] = closure
        receipt['priorDesignReferences'] = owner['priorDesignReferences']
        while pending or active:
            actual = resources()
            if drain_requested is None and Path(config['drainRequest']).exists():
                drain_requested = validate_drain_request(load(config['drainRequest']), owner)
                receipt['supportedDrainRequest'] = binding(config['drainRequest'])
                receipt['operationalDrainOnly'] = True
                # Pending cases remain explicit; they are never silently discarded.
                receipt['notExecutedPendingCaseNames'] = [x['name'] for x in pending]
            # Low resource observations stop future admissions; running solvers retain
            # their own original guards and finish under their real Popen ownership.
            for item in list(active.values()):
                item['minimumPhysicalGiB'] = min(item['minimumPhysicalGiB'], actual['availablePhysicalGiB'])
                item['minimumCommitGiB'] = min(item['minimumCommitGiB'], actual['commitHeadroomGiB'])
                process = item['process']
                if process.poll() is None:
                    continue
                actual_code = process.wait()
                for stream in item['streams']:
                    stream.close()
                write(exit_witness_path(item['output'], campaign), {'schema': 'actual-retained-isolated-nan-child-exit-v1',
                      'completedUtc': utc(), 'actualChildPid': process.pid, 'actualExitCode': actual_code,
                      'actualRetainedPopenWaitReturned': True, 'command': item['command'],
                      'workerToken': item['grant']['workerToken'], 'campaignToken': token,
                      'output': str(item['output'])})
                record = {'studyCase': item['row'], 'output': str(item['output']),
                          'workerToken': item['grant']['workerToken'], 'status': 'failed',
                          'actualDriverExitCode': actual_code,
                          'actualParentExit': binding(exit_witness_path(item['output'], campaign))}
                try:
                    verify_sources(sources)
                    record['verification'] = verify_worker(item['output'], item['grant'], token, actual_code, sources)
                    record['status'] = 'completed'
                    if item['row']['control'] and item['grant'].get('role') != 'isolation_probe':
                        control = item['output']
                        receipt['controlPassed'] = True
                        owner['closedControlExecution'] = binding(item['output'] / 'actual_retained_child_exit.json')
                        # Never shrink the configured budget from one observation.
                        # Capture adverse whole-machine deltas as an additional bound.
                        budget = {**budget,
                                  'physicalGiB': max(budget['physicalGiB'], 1.25 * max(0., item['startResources']['availablePhysicalGiB'] - item['minimumPhysicalGiB']) + 2.),
                                  'commitGiB': max(budget['commitGiB'], 1.25 * max(0., item['startResources']['commitHeadroomGiB'] - item['minimumCommitGiB']) + 2.)}
                        receipt['observedControlAdmissionBudget'] = budget
                except BaseException as error:
                    record['error'] = {'type': type(error).__name__, 'message': str(error)}
                    failure = record['error']
                owner['grants'][item['grant']['workerToken']]['status'] = record['status']
                if item['grant'].get('role') == 'isolation_probe':
                    receipt['isolationProbes'].append(record)
                else:
                    receipt['cases'].append(record)
                del active[item['grant']['workerToken']]
                write(owner_path, owner)
                print(json.dumps({'event': 'actual_worker_returned', 'case': item['row']['name'],
                                  'actualExitCode': actual_code, 'verifiedStatus': record['status']}), flush=True)
            if drain_requested is not None:
                if not active:
                    break
                abort_waiting_probes(campaign, token, active, 'supported operational drain requested')
                status('supported_drain_waiting_actual_owned_children', resources=actual)
                time.sleep(15)
                continue
            if control is not None and not probes_inserted:
                probes = [{**rows[0], '_role': 'isolation_probe', '_probeNumber': i} for i in (1, 2, 3)]
                pending[0:0] = probes
                probes_inserted = True
            probes_active = [x for x in active.values() if x['grant'].get('role') == 'isolation_probe']
            barrier_path = campaign / 'probe_barrier_release.json'
            if (probe_started is not None and not barrier_path.exists() and probes_active
                    and time.monotonic() - probe_started >= PROBE_ABORT_AT_SECONDS):
                abort_waiting_probes(campaign, token, active, 'third-probe admission/barrier not established within bounded300s window')
                failure = {'type': 'ThreeWayProbeBarrierAdmissionTimeout',
                           'message': 'No design admitted; new diagnostic probes receive genuine cooperative abort'}
            if len(probes_active) == MAXIMUM_WORKERS and not barrier_path.exists() and not failure:
                ready_paths = [x['output'] / 'probe_ready.json' for x in probes_active]
                if all(p.exists() for p in ready_paths):
                    allowed, startup = exact_owned_containers(active)
                    if startup or len(allowed) != MAXIMUM_WORKERS:
                        raise ValueError('Three independent exact native probe owners not established')
                    observed = container_inventory(allowed)
                    present = {x['containerName'] for x in observed['actualNativeContainers']}
                    if present == allowed:
                        release = {'schema': 'isolated-nan-probe-release-v1', 'campaignToken': token,
                                   'workerTokens': sorted(x['grant']['workerToken'] for x in probes_active),
                                   'actualConcurrentDockerPresenceConfirmed': True, 'requiredIsolationWorkers': MAXIMUM_WORKERS, 'releasedUtc': utc(),
                                   'actualDockerObservation': observed,
                                   'probeReadyBindings': [binding(p) for p in ready_paths]}
                        write(barrier_path, release)
                        owner['nativeIsolationBarrier'] = binding(barrier_path)
                        write(owner_path, owner)
            if len(receipt['isolationProbes']) == MAXIMUM_WORKERS and not receipt['nativeParallelIsolationPassed']:
                if not all(x['status'] == 'completed' for x in receipt['isolationProbes']) or not barrier_path.exists():
                    failure = {'type': 'NativeParallelIsolationFailed', 'message': 'Three actually concurrent closed equivalent probes required'}
                else:
                    probe_outputs = [Path(x['output']) for x in receipt['isolationProbes']]
                    names = [load(p / 'probe_ready.json')['containerName'] for p in probe_outputs]
                    environments = [load(p / 'worker_result.json').get('environmentOverrides', {}) for p in probe_outputs]
                    if len(set(names)) != MAXIMUM_WORKERS or len({str(p.resolve()) for p in probe_outputs}) != MAXIMUM_WORKERS:
                        raise ValueError('Probe outputs or containers collided')
                    verify_probe_caches(environments)
                    isolation = {'schema': 'actual-closed-parallel-native-isolation-v1', 'completedUtc': utc(),
                                 'requiredIsolationWorkers': MAXIMUM_WORKERS, 'requiredWorkerCount': MAXIMUM_WORKERS,
                                 'allActualRetainedChildExitCodesZero': True, 'allPrefixSourceEquivalent': True,
                                 'allThreeIndependentCachesConfirmed': True,
                                 'actualConcurrentNativeContainersProven': binding(barrier_path),
                                 'probeResults': [x['verification']['workerResult'] for x in receipt['isolationProbes']],
                                 'actualParentExits': [binding(p / 'actual_retained_child_exit.json') for p in probe_outputs],
                                 'nativeParallelIsolationPassed': True, 'notStudyCases': True}
                    write(campaign / 'parallel_isolation_assessment.json', isolation)
                    receipt['nativeParallelIsolationPassed'] = True
                    owner['nativeParallelIsolationAssessment'] = binding(campaign / 'parallel_isolation_assessment.json')
                    receipt['nativeParallelIsolationAssessment'] = owner['nativeParallelIsolationAssessment']
                    write(owner_path, owner)
            if failure:
                pending.clear()
                if not active:
                    break
                status('failure_preserved_draining_already_owned_workers', failure=failure)
                time.sleep(15)
                continue
            if pending and Path(config['drainRequest']).exists():
                # Recheck after potentially slow closed-output verification and
                # immediately before starting another admission transaction.
                drain_requested = validate_drain_request(load(config['drainRequest']), owner)
                receipt['supportedDrainRequest'] = binding(config['drainRequest'])
                receipt['operationalDrainOnly'] = True
                receipt['notExecutedPendingCaseNames'] = [x['name'] for x in pending]
                continue
            if pending:
                allowed, startup = exact_owned_containers(active)
                next_row = pending[0]
                is_probe = next_row.get('_role') == 'isolation_probe'
                control_gate = next_row['control'] or (control is not None and receipt['nativeParallelIsolationPassed'])
                check = admission(actual, len(active), budget, 1 if next_row['control'] and not is_probe else MAXIMUM_WORKERS)
                if is_probe and not active:
                    # Reserve both full conservative worker budgets before the
                    # first probe enters its barrier, avoiding a one-worker wait
                    # that could never safely admit its partner.
                    check = {**check, **probe_pair_reservation(actual, budget)}
                if not startup and control_gate and check['passed']:
                    verify_sources(sources)
                    fluent_absent()
                    container_inventory(allowed)
                    output = campaign / ('c_' + uuid.uuid4().hex[:16])
                    # The worker owns creation of its fresh case output directory.
                    grant_token = uuid.uuid4().hex
                    grant = new_grant(next_row['name'], output, grant_token, token,
                                      probe=is_probe, control=control,
                                      trusted_reference=owner['trustedControlReference'])
                    owner['grants'][grant_token] = grant
                    write(owner_path, owner)
                    command = launch_command(Path(config['workerScript']), grant, owner_path)
                    streams = [(campaign / (output.name + '.stdout.log')).open('xb'),
                               (campaign / (output.name + '.stderr.log')).open('xb')]
                    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8',
                                       OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMBA_NUM_THREADS='4')
                    try:
                        process = subprocess.Popen(command, stdout=streams[0], stderr=streams[1], stdin=subprocess.DEVNULL,
                                                   env=environment, cwd=PACKET,
                                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                    except BaseException:
                        for stream in streams:
                            stream.close()
                        raise
                    pending.pop(0)
                    if is_probe and probe_started is None:
                        probe_started = time.monotonic()
                    grant['status'] = 'running'
                    grant['actualChildPid'] = process.pid
                    grant['childIdentity'] = WinProcesses().identity(process.pid)
                    write(owner_path, owner)
                    active[grant_token] = {'row': next_row, 'grant': grant, 'output': output, 'process': process,
                                          'streams': streams, 'command': command, 'startResources': actual,
                                          'minimumPhysicalGiB': actual['availablePhysicalGiB'],
                                          'minimumCommitGiB': actual['commitHeadroomGiB']}
                    print(json.dumps({'event': 'fresh_isolated_worker_started', 'case': next_row['name'],
                                      'actualChildPid': process.pid, 'output': str(output), 'admission': check}), flush=True)
                    status('running_isolation_probes' if is_probe else 'running_control' if next_row['control'] else 'running_parallel_designs', resources=actual)
                    continue
                status('running_or_waiting_resource_admission', resources=actual, admission=check,
                       startupOwnershipPending=startup, waitingForControl=not control_gate)
            else:
                status('draining_actual_workers', resources=actual)
            time.sleep(15)
        if drain_requested is not None:
            receipt['status'] = 'operationally_drained'
            receipt['notExecutedPendingCaseNames'] = [x['name'] for x in pending]
            receipt['qualifiedCaseNames'] = qualified_names(receipt)
            code = 3
        elif failure:
            receipt['failure'] = failure
            receipt['status'] = 'failed'
            code = 1
        elif final_design_set_passes(receipt, rows):
            # Rebind the immutable references and every new retained child receipt
            # at final closure; an old qualification is never silently promoted.
            verify_bound(owner['priorDesignReferences'])
            prior_at_close = references.verify_closed_reference_set(config['priorDesignReferences'], rows)
            if prior_at_close['cases'] != receipt['referencedCases']:
                raise ValueError('Prior qualified reference set changed during this continuation')
            for record in receipt['cases']:
                verify_bound(record['actualParentExit'])
                verify_bound(record['verification']['workerResult'])
            receipt['all28CaseNames'] = qualified_names(receipt)
            receipt['status'] = 'completed'
            code = 0
        else:
            raise RuntimeError('No all-case completion evidence')
    except BaseException as error:
        receipt.update(status='failed', failure={'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        # Never abandon a child or replace an actual exit with PID disappearance.
        for item in active.values():
            actual_code = item['process'].wait()
            for stream in item['streams']:
                stream.close()
            witness = exit_witness_path(item['output'], campaign)
            write(witness, {'schema': 'actual-retained-isolated-nan-child-exit-v1',
                  'completedUtc': utc(), 'actualChildPid': item['process'].pid,
                  'actualExitCode': actual_code, 'actualRetainedPopenWaitReturned': True,
                  'command': item['command'], 'workerToken': item['grant']['workerToken'],
                  'campaignToken': token, 'output': str(item['output'])})
            record = {'studyCase': item['row'], 'output': str(item['output']),
                      'workerToken': item['grant']['workerToken'], 'status': 'failed',
                      'actualDriverExitCode': actual_code, 'collectedDuringOperationalDrain': True,
                      'actualParentExit': binding(witness)}
            try:
                verify_sources(sources)
                record['verification'] = verify_worker(item['output'], item['grant'], token, actual_code, sources)
                record['status'] = 'completed'
            except BaseException as error:
                record['error'] = {'type': type(error).__name__, 'message': str(error)}
            if item['grant'].get('role') == 'isolation_probe':
                receipt['isolationProbes'].append(record)
            else:
                receipt['cases'].append(record)
            owner['grants'][item['grant']['workerToken']]['status'] = record['status']
        safe = False
        try:
            container_inventory(set())
            verify_sources(sources)
            safe = True
        except BaseException as error:
            receipt['ownershipOrSourceClosureError'] = str(error)
        if safe:
            support.release(acquired, token)
            if lock.exists() and load(lock).get('identity') == token:
                lock.unlink()
        else:
            receipt['retainedOwnershipLocks'] = [str(p) for p in acquired]
            code = 1
            receipt['status'] = 'failed'
        owner.update(status=receipt['status'], ownershipReleased=safe, endedUtc=utc())
        write(owner_path, owner)
        receipt.update(endedUtc=utc(), actualDriverExitCode=code, ownershipReleased=safe)
        write(campaign / 'execution_receipt.json', receipt)
        write(PACKET / 'progress.json', {'updatedUtc': utc(), 'phase': receipt['status'], 'campaign': str(campaign),
              'completedCases': [x['studyCase']['name'] for x in (*receipt['referencedCases'], *receipt['cases']) if x['status'] == 'completed'],
              'controlPassed': receipt['controlPassed'], 'actualDriverExitCode': code,
              'referencedControlOnly': True, 'newFullControlExecuted': False,
              'ownershipReleased': safe})
    print(json.dumps({'status': receipt['status'], 'actualDriverExitCode': code,
                      'ownershipReleased': receipt['ownershipReleased'], 'campaign': str(campaign)}), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
