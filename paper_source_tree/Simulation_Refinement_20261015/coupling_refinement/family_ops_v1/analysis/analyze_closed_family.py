"""Analyze one closed host-operational 160/320/640 family, without solvers.

This explicit host-schema loader preserves the exact canonical v3 numerical model.
It does not rewrite receipts or relabel original case schemas.
Only the frozen mathematical statistics and numeric criteria are reused.
Raw gigabyte frame/trial archives are not opened by this analysis.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parent
NUMERICAL_RUNTIME = RUNTIME.parent / 'v3'
FRESH = RUNTIME.parents[1]
BASE = Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156')
V4 = FRESH / 'experimental_bdf2/v4/runtime_revision'
STATS_PATH = FRESH / 'analysis/assess_explicit_refinement.py'
STATS_SHA = '8136e53e9290806cafbf136c5521143c0cab6180763ab52a4b268f121dfdc056'
POLICY_SHA = '2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f'
CRITERIA_PATH = BASE / '03_cases/verification_criteria_frozen.json'
AXES = ('Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm')
GROUPS = ('total', 'left', 'right')
TIME_KEYS = {'native_dt_s', 'steps_per_cycle', 'resolved_native_dt_s',
             'resolved_structural_dt_s', 'num_intervals', 'num_frames', 'max_wake_rows'}
EXPECTED_LABELS = {160: 'coupled160_twelve_cycles', 320: 'coupled320_twelve_cycles',
                   640: 'coupled640_twelve_cycles'}
CASE_SCHEMA = 'native-same-time-coupled-family-host-operations-v1'
CAMPAIGN_SCHEMA = 'host-operational-twelve-cycle-family-v1'
PROOF_SCHEMA = 'same-time-coupling-native-experiment-v3-canonical-clock'
OPERATIONAL_SCOPE = 'Elapsed host wall-time abort guard only; physical model, native numerical kernels and numerical acceptance policy unchanged'
SHORT_GATE_SCHEMA = 'host-operational-short-gate-after-exact-timeout-v1'
TIMEOUT_MESSAGE = 'Coupled experiment wall guard exceeded before new physical interval'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def binding(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': sha(path), 'bytes': path.stat().st_size}


def statistics():
    require(sha(STATS_PATH) == STATS_SHA, 'Frozen mathematical statistics source changed.')
    spec = importlib.util.spec_from_file_location('frozen_explicit_refinement_statistics', STATS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_sources(bindings):
    require(isinstance(bindings, dict) and bool(bindings), 'Actual source bindings missing.')
    for path, expected in bindings.items():
        source = Path(path).resolve()
        require(source.is_file() and source.stat().st_size == expected['bytes']
                and sha(source) == expected['sha256'], 'Preserved bound source changed: ' + str(source))


def verify_frozen_closure():
    """Small source files only; never follows output archives as source files."""
    branch = read(V4 / 'branch_manifest.json')
    verify_sources({str(V4 / path): value for path, value in branch['runtimeSourceBindings'].items()})
    donor = V4 / '01_sources/donor_native'
    snapshot = read(donor / 'snapshot_manifest.json')
    for row in snapshot['rows']:
        source = (donor / row['path']).resolve()
        require(source.is_relative_to(donor) and source.is_file() and sha(source) == row['sha256'],
                'Frozen donor source changed: ' + row['path'])
    return {'branch': binding(V4 / 'branch_manifest.json'),
            'donorSnapshot': binding(donor / 'snapshot_manifest.json'),
            'donorRowsVerifiedAtAssessment': len(snapshot['rows'])}


def validate_closed_metadata(receipt, terminal):
    """Pure metadata gate; tests do not manufacture native recording files."""
    require(terminal.get('exit_code') == 0 and terminal.get('session_id') is None,
            'Actual retained family command has not been observed exiting zero.')
    require(receipt.get('schema') == CAMPAIGN_SCHEMA and receipt.get('status') == 'completed'
            and receipt.get('actualDriverExitCode') == 0 and receipt.get('ownershipReleased') is True
            and bool(receipt.get('endedUtc')) and receipt.get('nativeLaunched') is True,
            'Family driver has not completed and released fresh ownership.')
    require(receipt.get('failure') is None, 'Completed family retains a driver failure.')
    require(receipt.get('numericalCouplingPolicySha256') == POLICY_SHA, 'Wrong unchanged v3 numerical coupling policy.')
    require(Path(receipt['numericalRuntime']).resolve() == NUMERICAL_RUNTIME.resolve(), 'Operational driver used another numerical runtime.')
    require(receipt.get('originalConfigurationWallBudgetS') == 3600., 'Original native configuration wall guard changed.')
    budgets = receipt.get('operationalWallBudgetsS', {})
    require(set(budgets) == {'160', '320', '640'}, 'Admitted CLI-derived operational budgets are incomplete.')
    for value in budgets.values(): positive_budget(value)
    queue = receipt.get('queue', [])
    require(len(queue) == 3 and {q.get('label') for q in queue} == set(EXPECTED_LABELS.values()),
            'Admitted operational family queue is incomplete.')
    for steps, label in EXPECTED_LABELS.items():
        row = next(q for q in queue if q['label'] == label)
        require(row.get('stepsPerCycle') == steps and row.get('cycles') == 12
                and row.get('effectiveOperationalWallBudgetS') == budgets[str(steps)],
                'Operational queue does not match its admitted CLI-derived budget.')


def positive_budget(value):
    require(not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value) and value > 0, 'Operational wall budget must be finite positive seconds.')
    return float(value)


def validate_operational_guard(manifest, entry, cfg, receipt, steps):
    budget = positive_budget(receipt['operationalWallBudgetsS'][str(steps)])
    require(cfg.get('wall_budget_s') == 3600.
            and manifest.get('originalConfigurationWallBudgetS') == cfg['wall_budget_s']
            and receipt['originalConfigurationWallBudgetS'] == cfg['wall_budget_s'],
            'Original 3600-second configuration guard was changed or mislabeled.')
    require(entry.get('operationalWallBudgetS') == budget
            and manifest.get('effectiveOperationalWallBudgetS') == budget
            and manifest.get('operationalWallBudgetOverrideS') == budget,
            'Recorded case operational wall guard differs from the admitted CLI-derived driver budget.')
    require(Path(manifest['numericalRuntimeRoot']).resolve() == NUMERICAL_RUNTIME.resolve()
            and manifest.get('operationalOverrideScope') == OPERATIONAL_SCOPE,
            'Operational override scope or numerical runtime identity differs.')
    return {'originalConfigurationWallBudgetS': cfg['wall_budget_s'],
            'effectiveOperationalWallBudgetS': budget, 'overrideScope': OPERATIONAL_SCOPE,
            'verificationScope': 'Exact agreement with CLI-derived admitted driver map, queue and case entry; raw launch command text is not independently recorded in this driver schema.'}


def validate_original_timeout_manifest(manifest):
    """The historical proof stays failed; only this exact host timeout qualifies."""
    failure, metrics, cfg = manifest.get('failure', {}), manifest['metrics'], manifest['resolvedConfig']
    require(manifest.get('status') == 'failed' and failure.get('type') == 'TimeoutError'
            and failure.get('message') == TIMEOUT_MESSAGE and failure.get('attachedFailureEvidence') is None,
            'Original proof is not the exact preserved host-only timeout.')
    require(metrics.get('acceptedPhysicalIntervals') == 933 and metrics.get('acceptedRecordedFrames') == 934
            and metrics.get('requestedExecutedIntervals') == 960 and metrics.get('maximumAcceptedEndpointCouplingIterations') == 4
            and cfg.get('steps_per_cycle') == 320 and cfg.get('cycle_count') == 3 and cfg.get('wall_budget_s') == 3600.,
            'Original timeout counts/configuration differ from the preserved native recording.')
    last = failure.get('lastControllerResult', {})
    require(last.get('iterations') == 4 and last.get('diagnostics', {}).get('converged') is True
            and last.get('finalTrial', {}).get('completed') is True and last.get('raw', {}).get('step') == 933,
            'Original timeout did not follow the recorded completed accepted endpoint.')
    for side in ('left', 'right'):
        state = last['nativeStates'][side]; guard = state.get('structuralGuard', {})
        require(state.get('step') == 3732 and guard.get('nativeStepReturned') is True
                and guard.get('finiteArraysPassed') is True and guard.get('nativeFailureMarkerObserved') is False,
                'Native failure cannot be reclassified as an operational timeout.')


def validate_replacement_gate_header(receipt, terminal, manifest):
    require(receipt.get('schema') == SHORT_GATE_SCHEMA and receipt.get('status') == 'completed'
            and receipt.get('actualDriverExitCode') == 0 and receipt.get('ownershipReleased') is True
            and bool(receipt.get('endedUtc')) and terminal.get('exit_code') == 0 and terminal.get('session_id') is None,
            'Replacement short gate is not an actual closed successful retained command.')
    require(receipt.get('priorPhysicalStateResumed') is False and receipt.get('operationalWallBudgetS') == 7200.
            and receipt.get('originalConfigurationWallBudgetS') == 3600.,
            'Replacement gate has another continuation scope or operational budget.')
    metrics, cfg = manifest['metrics'], manifest['resolvedConfig']
    require(manifest.get('schema') == CASE_SCHEMA and manifest.get('status') == 'completed'
            and manifest.get('failure') is None and manifest.get('explicitLimitedPrefix') is False
            and metrics.get('acceptedPhysicalIntervals') == 960 and metrics.get('acceptedRecordedFrames') == 961
            and metrics.get('completeRequestedExecutedHorizon') is True
            and cfg.get('steps_per_cycle') == 320 and cfg.get('cycle_count') == 3 and cfg.get('wall_budget_s') == 3600.
            and manifest.get('effectiveOperationalWallBudgetS') == manifest.get('operationalWallBudgetOverrideS') == 7200.
            and manifest.get('numericalCouplingPolicySha256') == POLICY_SHA,
            'Replacement full configured three-cycle horizon/guard/policy differs.')


def verify_operational_prerequisites(receipt):
    info = receipt['prerequisites']
    proof = Path(receipt['proofPrerequisite']).resolve()
    component = Path(receipt['componentPrerequisite']).resolve()
    require(proof == Path(info['proofCampaign']).resolve() and proof.is_relative_to(NUMERICAL_RUNTIME/'runs')
            and component == Path(info['componentCampaign']).resolve()
            and component.is_relative_to(RUNTIME.parent/'v1/runs'), 'Operational prerequisite campaign identity differs.')
    bound = info['boundReceiptAndCaseManifests']
    verify_sources(bound)
    for path, value in bound.items():
        require(receipt['sourceBindings'].get(path) == value, 'Prerequisite source/receipt binding differs from admitted driver: '+path)
    require(info.get('originalV3ProofRemainsFailed') is True, 'The original timed-out proof must remain historically failed.')
    for directory in (proof, component):
        for name in ('execution_receipt.json', 'actual_retained_tool_terminal.json'):
            require(str((directory/name).resolve()) in bound, 'Required closed prerequisite binding missing.')
        r, t = read(directory/'execution_receipt.json'), read(directory/'actual_retained_tool_terminal.json')
        expected_exit = 1 if directory == proof else 0
        expected_status = 'failed' if directory == proof else 'completed'
        require(r.get('status') == expected_status and r.get('actualDriverExitCode') == expected_exit
                and r.get('ownershipReleased') is True and bool(r.get('endedUtc'))
                and t.get('exit_code') == expected_exit and t.get('session_id') is None,
                'Bound prerequisite actual execution/closure differs from its preserved outcome.')
        verify_sources(r['sourceBindings'])
    proof_receipt = read(proof/'execution_receipt.json')
    require(proof_receipt.get('schema') == PROOF_SCHEMA and proof_receipt.get('stage') == 'proof'
            and proof_receipt.get('prospectivePolicySha256') == POLICY_SHA, 'Bound proof used another numerical method.')
    labels = {'transaction_identity_641', 'coupled320_prefix7', 'coupled320_three_cycles'}
    require(len(proof_receipt['cases']) == 3 and {x['label'] for x in proof_receipt['cases']} == labels,
            'Bound native implementation proof queue is incomplete.')
    for case in proof_receipt['cases']:
        path = Path(case['result']['output']).resolve()
        label = case['label']
        expected_status = 'failed' if label == 'coupled320_three_cycles' else 'completed'
        require(path.parent == proof and case['result'].get('status') == expected_status, 'Bound proof case identity/status differs.')
        manifest_path = path/'run_manifest.json'
        require(str(manifest_path) in bound and info['proofCases'][case['label']]['manifestSha256'] == sha(manifest_path),
                'Actual proof case manifest is not exactly bound to the family admission.')
        m = read(manifest_path)
        if label != 'coupled320_three_cycles':
            require(m.get('status') == 'completed' and m.get('failure') is None, 'Bound implementation proof case did not complete cleanly.')
        if label == 'transaction_identity_641':
            require(m.get('exactAcceptedReferenceFrames') == 642 and m.get('nativeEquivalenceEstablishedForThisPrefix') is True
                    and {x['endpoint'] for x in m['repeatedTrialChecks'] if x['passed']} == {1, 2, 3, 640, 641},
                    'Bound native transaction identity/wake-wrap proof is incomplete.')
        else:
            if label == 'coupled320_prefix7':
                require(m['metrics']['acceptedPhysicalIntervals'] == 6 and m['metrics']['acceptedRecordedFrames'] == 7
                        and m['metrics']['completeRequestedExecutedHorizon'] is True
                        and m['numericalCouplingPolicySha256'] == POLICY_SHA, 'Bound native coupled prefix is incomplete.')
            else:
                validate_original_timeout_manifest(m)
            own = read(path/'worker_ownership.json')
            require(m['workerOwnership'] == own and own.get('nativeClosed') is True
                    and own.get('actualDockerClientExitCode') == 0
                    and own.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True,
                    'Actual bound proof native worker closure is unconfirmed.')
    replacement = info['replacementShortGate']
    gate = Path(receipt['replacementShortGatePrerequisite']).resolve()
    require(gate == Path(replacement['campaign']).resolve() and gate.is_relative_to(RUNTIME/'runs'),
            'Fresh replacement short-gate campaign identity differs.')
    for name in ('execution_receipt.json', 'actual_retained_tool_terminal.json'):
        require(str((gate/name).resolve()) in bound, 'Closed replacement-gate receipt binding missing.')
    gr, gt = read(gate/'execution_receipt.json'), read(gate/'actual_retained_tool_terminal.json')
    require(Path(gr['componentPrerequisite']).resolve() == component and Path(gr['proofPrerequisite']).resolve() == proof,
            'Replacement gate used other original prerequisites.')
    verify_sources(gr['sourceBindings'])
    require(len(gr['cases']) == 1 and gr['cases'][0]['label'] == 'coupled320_three_cycles_fresh_7200s',
            'Replacement gate must contain exactly one new three-cycle recording.')
    gc = gr['cases'][0]
    gp = Path(gc['result']['output']).resolve()
    require(gp.parent == gate and gc['result'].get('status') == 'completed'
            and gp == Path(replacement['caseOutput']).resolve() and str(gp/'run_manifest.json') in bound
            and sha(gp/'run_manifest.json') == replacement['manifestSha256'],
            'Replacement native case identity/manifest binding differs from actual admission.')
    gm = read(gp/'run_manifest.json')
    validate_replacement_gate_header(gr, gt, gm)
    require(replacement['operationalWallBudgetS'] == 7200. and replacement['acceptedPhysicalIntervals'] == 960,
            'Replacement admitted horizon/budget metadata differs.')
    verify_sources(gm['sourceBindings'])
    go = read(gp/'worker_ownership.json')
    require(gm['workerOwnership'] == go and go.get('nativeClosed') is True and go.get('actualDockerClientExitCode') == 0
            and go.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True,
            'Actual replacement native worker closure is unconfirmed.')
    for label, key, expected in (('aero_only_320', 'completedNativeFrames', 3841),
                                 ('structure_full_drive_320', 'acceptedNativeQuarterSteps', 15360)):
        path = component/label/'run_manifest.json'
        require(str(path.resolve()) in bound, 'Component manifest binding missing from family admission.')
        m = read(path)
        require(m.get('status') == 'completed' and m.get('failure') is None and m.get(key) == expected,
                'Actual bound component full native horizon is incomplete.')
    copy_receipt = read(RUNTIME/'host_copy_receipt.json')
    require(copy_receipt['sourceSha256'] == sha(NUMERICAL_RUNTIME/'coupled_backend.py'),
            'Operational backend ancestry does not match the actually bound canonical numerical host.')
    return {'proofCampaign': str(proof), 'componentCampaign': str(component),
            'exactBoundPrerequisiteEntriesVerified': len(bound), 'proofSchema': PROOF_SCHEMA,
            'originalV3ProofRemainsFailed': True, 'replacementShortGate': replacement,
            'hostCopyReceipt': binding(RUNTIME/'host_copy_receipt.json')}


def require_closed_family(campaign):
    campaign = Path(campaign).resolve(strict=True)
    require(campaign.is_relative_to(RUNTIME / 'runs'), 'Use an explicitly identified independent operational family campaign.')
    receipt = read(campaign / 'execution_receipt.json')
    terminal = read(campaign / 'actual_retained_tool_terminal.json')
    validate_closed_metadata(receipt, terminal)
    require(Path(receipt['output']).resolve() == campaign, 'Actual admitted campaign output path differs from selected directory.')
    verify_sources(receipt['sourceBindings'])
    receipt['_derivedPrerequisiteVerification'] = verify_operational_prerequisites(receipt)
    entries = receipt.get('cases', [])
    require(len(entries) == 3 and {e.get('label') for e in entries} == set(EXPECTED_LABELS.values()),
            'This analysis requires exactly the fresh own 160/320/640 full family.')
    cases = {}
    for steps, label in EXPECTED_LABELS.items():
        entry = next(e for e in entries if e['label'] == label)
        require(entry['result'].get('status') == 'completed', 'Family case did not complete: ' + label)
        directory = Path(entry['result']['output']).resolve(strict=True)
        require(directory.parent == campaign and isinstance(entry.get('caseIdentity'), str) and bool(entry['caseIdentity']),
                'Case result identity/path escaped this fresh campaign.')
        cases[steps] = (directory, entry)
    return campaign, receipt, terminal, cases


def _verify_small_output(directory, manifest, name):
    path = directory / name
    declared = manifest.get('outputs', {}).get(name)
    require(path.is_file() and declared is not None, 'Required v2 recorded output missing: ' + name)
    require(path.stat().st_size == declared['bytes'] and sha(path) == declared['sha256'],
            'Recorded output differs from its completed manifest: ' + name)
    return path


def _resolved_from_case(raw):
    """Re-evaluate the frozen stdlib-only config schema; no native imports."""
    path = V4 / '02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native/configuration.py'
    spec = importlib.util.spec_from_file_location('v4_config_schema_analysis_only', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.FixedWingConfig.from_dict(raw).resolved()


def load_canonical_case(directory, entry, steps_per_cycle, campaign_receipt, stats, criteria):
    """Strict explicit loader for actual new manifest, metrics and CSV schemas."""
    directory = Path(directory).resolve()
    manifest = read(directory / 'run_manifest.json')
    require(manifest.get('schema') == CASE_SCHEMA
            and manifest.get('status') == 'completed' and manifest.get('failure') is None,
            'Not a completed actual canonical-clock v3 coupled native recording.')
    require(manifest.get('explicitLimitedPrefix') is False, 'Limited proof prefixes are not full research cases.')
    require(manifest.get('numericalCouplingPolicySha256') == POLICY_SHA, 'Case used another coupling policy.')
    verify_sources(manifest['sourceBindings'])
    for path, expected in manifest['sourceBindings'].items():
        require(campaign_receipt['sourceBindings'].get(path) == expected,
                'Case source is not bound to the actual retained family driver: ' + path)
    numerical_paths = [NUMERICAL_RUNTIME/'coupling_policy.json', NUMERICAL_RUNTIME/'coupled_backend.py',
                       RUNTIME/'coupled_backend_ops.py', RUNTIME/'host_copy_receipt.json']
    for component in ('structural_interface', 'transactional_aero', 'coupling_controller'):
        numerical_paths.extend(sorted((NUMERICAL_RUNTIME/component).glob('*.py')))
    require(all(str(p.resolve()) in manifest['sourceBindings'] for p in numerical_paths),
            'Case lacks explicit unchanged canonical numerical-source bindings.')
    names = ('resolved_config.json', 'case.json', 'metrics.json', 'history.csv', 'worker_ownership.json', 'initialize_request.json')
    files = {name: _verify_small_output(directory, manifest, name) for name in names}
    cfg, raw_case, metrics, ownership, initialize = [read(files[name]) for name in
        ('resolved_config.json', 'case.json', 'metrics.json', 'worker_ownership.json', 'initialize_request.json')]
    require(cfg == manifest['resolvedConfig'] == _resolved_from_case(raw_case),
            'Actual case/resolved configuration differs from its preserved source schema.')
    operational_guard = validate_operational_guard(manifest, entry, cfg, campaign_receipt, steps_per_cycle)
    require(metrics == manifest['metrics'], 'Metrics file differs from the actual completed case manifest.')
    require(manifest.get('workerOwnership') == ownership and ownership.get('nativeClosed') is True
            and ownership.get('actualDockerClientExitCode') == 0
            and ownership.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True,
            'Fresh owned native worker closure/absence is unconfirmed.')
    require(ownership.get('containerName', '').startswith('v5-coupling-guard-'), 'Unexpected native worker identity.')
    intervals, frames = 12 * steps_per_cycle, 12 * steps_per_cycle + 1
    require(cfg['steps_per_cycle'] == steps_per_cycle and cfg['cycle_count'] == 12
            and cfg['num_intervals'] == intervals and cfg['num_frames'] == frames,
            'Case does not contain the full requested 12-cycle resolution.')
    require(cfg['structural_substeps'] == 4 and cfg['geometry_branch'] == 'live_effective_beam_z',
            'Wrong structural-quarter or live geometry method.')
    require(manifest['requestedFullResearchIntervals'] == manifest['requestedExecutedIntervals'] == intervals,
            'Executed interval horizon is a prefix or differs from configured research horizon.')
    require(metrics.get('explicitLimitedPrefix') is False and metrics.get('completeFullResearchHorizon') is True
            and metrics.get('completeRequestedExecutedHorizon') is True
            and metrics.get('acceptedPhysicalIntervals') == intervals
            and metrics.get('acceptedRecordedFrames') == frames,
            'Full accepted native horizon has not been established.')
    probe_indices = manifest['fourQuarterCheckpointReplayIndicesRequested']
    require(probe_indices == [0, 320] and metrics['successfulFourQuarterReplayProbeIndices'] == probe_indices,
            'Requested native four-quarter replay proofs did not complete.')
    for index in probe_indices:
        proof_path = _verify_small_output(directory, manifest, 'four_quarter_checkpoint_replay_%06d.json' % index)
        proof = read(proof_path)
        require(proof.get('completed') is True
                and len(proof.get('quarterComparisons', [])) == 4
                and all(q['allReturnedNumericalArraysAndClocksExactlyEqual'] for q in proof['quarterComparisons'])
                and proof.get('acceptedStartRestoreComparison', {}).get('allReturnedNumericalArraysAndClocksExactlyEqual') is True,
                'Recorded native checkpoint proof lacks exact returned-array/clock replay.')
    require(entry['result']['acceptedPhysicalIntervals'] == intervals
            and entry['result']['acceptedRecordedFrames'] == frames
            and entry['result'].get('explicitLimitedPrefix') is False,
            'Driver result and actual recorded metrics disagree.')
    dt, frequency = cfg['resolved_native_dt_s'], cfg['frequency_hz']
    require(math.isclose(dt * frequency * steps_per_cycle, 1., rel_tol=0, abs_tol=1e-12)
            and math.isclose(cfg['resolved_structural_dt_s'], dt/4, rel_tol=0, abs_tol=1e-15)
            and math.isclose(cfg['max_wake_rows'] * dt, cfg['resolved_wake_horizon_s'], rel_tol=0, abs_tol=1e-12),
            'Recorded temporal/physical wake resolution is inconsistent.')
    for side in ('left', 'right'):
        require(initialize[side]['dtS'] == dt/4 and initialize[side]['numSteps'] == 4 * intervals
                and initialize[side]['elements'] == cfg['beam_elements']
                and initialize[side]['stiffnessScale'] == cfg['stiffness_scale']
                and initialize[side]['thicknessM'] == cfg['effective_beam_thickness_m'],
                'Native structural initialization differs from declared step/beam parameters.')
    transaction = metrics['aerodynamicTransactionDiagnostics']
    require(transaction.get('state') == 'accepted' and transaction.get('acceptedStep') == intervals
            and transaction.get('acceptedPointCaptureCount') == frames
            and transaction.get('acceptedGammaShiftCount') == frames,
            'Aerodynamic accepted clock/history capture did not commit exactly once per physical frame.')
    counts = metrics['acceptedEndpointCouplingIterations']
    require(len(counts) == intervals and all(type(v) is int and 2 <= v <= 40 for v in counts),
            'Accepted endpoints lack valid completed coupling iteration counts.')
    require(metrics['maximumAcceptedEndpointCouplingIterations'] == max(counts),
            'Maximum accepted coupling iteration count differs from its complete ledger.')
    with files['history.csv'].open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        rows = list(reader)
    required = ['step', 'time_s', 'phase_rad', *AXES]
    required += [side + '_' + axis for side in ('left', 'right') for axis in AXES]
    required += ['coupling_iterations', 'linear_backward_error']
    require(header and set(required) <= set(header) and len(header) == len(set(header)), 'Unexpected v2 signed-load CSV schema.')
    require(len(rows) == frames, 'Full v2 CSV native frame count differs from completed metrics.')
    arrays = np.asarray([[float(row[name]) for name in header] for row in rows], dtype=float)
    require(np.isfinite(arrays).all(), 'Recorded native CSV contains nonfinite numeric values.')
    columns = {name: arrays[:, i] for i, name in enumerate(header)}
    require(np.array_equal(columns['step'], np.arange(frames)), 'CSV native physical steps skipped or repeated.')
    times = columns['time_s']
    require(np.all(np.diff(times) > 0) and np.max(np.abs(times - np.arange(frames)*dt)) <= 1e-10,
            'Native CSV clock differs from its full configured timestep.')
    require(np.max(np.abs(columns['phase_rad'] - times*2*np.pi*frequency)) <= 1e-9,
            'Recorded unwrapped phase differs from the actual physical clock.')
    require(math.isclose(times[-1], cfg['resolved_duration_s'], rel_tol=0, abs_tol=1e-10)
            and math.isclose(times[-1], metrics['acceptedDurationS'], rel_tol=0, abs_tol=1e-10),
            'Completed configuration/metrics/history clocks disagree.')
    require(np.array_equal(columns['coupling_iterations'][1:], counts)
            and columns['coupling_iterations'][0] == 0
            and np.all((columns['linear_backward_error'] >= 0) & (columns['linear_backward_error'] <= 1e-10)),
            'Accepted CSV iterations or existing native backward-error guard differ from metrics.')
    wrenches = {'total': np.column_stack([columns[axis] for axis in AXES])}
    wrenches.update({side: np.column_stack([columns[side + '_' + axis] for axis in AXES]) for side in ('left', 'right')})
    signed_sum_error = np.max(np.abs(wrenches['total'] - wrenches['left'] - wrenches['right']), axis=0)
    require(np.all(signed_sum_error <= 1e-11 + 1e-10*np.max(np.abs(wrenches['total']), axis=0)),
            'Native total six signed loads differ from independent wing sum.')
    summary = summarize_signed_history(times, wrenches, frequency, stats, criteria)
    declared_raw = {name: value for name, value in manifest['outputs'].items() if name.startswith('raw_outputs/')}
    require(bool(declared_raw), 'Native accepted/trial archive preservation is undeclared.')
    for name, value in declared_raw.items():
        path = (directory / name).resolve()
        require(path.is_relative_to(directory) and path.is_file() and path.stat().st_size == value['bytes'],
                'Declared native archive is missing or its preserved byte size changed: ' + name)
    return {'directory': str(directory), 'manifest': manifest, 'metrics': metrics, 'config': cfg,
            'header': header, 'arrays': arrays, 'times': times, 'wrenches': wrenches,
            'summary': summary, 'inputBindings': {name: binding(path) for name, path in files.items()},
            'manifestBinding': binding(directory / 'run_manifest.json'),
            'operationalGuard': operational_guard,
            'declaredRawArchiveBindingsNotReread': declared_raw,
            'signedIndependentWingSumMaximumErrorByComponent': dict(zip(AXES, signed_sum_error.tolist())),
            'rawArchivesRead': 0}


def summarize_signed_history(times, wrenches, frequency, stats, criteria):
    """Exact frozen piecewise-linear means/RMS, including negative force/moment."""
    complete = math.floor(times[-1] * frequency + 1e-8)
    require(complete == 12, 'Full own research statistics require exactly 12 complete cycles.')
    cycles = []
    for index in range(1, complete+1):
        start, end = (index-1)/frequency, index/frequency
        knots = np.r_[start, times[(times > start) & (times < end)], end]
        entry = {'cycleIndex': index, 'startS': start, 'endS': end, 'groups': {}}
        for group in GROUPS:
            values = np.column_stack([np.interp(knots, times, wrenches[group][:, i]) for i in range(6)])
            entry['groups'][group] = {axis: {'signedMean': stats.exact_linear_mean(values[:, j], knots),
                                                  'signedRms': stats.exact_linear_rms(values[:, j], knots)}
                                      for j, axis in enumerate(AXES)}
        cycles.append(entry)
    final_count = criteria['periodicCycleMean']['finalCompleteCycles']
    means = {group: {axis: float(np.mean([c['groups'][group][axis]['signedMean'] for c in cycles[-final_count:]]))
                    for axis in AXES} for group in GROUPS}
    periodic = []
    policy = criteria['periodicCycleMean']
    for end in sorted(set(policy['completeCycles'] + [complete])):
        if final_count <= end <= complete:
            values = [c['groups']['total']['Fz_N']['signedMean'] for c in cycles[end-final_count:end]]
            mean, spread = float(np.mean(values)), float(np.ptp(values))
            limit = max(policy['absoluteLiftToleranceN'], policy['relativeTolerance']*abs(mean))
            periodic.append({'endingCycle': end, 'cycleIndices': list(range(end-final_count+1, end+1)),
                             'threeCycleSignedMeanN': mean, 'threeCycleRangeN': spread,
                             'limitN': limit, 'passed': spread <= limit})
    phase = np.linspace(0., 1., criteria['refinement']['phaseSamplesPerCycle']+1)
    waveforms = {group: np.column_stack([np.interp((complete-1+phase)/frequency, times, wrenches[group][:, j])
                                       for j in range(6)]) for group in GROUPS}
    return {'completeCycles': complete, 'cycles': cycles, 'finalCycleIndices': [10, 11, 12],
            'finalThreeCycleSignedMeans': means, 'periodicityScreens': periodic,
            'finalPeriodicityPassed': periodic[-1]['passed'], 'phase': phase, 'waveforms': waveforms}


def compatibility(coarse, fine):
    differences = []
    for key in sorted(set(coarse['config']) | set(fine['config'])):
        a, b = coarse['config'].get(key), fine['config'].get(key)
        if a != b:
            differences.append({'key': key, 'coarse': a, 'fine': b,
                                'classification': 'declared_time_resolution' if key in TIME_KEYS else 'incompatible'})
    ma, mb = coarse['manifest'], fine['manifest']
    method_keys = ('schema', 'coupling', 'forceAuthority', 'numericalCouplingPolicySha256',
                   'acceptedWakeExportStride', 'trialWakeGeometryExport', 'physicalModelParametersChanged',
                   'endpointClockPolicy', 'numericalRuntimeRoot', 'originalConfigurationWallBudgetS', 'operationalOverrideScope')
    method_differences = {key: {'coarse': ma.get(key), 'fine': mb.get(key)} for key in method_keys if ma.get(key) != mb.get(key)}
    source_a, source_b = ma['sourceBindings'], mb['sourceBindings']
    source_differences = {key: {'coarse': source_a.get(key), 'fine': source_b.get(key)}
                          for key in sorted(set(source_a) | set(source_b)) if source_a.get(key) != source_b.get(key)}
    errors = []
    if any(d['classification'] == 'incompatible' for d in differences): errors.append('Undeclared non-time configuration differs.')
    if not any(d['classification'] == 'declared_time_resolution' for d in differences): errors.append('No declared time-resolution difference.')
    if method_differences: errors.append('Actual new coupling method/policy metadata differs.')
    if source_differences: errors.append('Actual new bound source identities differ.')
    return {'compatible': not errors, 'declaredVary': ['time'], 'excludedConfigurationKeys': sorted(TIME_KEYS),
            'configurationDifferences': differences, 'methodDifferences': method_differences,
            'sourceDifferences': source_differences, 'errors': errors,
            'recordedOperationalWallGuards': {'coarse': coarse.get('operationalGuard'), 'fine': fine.get('operationalGuard')},
            'operationalWallGuardAffectsNumericalCriteria': False,
            'runtimeScope': 'Cases share one actually closed retained family process and exact canonical v3 numerical sources. Different admitted elapsed-wall abort guards are recorded operational metadata.'}


def assess_pair(coarse, fine, stats, criteria):
    match = compatibility(coarse, fine)
    ref = criteria['refinement']
    ca, fi = coarse['summary'], fine['summary']
    a = ca['finalThreeCycleSignedMeans']['total']['Fz_N']
    b = fi['finalThreeCycleSignedMeans']['total']['Fz_N']
    mean_difference = abs(a-b)
    fine_wave = fi['waveforms']['total'][:, 2]
    error = ca['waveforms']['total'][:, 2] - fine_wave
    wave_difference = stats.exact_linear_rms(error, fi['phase'])
    reference_rms = stats.exact_linear_rms(fine_wave, fi['phase'])
    mean_limit = max(ref['absoluteLiftToleranceN'], ref['relativeMeanTolerance']*abs(b))
    wave_limit = max(ref['absoluteWaveformRmsToleranceN'], ref['relativePhaseWaveformRmsTolerance']*reference_rms)
    mean_pass, wave_pass = mean_difference <= mean_limit, wave_difference <= wave_limit
    all_six = {}
    for j, axis in enumerate(AXES):
        x, y = ca['waveforms']['total'][:, j], fi['waveforms']['total'][:, j]
        difference = stats.exact_linear_rms(x-y, fi['phase'])
        reference = stats.exact_linear_rms(y, fi['phase'])
        all_six[axis] = {'unit': 'N' if j < 3 else 'N m', 'phaseWaveformRmsDifference': difference,
                        'finePhaseWaveformRms': reference,
                        'relativePhaseWaveformRmsDifference': difference/reference if reference else None,
                        'signedCoarseFinalThreeCycleMean': ca['finalThreeCycleSignedMeans']['total'][axis],
                        'signedFineFinalThreeCycleMean': fi['finalThreeCycleSignedMeans']['total'][axis],
                        'newAcceptanceThresholdAdded': False}
    return {'schema': 'host-operational-family-refinement-pair-1', 'compatibility': match,
            'coarseDirectory': coarse['directory'], 'fineDirectory': fine['directory'],
            'meanDifferenceN': mean_difference, 'meanDifferencePercent': 100*mean_difference/abs(b) if b else None,
            'meanLimitN': mean_limit, 'meanPassed': mean_pass,
            'fineWaveformRmsN': reference_rms, 'waveformRmsDifferenceN': wave_difference,
            'waveformRmsDifferencePercent': 100*wave_difference/reference_rms if reference_rms else None,
            'waveformLimitN': wave_limit, 'waveformPassed': wave_pass,
            'compatibleRefinementPairPassed': match['compatible'] and mean_pass and wave_pass,
            'bothFinalPeriodicityScreensPassed': ca['finalPeriodicityPassed'] and fi['finalPeriodicityPassed'],
            'allSixSignedWrenchDifferencesDescriptive': all_six,
            'nativeFSIStabilityEstablished': False, 'physicalValidationEstablished': False}


def resolved_spectrum(values, sample_rate):
    """Signed normalized complex rFFT and exact one-sided Parseval power."""
    values = np.asarray(values, dtype=float)
    require(values.ndim == 1 and len(values) >= 4 and np.isfinite(values).all(), 'Finite complete native cycle samples required.')
    require(math.isfinite(sample_rate) and sample_rate > 0, 'Finite positive native sample rate required.')
    coefficient = np.fft.rfft(values) / len(values)
    frequency = np.fft.rfftfreq(len(values), 1/sample_rate)
    weights = np.full(len(coefficient), 2.)
    weights[0] = 1.
    if len(values) % 2 == 0: weights[-1] = 1.
    with np.errstate(over='ignore', invalid='ignore'):
        power = weights * np.abs(coefficient)**2
        mean_square = float(np.mean(values**2))
    require(np.isfinite(coefficient).all() and np.isfinite(power).all() and math.isfinite(mean_square),
            'Native spectrum/second moment overflowed; no finite diagnostic can be reported.')
    require(math.isclose(float(power.sum()), mean_square, rel_tol=1e-12, abs_tol=1e-24),
            'Complete native FFT failed one-sided Parseval consistency.')
    return frequency, coefficient, power


def spectral_bands(frequency, power, nyquist):
    """Disjoint 500-Hz partition; final band alone includes Nyquist."""
    def integral(mask): return float(np.sqrt(power[mask].sum()))
    disjoint = []
    low = 0.
    while low < nyquist:
        high = min(low + 500., nyquist)
        last = high == nyquist
        mask = (frequency >= low) & ((frequency <= high) if last else (frequency < high))
        disjoint.append({'lowHzInclusive': low, 'highHz': high, 'highInclusive': last,
                         'rms': integral(mask), 'binCount': int(np.count_nonzero(mask))})
        low = high
    bands_power = sum(x['rms']**2 for x in disjoint)
    require(math.isclose(bands_power, float(power.sum()), rel_tol=1e-12, abs_tol=1e-24),
            'Disjoint native spectral bands do not partition the full resolved power.')
    old_resolved = nyquist >= 3500.
    return {'nyquistHz': nyquist, 'disjoint500HzBands': disjoint,
            'fullResolvedRms': integral(np.ones(len(frequency), dtype=bool)),
            'above500HzInclusiveRms': integral(frequency >= 500.) if nyquist >= 500. else None,
            'legacy3000to3500HzHalfOpenRms': integral((frequency >= 3000.) & (frequency < 3500.)) if old_resolved else None,
            'diagnostic3000to3500HzClosedRms': integral((frequency >= 3000.) & (frequency <= 3500.)) if old_resolved else None,
            'legacy3000to3500BandFullyResolved': old_resolved,
            'unresolvedFrequenciesAreNotZero': True}


def _growth(a, b):
    return {'cycle3Rms': a, 'cycle12Rms': b,
            'cycle12OverCycle3': b/a if a is not None and a > 0 and b is not None else None,
            'difference': b-a if a is not None and b is not None else None,
            'acceptanceThreshold': None, 'meaning': 'Descriptive growth only; no retroactive pass/fail criterion.'}


def write_spectra(case, output):
    n = case['config']['steps_per_cycle']
    sample_rate = 1/case['config']['resolved_native_dt_s']
    ledger = {group: {axis: [] for axis in AXES} for group in GROUPS}
    with (output / 'full_resolved_signed_fft.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['group', 'component', 'unit', 'cycle', 'native_samples', 'frequency_hz',
                         'normalized_fft_real', 'normalized_fft_imag', 'one_sided_power', 'nyquist_hz'])
        for group in GROUPS:
            for j, axis in enumerate(AXES):
                unit = 'N' if j < 3 else 'N m'
                for cycle in range(1, 13):
                    # Exclude the repeated cycle endpoint: exactly n native samples.
                    values = case['wrenches'][group][(cycle-1)*n:cycle*n, j]
                    frequency, coefficient, power = resolved_spectrum(values, sample_rate)
                    writer.writerows([group, axis, unit, cycle, n, float(f), float(c.real), float(c.imag), float(p), sample_rate/2]
                                     for f, c, p in zip(frequency, coefficient, power))
                    bands = spectral_bands(frequency, power, sample_rate/2)
                    ledger[group][axis].append({'cycle': cycle, 'unit': unit, **bands})
    growth = {group: {} for group in GROUPS}
    for group in GROUPS:
        for axis in AXES:
            a, b = ledger[group][axis][2], ledger[group][axis][11]
            growth[group][axis] = {'fullResolved': _growth(a['fullResolvedRms'], b['fullResolvedRms']),
                'above500HzInclusive': _growth(a['above500HzInclusiveRms'], b['above500HzInclusiveRms']),
                'legacy3000to3500HzHalfOpen': _growth(a['legacy3000to3500HzHalfOpenRms'], b['legacy3000to3500HzHalfOpenRms']),
                'diagnostic3000to3500HzClosed': _growth(a['diagnostic3000to3500HzClosedRms'], b['diagnostic3000to3500HzClosedRms']),
                'disjoint500HzBands': [{'lowHzInclusive': x['lowHzInclusive'], 'highHz': x['highHz'],
                                       'highInclusive': x['highInclusive'], **_growth(x['rms'], y['rms'])}
                                      for x, y in zip(a['disjoint500HzBands'], b['disjoint500HzBands'])]}
    write(output / 'native_cycle_band_ledger.json', ledger)
    write(output / 'descriptive_cycle3_to12_growth.json', growth)
    return ledger, growth


def plots(cases, spectral, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors = {160: '#2364AA', 320: '#D66B32', 640: '#168A80'}
    for kind in ('signed_final_cycle', 'signed_cycle_means', 'full_resolved_final_cycle_fft', 'descriptive_high_frequency_growth'):
        fig, axes = plt.subplots(2, 3, figsize=(12, 6.5), constrained_layout=True)
        for j, axis_name in enumerate(AXES):
            ax = axes.flat[j]
            unit = 'N' if j < 3 else 'N m'
            for steps, case in cases.items():
                color, label = colors[steps], str(steps) + ' intervals/cycle'
                if kind == 'signed_final_cycle':
                    ax.plot(case['summary']['phase']*360, case['summary']['waveforms']['total'][:, j], color=color, label=label)
                    ax.set(xlabel='Unshifted cycle phase (deg)', ylabel=unit)
                elif kind == 'signed_cycle_means':
                    means = [c['groups']['total'][axis_name]['signedMean'] for c in case['summary']['cycles']]
                    ax.plot(range(1, 13), means, '-o', ms=3, color=color, label=label)
                    ax.set(xlabel='Complete cycle', ylabel='Signed mean (' + unit + ')')
                elif kind == 'full_resolved_final_cycle_fft':
                    n = steps
                    frequency, coefficient, power = resolved_spectrum(case['wrenches']['total'][11*n:12*n, j], 1/case['config']['resolved_native_dt_s'])
                    amplitude = np.sqrt(power)
                    nonzero = amplitude > 0
                    ax.semilogy(frequency[nonzero], amplitude[nonzero], color=color, label=label)
                    ax.set(xlabel='Resolved native frequency (Hz)', ylabel='One-sided bin RMS (' + unit + ')')
                else:
                    rows = spectral[steps]['total'][axis_name]
                    values = np.array([r['above500HzInclusiveRms'] for r in rows])
                    positive = values > 0
                    ax.semilogy(np.arange(1, 13)[positive], values[positive], '-o', ms=3, color=color, label=label)
                    ax.set(xlabel='Complete cycle', ylabel='Resolved ≥500 Hz RMS (' + unit + ')')
            ax.set_title(axis_name)
            ax.grid(alpha=.2)
            if j == 0: ax.legend(fontsize=7)
        fig.suptitle('Actual closed native family — canonical v3 numerics — ' + kind.replace('_', ' '), fontsize=12)
        fig.savefig(output / (kind + '.png'), dpi=180)
        fig.savefig(output / (kind + '.pdf'))
        plt.close(fig)


def analyze_closed_family(campaign):
    campaign, receipt, terminal, entries = require_closed_family(campaign)
    stats = statistics()
    criteria = stats.criteria_from(CRITERIA_PATH)
    frozen_closure = verify_frozen_closure()
    cases = {steps: load_canonical_case(path, entry, steps, receipt, stats, criteria)
             for steps, (path, entry) in entries.items()}
    pairs = {str(a) + '_to_' + str(b): assess_pair(cases[a], cases[b], stats, criteria)
             for a, b in ((160, 320), (320, 640))}
    output = campaign / 'analysis_closed_family'
    require(not output.exists(), 'Analysis is append-only; output already exists.')
    output.mkdir(exist_ok=False)
    spectral, growth, public_cases = {}, {}, {}
    for steps, case in cases.items():
        folder = output / str(steps)
        folder.mkdir()
        # Every CSV numeric column is preserved, including all independent wing
        # six-load vectors, structural diagnostics and iteration counts.
        np.savez_compressed(folder / 'all_native_history_arrays.npz', header=np.asarray(case['header']),
                            all_columns=case['arrays'], times=case['times'],
                            total_wrench=case['wrenches']['total'], left_wrench=case['wrenches']['left'],
                            right_wrench=case['wrenches']['right'])
        summary = {k: v for k, v in case['summary'].items() if k not in ('phase', 'waveforms')}
        write(folder / 'signed_cycle_statistics.json', summary)
        with (folder / 'final_cycle_unshifted_160_intervals.csv').open('x', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream)
            writer.writerow(['phase_fraction', 'phase_deg'] + [g + '_' + axis for g in GROUPS for axis in AXES])
            writer.writerows([phase, phase*360, *[float(case['summary']['waveforms'][g][i, j]) for g in GROUPS for j in range(6)]]
                             for i, phase in enumerate(case['summary']['phase']))
        spectral[steps], growth[steps] = write_spectra(case, folder)
        public_cases[str(steps)] = {'directory': case['directory'], 'inputBindings': case['inputBindings'],
            'manifestBinding': case['manifestBinding'], 'completeCycles': 12, 'nativeFrames': len(case['times']),
            'operationalGuard': case['operationalGuard'],
            'declaredRawArchiveBindingsNotReread': case['declaredRawArchiveBindingsNotReread'],
            'nyquistHz': .5/case['config']['resolved_native_dt_s'],
            'finalThreeCycleSignedMeans': case['summary']['finalThreeCycleSignedMeans'],
            'finalPeriodicityPassed': case['summary']['finalPeriodicityPassed'],
            'signedIndependentWingSumMaximumErrorByComponent': case['signedIndependentWingSumMaximumErrorByComponent'],
            'rawArchivesRead': 0}
    for key, result in pairs.items(): write(output / (key + '_refinement.json'), result)
    plots(cases, spectral, output)
    report = {'schema': 'host-operational-closed-family-assessment-1',
        'createdUtc': datetime.now(timezone.utc).isoformat(), 'campaign': str(campaign),
        'actualClosedTerminal': binding(campaign / 'actual_retained_tool_terminal.json'),
        'closedExecutionReceipt': binding(campaign / 'execution_receipt.json'),
        'prerequisiteVerification': receipt['_derivedPrerequisiteVerification'],
        'operationalWallBudgetsS': receipt['operationalWallBudgetsS'],
        'originalConfigurationWallBudgetS': 3600., 'unchangedNumericalRuntime': str(NUMERICAL_RUNTIME),
        'analysisSource': binding(__file__), 'frozenStatisticsSource': binding(STATS_PATH),
        'criteriaReference': binding(CRITERIA_PATH), 'frozenSourceClosureAtAssessment': frozen_closure,
        'criteria': criteria, 'criteriaReuseScope': 'Unchanged numeric signed-lift mean/waveform/periodicity screens only; historical method wording in the cited criteria is retained verbatim and does not describe this new v3 coupling.',
        'signedLoadDefinition': 'All six native WORLD forces and axial moments about the fixed reference CG, total plus independent left/right. Signed means/complex FFT are preserved without rectification.',
        'statisticsDefinition': {'mean': 'Arithmetic mean of exact frozen piecewise-linear signed means of cycles10–12.',
            'waveform': 'Final complete cycle; 160 unshifted phase intervals and161 inclusive endpoints.',
            'rms': 'Exact frozen piecewise-linear second moment, without fitted phase shift.',
            'fft': 'Exactly one complete native cycle, endpoint excluded, no filtering/window/detrending; normalized signed complex rFFT and one-sided Parseval power.',
            'bands': 'Disjoint500Hz half-open intervals; only final band includes Nyquist. Legacy3–3.5k half-open and explicitclosed variants are overlapping separate diagnostics, never added to disjointpartition.',
            'growth': 'Cycle3→12 ratios/differences descriptive only; unresolved frequency ranges null, no inventedzero or new pass threshold.'},
        'cases': public_cases, 'pairs': pairs,
        'bothOwnRefinementPairsPassed': all(p['compatibleRefinementPairPassed'] for p in pairs.values()),
        'allFinalPeriodicityScreensPassed': all(case['summary']['finalPeriodicityPassed'] for case in cases.values()),
        'highFrequencyAcceptanceThresholdAdded': False, 'rawArchivesRead': 0,
        'nativeFSIStabilityEstablished': False, 'fullCoupledSecondOrderEstablished': False,
        'physicalPI_CFRPWingQualified': False, 'physicalValidationEstablished': False,
        'limitations': ['A mean/waveform numerical screen does not establish bounded high-frequency response or continuous solver accuracy.',
            'FFT bins end at each actual native Nyquist; different resolutions do not resolve identical upper frequency ranges.',
            'Completion and observed structural finite/error guards do not provide a positive native structural convergence flag.',
            'Source hashes checked from preserved execution bindings and again at assessment; this does not add missing in-process import/package provenance.']}
    report['derivedOutputs'] = {p.relative_to(output).as_posix(): {'sha256': sha(p), 'bytes': p.stat().st_size}
                                for p in output.rglob('*') if p.is_file()}
    write(output / 'closed_family_assessment.json', report)
    return {'output': str(output), 'bothOwnRefinementPairsPassed': report['bothOwnRefinementPairsPassed'],
            'allFinalPeriodicityScreensPassed': report['allFinalPeriodicityScreensPassed'],
            'nativeFSIStabilityEstablished': False, 'physicalValidationEstablished': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('campaign', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze_closed_family(args.campaign), indent=2))
