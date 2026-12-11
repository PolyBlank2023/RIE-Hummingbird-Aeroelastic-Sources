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


if __name__ == '__main__':
    unittest.main(verbosity=2)
