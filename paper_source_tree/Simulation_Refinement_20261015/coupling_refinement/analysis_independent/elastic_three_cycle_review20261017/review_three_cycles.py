"""Prospective, closed-only compact review of the fresh three-cycle gate.

No raw archives or native engines are opened. Candidate numerical histories
cannot be read until actual retained native AND automatic analysis exits are
zero and the frozen closed-case loader confirms all counts/source/worker gates.
Spectra, comparisons and growth ratios remain descriptive, without new screens.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
CPL = HERE.parents[1]
DEFAULT_CASE = CPL / 'elastic_velocity_v1/runs/g_11513e3f9b054440/c_1925fc0c77fe4237'
AUTO_SOURCE = CPL / 'elastic_velocity_v1/analysis/assess_candidate.py'
AUTO_SHA = '0bc314a29fb62eb7a14028b4e15faecc068df3908258a582823079bd114282f0'
CANONICAL = CPL / 'family_ops_v1/analysis/analyze_closed_family.py'
CANONICAL_SHA = '3efc2a1da10661e6de8d137e82587bd1353bb842878bde08103bd64a4a0e543e'
ONEWAY = CPL / 'components640_v1/runs/s_e311cb4dec62484b'
OLD_MOTION = CPL / 'analysis_independent/spectral_review20261017/closed640_native_motion'
AXES = ('Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm')
GROUPS = ('total', 'left', 'right')
TIP = ('tip_z_m', 'tip_velocity_z_mps', 'tip_acceleration_z_mps2')
N, FS, QN, QFS = 640, 16000., 2560, 64000.


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bind(path):
    p = Path(path)
    return {'path': p.as_posix(), 'sha256': sha(p), 'bytes': p.stat().st_size}


def verify(value):
    actual = bind(Path(value['path']))
    assert actual['sha256'] == value['sha256'] and actual['bytes'] == value['bytes'], value['path']


def module(path, expected, name):
    assert sha(path) == expected, path
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def ratio(a, b):
    return float(a/b) if b != 0 else None


def validate_analysis_completion(terminal, assessment):
    """Pure metadata guard; tests do not manufacture any native recording."""
    assert terminal.get('exit_code') == 0 and terminal.get('session_id') is None
    assert assessment.get('schema') == 'closed-elastic-velocity-candidate-descriptive-analysis-v1'
    assert assessment.get('completeRecordedIntervals') == 1920
    assert assessment.get('completeCycles') == 3 and assessment.get('partialCycleIntervals') == 0
    assert assessment.get('nativeFSIStabilityEstablished') is False
    assert assessment.get('newAcceptanceThresholdAdded') is False


def table_npz(path):
    with np.load(path, allow_pickle=False) as z:
        header, array = z['header'].tolist(), z['all_columns']
    assert array.ndim == 2 and len(header) == array.shape[1] and np.isfinite(array).all()
    return {key: array[:, i] for i, key in enumerate(header)}


def band(f, p, lo, hi):
    assert f[-1] >= hi
    return float(np.sqrt(p[(f >= lo) & (f <= hi)].sum()))


def selected_spectrum(values, fs, shared):
    f, c, p = shared.resolved_spectrum(values, fs)
    selection = (0, 25, 500, 575, 3350, 4000, 7675, 7700, 7725, 8000,
                 8250, 8275, 8300, 8325, 8350, 16000, 23700, 24300, 32000)
    bins = {}
    for hz in selection:
        if hz > fs/2:
            bins[str(hz)] = {'resolved': False, 'binRms': None}
            continue
        k = int(round(hz/(fs/len(values))))
        assert f[k] == hz
        bins[str(hz)] = {'resolved': True, 'binRms': float(np.sqrt(p[k])),
            'coefficientReal': float(c[k].real), 'coefficientImag': float(c[k].imag)}
    upper = np.flatnonzero(f >= 500)
    peak = int(upper[np.argmax(p[upper])])
    result = {'nyquistHz': fs/2, 'fullResolvedRms': float(np.sqrt(p.sum())),
        'above500HzInclusiveRms': band(f, p, 500, fs/2),
        'closed4000to8000HzRms': band(f, p, 4000, 8000),
        'closed8000to8500HzRms': band(f, p, 8000, 8500) if fs/2 >= 8500 else None,
        'closed8250to8350HzRms': band(f, p, 8250, 8350) if fs/2 >= 8350 else None,
        'above500PeakFrequencyHz': float(f[peak]), 'above500PeakBinRms': float(np.sqrt(p[peak])),
        'selectedBins': bins}
    # Same disjoint partition as the sealed family; Nyquist counted once.
    result['disjoint500HzBands'] = shared.spectral_bands(f, p, fs/2)['disjoint500HzBands']
    return result, (f, c, p)


def exact_decimation(values, factor=4):
    """Actual decimation, no filtering or fitted shifts; full DFT alias sum."""
    fine = np.fft.fft(values)/len(values)
    coarse = np.fft.rfft(values[::factor])/len(values[::factor])
    n = len(values[::factor])
    folded = np.array([sum(fine[k+j*n] for j in range(factor)) for k in range(len(coarse))])
    scale = max(float(np.max(np.abs(values))), np.finfo(float).tiny)
    # Dimensionless FFT roundoff consistency, not a physical/stability screen.
    np.testing.assert_allclose(coarse/scale, folded/scale, rtol=0., atol=128*np.finfo(float).eps)
    return coarse, folded, float(np.max(np.abs(coarse-folded)))


def save_csv(path, rows):
    with Path(path).open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--case', type=Path, default=DEFAULT_CASE)
    args = ap.parse_args(argv)
    case, output = args.case.resolve(), HERE/'outputs'
    assert not output.exists(), 'Review outputs are append-only.'
    auto = module(AUTO_SOURCE, AUTO_SHA, 'frozen_elastic_auto_analysis_for_independent_review')
    shared = module(CANONICAL, CANONICAL_SHA, 'frozen_family_spectral_math_for_elastic_review')
    # All operations above are source-only. No candidate history before these gates.
    manifest, receipt, native_terminal = auto.closed_case(case)
    assert receipt['stage'] == 'gate'
    analysis_terminal = read(case.parent/'actual_analysis_tool_terminal.json')
    assessment = read(case/'analysis_candidate/assessment.json')
    validate_analysis_completion(analysis_terminal, assessment)
    assert Path(assessment['case']).resolve() == case and assessment['source']['sha256'] == AUTO_SHA
    for value in assessment['smallInputBindings'].values(): verify(value)
    assert manifest['resolvedConfig']['steps_per_cycle'] == N
    assert manifest['resolvedConfig']['resolved_native_dt_s'] == 1/FS
    hist = auto.load_table(case/'history.csv')
    quarter = auto.load_table(case/'accepted_quarters.csv')
    with np.load(case/'analysis_candidate/accepted_compact_histories.npz', allow_pickle=False) as z:
        for key, value in hist.items(): np.testing.assert_array_equal(z['aero_'+key], value)
        for key, value in quarter.items(): np.testing.assert_array_equal(z['quarter_'+key], value)
    np.testing.assert_array_equal(hist['step'], np.arange(1921))
    np.testing.assert_array_equal(quarter['native_step'], np.arange(7681))
    np.testing.assert_allclose(hist['time_s'], np.arange(1921)/FS, rtol=0., atol=1.e-15)
    np.testing.assert_allclose(quarter['time_s'], np.arange(7681)/QFS, rtol=0., atol=1.e-15)
    np.testing.assert_array_equal(quarter['time_s'][::4], hist['time_s'])
    # Old coupled and fresh one-way experiments retain separate source bindings.
    verify(assessment['baselineHistory'])
    baseline = auto.load_table(Path(assessment['baselineHistory']['path']))
    for name in ('actual_retained_tool_terminal.json', 'actual_analysis_tool_terminal.json'):
        value = read(ONEWAY/name)
        assert value['exit_code'] == 0 and value.get('session_id') is None
    oneway_receipt = read(ONEWAY/'execution_receipt.json')
    assert oneway_receipt['status'] == 'completed' and oneway_receipt['ownershipReleased'] is True
    components = read(ONEWAY/'analysis640/component_assessment.json')
    for name in ('aerodynamics_all_numeric_history.npz', 'structure_all_numeric_history.npz'):
        expected = components['derivedOutputs'][name]
        verify({'path': str(ONEWAY/'analysis640'/name), **expected})
    oneway_aero = table_npz(ONEWAY/'analysis640/aerodynamics_all_numeric_history.npz')
    oneway_quarter = table_npz(ONEWAY/'analysis640/structure_all_numeric_history.npz')
    np.testing.assert_array_equal(oneway_quarter['native_step'], np.arange(1, 30721))
    np.testing.assert_allclose(oneway_quarter['time_s'], np.arange(1, 30721)/QFS, rtol=0., atol=1.e-15)
    extraction = read(OLD_MOTION/'extraction_receipt.json')
    verify(extraction['outputs']['actual_native_endpoint_arrays.npz'])
    with np.load(OLD_MOTION/'actual_native_endpoint_arrays.npz', allow_pickle=False) as z:
        np.testing.assert_array_equal(z['timestamps_s'][:1921], hist['time_s'])
        old_tip = {side: {TIP[0]: z[side+'_derived_beamZ_m'][:1921, -1],
            TIP[1]: z[side+'_velocityAMps'][:1921, -1, 2],
            TIP[2]: z[side+'_accelerationAMps2'][:1921, -1, 2]} for side in ('left', 'right')}
    sources = {name: bind(path) for name, path in {
        'review': __file__, 'frozenAutoAnalysis': AUTO_SOURCE, 'frozenMath': CANONICAL,
        'nativeTerminal': case.parent/'actual_retained_tool_terminal.json',
        'analysisTerminal': case.parent/'actual_analysis_tool_terminal.json',
        'candidateAutoAssessment': case/'analysis_candidate/assessment.json',
        'candidateCompactArrays': case/'analysis_candidate/accepted_compact_histories.npz',
        'componentAssessment': ONEWAY/'analysis640/component_assessment.json',
        'onewayAeroCompact': ONEWAY/'analysis640/aerodynamics_all_numeric_history.npz',
        'onewayQuarterCompact': ONEWAY/'analysis640/structure_all_numeric_history.npz'}.items()}
    aero_rows, aero_spectra, aero_details, means = [], {}, {}, []
    stats = shared.statistics()
    for branch, data in (('candidate', hist), ('oldCoupled', baseline), ('onewayAero', oneway_aero)):
        aero_spectra[branch], aero_details[branch] = {}, {}
        for group in GROUPS:
            for axis in AXES:
                key = axis if branch != 'onewayAero' and group == 'total' else group+'_'+axis
                series = data[key]
                channel = group+'/'+axis
                aero_spectra[branch][channel], aero_details[branch][channel] = [], []
                for cycle in range(1, 4):
                    start, end = (cycle-1)*N, cycle*N
                    detail, spectrum = selected_spectrum(series[start:end], FS, shared)
                    detail.update(cycle=cycle, firstSampleTimeS=float(data['time_s'][start]))
                    aero_details[branch][channel].append(detail)
                    aero_spectra[branch][channel].append(spectrum)
                    aero_rows.append({'branch': branch, 'group': group, 'component': axis, 'cycle': cycle,
                        'unit': 'N' if axis.startswith('F') else 'N m',
                        'signedCycleMean': float(stats.exact_linear_mean(series[start:end+1], data['time_s'][start:end+1])),
                        'fullResolvedRms': detail['fullResolvedRms'], 'ge500HzRms': detail['above500HzInclusiveRms'],
                        'closed4000to8000HzRms': detail['closed4000to8000HzRms']})
    for cycle in range(1, 4):
        sl = slice((cycle-1)*N, cycle*N+1); time = hist['time_s'][sl]
        for group in GROUPS:
            for axis in AXES:
                key = axis if group == 'total' else group+'_'+axis
                value = {'cycle': cycle, 'group': group, 'component': axis,
                    'candidateSignedMean': float(stats.exact_linear_mean(hist[key][sl], time)),
                    'baselineSignedMean': float(stats.exact_linear_mean(baseline[key][sl], time)),
                    'unshiftedWaveformRmsDifference': float(stats.exact_linear_rms(hist[key][sl]-baseline[key][sl], time)),
                    'baselineWaveformRms': float(stats.exact_linear_rms(baseline[key][sl], time))}
                recorded = assessment['signedCycleComparisons'][cycle-1]['groups'][group][axis]
                for field in ('candidateSignedMean', 'baselineSignedMean', 'unshiftedWaveformRmsDifference', 'baselineWaveformRms'):
                    assert value[field] == recorded[field]
                means.append(value)
    structural, structure_rows, endpoint_rows, alias_rows, plot_spectra = {}, [], [], [], {}
    for branch in ('candidateQuarter', 'onewayQuarter'):
        structural[branch] = {}
        for side in ('left', 'right'):
            structural[branch][side] = {}
            for suffix in TIP:
                component = suffix if branch == 'candidateQuarter' or suffix != 'tip_z_m' else 'tip_displacement_z_m'
                data = quarter if branch == 'candidateQuarter' else oneway_quarter
                series = data[side+'_'+component]
                structural[branch][side][suffix] = []
                for cycle in range(1, 4):
                    start, end = (cycle-1)*QN, cycle*QN
                    detail, spectrum = selected_spectrum(series[start:end], QFS, shared)
                    detail.update(cycle=cycle, firstSampleTimeS=float(data['time_s'][start]),
                        sampleOffsetFromPhaseZeroS=0. if branch == 'candidateQuarter' else 1/QFS)
                    structural[branch][side][suffix].append(detail)
                    if side == 'left' and cycle == 3: plot_spectra[branch+'/'+suffix] = spectrum
                    structure_rows.append({'branch': branch, 'side': side, 'component': suffix, 'cycle': cycle,
                        'firstSampleTimeS': detail['firstSampleTimeS'], 'nyquistHz': QFS/2,
                        'fullResolvedRms': detail['fullResolvedRms'], 'ge500HzRms': detail['above500HzInclusiveRms'],
                        'closed4000to8000HzRms': detail['closed4000to8000HzRms'],
                        'closed8000to8500HzRms': detail['closed8000to8500HzRms'],
                        'closed8250to8350HzRms': detail['closed8250to8350HzRms'],
                        'bin8275Rms': detail['selectedBins']['8275']['binRms'],
                        'bin8300Rms': detail['selectedBins']['8300']['binRms'],
                        'bin8325Rms': detail['selectedBins']['8325']['binRms']})
    # Endpoint comparison is exact actual quarter[::4], not a reconstructed
    # waveform. One-way cycle1 phase-zero is absent from its compact h_s-first
    # history and is explicitly excluded, never replaced by assumed zero.
    for side in ('left', 'right'):
        for suffix in TIP:
            candidate_endpoint = quarter[side+'_'+suffix][::4]
            np.testing.assert_array_equal(candidate_endpoint, hist[side+'_'+suffix])
            component = suffix if suffix != 'tip_z_m' else 'tip_displacement_z_m'
            for cycle in range(1, 4):
                start, end = (cycle-1)*N, cycle*N
                actual_fine = quarter[side+'_'+suffix][4*start:4*end]
                coarse, folded, error = exact_decimation(actual_fine)
                branches = [('candidateEndpoint', candidate_endpoint[start:end]),
                            ('oldCoupledEndpoint', old_tip[side][suffix][start:end])]
                alias_rows.append({'branch': 'candidateQuarter', 'side': side, 'component': suffix,
                    'cycle': cycle, 'actualPhaseZeroStartS': float(quarter['time_s'][4*start]),
                    'exactDecimationIdentityMaxError': error})
                if cycle >= 2:
                    qstart = (cycle-1)*QN-1
                    fine_oneway = oneway_quarter[side+'_'+component][qstart:qstart+QN]
                    assert oneway_quarter['native_step'][qstart] == (cycle-1)*QN
                    downsampled, unused, one_error = exact_decimation(fine_oneway)
                    branches.append(('onewayActualEndpoint', fine_oneway[::4]))
                    alias_rows.append({'branch': 'onewayQuarter', 'side': side, 'component': suffix,
                        'cycle': cycle, 'actualPhaseZeroStartS': float(oneway_quarter['time_s'][qstart]),
                        'exactDecimationIdentityMaxError': one_error})
                for branch, values in branches:
                    detail, spectrum = selected_spectrum(values, FS, shared)
                    if side == 'left' and cycle == 3: plot_spectra[branch+'/'+suffix] = spectrum
                    for hz in (7675, 7700, 7725):
                        selected = detail['selectedBins'][str(hz)]
                        endpoint_rows.append({'branch': branch, 'side': side, 'component': suffix, 'cycle': cycle,
                            'frequencyHz': hz, 'binRms': selected['binRms'],
                            'coefficientReal': selected['coefficientReal'], 'coefficientImag': selected['coefficientImag'],
                            'closed4000to8000HzRms': detail['closed4000to8000HzRms']})
    comparisons = []
    for group in GROUPS:
        for axis in AXES:
            channel = group+'/'+axis
            values = {branch: aero_details[branch][channel][2]['closed4000to8000HzRms'] for branch in aero_details}
            comparisons.append({'group': group, 'component': axis,
                'candidateCycle3_4to8kRms': values['candidate'], 'oldCoupledCycle3_4to8kRms': values['oldCoupled'],
                'onewayCycle3_4to8kRms': values['onewayAero'],
                'candidateOverOldCycle3': ratio(values['candidate'], values['oldCoupled']),
                'candidateCycle3Over1': ratio(values['candidate'], aero_details['candidate'][channel][0]['closed4000to8000HzRms'])})
    output.mkdir()
    save_csv(output/'all18_aero_cycle_bands.csv', aero_rows)
    save_csv(output/'all18_aero_cycle3_comparisons.csv', comparisons)
    save_csv(output/'all6_native_quarter_cycle_bands.csv', structure_rows)
    save_csv(output/'actual_endpoint_7700_neighborhood.csv', endpoint_rows)
    save_csv(output/'unshifted_first3_mean_wave_comparisons.csv', means)
    result = {'schema': 'closed-three-cycle-elastic-candidate-independent-review-v1', 'case': case.as_posix(),
        'sourceAndSmallInputBindings': sources, 'oldCoupledEndpointInput': extraction['outputs']['actual_native_endpoint_arrays.npz'],
        'actualNativeTerminalChunk': native_terminal.get('chunk_id'),
        'actualAutoAnalysisTerminalChunk': analysis_terminal.get('chunk_id'),
        'implementationGateCompleted': True, 'acceptedIntervals': 1920, 'acceptedFrames': 1921,
        'acceptedQuarterRows': 7681, 'completeCycles': 3, 'rawArchivesRead': 0,
        'nativeReruns': 0, 'all18AeroCycle3Comparisons': comparisons,
        'aeroAll18CompleteSpectralBands': aero_details, 'signedNativeQuarterAllSixFull32kSpectra': structural,
        'actualQuarterDecimationChecks': alias_rows, 'onewayPhaseZeroCycle1Available': False,
        'onewayMainWindowOffsetS': 1/QFS, 'matchedOldCoupledWindowOffsetS': 0., 'candidateWindowOffsetS': 0.,
        'maximumDecimationIdentityAbsoluteError': max(v['exactDecimationIdentityMaxError'] for v in alias_rows),
        'units': {'tip_z_m': 'm', 'tip_velocity_z_mps': 'm/s', 'tip_acceleration_z_mps2': 'm/s^2'},
        'iterationDistribution': {str(int(k)): int(v) for k, v in zip(*np.unique(hist['coupling_iterations'][1:], return_counts=True))},
        'maximumNativeEndpointBeamZM': {s: float(hist[s+'_max_beam_z_m'].max()) for s in ('left', 'right')},
        'maximumNativeEndpointAccelerationMps2': {s: float(hist[s+'_max_acceleration_mps2'].max()) for s in ('left', 'right')},
        'limitations': ['Three cycles characterize short behavior only; C3-to-C12 growth requires a fresh long run.',
            'One-way prescribed geometry and structural replay have different aerodynamic load histories from either coupled run.',
            'All spectral ratios and mean/wave comparisons are descriptive; no acceptance thresholds were added.',
            'No viscous-flow, physical membrane/rod or full coupled accuracy qualification follows from these numerical checks.'],
        'nativeFSIStabilityEstablished': False, 'fullRefinementQualified': False,
        'physicalValidationEstablished': False, 'newAcceptanceThresholdAdded': False,
        'nextDiagnosticScope': 'Own fresh 12-cycle experiment with unchanged parameters, policy and guards to measure C3-to-C12 growth, if root admits after reviewing these short results.'}
    (output/'review.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    plot(output, hist, baseline, oneway_aero, aero_details, plot_spectra)
    (output/'FINDINGS.md').write_text(
        'The fresh three-cycle implementation gate completed with the actual native and automatic analysis commands closed at exit 0. '
        'This independent review uses compact native histories only. All first-three-cycle mean/wave statistics match the sealed analysis exactly.\n\n'
        'See all18_aero_cycle3_comparisons.csv for every signed force/moment channel, all6_native_quarter_cycle_bands.csv for resolved native 0–32 kHz motion, '
        'and actual_endpoint_7700_neighborhood.csv for actual downsampled quarter data versus the old coupled endpoints. '
        'Main one-way quarter windows start at h_s; supplementary phase-zero comparisons use actual preceding endpoints for cycles 2/3. No fitted shifts or assumed cold samples are used.\n\n'
        'Three-cycle completion does not establish stability. The next unchanged 12-cycle diagnostic is needed to measure C3-to-C12 growth. '
        'No new pass/fail threshold or physical qualification was introduced.\n', encoding='utf-8')
    print(json.dumps({'output': output.as_posix(), 'completeCycles': 3,
        'all18Cycle3Ratios': comparisons, 'nativeFSIStabilityEstablished': False}))


def plot(output, hist, baseline, oneway, aero_details, spectra):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors = {'candidate': '#d65f2d', 'oldCoupled': '#516579', 'onewayAero': '#188f86'}
    fig, axes = plt.subplots(3, 2, figsize=(11, 10), constrained_layout=True)
    for branch, data in (('candidate', hist), ('oldCoupled', baseline), ('onewayAero', oneway)):
        key = 'total_Fz_N' if branch == 'onewayAero' else 'Fz_N'
        axes[0, 0].plot(np.arange(N+1)/N*360, data[key][2*N:3*N+1]*1000, label=branch, color=colors[branch], lw=.9)
        axes[0, 1].plot((1, 2, 3), [v['closed4000to8000HzRms']*1000 for v in aero_details[branch]['left/Fx_N']],
                        '-o', ms=3, label=branch, color=colors[branch])
    axes[0, 0].set(xlabel='Actual cycle-3 phase (deg)', ylabel='Signed total Fz (mN)', title='Unshifted native trajectories')
    axes[0, 1].set(xlabel='Complete cycle', ylabel='Left Fx 4–8 kHz RMS (mN)', title='Descriptive short-cycle response')
    for suffix, ax, scale, unit in ((TIP[1], axes[1, 0], 1000, 'mm/s'), (TIP[2], axes[1, 1], 1, 'm/s²')):
        for branch, col in (('candidateQuarter', colors['candidate']), ('onewayQuarter', colors['onewayAero'])):
            f, unused, p = spectra[branch+'/'+suffix]
            ax.semilogy(f/1000, np.maximum(np.sqrt(p)*scale, 1.e-18), color=col, label=branch, lw=.8)
        ax.axvline(8., color=colors['oldCoupled'], ls='--', lw=.7)
        ax.set(xlabel='Frequency (kHz)', ylabel='Signed tip bin RMS ('+unit+')', xlim=(0, 32), title='Actual quarter data; cycle 3')
    for branch, col in (('candidateEndpoint', colors['candidate']), ('oldCoupledEndpoint', colors['oldCoupled']), ('onewayActualEndpoint', colors['onewayAero'])):
        f, unused, p = spectra[branch+'/'+TIP[1]]
        axes[2, 0].semilogy(f/1000, np.maximum(np.sqrt(p)*1000, 1.e-18), color=col, marker='o', ms=2, label=branch)
    axes[2, 0].set(xlabel='Endpoint frequency (kHz)', ylabel='Tip velocity bin RMS (mm/s)', xlim=(7.6, 7.8), title='Actual phase-zero endpoints; no filtering')
    for branch, col in (('candidateQuarter', colors['candidate']), ('onewayQuarter', colors['onewayAero'])):
        f, unused, p = spectra[branch+'/'+TIP[2]]
        axes[2, 1].semilogy(f/1000, np.maximum(np.sqrt(p), 1.e-18), color=col, marker='o', ms=2, label=branch)
    axes[2, 1].set(xlabel='Resolved native frequency (kHz)', ylabel='Tip acceleration bin RMS (m/s²)', xlim=(8.15, 8.45), title='Unfiltered native quarter neighborhood')
    for ax in axes.flat:
        ax.grid(alpha=.2); ax.legend(fontsize=7)
    fig.suptitle('Three-cycle native observations: completion is separate from stability', fontsize=11)
    fig.savefig(output/'independent_three_cycle_observations.png', dpi=160)
    fig.savefig(output/'independent_three_cycle_observations.pdf')
    plt.close(fig)


if __name__ == '__main__':
    main()
