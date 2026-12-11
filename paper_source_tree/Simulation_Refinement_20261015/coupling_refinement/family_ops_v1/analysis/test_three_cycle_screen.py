"""Analytical three-cycle statistics and closed-proof metadata gate tests only."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_three_cycle_screen as screen


class ThreeCycleScreenTests(unittest.TestCase):
    def test_signed_constant_load_means_all_six_axes_and_cold_start_label(self):
        times = np.arange(961)/(320*25)
        signed = np.array([-.1, .2, -.3, -.04, .05, -.06])
        case = {'times': times, 'config': {'frequency_hz': 25.},
                'wrenches': {group: np.tile(factor*signed, (961, 1))
                             for group, factor in [('total', 1.), ('left', .25), ('right', .75)]}}
        actual = screen.three_cycle_statistics(case, screen.shared.statistics())
        self.assertEqual([x['cycle'] for x in actual], [1, 2, 3])
        self.assertEqual([x['coldStartCycle'] for x in actual], [True, False, False])
        for cycle in actual:
            for j, name in enumerate(screen.AXES):
                self.assertAlmostEqual(cycle['groups']['total'][name]['signedMean'], signed[j], places=14)
                self.assertAlmostEqual(cycle['groups']['total'][name]['signedWaveformRms'], abs(signed[j]), places=14)
        self.assertNotIn('stabilityPassed', actual[-1])

    def test_proof_gate_rejects_unclosed_worker_family_status_or_unobserved_native_exit(self):
        # In-memory metadata gate inputs only; no native receipt file is made.
        r = {'schema': screen.PROOF_SCHEMA, 'stage': 'proof', 'status': 'completed',
             'actualDriverExitCode': 0, 'ownershipReleased': True, 'endedUtc': 'ANALYTICAL_TEST_ONLY',
             'nativeLaunched': True, 'priorPhysicalStateResumed':False,
             'operationalWallBudgetS':7200.,'originalConfigurationWallBudgetS':3600.}
        screen.validate_proof_metadata(r, {'exit_code': 0})
        for key, value in [('status', 'running'), ('actualDriverExitCode', 1), ('ownershipReleased', False),
                           ('priorPhysicalStateResumed', True), ('schema', 'old-v2'), ('endedUtc', None)]:
            changed = deepcopy(r); changed[key] = value
            with self.assertRaises(ValueError): screen.validate_proof_metadata(changed, {'exit_code': 0})
        with self.assertRaises(ValueError): screen.validate_proof_metadata(r, {'exit_code': 0, 'session_id': 123})
        with self.assertRaises(ValueError): screen.validate_proof_metadata(r, {'exit_code': 1})

    def test_shared_fft_uses_only_three_separate_native_cycle_windows(self):
        n = np.arange(320)
        amplitudes = [1., .5, .25]
        for amplitude in amplitudes:
            samples = -amplitude*np.sin(2*np.pi*130*n/320)
            f, c, p = screen.shared.resolved_spectrum(samples, 8000.)
            result = screen.shared.spectral_bands(f, p, 4000.)
            self.assertAlmostEqual(c[130].imag, amplitude/2, places=12)
            self.assertAlmostEqual(result['legacy3000to3500HzHalfOpenRms'], amplitude/np.sqrt(2), places=12)
            self.assertEqual(result['nyquistHz'], 4000.)
        self.assertFalse(any(x == 'pterasoftware' or x.startswith('pterasoftware.')
                             or x == 'sharpy' or x.startswith('sharpy.') for x in sys.modules))

    def test_prefix_comparison_matches_columns_by_name_and_ignores_only_wall_or_ids(self):
        header = ['step', 'time_s', 'phase_rad', 'Fx_N', 'linear_backward_error', 'elapsed_wall_s', 'driver_pid']
        a = np.array([[0, 0, 0, -.2, 1e-16, 2, 14], [1, .01, .5, -.3, 2e-16, 3, 14]], dtype=float)
        order = [4, 2, 0, 6, 3, 1, 5]
        b = np.vstack([a, [2, .02, 1., -.4, 1e-16, 4, 14]])[:, order]
        b[:, order.index(5)] += 100
        b[:, order.index(6)] += 1
        result = screen.compare_numeric_prefix(header, a, [header[i] for i in order], b)
        self.assertTrue(result['nativeStepPrefixAligned'])
        self.assertEqual(result['comparisonRows'], 2)
        self.assertTrue(result['allSharedNumericColumnsExactlyEqual'])
        self.assertTrue(result['allSharedNumericColumnsFloat64BitwiseEqual'])
        self.assertEqual(result['excludedWallTimeOrIdentityColumns'], ['elapsed_wall_s', 'driver_pid'])
        self.assertEqual(result['columns']['Fx_N']['maximumAbsoluteDifference'], 0.)
        self.assertFalse(result['usedAsAdmissionOrStabilityGate'])
        self.assertFalse(result['toleranceApplied'])

    def test_prefix_comparison_never_shifts_or_truncates_native_step_alignment(self):
        header = ['step', 'time_s', 'Fz_N']
        a = np.array([[0, 0, -1], [1, .01, -2]], dtype=float)
        shifted = a.copy(); shifted[:, 0] += 1
        for candidate in (shifted, a[:1]):
            result = screen.compare_numeric_prefix(header, a, header, candidate)
            self.assertFalse(result['nativeStepPrefixAligned'])
            self.assertFalse(result['comparisonPerformed'])
            self.assertEqual(result['comparisonRows'], 0)
            self.assertIsNone(result['allSharedNumericColumnsExactlyEqual'])
            self.assertEqual(result['columns'], {})
        with self.assertRaises(ValueError):
            screen.compare_numeric_prefix(['step', 'step', 'Fz_N'], a, header, a)

    def test_prefix_exact_comparison_reports_one_ulp_without_tolerance(self):
        header = ['step', 'time_s', 'Fz_N']
        a = np.array([[0, 0, -1], [1, .01, -2]], dtype=float)
        b = a.copy(); b[1, 2] = np.nextafter(b[1, 2], -np.inf)
        result = screen.compare_numeric_prefix(header, a, header, b)
        self.assertFalse(result['allSharedNumericColumnsExactlyEqual'])
        self.assertEqual(result['columns']['Fz_N']['differingValueCount'], 1)
        self.assertEqual(result['columns']['Fz_N']['differingBitPatternCount'], 1)
        self.assertEqual(result['columns']['Fz_N']['maximumAbsoluteDifference'], abs(b[1, 2]-a[1, 2]))
        self.assertFalse(result['usedAsAdmissionOrStabilityGate'])

    def test_prefix_distinguishes_signed_zero_bit_patterns(self):
        header = ['step', 'time_s', 'Mx_Nm']
        a = np.array([[0., 0., 0.], [1., .01, -.2]])
        b = a.copy(); b[0, 2] = -0.
        result = screen.compare_numeric_prefix(header, a, header, b)
        self.assertTrue(result['allSharedNumericColumnsExactlyEqual'])
        self.assertFalse(result['allSharedNumericColumnsFloat64BitwiseEqual'])
        self.assertEqual(result['columns']['Mx_Nm']['maximumAbsoluteDifference'], 0.)
        self.assertEqual(result['columns']['Mx_Nm']['differingBitPatternCount'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
