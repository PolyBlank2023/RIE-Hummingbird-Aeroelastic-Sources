"""Read-only signed native third-cycle reference from nine bound histories.

The exported waveform preserves the original CSV numeric tokens and actual
clock. No solver, regenerated motion, phase shift, filtering, or CFD values.
"""
from pathlib import Path
from datetime import datetime, timezone
import csv, hashlib, json, math
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CASES = [f'r{r:03d}_f{f}' for r in (60, 70, 80) for f in (20, 25, 30)]


def bind(path):
    p = Path(path)
    with p.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    return {'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest}


def main():
    records, output_rows = [], []
    for case in CASES:
        folder = ROOT / 'motion' / case
        source_path = folder / 'source_manifest.json'
        source = json.loads(source_path.read_text(encoding='utf-8'))
        exported_path = folder / 'export_manifest.json'
        exported = json.loads(exported_path.read_text(encoding='utf-8'))
        assert source['exportManifest']['sha256'] == bind(exported_path)['sha256']
        assert source['sourceStatus'] == 'completed' and source['sourceDriverActualExitCode'] == 0
        span, freq = int(case[1:4]), int(case.split('_f')[1])
        assert freq == exported['frequencyHz']
        case_binding = next(item for item in source['sourceBindings'] if Path(item['path']).name == 'case.dat')
        case_dat = Path(case_binding['path'])
        assert bind(case_dat)['sha256'] == case_binding['sha256']
        geometry = {}
        for line in case_dat.read_text(encoding='utf-8').splitlines():
            pair = line.split('\t')
            if len(pair) == 2 and pair[0] in ('semi_span_m', 'half_wing_area_m2', 'aspect_ratio', 'root_chord_m', 'tip_chord_m'):
                geometry[pair[0]] = float(pair[1])
        assert geometry['semi_span_m'] == span / 1000
        history = Path(source['sourceRun']) / 'history.csv'
        before = bind(history)
        expected = next(item for item in source['sourceBindings'] if Path(item['path']) == history)
        assert before['bytes'] == expected['bytes'] and before['sha256'] == expected['sha256']
        with history.open(newline='', encoding='utf-8') as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) == 1921 and [int(row['step']) for row in rows] == list(range(1921))
        times = np.asarray([float(row['time_s']) for row in rows])
        exported_times = np.load(folder / 'times_s.npy')
        assert times.tobytes() == exported_times.tobytes()
        lo, hi = 2.0 / freq, 3.0 / freq
        # Bounds select recorded native endpoints only. The endpoint identities
        # and actual clock are asserted; there is no interpolation or rescaling.
        chosen = [row for row in rows if lo - 1e-14 <= float(row['time_s']) <= hi + 1e-14]
        assert len(chosen) == 641
        assert [int(row['step']) for row in chosen] == list(range(1280, 1921))
        t = np.asarray([float(row['time_s']) for row in chosen])
        phase = np.asarray([float(row['phase_rad']) for row in chosen])
        fz = np.asarray([float(row['Fz_N']) for row in chosen])
        left = np.asarray([float(row['left_Fz_N']) for row in chosen])
        right = np.asarray([float(row['right_Fz_N']) for row in chosen])
        assert abs(t[0] - lo) < 1e-14 and abs(t[-1] - hi) < 1e-14
        assert np.isfinite([t, phase, fz, left, right]).all() and np.all(np.diff(t) > 0)
        assert abs(phase[0] - 4 * np.pi) < 1e-12 and abs(phase[-1] - 6 * np.pi) < 1e-12
        wrench_sum_error = float(np.max(np.abs(fz - (left + right))))
        assert wrench_sum_error < 1e-12
        duration = hi - lo
        signed_mean = float(np.trapezoid(fz, t) / duration)
        rms = float(np.sqrt(np.trapezoid(fz * fz, t) / duration))
        fluctuating_rms = float(np.sqrt(np.trapezoid((fz - signed_mean) ** 2, t) / duration))
        python_mean = math.fsum(float(t[k + 1] - t[k]) * float(fz[k] + fz[k + 1]) / 2 for k in range(len(t) - 1)) / duration
        assert abs(signed_mean - python_mean) < 1e-14
        records.append({'case': case, 'spanMm': span, 'frequencyHz': freq,
            'sourceHistory': before, 'sourceManifest': bind(source_path), 'exportManifest': bind(exported_path),
            'frozenCaseDat': bind(case_dat), 'frozenGeometry': geometry,
            'recordedTimeRangeS': [float(t[0]), float(t[-1])], 'requestedCycle3BoundsS': [lo, hi],
            'recordedEndpointsExactlyEqualRequestedBounds': bool(t[0] == lo and t[-1] == hi),
            'recordedEndpointMinusRequestedS': [float(t[0] - lo), float(t[-1] - hi)],
            'integrationDurationS': duration, 'recordedSamples': len(chosen), 'firstStep': 1280, 'lastStep': 1920,
            'recordedPhaseRangeRad': [float(phase[0]), float(phase[-1])],
            'signedFzMeanN': signed_mean, 'signedFzMean_mN': signed_mean * 1000,
            'FzRmsN': rms, 'FzRms_mN': rms * 1000,
            'FzFluctuatingRmsN': fluctuating_rms, 'signedFzMinN': float(fz.min()),
            'signedFzMaxN': float(fz.max()), 'signedFzMin_mN': float(fz.min()) * 1000,
            'signedFzMax_mN': float(fz.max()) * 1000,
            'maximumRecordedTotalMinusLeftAndRightFzN': wrench_sum_error,
            'independentPythonFsumMeanN': python_mean,
            'sourceHistoryUnchangedDuringExtraction': before == bind(history)})
        assert records[-1]['sourceHistoryUnchangedDuringExtraction']
        for row in chosen:
            output_rows.append({'case': case, 'span_mm': str(span), 'frequency_Hz': str(freq),
                **{key: row[key] for key in ('step', 'time_s', 'phase_rad', 'Fz_N', 'left_Fz_N', 'right_Fz_N')}})
    waveforms = ROOT / 'analysis' / 'native_C3_waveforms.csv'
    with waveforms.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output_rows[0]))
        writer.writeheader(); writer.writerows(output_rows)
    with waveforms.open(newline='', encoding='utf-8') as handle:
        readback = list(csv.DictReader(handle))
    assert readback == output_rows and len(readback) == 9 * 641
    result = {'schema': 'nine-case-actual-native-third-cycle-force-reference-v1',
        'createdUtc': datetime.now(timezone.utc).isoformat(), 'extractor': bind(__file__),
        'expectedCases': CASES, 'caseCount': len(records), 'waveformRows': len(output_rows),
        'waveformCsv': bind(waveforms), 'waveformReadbackPreservesAllOriginalNumericTokens': True,
        'integrationMethod': 'Trapezoidal integral of the recorded signed total Fz over exact [2/f,3/f], divided by 1/f; total RMS is sqrt(integral(Fz^2)/(1/f)). Recorded endpoints included once each with trapezoid half weights.',
        'forceConvention': 'Original history.csv signed Fz_N (left plus right); no absolute value or sign change.',
        'clockAndPhaseConvention': 'Original actual time_s and unwrapped phase_rad; no alignment, wrapping, interpolation, filtering, or regenerated trajectory.',
        'sampleWindow': '641 original native samples, accepted steps 1280 through 1920 inclusive.',
        'nativeOrFluentSolverLaunched': False, 'containsCfdResults': False, 'references': records}
    destination = ROOT / 'analysis' / 'native_grid_reference.json'
    destination.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'reference': bind(destination), 'waveformCsv': bind(waveforms), 'caseCount': len(records),
        'signedMean_mN': {record['case']: record['signedFzMean_mN'] for record in records}}), flush=True)


if __name__ == '__main__':
    main()
