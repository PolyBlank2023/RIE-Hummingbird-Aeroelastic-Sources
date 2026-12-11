"""Describe a closed fresh operational three-cycle replacement screen.

Prepared outside v3 runtime binding. No solver launch, live history read,
full-family refinement claim or newly invented stability threshold.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_closed_family as shared

TARGET = HERE.parent
PROOF_SCHEMA = 'host-operational-short-gate-after-exact-timeout-v1'
CASE_SCHEMA = 'native-same-time-coupled-family-host-operations-v1'
LABEL = 'coupled320_three_cycles_fresh_7200s'
EXPECTED_LABELS = {LABEL}
AXES, GROUPS = shared.AXES, shared.GROUPS
read, require, sha, write, binding = shared.read, shared.require, shared.sha, shared.write, shared.binding


def validate_proof_metadata(receipt, terminal):
    require(receipt.get('schema') == PROOF_SCHEMA
            and receipt.get('status') == 'completed' and receipt.get('actualDriverExitCode') == 0
            and receipt.get('ownershipReleased') is True and bool(receipt.get('endedUtc'))
            and receipt.get('failure') is None and receipt.get('nativeLaunched') is True,
            'Fresh operational short-gate driver did not complete and release ownership.')
    require(terminal.get('exit_code') == 0 and terminal.get('session_id') is None,
            'Actual retained proof command has not been observed exiting zero.')
    require(receipt.get('operationalWallBudgetS') == 7200. and receipt.get('originalConfigurationWallBudgetS') == 3600.
            and receipt.get('priorPhysicalStateResumed') is False,
            'Fresh short gate used another operational guard or resumed physical state.')


def _owned_closed(directory, manifest):
    own_path = shared._verify_small_output(directory, manifest, 'worker_ownership.json')
    own = read(own_path)
    require(manifest.get('workerOwnership') == own and own.get('nativeClosed') is True
            and own.get('actualDockerClientExitCode') == 0
            and own.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True
            and own.get('containerName', '').startswith('v5-coupling-guard-'),
            'Fresh native structural worker closure/absence is unconfirmed.')
    return own


def require_closed_proof(campaign):
    campaign = Path(campaign).resolve(strict=True)
    require(campaign.is_relative_to(TARGET / 'runs'), 'Identify a fresh operational short-gate campaign explicitly.')
    receipt = read(campaign / 'execution_receipt.json')
    terminal = read(campaign / 'actual_retained_tool_terminal.json')
    validate_proof_metadata(receipt, terminal)
    require(Path(receipt['output']).resolve() == campaign, 'Actual short-gate receipt output differs from selected path.')
    shared.verify_sources(receipt['sourceBindings'])
    info = receipt['prerequisites']; bound = info['boundReceiptAndCaseManifests']
    require(info.get('originalV3ProofRemainsFailed') is True, 'Original timed-out V3 recording must remain failed.')
    shared.verify_sources(bound)
    require(all(receipt['sourceBindings'].get(path) == value for path,value in bound.items()),
            'Original prerequisite source/receipt bindings differ from fresh admission.')
    original = Path(receipt['proofPrerequisite']).resolve()
    component = Path(receipt['componentPrerequisite']).resolve()
    require(original == Path(info['proofCampaign']).resolve() and component == Path(info['componentCampaign']).resolve(),
            'Original component/proof prerequisite identities differ.')
    for folder, status, code in ((original,'failed',1),(component,'completed',0)):
        require(str((folder/'execution_receipt.json').resolve()) in bound
                and str((folder/'actual_retained_tool_terminal.json').resolve()) in bound, 'Closed prerequisite binding missing.')
        r,t=read(folder/'execution_receipt.json'),read(folder/'actual_retained_tool_terminal.json')
        require(r.get('status') == status and r.get('actualDriverExitCode') == code and r.get('ownershipReleased') is True
                and bool(r.get('endedUtc')) and t.get('exit_code') == code and t.get('session_id') is None,
                'Original prerequisite outcome/closure was changed.')
    old_case=Path(info['proofCases']['coupled320_three_cycles']['output']).resolve()
    require(str(old_case/'run_manifest.json') in bound, 'Original timeout case manifest is unbound.')
    shared.validate_original_timeout_manifest(read(old_case/'run_manifest.json'))
    entries = receipt.get('cases', [])
    require(len(entries) == 1 and {x.get('label') for x in entries} == EXPECTED_LABELS,
            'Replacement must contain exactly one fresh configured three-cycle screen.')
    selected = None
    for entry in entries:
        result = entry['result']
        require(result.get('status') == 'completed', 'A native proof prerequisite did not complete.')
        directory = Path(result['output']).resolve(strict=True)
        require(directory.parent == campaign and isinstance(entry.get('caseIdentity'),str) and bool(entry['caseIdentity']),
                'Fresh proof result identity/path escaped this campaign.')
        manifest = read(directory / 'run_manifest.json')
        require(manifest.get('status') == 'completed' and manifest.get('failure') is None,
                'Actual prerequisite manifest did not complete cleanly.')
        _owned_closed(directory, manifest)
        shared.validate_replacement_gate_header(receipt, terminal, manifest)
        if entry['label'] == LABEL:
            selected = directory, manifest, entry
    require(selected is not None, 'Three-cycle native screen is absent.')
    return campaign, receipt, selected


def load_three_cycle_case(directory, manifest, entry, receipt):
    require(manifest.get('schema') == CASE_SCHEMA and manifest.get('explicitLimitedPrefix') is False,
            'Three-cycle analysis requires the full configured v3 screen, not a prefix or v2 recording.')
    require(manifest.get('numericalCouplingPolicySha256') == shared.POLICY_SHA,
            'Actual screen policy differs from its prospective numerical policy.')
    shared.verify_sources(manifest['sourceBindings'])
    for path, value in manifest['sourceBindings'].items():
        require(receipt['sourceBindings'].get(path) == value, 'Screen/retained-driver source binding differs: ' + path)
    require(manifest['originalConfigurationWallBudgetS'] == 3600.
            and manifest['effectiveOperationalWallBudgetS'] == manifest['operationalWallBudgetOverrideS'] == entry['operationalWallBudgetS'] == 7200.,
            'Native screen guard differs from admitted fresh operational guard.')
    names = ('case.json', 'resolved_config.json', 'metrics.json', 'history.csv', 'initialize_request.json')
    files = {name: shared._verify_small_output(directory, manifest, name) for name in names}
    cfg, raw, metrics, initialize = [read(files[name]) for name in
                                   ('resolved_config.json', 'case.json', 'metrics.json', 'initialize_request.json')]
    require(cfg == manifest['resolvedConfig'] == shared._resolved_from_case(raw),
            'Three-cycle source case/resolved configuration differs.')
    require(cfg['steps_per_cycle'] == 320 and cfg['cycle_count'] == 3
            and cfg['num_intervals'] == 960 and cfg['num_frames'] == 961
            and cfg['structural_substeps'] == 4 and cfg['geometry_branch'] == 'live_effective_beam_z',
            'This screen must contain exactly320 intervals/cycle, threecycles andfourquarters.')
    require(metrics == manifest['metrics'] and metrics.get('acceptedPhysicalIntervals') == 960
            and metrics.get('acceptedRecordedFrames') == 961 and metrics.get('explicitLimitedPrefix') is False
            and metrics.get('completeRequestedExecutedHorizon') is True
            and manifest['requestedFullResearchIntervals'] == manifest['requestedExecutedIntervals'] == 960,
            'Three-cycle actual accepted horizon is incomplete or inconsistent.')
    require(entry['result']['acceptedPhysicalIntervals'] == 960 and entry['result']['acceptedRecordedFrames'] == 961,
            'Retained driver result differs from the actual completed screen.')
    dt, frequency = cfg['resolved_native_dt_s'], cfg['frequency_hz']
    require(math.isclose(dt*frequency*320, 1., rel_tol=0, abs_tol=1e-12)
            and math.isclose(cfg['resolved_structural_dt_s'], dt/4, rel_tol=0, abs_tol=1e-15),
            'Actual native/structural screen clocks are inconsistent.')
    for side in ('left', 'right'):
        require(initialize[side]['dtS'] == dt/4 and initialize[side]['numSteps'] == 3840
                and initialize[side]['elements'] == cfg['beam_elements']
                and initialize[side]['stiffnessScale'] == cfg['stiffness_scale']
                and initialize[side]['thicknessM'] == cfg['effective_beam_thickness_m'],
                'Native screen beam initialization differs from declared parameters.')
    require(metrics['successfulFourQuarterReplayProbeIndices'] == [0, 320], 'Native four-quarter replay probes are incomplete.')
    for index in (0, 320):
        proof_path = shared._verify_small_output(directory, manifest, 'four_quarter_checkpoint_replay_%06d.json' % index)
        proof = read(proof_path)
        require(proof.get('completed') is True and len(proof.get('quarterComparisons', [])) == 4
                and all(q['allReturnedNumericalArraysAndClocksExactlyEqual'] for q in proof['quarterComparisons'])
                and proof['acceptedStartRestoreComparison']['allReturnedNumericalArraysAndClocksExactlyEqual'] is True,
                'Actual native checkpoint replay did not match all returned quarters/start.')
    tx = metrics['aerodynamicTransactionDiagnostics']
    require(tx.get('state') == 'accepted' and tx.get('acceptedStep') == 960
            and tx.get('acceptedPointCaptureCount') == tx.get('acceptedGammaShiftCount') == 961,
            'Native aerodynamic capture/commit ledger is inconsistent.')
    counts = metrics['acceptedEndpointCouplingIterations']
    require(len(counts) == 960 and all(type(n) is int and 2 <= n <= 40 for n in counts)
            and metrics['maximumAcceptedEndpointCouplingIterations'] == max(counts),
            'Accepted coupling iteration ledger is incomplete.')
    with files['history.csv'].open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream); header = reader.fieldnames; rows = list(reader)
    required = ['step', 'time_s', 'phase_rad', *AXES, 'coupling_iterations', 'linear_backward_error']
    required += [side+'_'+name for side in ('left', 'right') for name in (*AXES, 'max_beam_z_m', 'max_acceleration_mps2')]
    require(header and set(required) <= set(header) and len(header) == len(set(header)) and len(rows) == 961,
            'Actual three-cycle CSV schema/frame count is incomplete.')
    arrays = np.asarray([[float(row[k]) for k in header] for row in rows])
    require(np.isfinite(arrays).all(), 'Actual native history contains nonfinite numeric values.')
    columns = {name: arrays[:, i] for i, name in enumerate(header)}
    times = columns['time_s']
    require(np.array_equal(columns['step'], np.arange(961)) and np.all(np.diff(times) > 0)
            and np.max(np.abs(times-np.arange(961)*dt)) <= 1e-10
            and np.max(np.abs(columns['phase_rad']-times*2*np.pi*frequency)) <= 1e-9
            and math.isclose(times[-1], 3/frequency, rel_tol=0, abs_tol=1e-10)
            and math.isclose(times[-1], metrics['acceptedDurationS'], rel_tol=0, abs_tol=1e-10),
            'Actual native steps/time/phase do not cover the complete configured three cycles.')
    require(columns['coupling_iterations'][0] == 0 and np.array_equal(columns['coupling_iterations'][1:], counts)
            and np.all((columns['linear_backward_error'] >= 0) & (columns['linear_backward_error'] <= 1e-10)),
            'History coupling/native linear-solve ledger differs from accepted metrics.')
    wrenches = {'total': np.column_stack([columns[k] for k in AXES])}
    wrenches.update({side: np.column_stack([columns[side+'_'+k] for k in AXES]) for side in ('left', 'right')})
    difference = np.max(np.abs(wrenches['total']-wrenches['left']-wrenches['right']), axis=0)
    require(np.all(difference <= 1e-11+1e-10*np.max(np.abs(wrenches['total']), axis=0)),
            'Actual native six signed totals differ from independent wing sum.')
    for side in ('left', 'right'):
        require(np.all(columns[side+'_max_beam_z_m'] >= 0) and np.all(columns[side+'_max_acceleration_mps2'] >= 0),
                'Native absolute structural diagnostic column contains negative values.')
    return {'directory': str(directory), 'manifest': manifest, 'metrics': metrics, 'config': cfg,
            'header': header, 'arrays': arrays, 'columns': columns, 'times': times, 'wrenches': wrenches,
            'inputBindings': {name: binding(path) for name, path in files.items()},
            'manifestBinding': binding(directory/'run_manifest.json'),
            'signedWingSumMaximumError': dict(zip(AXES, difference.tolist()))}


def three_cycle_statistics(case, stats):
    frequency, times = case['config']['frequency_hz'], case['times']
    cycles = []
    for cycle in (1, 2, 3):
        start, end = (cycle-1)/frequency, cycle/frequency
        knots = np.r_[start, times[(times > start) & (times < end)], end]
        groups = {}
        for group in GROUPS:
            groups[group] = {}
            for j, name in enumerate(AXES):
                values = np.interp(knots, times, case['wrenches'][group][:, j])
                groups[group][name] = {'signedMean': stats.exact_linear_mean(values, knots),
                                     'signedWaveformRms': stats.exact_linear_rms(values, knots)}
        cycles.append({'cycle': cycle, 'startS': start, 'endS': end, 'coldStartCycle': cycle == 1, 'groups': groups})
    return cycles


def compare_numeric_prefix(reference_header, reference_arrays, candidate_header, candidate_arrays):
    """Compare unshifted numeric CSV prefixes exactly; this is never an admission gate.

    Mathematical float equality and float64 bit-pattern equality are reported
    separately, so signed zeros cannot be called bitwise identical by accident.
    Wall-time/identity columns are excluded explicitly and native clocks remain.
    If native-step indices differ, no positional comparison is manufactured.
    """
    def prepare(header, arrays):
        require(header and len(header) == len(set(header)), 'Prefix numeric headers are missing or duplicated.')
        arrays = np.asarray(arrays, dtype=np.float64)
        require(arrays.ndim == 2 and arrays.shape[1] == len(header) and len(arrays) > 0
                and np.isfinite(arrays).all(), 'Prefix numeric arrays have an invalid shape or nonfinite values.')
        require('step' in header, 'Native step indices are required for prefix alignment.')
        return arrays, {name: i for i, name in enumerate(header)}

    reference, ri = prepare(reference_header, reference_arrays)
    candidate, ci = prepare(candidate_header, candidate_arrays)
    shared_columns = [name for name in reference_header if name in ci]
    excluded = []
    compared = []
    identity_names = {'id', 'pid', 'driver_pid', 'docker_client_pid', 'run_id', 'case_id',
                      'recording_id', 'job_id', 'identity', 'caseidentity'}
    for name in shared_columns:
        lower = name.lower()
        if 'wall' in lower or lower in identity_names or lower.endswith('_pid') or lower.endswith('_id'):
            excluded.append(name)
        else:
            compared.append(name)
    rows = len(reference)
    reference_steps = reference[:, ri['step']]
    reference_is_prefix = np.array_equal(reference_steps, np.arange(rows, dtype=np.float64))
    enough_candidate_rows = len(candidate) >= rows
    aligned = (reference_is_prefix and enough_candidate_rows
               and np.array_equal(candidate[:rows, ci['step']], reference_steps))
    report = {'schema': 'closed-native-numeric-prefix-exact-comparison-1',
              'referenceRows': rows, 'candidateRows': len(candidate),
              'comparisonRows': rows if aligned else 0,
              'nativeStepPrefixAligned': bool(aligned),
              'referenceNativeStepsStartAtZeroWithoutGaps': bool(reference_is_prefix),
              'candidateContainsEntireReferencePrefix': enough_candidate_rows,
              'comparedColumns': compared, 'excludedWallTimeOrIdentityColumns': excluded,
              'referenceOnlyColumns': [name for name in reference_header if name not in ci],
              'candidateOnlyColumns': [name for name in candidate_header if name not in ri],
              'comparisonPerformed': bool(aligned),
              'allSharedNumericColumnsExactlyEqual': None,
              'allSharedNumericColumnsFloat64BitwiseEqual': None, 'columns': {},
              'toleranceApplied': False, 'rowsShiftedOrPhaseAligned': False,
              'usedAsAdmissionOrStabilityGate': False,
              'scope': 'Observed numeric CSV prefix only; equality does not establish full-run equivalence or stability.'}
    if not aligned:
        return report
    for name in compared:
        a = np.ascontiguousarray(reference[:, ri[name]])
        b = np.ascontiguousarray(candidate[:rows, ci[name]])
        mathematical_differences = a != b
        bit_differences = a.view(np.uint64) != b.view(np.uint64)
        maximum = np.max(np.abs(a.astype(np.longdouble)-b.astype(np.longdouble)))
        maximum_float = float(maximum)
        report['columns'][name] = {
            'exactlyEqual': bool(np.array_equal(a, b)),
            'float64BitwiseEqual': bool(np.array_equal(a.view(np.uint64), b.view(np.uint64))),
            'differingValueCount': int(np.count_nonzero(mathematical_differences)),
            'differingBitPatternCount': int(np.count_nonzero(bit_differences)),
            'maximumAbsoluteDifference': maximum_float if math.isfinite(maximum_float) else None,
            'maximumAbsoluteDifferenceExceedsFloat64': not math.isfinite(maximum_float),
            'extendedMaximumAbsoluteDifference': str(maximum) if not math.isfinite(maximum_float) else None}
    report['allSharedNumericColumnsExactlyEqual'] = all(x['exactlyEqual'] for x in report['columns'].values())
    report['allSharedNumericColumnsFloat64BitwiseEqual'] = all(x['float64BitwiseEqual'] for x in report['columns'].values())
    return report


def compare_closed_timeout_prefix(case, receipt):
    """Read only the preserved closed timeout after the new screen is closed."""
    directory = Path(receipt['prerequisites']['proofCases']['coupled320_three_cycles']['output']).resolve(strict=True)
    manifest_path = directory/'run_manifest.json'
    manifest = read(manifest_path)
    shared.validate_original_timeout_manifest(manifest)
    history_path = shared._verify_small_output(directory, manifest, 'history.csv')
    with history_path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream); header = reader.fieldnames; rows = list(reader)
    require(header and len(rows) == 934, 'Original closed timeout CSV does not contain its preserved934 frames.')
    arrays = np.asarray([[float(row[k]) for k in header] for row in rows], dtype=np.float64)
    report = compare_numeric_prefix(header, arrays, case['header'], case['arrays'])
    report.update({'originalTimeoutRemainsFailed': True,
                   'referenceManifest': binding(manifest_path), 'referenceHistory': binding(history_path),
                   'candidateManifest': case['manifestBinding'], 'candidateHistory': case['inputBindings']['history.csv']})
    return report


def write_screen_spectra(case, output):
    rate = 1/case['config']['resolved_native_dt_s']
    n = 320
    ledger = {group: {name: [] for name in AXES} for group in GROUPS}
    with (output/'full_resolved_signed_fft.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['group', 'component', 'unit', 'cycle', 'native_samples', 'frequency_hz', 'normalized_fft_real', 'normalized_fft_imag', 'one_sided_power', 'nyquist_hz'])
        for group in GROUPS:
            for j, name in enumerate(AXES):
                for cycle in (1, 2, 3):
                    f, c, p = shared.resolved_spectrum(case['wrenches'][group][(cycle-1)*n:cycle*n, j], rate)
                    unit = 'N' if j < 3 else 'N m'
                    writer.writerows([group, name, unit, cycle, n, float(fi), float(ci.real), float(ci.imag), float(pi), rate/2]
                                     for fi, ci, pi in zip(f, c, p))
                    ledger[group][name].append({'cycle': cycle, 'unit': unit, **shared.spectral_bands(f, p, rate/2)})
    write(output/'native_three_cycle_band_ledger.json', ledger)
    return ledger


def _plots(case, bands, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.5), constrained_layout=True)
    for j, name in enumerate(AXES):
        ax = axes.flat[j]
        for group, color in [('total', '#243649'), ('left', '#2364AA'), ('right', '#D66B32')]:
            ax.plot(case['times'], case['wrenches'][group][:, j], lw=.7, color=color, label=group)
        ax.set(title=name, xlabel='Actual native time (s)', ylabel='N' if j < 3 else 'N m')
        ax.grid(alpha=.2)
        if j == 0: ax.legend(fontsize=8)
    fig.suptitle('Actual closed v3 three-cycle screen — six signed native loads')
    fig.savefig(output/'signed_native_loads.png', dpi=180); fig.savefig(output/'signed_native_loads.pdf'); plt.close(fig)
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.5), constrained_layout=True)
    for j, name in enumerate(AXES):
        ax = axes.flat[j]
        for cycle, color in [(1, '#A3B1BD'), (2, '#2364AA'), (3, '#D66B32')]:
            f, c, p = shared.resolved_spectrum(case['wrenches']['total'][(cycle-1)*320:cycle*320, j], 1/case['config']['resolved_native_dt_s'])
            amplitude = np.sqrt(p); selected = amplitude > 0
            ax.semilogy(f[selected], amplitude[selected], color=color, lw=.8, label='cycle '+str(cycle))
        ax.set(title=name, xlabel='Resolved native frequency (Hz)', ylabel='Bin RMS (N)' if j < 3 else 'Bin RMS (N m)')
        ax.grid(alpha=.2)
        if j == 0: ax.legend(fontsize=8)
    fig.suptitle('Descriptive native full resolved spectra — no stability acceptance threshold')
    fig.savefig(output/'native_cycle_spectra.png', dpi=180); fig.savefig(output/'native_cycle_spectra.pdf'); plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.5), constrained_layout=True)
    for side, color in [('left', '#2364AA'), ('right', '#D66B32')]:
        axes[0].plot(case['times'], 1000*case['columns'][side+'_max_beam_z_m'], color=color, label=side)
        axes[1].plot(case['times'], case['columns'][side+'_max_acceleration_mps2'], color=color, label=side)
    axes[0].set(xlabel='Time (s)', ylabel='Maximum absolute beam Z (mm)')
    axes[1].set(xlabel='Time (s)', ylabel='Maximum absolute acceleration (m/s²)')
    axes[2].plot(case['times'][1:], case['columns']['coupling_iterations'][1:], lw=.8, color='#168A80')
    axes[2].set(xlabel='Time (s)', ylabel='Accepted endpoint coupling trials')
    for ax in axes: ax.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    fig.suptitle('Actual structural and numerical observations — three cycles only')
    fig.savefig(output/'structural_and_iteration_observations.png', dpi=180); fig.savefig(output/'structural_and_iteration_observations.pdf'); plt.close(fig)


def analyze_three_cycle_screen(campaign):
    campaign, receipt, selected = require_closed_proof(campaign)
    case = load_three_cycle_case(*selected, receipt)
    stats = shared.statistics()
    closure = shared.verify_frozen_closure()
    cycles = three_cycle_statistics(case, stats)
    prefix_comparison = compare_closed_timeout_prefix(case, receipt)
    output = campaign/'analysis_three_cycle_screen'
    require(not output.exists(), 'Derived screening analysis is append-only.')
    output.mkdir(exist_ok=False)
    write(output/'overlapping_timeout_numeric_prefix_comparison.json', prefix_comparison)
    np.savez_compressed(output/'all_native_history_arrays.npz', header=np.asarray(case['header']), all_columns=case['arrays'],
                        times=case['times'], total_wrench=case['wrenches']['total'],
                        left_wrench=case['wrenches']['left'], right_wrench=case['wrenches']['right'])
    bands = write_screen_spectra(case, output)
    observations = {side: {'maximumAbsoluteBeamZM': float(np.max(case['columns'][side+'_max_beam_z_m'])),
                           'maximumAbsoluteAccelerationMps2': float(np.max(case['columns'][side+'_max_acceleration_mps2']))}
                    for side in ('left', 'right')}
    counts = case['metrics']['acceptedEndpointCouplingIterations']
    unique, frequency = np.unique(counts, return_counts=True)
    _plots(case, bands, output)
    report = {'schema': 'closed-operational-three-cycle-descriptive-screen-analysis-1',
        'createdUtc': datetime.now(timezone.utc).isoformat(), 'campaign': str(campaign),
        'analysisSource': binding(__file__), 'sharedAnalysisFormulaSource': binding(shared.__file__),
        'frozenScalarStatisticsSource': binding(shared.STATS_PATH),
        'actualRetainedTerminal': binding(campaign/'actual_retained_tool_terminal.json'),
        'closedProofExecutionReceipt': binding(campaign/'execution_receipt.json'),
        'sourceClosureVerifiedAtAssessment': closure, 'inputBindings': case['inputBindings'],
        'caseManifest': case['manifestBinding'], 'nativeFrames': 961, 'completeCycles': 3,
        'originalV3ProofRemainsFailed': True, 'effectiveOperationalWallBudgetS':7200., 'originalConfigurationWallBudgetS':3600.,
        'nativeDurationS': float(case['times'][-1]), 'configuredThreeCycleScreenCompleted': True,
        'fullTwelveCycleResearchCompleted': False, 'twelveCycleTemporalRefinementEstablished': False,
        'cycles': cycles, 'structuralObservations': observations,
        'originalTimeoutNumericPrefixComparison': prefix_comparison,
        'iterationObservations': {'minimum': min(counts), 'maximum': max(counts), 'mean': float(np.mean(counts)),
                                  'countsByTrialCount': {str(int(v)): int(n) for v, n in zip(unique, frequency)}},
        'nyquistHz': .5/case['config']['resolved_native_dt_s'],
        'signedIndependentWingSumMaximumError': case['signedWingSumMaximumError'],
        'spectralGrowthIsDescriptiveOnly': True, 'newStabilityThresholdAdded': False,
        'nativeFSIStabilityEstablished': False, 'positiveNativeStructuralConvergenceEstablished': False,
        'fullCoupledSecondOrderEstablished': False, 'physicalPI_CFRPWingQualified': False,
        'rawFrameArchivesRead': 0,
        'definitions': {'loads': 'Actual six signed WORLD native loads about fixed reference CG, with independent wing components.',
            'means': 'Exact frozen piecewise-linear signed cycle means. Cycle1 is cold start; three cycles are not a steady final12-cycle window.',
            'fft': 'Native320 samples per complete cycle, repeated endpoint excluded. Unchanged shared signed complex rFFT/one-sided Parseval power and disjoint500Hz bands; Nyquist included once.',
            'completion': 'Completed configured three-cycle recording and observed native guards; no invented stability pass threshold or full-family refinement claim.'},
        'derivedOutputs': {p.relative_to(output).as_posix(): {'sha256': sha(p), 'bytes': p.stat().st_size} for p in output.iterdir() if p.is_file()}}
    write(output/'three_cycle_screen_assessment.json', report)
    return {'output': str(output), 'configuredThreeCycleScreenCompleted': True,
            'fullTwelveCycleResearchCompleted': False, 'nativeFSIStabilityEstablished': False,
            'structuralObservations': observations, 'iterationObservations': report['iterationObservations']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('campaign', type=Path)
    print(json.dumps(analyze_three_cycle_screen(parser.parse_args().campaign), indent=2))
