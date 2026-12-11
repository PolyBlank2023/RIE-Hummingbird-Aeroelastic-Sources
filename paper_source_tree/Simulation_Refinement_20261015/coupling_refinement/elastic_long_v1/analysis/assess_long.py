"""Analyze only a genuinely closed twelve-cycle elastic-velocity diagnostic.

Derived from the byte-preserved short analyzer. No solvers, frame/trial archive
reads, filtering, phase fitting, new acceptance thresholds or physical claims.
The existing numeric limits describe differences and periodicity, not stability.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WRAPPER = HERE.parent
CPL = WRAPPER.parent
RUNTIME = CPL / 'elastic_velocity_v1'
ORIGINAL = RUNTIME / 'analysis/assess_candidate.py'
ORIGINAL_SHA = '0bc314a29fb62eb7a14028b4e15faecc068df3908258a582823079bd114282f0'
CANONICAL = CPL / 'family_ops_v1/analysis/analyze_closed_family.py'
CANONICAL_SHA = '3efc2a1da10661e6de8d137e82587bd1353bb842878bde08103bd64a4a0e543e'
BACKEND = RUNTIME / 'coupled_backend_elastic.py'
BACKEND_SHA = 'a8fd6d9527411bbf744e14a39bedfff18be493325e9e5853b62de13314bcbed9'
DRIVER_SHA = '41532e84b0c81f459a135bb45d6987be6212ad0f789eae3bc7b1e0c01f2e41f2'
READINESS_SHA = '3a2ec8f963740911e501231a978495d21429026ee1fde37c8d14ad6fb91b95ae'
POLICY_SHA = '2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f'
BASELINE = CPL / 'family_ops_v1/runs/f_810927821fe14190/n640_bdb7f0300b034c00'
AXES = ('Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm')
GROUPS = ('total', 'left', 'right')
TIP_CHANNELS = ('tip_z_m', 'tip_velocity_z_mps', 'tip_acceleration_z_mps2')
COUNT, FRAMES, QUARTERS = 7680, 7681, 30721
N, FS, QUARTER_FS = 640, 16000., 64000.
CAMPAIGN_SCHEMA = 'elastic-velocity-owned-long-experiment-v1'
CASE_SCHEMA = 'native-elastic-velocity-coupled-v1'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    # Small files only. Raw archives are checked for existence/size, never read.
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def binding(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': sha(path), 'bytes': path.stat().st_size}


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def load_pinned(name, path, digest):
    require(sha(path) == digest, 'Pinned analysis source changed: ' + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_modules():
    copy = HERE / 'provenance_original/assess_candidate.py'
    copied = read(HERE / 'source_copy_receipt.json')
    require(copied['sourceSha256'] == copied['copySha256'] == ORIGINAL_SHA
            and sha(copy) == ORIGINAL_SHA and copied['originalModified'] is False,
            'The original short-analysis source copy is not exact.')
    original = load_pinned('_frozen_short_elastic_analysis', ORIGINAL, ORIGINAL_SHA)
    shared = load_pinned('_frozen_long_elastic_statistics', CANONICAL, CANONICAL_SHA)
    return original, shared


def verify_sources(bindings):
    require(isinstance(bindings, dict) and bindings, 'Source bindings missing.')
    for path, expected in bindings.items():
        p = Path(path).resolve()
        require(p.is_file() and p.stat().st_size == expected['bytes']
                and sha(p) == expected['sha256'], 'Bound source changed: ' + str(p))


def validate_closed_header(path, receipt, terminal, manifest):
    """Pure metadata gate: no histories opened until every closure gate passes."""
    path = Path(path).resolve()
    campaign = path.parent
    require(path.parent.parent == (RUNTIME / 'runs').resolve()
            and re.fullmatch(r'l_[0-9a-f]{16}', campaign.name)
            and re.fullmatch(r'c_[0-9a-f]{16}', path.name),
            'Require the original backend\'s independent fresh l_UUID16/c_UUID16 output.')
    require(terminal.get('exit_code') == 0 and terminal.get('session_id') is None,
            'Actual retained long command has not exited zero.')
    require(receipt.get('schema') == CAMPAIGN_SCHEMA and receipt.get('stage') == 'long'
            and receipt.get('status') == 'completed' and receipt.get('actualDriverExitCode') == 0
            and receipt.get('ownershipReleased') is True and receipt.get('endedUtc')
            and receipt.get('nativeLaunched') is True and receipt.get('failure') is None,
            'Long campaign is not genuinely closed with released ownership.')
    entries = receipt.get('cases', [])
    require(Path(receipt.get('output', '')).resolve() == campaign and len(entries) == 1
            and entries[0].get('label') == 'elastic640_twelve_cycles'
            and Path(entries[0].get('result', {}).get('output', '')).resolve() == path
            and entries[0]['result'].get('status') == 'completed',
            'Requested case is not the sole completed long child.')
    require(Path(receipt.get('wrapperRuntimeRoot', '')).resolve() == WRAPPER.resolve()
            and Path(receipt.get('nativeBackendRuntimeRoot', '')).resolve() == RUNTIME.resolve()
            and Path(receipt.get('frozenBackendPath', '')).resolve() == BACKEND.resolve()
            and receipt.get('frozenBackendSha256') == BACKEND_SHA,
            'Long wrapper or frozen native backend identity differs.')
    require(receipt.get('stepsPerCycle') == N and receipt.get('cycles') == 12
            and receipt.get('requestedExecutedIntervals') == COUNT
            and receipt.get('requestedAcceptedFrames') == FRAMES
            and receipt.get('requestedAcceptedQuarterRows') == QUARTERS,
            'Admitted long request is not 640 steps/cycle for twelve cycles.')
    require(manifest.get('schema') == CASE_SCHEMA and manifest.get('status') == 'completed'
            and manifest.get('failure') is None and manifest.get('endedUtc')
            and manifest.get('explicitLimitedPrefix') is False
            and manifest.get('requestedFullResearchIntervals') == COUNT
            and manifest.get('requestedExecutedIntervals') == COUNT
            and manifest.get('numericalCouplingPolicySha256') == POLICY_SHA,
            'Native long case is incomplete, a prefix, or uses a changed policy.')
    cfg = manifest['resolvedConfig']
    require(cfg.get('steps_per_cycle') == N and cfg.get('cycle_count') == 12
            and cfg.get('num_intervals') == COUNT and cfg.get('num_frames') == FRAMES
            and math.isclose(cfg['resolved_native_dt_s'], 1 / FS, rel_tol=0, abs_tol=1e-18)
            and math.isclose(cfg['resolved_structural_dt_s'], 1 / QUARTER_FS, rel_tol=0, abs_tol=1e-18),
            'Long resolved geometry clock/horizon differs.')
    metrics = manifest['metrics']
    require(metrics.get('acceptedPhysicalIntervals') == COUNT
            and metrics.get('requestedExecutedIntervals') == COUNT
            and metrics.get('requestedFullResearchIntervals') == COUNT
            and metrics.get('acceptedRecordedFrames') == FRAMES
            and metrics.get('acceptedRecordedNativeQuarterRows') == QUARTERS
            and metrics.get('completeRequestedExecutedHorizon') is True
            and metrics.get('completeFullResearchHorizon') is True
            and metrics.get('explicitLimitedPrefix') is False,
            'Actual 7680/7681/30721 long counts are incomplete.')
    require(manifest.get('fourQuarterCheckpointReplayIndicesRequested') == [0, 320]
            and metrics.get('successfulFourQuarterReplayProbeIndices') == [0, 320]
            and manifest.get('elasticRateReplayEndpointsRequested') == [1, 2, 1280, 1281]
            and metrics.get('successfulElasticRateReplayEndpoints') == [1, 2, 1280, 1281],
            'Native four-quarter/rate-replay proof lists are incomplete.')
    txn = metrics.get('aerodynamicTransactionDiagnostics', {})
    require(txn.get('state') == 'accepted' and txn.get('acceptedStep') == COUNT
            and txn.get('acceptedPointCaptureCount') == FRAMES
            and txn.get('acceptedGammaShiftCount') == FRAMES
            and txn.get('elasticVelocityAdapter', {}).get('acceptedMotionCommitCount') == FRAMES,
            'Native aerodynamic/elastic histories were not committed once per frame.')
    worker = manifest.get('workerOwnership', {})
    require(worker.get('createdByThisFreshBackend') is True and worker.get('nativeClosed') is True
            and worker.get('actualDockerClientExitCode') == 0
            and worker.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True,
            'Fresh owned native worker exit zero and absence are unconfirmed.')
    return metrics, cfg


def verify_bound_output(case, manifest, name):
    p = (case / name).resolve()
    expected = manifest['outputs'][name]
    require(p.is_relative_to(case) and p.is_file() and p.stat().st_size == expected['bytes']
            and sha(p) == expected['sha256'], 'Recorded small output changed: ' + name)
    return p


def verify_replays(case, manifest):
    sources = {}
    for index in (0, 320):
        p = verify_bound_output(case, manifest, f'four_quarter_checkpoint_replay_{index:06d}.json')
        value = read(p)
        require(value.get('schema') == 'native-four-quarter-checkpoint-replay-proof-1'
                and value.get('completed') is True and value.get('netAcceptedPhysicalIntervals') == 0
                and value.get('acceptedStartNativeStep') == 4 * index
                and len(value.get('quarterComparisons', [])) == 4
                and all(x.get('allReturnedNumericalArraysAndClocksExactlyEqual') is True
                        for x in value['quarterComparisons'])
                and value.get('acceptedStartRestoreComparison', {}).get(
                    'allReturnedNumericalArraysAndClocksExactlyEqual') is True,
                'Actual four-quarter replay proof is not exact and net-zero.')
        sources[p.name] = binding(p)
    for index in (1, 2, 1280, 1281):
        p = verify_bound_output(case, manifest, f'endpoint_replay_{index:06d}.json')
        value = read(p)
        require(value.get('schema') == 'native-elastic-rate-only-pending-A-B-A-v1'
                and value.get('nativeStep') == index and value.get('completed') is True
                and value.get('passed') is True and value.get('acceptedSourcesUnchanged') is True
                and value.get('originalEqualsFirstA') is True and value.get('originalEqualsFinalA') is True
                and value.get('A1equalsA2AllNativeWingsLoadsCirculationAndDerivatives') is True
                and value.get('BdiffersFromA') is True and value.get('actualNativeStepAfter') == index
                and re.fullmatch(r'[0-9a-f]{64}', value.get('acceptedSourcesBeforeSha256', ''))
                and value['acceptedSourcesBeforeSha256'] == value.get('acceptedSourcesAfterSha256')
                and len(value.get('perPointActualReturnedVelocity', {})) == 5
                and all(x.get('A1equalsA2') is True and x.get('BdiffersFromA') is True
                        for x in value['perPointActualReturnedVelocity'].values()),
                'Actual pending native elastic-rate replay proof failed.')
        sources[p.name] = binding(p)
    return sources


def closed_case(case):
    case = Path(case).resolve()
    receipt = read(case.parent / 'execution_receipt.json')
    terminal = read(case.parent / 'actual_retained_tool_terminal.json')
    manifest = read(case / 'run_manifest.json')
    validate_closed_header(case, receipt, terminal, manifest)
    verify_sources(manifest['sourceBindings'])
    verify_sources(receipt['sourceBindings'])
    for p, digest in ((BACKEND, BACKEND_SHA), (RUNTIME / 'run_candidate.py', DRIVER_SHA),
                      (RUNTIME / 'source_readiness.json', READINESS_SHA)):
        require(sha(p) == digest, 'Frozen original runtime identity changed: ' + str(p))
        require(str(p.resolve()) in receipt['sourceBindings'], 'Original source not bound by actual wrapper.')
    for p in (WRAPPER / 'run_long.py', WRAPPER / 'source_copy_receipt.json', WRAPPER / 'source_readiness.json'):
        require(str(p.resolve()) in receipt['sourceBindings'], 'Actual long wrapper source identity missing.')
    for name in ('history.csv', 'accepted_quarters.csv', 'resolved_config.json', 'metrics.json', 'worker_ownership.json'):
        verify_bound_output(case, manifest, name)
    require(read(case / 'resolved_config.json') == manifest['resolvedConfig'], 'Resolved config copies disagree.')
    require(read(case / 'metrics.json') == manifest['metrics'], 'Closed metric copies disagree.')
    require(read(case / 'worker_ownership.json') == manifest['workerOwnership'], 'Worker closure copies disagree.')
    replays = verify_replays(case, manifest)
    for name, value in manifest['outputs'].items():
        if name.startswith('raw_outputs/'):
            p = (case / name).resolve()
            require(p.is_relative_to(case) and p.is_file() and p.stat().st_size == value['bytes'],
                    'Preserved raw recording missing/size changed.')
    return manifest, receipt, terminal, replays


def validate_histories(hist, quarter, metrics):
    require(len(hist['step']) == FRAMES and np.array_equal(hist['step'], np.arange(FRAMES)),
            'Aero endpoints skipped or repeated.')
    require(np.max(np.abs(hist['time_s'] - np.arange(FRAMES) / FS)) < 1e-12,
            'Aero endpoint clock mismatch.')
    require(np.max(np.abs(hist['phase_rad'] - hist['time_s'] * 2 * np.pi * 25)) < 1e-9,
            'Aero phase clock mismatch.')
    require(np.array_equal(hist['coupling_iterations'][1:], metrics['acceptedEndpointCouplingIterations']),
            'Accepted iteration history differs from actual native metrics.')
    require(np.all((hist['linear_backward_error'] >= 0) & (hist['linear_backward_error'] <= 1e-10)),
            'Existing native linear backward-error guard failed.')
    require(len(quarter['native_step']) == QUARTERS
            and np.array_equal(quarter['native_step'], np.arange(QUARTERS)),
            'Native quarter rows require cold row 0 then exactly four accepted rows per interval.')
    require(np.max(np.abs(quarter['time_s'] - np.arange(QUARTERS) / QUARTER_FS)) < 1e-12
            and np.max(np.abs(quarter['time_s'][::4] - hist['time_s'])) < 1e-12,
            'Quarter clock/endpoint correspondence mismatch.')
    for side in ('left', 'right'):
        for channel in TIP_CHANNELS:
            require(side + '_' + channel in quarter, 'Actual signed native quarter tip channel missing.')
            require(side + '_' + channel in hist and np.array_equal(
                quarter[side + '_' + channel][::4], hist[side + '_' + channel]),
                'Signed native quarter endpoint and aerodynamic endpoint tip telemetry disagree.')
    wrenches = {g: np.column_stack([hist[a if g == 'total' else g + '_' + a] for a in AXES]) for g in GROUPS}
    sum_error = np.max(np.abs(wrenches['total'] - wrenches['left'] - wrenches['right']), axis=0)
    require(np.all(sum_error < 1e-11), 'All six total signed loads must equal actual independent wing sum.')
    return wrenches, sum_error


def closed_baseline(original):
    receipt = read(BASELINE.parent / 'execution_receipt.json')
    terminal = read(BASELINE.parent / 'actual_retained_tool_terminal.json')
    require(receipt.get('schema') == 'host-operational-twelve-cycle-family-v1'
            and receipt.get('status') == 'completed' and receipt.get('actualDriverExitCode') == 0
            and receipt.get('ownershipReleased') is True and receipt.get('endedUtc')
            and terminal.get('exit_code') == 0 and terminal.get('session_id') is None,
            'Compared historical family is not actually closed.')
    m = read(BASELINE / 'run_manifest.json')
    require(m.get('status') == 'completed' and m.get('failure') is None and m.get('endedUtc')
            and m['metrics'].get('acceptedPhysicalIntervals') == COUNT
            and m['metrics'].get('acceptedRecordedFrames') == FRAMES,
            'Historical 640 baseline has not completed twelve cycles.')
    w = m.get('workerOwnership', {})
    require(w.get('nativeClosed') is True and w.get('actualDockerClientExitCode') == 0
            and w.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True,
            'Historical baseline native worker closure is unconfirmed.')
    verify_sources(m['sourceBindings'])
    verify_sources(receipt['sourceBindings'])
    p = verify_bound_output(BASELINE, m, 'history.csv')
    hist = original.load_table(p)
    require(len(hist['step']) == FRAMES and np.array_equal(hist['step'], np.arange(FRAMES))
            and np.max(np.abs(hist['time_s'] - np.arange(FRAMES) / FS)) < 1e-12,
            'Historical baseline endpoint clock is not the matched 16 kHz clock.')
    return m, hist, {'manifest': binding(BASELINE / 'run_manifest.json'),
                    'history': binding(p), 'executionReceipt': binding(BASELINE.parent / 'execution_receipt.json'),
                    'actualTerminal': binding(BASELINE.parent / 'actual_retained_tool_terminal.json')}


def compare_summaries(candidate, baseline, stats, criteria):
    """Exact frozen numeric formulas; method comparison, not a refinement pair."""
    policy = criteria['refinement']
    a = candidate['finalThreeCycleSignedMeans']['total']['Fz_N']
    b = baseline['finalThreeCycleSignedMeans']['total']['Fz_N']
    mean_difference = abs(a - b)
    phase = baseline['phase']
    reference = stats.exact_linear_rms(baseline['waveforms']['total'][:, 2], phase)
    waveform = stats.exact_linear_rms(candidate['waveforms']['total'][:, 2] - baseline['waveforms']['total'][:, 2], phase)
    mean_limit = max(policy['absoluteLiftToleranceN'], policy['relativeMeanTolerance'] * abs(b))
    wave_limit = max(policy['absoluteWaveformRmsToleranceN'], policy['relativePhaseWaveformRmsTolerance'] * reference)
    differences = {}
    for group in GROUPS:
        differences[group] = {}
        for j, axis in enumerate(AXES):
            ca, ba = candidate['waveforms'][group][:, j], baseline['waveforms'][group][:, j]
            delta, ref = stats.exact_linear_rms(ca - ba, phase), stats.exact_linear_rms(ba, phase)
            differences[group][axis] = {
                'unit': 'N' if j < 3 else 'N m', 'unshiftedFinalCycleWaveformRmsDifference': delta,
                'baselineWaveformRms': ref, 'relativeDifference': delta / ref if ref else None,
                'candidateFinalThreeCycleSignedMean': candidate['finalThreeCycleSignedMeans'][group][axis],
                'baselineFinalThreeCycleSignedMean': baseline['finalThreeCycleSignedMeans'][group][axis],
                'acceptanceThresholdAdded': False}
    return {'meaning': 'Unchanged numerical mean/waveform limits applied descriptively to two methods at identical h. This is not temporal refinement or equivalence validation.',
            'signedLiftMeanDifferenceN': mean_difference, 'signedLiftMeanLimitN': mean_limit,
            'signedLiftMeanWithinFrozenLimit': mean_difference <= mean_limit,
            'signedLiftWaveformRmsDifferenceN': waveform, 'signedLiftWaveformLimitN': wave_limit,
            'signedLiftWaveformWithinFrozenLimit': waveform <= wave_limit,
            'all18SignedDifferences': differences, 'newAcceptanceThresholdAdded': False}


def growth_rows(spectra):
    """Full resolved bands, including tiny cancellation residuals; no thresholds."""
    rows = []
    for channel, cycles in spectra.items():
        require(len(cycles) == 12, 'Growth comparison requires actual cycles 1 through 12.')
        first, last = cycles[2], cycles[11]
        keys = ['fullResolvedRms', 'above500HzInclusiveRms', 'legacy3000to3500HzHalfOpenRms',
                'diagnostic3000to3500HzClosedRms', 'band_4000_8000_closed_rms',
                'band_8000_8500_closed_rms', 'band_8250_8350_closed_rms', 'band_23000_25000_closed_rms']
        pairs = [(k, first[k], last[k]) for k in keys]
        for a, b in zip(first['disjoint500HzBands'], last['disjoint500HzBands']):
            require((a['lowHzInclusive'], a['highHz'], a['highInclusive'])
                    == (b['lowHzInclusive'], b['highHz'], b['highInclusive']), 'Spectral partition changed between cycles.')
            pairs.append((f"partition_{a['lowHzInclusive']:g}_{a['highHz']:g}_{'closed' if a['highInclusive'] else 'halfOpen'}_rms", a['rms'], b['rms']))
        for band, a, b in pairs:
            rows.append({'channel': channel, 'band': band, 'cycle3Rms': a, 'cycle12Rms': b,
                         'cycle12OverCycle3': b / a if a is not None and a > 0 and b is not None else None,
                         'difference': b - a if a is not None and b is not None else None,
                         'acceptanceThreshold': None})
    return rows


def render(output, hist, q, base, spectra, shared):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors = {'baseline': '#516579', 'candidate': '#d65f2d'}
    for group in GROUPS:
        fig, axes = plt.subplots(3, 2, figsize=(11, 9), constrained_layout=True)
        for j, (axis, ax) in enumerate(zip(AXES, axes.flat)):
            name = axis if group == 'total' else group + '_' + axis
            for branch, data in (('baseline', base), ('candidate', hist)):
                f, _, power = shared.resolved_spectrum(data[name][11 * N:12 * N], FS)
                ax.semilogy(f / 1000, np.maximum(np.sqrt(power), 1e-24), color=colors[branch], label=branch)
            ax.set(title=axis, xlabel='Frequency (kHz)', ylabel='Signed bin RMS (' + ('N' if j < 3 else 'N m') + ')', xlim=(0, 8))
            ax.grid(alpha=.2)
        axes.flat[0].legend()
        fig.suptitle(f'Actual cycle 12: {group}, complete 16 kHz endpoint spectra')
        fig.savefig(output / f'final_cycle_fft_{group}.png', dpi=160)
        fig.savefig(output / f'final_cycle_fft_{group}.pdf')
        plt.close(fig)
    fig, axes = plt.subplots(3, 2, figsize=(11, 9), constrained_layout=True)
    for col, side in enumerate(('left', 'right')):
        for row, channel in enumerate(TIP_CHANNELS):
            ax = axes[row, col]
            for cycle, color in ((3, '#516579'), (12, '#d65f2d')):
                values = q[side + '_' + channel][(cycle - 1) * 4 * N:cycle * 4 * N]
                f, _, power = shared.resolved_spectrum(values, QUARTER_FS)
                ax.semilogy(f / 1000, np.maximum(np.sqrt(power), 1e-24), color=color, label=f'cycle {cycle}')
            ax.axvline(8, color='#516579', linestyle='--', linewidth=.8)
            ax.set(title=side + ' ' + channel, xlabel='Frequency (kHz)', ylabel='Signed bin RMS (native SI)', xlim=(0, 32))
            ax.grid(alpha=.2)
    axes[0, 0].legend()
    fig.suptitle('Candidate actual 64 kHz native quarter tip spectra; baseline quarters unavailable')
    fig.savefig(output / 'actual_quarter_tip_full_spectra.png', dpi=160)
    fig.savefig(output / 'actual_quarter_tip_full_spectra.pdf')
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', type=Path)
    args = parser.parse_args(argv)
    original, shared = source_modules()
    case = args.case.resolve()
    manifest, receipt, terminal, replay_bindings = closed_case(case)
    hist = original.load_table(case / 'history.csv')
    quarter = original.load_table(case / 'accepted_quarters.csv')
    wrenches, sum_error = validate_histories(hist, quarter, manifest['metrics'])
    baseline_manifest, base, baseline_binding = closed_baseline(original)
    require(manifest['resolvedConfig'] == baseline_manifest['resolvedConfig'],
            'Long candidate and baseline physical/time resolved configurations differ.')
    stats = shared.statistics()
    criteria = stats.criteria_from(shared.CRITERIA_PATH)
    baseline_wrenches = {g: np.column_stack([base[a if g == 'total' else g + '_' + a] for a in AXES]) for g in GROUPS}
    summary = shared.summarize_signed_history(hist['time_s'], wrenches, 25., stats, criteria)
    baseline_summary = shared.summarize_signed_history(base['time_s'], baseline_wrenches, 25., stats, criteria)
    comparison = compare_summaries(summary, baseline_summary, stats, criteria)
    output = case / 'analysis_long'
    output.mkdir(exist_ok=False)
    (output / 'analysis_source_executed.py').write_bytes(Path(__file__).read_bytes())
    result = {
        'schema': 'closed-twelve-cycle-elastic-velocity-descriptive-analysis-v1',
        'createdUtc': datetime.now(timezone.utc).isoformat(), 'case': str(case),
        'completeRecordedIntervals': COUNT, 'completeCycles': 12, 'partialCycleIntervals': 0,
        'source': binding(__file__), 'originalAnalyzer': binding(ORIGINAL),
        'sourceCopyReceipt': binding(HERE / 'source_copy_receipt.json'),
        'canonicalStatistics': binding(CANONICAL), 'frozenCriteria': binding(shared.CRITERIA_PATH),
        'smallInputBindings': {n: binding(case / n) for n in ('history.csv', 'accepted_quarters.csv', 'run_manifest.json', 'resolved_config.json', 'metrics.json', 'worker_ownership.json')},
        'closedCampaignBindings': {n: binding(case.parent / n) for n in ('execution_receipt.json', 'actual_retained_tool_terminal.json')},
        'replayProofBindings': replay_bindings, 'baselineBindings': baseline_binding,
        'sixSignedSumMaximumError': dict(zip(AXES, sum_error.tolist())),
        'recordingCompleted': True, 'existingCouplingResidualScreensCompleted': True,
        'candidateSummary': {k: v for k, v in summary.items() if k not in ('phase', 'waveforms')},
        'baselineSummary': {k: v for k, v in baseline_summary.items() if k not in ('phase', 'waveforms')},
        'baselineDifferenceUsingFrozenNumericLimits': comparison,
        'numericScreenFlags': {
            'candidateFinalSignedLiftPeriodicityPassed': summary['finalPeriodicityPassed'],
            'baselineFinalSignedLiftPeriodicityPassed': baseline_summary['finalPeriodicityPassed'],
            'signedLiftMeanDifferenceWithinFrozenLimit': comparison['signedLiftMeanWithinFrozenLimit'],
            'signedLiftWaveformDifferenceWithinFrozenLimit': comparison['signedLiftWaveformWithinFrozenLimit']},
        'spectra': {}, 'rawArchivesRead': 0, 'newAcceptanceThresholdAdded': False,
        'nativeFSIStabilityEstablished': False, 'physicalValidationEstablished': False,
        'fullCoupledSecondOrderEstablished': False, 'PI_CFRPMembraneQualified': False,
        'nativePositiveStructuralConvergenceFlagAvailable': False,
        'baselineNativeQuarterComparison': {'available': False,
            'reason': 'The closed coupled OPS640 baseline records accepted endpoints, not actual four quarter tip histories. 16 kHz endpoints cannot determine structural spectra above 8 kHz. No reconstructed or separate replay spectrum substitutes for that missing baseline.'},
        'spectralDefinitions': {
            'signedChannels': 'All six TOTAL and separate left/right native signed forces and moments; no rectification or wing cancellation omitted.',
            'endpointWindows': 'Actual indices (cycle-1)*640 through cycle*640-1 at 16 kHz; final repeated endpoint excluded.',
            'quarterWindows': 'Actual cold/accepted quarter indices (cycle-1)*2560 through cycle*2560-1 at 64 kHz; final repeated endpoint excluded.',
            'fft': 'Canonical normalized signed complex rFFT, complete native cycle, exact one-sided Parseval power, no filter/window/detrend/phase fit.',
            'partitions': 'Disjoint 500 Hz bands; only final band includes Nyquist. Additional explicitly closed bands overlap intentionally.',
            'growth': 'Cycle 12 / cycle 3 descriptive RMS ratio; null if reference zero or band unresolved. No empirical pass/fail threshold.',
            'tinyTotals': 'Opposite per-wing responses may cancel in total Fy/Mx/Mz; absolute per-wing spectra are retained.'},
        'criteriaReuseScope': 'Exact frozen piecewise-linear signed statistics, periodicity and numerical mean/waveform limits only; historical method wording is preserved and is not this new coupling method.',
        'limitations': ['Twelve completed cycles or low-frequency screens do not establish general FSI stability.',
                        'The elastic velocity change is a controlled kinematic test; geometry, Gamma BDF2 and native force kernels remain bound separately.',
                        'The effective beam is not measured PI/CFRP membrane mechanics.',
                        'Potential-flow native wake is not viscous CFD.']}
    with gzip.open(output / 'all_signed_spectra.csv.gz', 'wt', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['branch', 'group', 'channel', 'cycle', 'samples', 'sample_rate_hz', 'frequency_hz', 'coefficient_real', 'coefficient_imag', 'one_sided_power'])
        for group in GROUPS:
            for j, axis in enumerate(AXES):
                for branch, values in (('candidate', wrenches[group][:COUNT, j]), ('baseline', baseline_wrenches[group][:COUNT, j])):
                    result['spectra'][f'{branch}/{group}/{axis}'] = original.cycles_of(values, N, FS, writer, (branch, group, axis), shared)
        for side in ('left', 'right'):
            for channel in TIP_CHANNELS:
                result['spectra'][f'candidateQuarter/{side}/{channel}'] = original.cycles_of(
                    quarter[side + '_' + channel][:4 * COUNT], 4 * N, QUARTER_FS, writer, ('candidateQuarter', side, channel), shared)
    growth = growth_rows(result['spectra'])
    result['cycle3To12DescriptiveGrowth'] = growth
    with (output / 'cycle3_to12_all_resolved_growth.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(growth[0]))
        writer.writeheader()
        writer.writerows(growth)
    np.savez_compressed(output / 'accepted_compact_histories.npz',
                        **{'aero_' + k: v for k, v in hist.items()}, **{'quarter_' + k: v for k, v in quarter.items()})
    render(output, hist, quarter, base, result['spectra'], shared)
    result['derivedOutputBindings'] = {p.name: binding(p) for p in output.iterdir() if p.is_file()}
    write(output / 'assessment.json', result)
    print(json.dumps({'output': str(output), 'completeCycles': 12, 'acceptedIntervals': COUNT,
                      'recordingCompleted': True, 'numericScreenFlags': result['numericScreenFlags'],
                      'nativeFSIStabilityEstablished': False, 'physicalValidationEstablished': False,
                      'newAcceptanceThresholdAdded': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
