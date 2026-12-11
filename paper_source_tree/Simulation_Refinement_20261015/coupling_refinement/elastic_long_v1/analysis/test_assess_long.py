"""Engine-free contracts only; no native recording or receipt is manufactured."""
from copy import deepcopy
import csv
import io
from pathlib import Path
import sys
import unittest

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assess_long as analysis


def metadata():
    case = analysis.RUNTIME / 'runs/l_0123456789abcdef/c_fedcba9876543210'
    metrics = {'acceptedPhysicalIntervals': 7680, 'requestedExecutedIntervals': 7680,
               'requestedFullResearchIntervals': 7680, 'acceptedRecordedFrames': 7681,
               'acceptedRecordedNativeQuarterRows': 30721, 'completeRequestedExecutedHorizon': True,
               'completeFullResearchHorizon': True, 'explicitLimitedPrefix': False,
               'successfulFourQuarterReplayProbeIndices': [0, 320],
               'successfulElasticRateReplayEndpoints': [1, 2, 1280, 1281],
               'aerodynamicTransactionDiagnostics': {'state': 'accepted', 'acceptedStep': 7680,
                   'acceptedPointCaptureCount': 7681, 'acceptedGammaShiftCount': 7681,
                   'elasticVelocityAdapter': {'acceptedMotionCommitCount': 7681}}}
    manifest = {'schema': analysis.CASE_SCHEMA, 'status': 'completed', 'failure': None,
                'endedUtc': 'TEST_METADATA_ONLY', 'explicitLimitedPrefix': False,
                'requestedFullResearchIntervals': 7680, 'requestedExecutedIntervals': 7680,
                'numericalCouplingPolicySha256': analysis.POLICY_SHA,
                'fourQuarterCheckpointReplayIndicesRequested': [0, 320],
                'elasticRateReplayEndpointsRequested': [1, 2, 1280, 1281],
                'resolvedConfig': {'steps_per_cycle': 640, 'cycle_count': 12, 'num_intervals': 7680,
                                  'num_frames': 7681, 'resolved_native_dt_s': 1/16000,
                                  'resolved_structural_dt_s': 1/64000},
                'metrics': metrics,
                'workerOwnership': {'createdByThisFreshBackend': True, 'nativeClosed': True,
                    'actualDockerClientExitCode': 0, 'ownedContainerFinalCheck': {'confirmedAbsent': True}}}
    receipt = {'schema': analysis.CAMPAIGN_SCHEMA, 'stage': 'long', 'status': 'completed',
               'actualDriverExitCode': 0, 'ownershipReleased': True, 'endedUtc': 'TEST_METADATA_ONLY',
               'nativeLaunched': True, 'output': str(case.parent),
               'cases': [{'label': 'elastic640_twelve_cycles', 'result': {'status': 'completed', 'output': str(case)}}],
               'wrapperRuntimeRoot': str(analysis.WRAPPER), 'nativeBackendRuntimeRoot': str(analysis.RUNTIME),
               'frozenBackendPath': str(analysis.BACKEND), 'frozenBackendSha256': analysis.BACKEND_SHA,
               'stepsPerCycle': 640, 'cycles': 12, 'requestedExecutedIntervals': 7680,
               'requestedAcceptedFrames': 7681, 'requestedAcceptedQuarterRows': 30721}
    return case, receipt, {'exit_code': 0, 'session_id': None}, manifest


class LongAnalysisContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original, cls.shared = analysis.source_modules()

    def test_closed_header_accepts_only_full_long_metadata(self):
        case, receipt, terminal, manifest = metadata()
        metrics, cfg = analysis.validate_closed_header(case, receipt, terminal, manifest)
        self.assertEqual(metrics['acceptedRecordedNativeQuarterRows'], 30721)
        self.assertEqual(cfg['cycle_count'], 12)

    def test_terminal_ownership_schema_and_path_rejected(self):
        case, receipt, terminal, manifest = metadata()
        variants = []
        for key, value in [('exit_code', 1), ('session_id', 123)]:
            t = deepcopy(terminal); t[key] = value
            variants.append((case, receipt, t, manifest))
        for key, value in [('status', 'running'), ('ownershipReleased', False),
                           ('schema', 'elastic-velocity-owned-experiment-v1'), ('stage', 'gate'),
                           ('nativeLaunched', False), ('actualDriverExitCode', 1)]:
            r = deepcopy(receipt); r[key] = value
            variants.append((case, r, terminal, manifest))
        r = deepcopy(receipt); r['cases'].append(deepcopy(r['cases'][0]))
        variants.append((case, r, terminal, manifest))
        variants.append((analysis.RUNTIME/'runs/g_0123456789abcdef'/case.name, receipt, terminal, manifest))
        for args in variants:
            with self.subTest(args=args[1].get('stage')), self.assertRaises(ValueError):
                analysis.validate_closed_header(*args)

    def test_native_worker_counts_policy_proofs_and_commits_rejected(self):
        case, receipt, terminal, manifest = metadata()
        variants = []
        for key, value in [('acceptedPhysicalIntervals', 7679), ('acceptedRecordedFrames', 7680),
                           ('acceptedRecordedNativeQuarterRows', 30720), ('completeFullResearchHorizon', False),
                           ('successfulFourQuarterReplayProbeIndices', [0]),
                           ('successfulElasticRateReplayEndpoints', [1, 2, 1280])]:
            m = deepcopy(manifest); m['metrics'][key] = value; variants.append(m)
        for key, value in [('nativeClosed', False), ('actualDockerClientExitCode', 1),
                           ('ownedContainerFinalCheck', {'confirmedAbsent': False})]:
            m = deepcopy(manifest); m['workerOwnership'][key] = value; variants.append(m)
        m = deepcopy(manifest); m['metrics']['aerodynamicTransactionDiagnostics']['acceptedGammaShiftCount'] -= 1
        variants.append(m)
        m = deepcopy(manifest); m['metrics']['aerodynamicTransactionDiagnostics']['elasticVelocityAdapter']['acceptedMotionCommitCount'] -= 1
        variants.append(m)
        m = deepcopy(manifest); m['numericalCouplingPolicySha256'] = 'CHANGED'; variants.append(m)
        for m in variants:
            with self.assertRaises(ValueError):
                analysis.validate_closed_header(case, receipt, terminal, m)

    def test_full_quarter_and_endpoint_clocks_with_signed_wing_sum(self):
        count = analysis.COUNT
        hist = {'step': np.arange(count+1), 'time_s': np.arange(count+1)/analysis.FS,
                'coupling_iterations': np.r_[0, np.full(count, 3)],
                'linear_backward_error': np.zeros(count+1)}
        hist['phase_rad'] = hist['time_s'] * 2*np.pi*25
        for j, axis in enumerate(analysis.AXES):
            hist['left_'+axis] = np.full(count+1, -float(j+1))
            hist['right_'+axis] = np.full(count+1, float(j+1) + .25)
            hist[axis] = hist['left_'+axis] + hist['right_'+axis]
        quarter = {'native_step': np.arange(analysis.QUARTERS),
                   'time_s': np.arange(analysis.QUARTERS)/analysis.QUARTER_FS}
        for side in ('left', 'right'):
            for channel in analysis.TIP_CHANNELS:
                quarter[side+'_'+channel] = np.zeros(analysis.QUARTERS)
                hist[side+'_'+channel] = np.zeros(count+1)
        metrics = {'acceptedEndpointCouplingIterations': np.full(count, 3)}
        loads, error = analysis.validate_histories(hist, quarter, metrics)
        np.testing.assert_array_equal(error, np.zeros(6))
        self.assertTrue(np.all(loads['left'] < 0))
        bad = {k: v.copy() for k, v in quarter.items()}; bad['native_step'][99] += 1
        with self.assertRaises(ValueError): analysis.validate_histories(hist, bad, metrics)
        bad = {k: v.copy() for k, v in quarter.items()}; bad['left_tip_velocity_z_mps'][4] = 1e-9
        with self.assertRaises(ValueError): analysis.validate_histories(hist, bad, metrics)
        bad = {k: v.copy() for k, v in quarter.items()}; bad['time_s'][11] += 1e-8
        with self.assertRaises(ValueError): analysis.validate_histories(hist, bad, metrics)
        hist['Mx_Nm'][100] += 1e-7
        with self.assertRaises(ValueError): analysis.validate_histories(hist, quarter, metrics)

    def test_actual_64k_mode_growth_and_unresolved_endpoint_band(self):
        writer = csv.writer(io.StringIO())
        t = np.arange(2560)/64000
        values = np.concatenate([cycle*np.sin(2*np.pi*8300*t) for cycle in range(1, 13)])
        cycles = self.original.cycles_of(values, 2560, 64000, writer, ('manufactured', 'left', 'signed'), self.shared)
        growth = analysis.growth_rows({'manufacturedNativeQuarter': cycles})
        row = next(r for r in growth if r['band'] == 'band_8250_8350_closed_rms')
        self.assertAlmostEqual(row['cycle12OverCycle3'], 4., places=12)
        self.assertIsNone(row['acceptanceThreshold'])
        self.assertEqual(cycles[-1]['nyquistHz'], 32000.)
        endpoint = 2*np.cos(np.pi*np.arange(640))
        lo = self.original.cycles_of(endpoint, 640, 16000, writer, ('manufactured', 'total', 'signed'), self.shared)[0]
        self.assertAlmostEqual(lo['band_4000_8000_closed_rms'], 2.)
        self.assertIsNone(lo['band_8000_8500_closed_rms'])
        self.assertTrue(lo['unresolvedFrequenciesAreNotZero'])

    def test_growth_zero_reference_returns_null_and_tiny_residual_is_retained(self):
        writer = csv.writer(io.StringIO())
        zero = self.original.cycles_of(np.zeros(12*640), 640, 16000, writer, ('mock', 'total', 'Fy_N'), self.shared)
        rows = analysis.growth_rows({'zeroCancellation': zero})
        self.assertTrue(all(x['cycle12OverCycle3'] is None for x in rows))
        tiny = np.concatenate([np.full(640, i*1e-18) for i in range(1, 13)])
        cycles = self.original.cycles_of(tiny, 640, 16000, writer, ('mock', 'total', 'Fy_N'), self.shared)
        r = next(x for x in analysis.growth_rows({'tinyCancellation': cycles}) if x['band'] == 'fullResolvedRms')
        self.assertAlmostEqual(r['cycle12OverCycle3'], 4.)
        self.assertAlmostEqual(r['cycle3Rms'], 3e-18, delta=1e-32)

    def test_frozen_signed_numeric_formula_reuse_without_stability_flag(self):
        time = np.arange(7681)/16000
        loads = {g: np.tile(np.arange(1., 7.), (len(time), 1)) for g in analysis.GROUPS}
        stats = self.shared.statistics()
        criteria = stats.criteria_from(self.shared.CRITERIA_PATH)
        baseline = self.shared.summarize_signed_history(time, loads, 25., stats, criteria)
        candidate_loads = {g: v.copy() for g, v in loads.items()}
        candidate_loads['total'][:, 2] += 1e-5
        candidate = self.shared.summarize_signed_history(time, candidate_loads, 25., stats, criteria)
        result = analysis.compare_summaries(candidate, baseline, stats, criteria)
        self.assertAlmostEqual(result['signedLiftMeanDifferenceN'], 1e-5, places=12)
        self.assertAlmostEqual(result['signedLiftWaveformRmsDifferenceN'], 1e-5, places=12)
        self.assertEqual(result['signedLiftMeanLimitN'], max(.0001, .02*3.))
        self.assertEqual(result['signedLiftWaveformLimitN'], max(.0001, .05*3.))
        self.assertTrue(result['signedLiftMeanWithinFrozenLimit'])
        self.assertTrue(candidate['finalPeriodicityPassed'])
        self.assertFalse(result['newAcceptanceThresholdAdded'])
        self.assertNotIn('nativeFSIStabilityEstablished', result)


if __name__ == '__main__':
    unittest.main(verbosity=2)
