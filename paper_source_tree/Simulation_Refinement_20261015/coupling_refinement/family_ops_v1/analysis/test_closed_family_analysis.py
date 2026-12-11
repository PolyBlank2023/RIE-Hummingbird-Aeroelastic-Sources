"""Analytical statistics/FFT and evidence-gate tests; no native recording made."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_closed_family as analysis


class AnalyticalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats = analysis.statistics()
        cls.criteria = cls.stats.criteria_from(analysis.CRITERIA_PATH)

    def test_frozen_piecewise_linear_negative_mean_and_affine_rms(self):
        x = np.array([0., .1, .4, 1.])
        self.assertEqual(self.stats.exact_linear_mean(np.full(4, -.125), x), -.125)
        self.assertEqual(self.stats.exact_linear_rms(np.full(4, -.125), x), .125)
        y = 2*x-.5
        self.assertAlmostEqual(self.stats.exact_linear_mean(y, x), .5, places=14)
        self.assertAlmostEqual(self.stats.exact_linear_rms(y, x), np.sqrt(7/12), places=14)
        self.assertAlmostEqual(self.stats.exact_linear_rms([1., -1.], [0., 1.]), 1/np.sqrt(3), places=14)

    def test_all_signed_components_cycle_means_and_unshifted_phase(self):
        n, frequency = 40, 25.
        times = np.arange(12*n+1)/(frequency*n)
        signed = np.array([-.03, .01, -.02, -.005, .006, -.007])
        wrenches = {group: np.tile(signed*factor, (len(times), 1))
                    for group, factor in [('total', 1.), ('left', .4), ('right', .6)]}
        result = analysis.summarize_signed_history(times, wrenches, frequency, self.stats, self.criteria)
        self.assertEqual(result['completeCycles'], 12)
        self.assertEqual(result['finalCycleIndices'], [10, 11, 12])
        self.assertEqual(len(result['phase']), 161)
        self.assertEqual(result['phase'][0], 0.)
        self.assertEqual(result['phase'][-1], 1.)
        for j, axis in enumerate(analysis.AXES):
            self.assertAlmostEqual(result['finalThreeCycleSignedMeans']['total'][axis], signed[j], places=14)
            np.testing.assert_allclose(result['waveforms']['total'][:, j], signed[j], rtol=0, atol=1e-15)
        self.assertTrue(result['finalPeriodicityPassed'])

    def test_complex_fft_preserves_sign_phase_and_nyquist_parseval_weight(self):
        n, rate = 640, 16000.
        t = np.arange(n)/rate
        values = -.7 + .2*np.sin(2*np.pi*25*t) + .3*np.cos(2*np.pi*3250*t)
        values += .4*np.cos(2*np.pi*3500*t) + .1*np.cos(2*np.pi*8000*t)
        frequency, coefficient, power = analysis.resolved_spectrum(values, rate)
        self.assertAlmostEqual(coefficient[0].real, -.7, places=13)
        self.assertAlmostEqual(coefficient[1].imag, -.1, places=13)
        self.assertAlmostEqual(coefficient[-1].real, .1, places=13)
        self.assertAlmostEqual(power[-1], .01, places=13)
        self.assertAlmostEqual(power.sum(), .7**2+.2**2/2+.3**2/2+.4**2/2+.1**2, places=13)
        np.testing.assert_allclose(np.fft.irfft(coefficient*n, n=n), values, rtol=0, atol=1e-14)
        bands = analysis.spectral_bands(frequency, power, rate/2)
        self.assertAlmostEqual(bands['legacy3000to3500HzHalfOpenRms'], .3/np.sqrt(2), places=12)
        self.assertAlmostEqual(bands['diagnostic3000to3500HzClosedRms'], np.sqrt((.3**2+.4**2)/2), places=12)
        self.assertAlmostEqual(sum(b['rms']**2 for b in bands['disjoint500HzBands']), power.sum(), places=13)

    def test_disjoint_500Hz_bands_include_every_bin_once_and_nyquist_only_once(self):
        n, rate = 320, 8000.
        frequency, coefficient, power = analysis.resolved_spectrum(np.cos(np.pi*np.arange(n)), rate)
        bands = analysis.spectral_bands(frequency, power, rate/2)['disjoint500HzBands']
        counts = np.zeros(len(frequency), dtype=int)
        for band in bands:
            mask = (frequency >= band['lowHzInclusive']) & ((frequency <= band['highHz']) if band['highInclusive'] else (frequency < band['highHz']))
            counts += mask
        np.testing.assert_array_equal(counts, np.ones(len(frequency)))
        self.assertTrue(bands[-1]['highInclusive'])
        self.assertTrue(all(not b['highInclusive'] for b in bands[:-1]))
        self.assertAlmostEqual(bands[-1]['rms'], 1., places=14)

    def test_unresolved_old_high_frequency_band_is_null_not_zero(self):
        f, c, p = analysis.resolved_spectrum(np.ones(160), 4000.)
        result = analysis.spectral_bands(f, p, 2000.)
        self.assertIsNone(result['legacy3000to3500HzHalfOpenRms'])
        self.assertIsNone(result['diagnostic3000to3500HzClosedRms'])
        self.assertFalse(result['legacy3000to3500BandFullyResolved'])
        self.assertEqual(result['nyquistHz'], 2000.)

    def test_fft_second_moment_overflow_is_rejected_not_reported_as_parseval_pass(self):
        with self.assertRaises(ValueError):
            analysis.resolved_spectrum(np.full(160, 1e200), 4000.)

    def test_growth_is_descriptive_with_undefined_zero_reference_ratio(self):
        self.assertEqual(analysis._growth(.1, .5)['cycle12OverCycle3'], 5.)
        self.assertIsNone(analysis._growth(0., .5)['cycle12OverCycle3'])
        self.assertIsNone(analysis._growth(None, None)['difference'])
        self.assertIsNone(analysis._growth(.1, .5)['acceptanceThreshold'])

    def pair_case(self, steps=160, mean=-.01, waveform=None):
        phase = np.linspace(0, 1, 161)
        waveform = np.full(161, mean) if waveform is None else waveform
        vectors = np.zeros((161, 6));vectors[:, 2] = waveform
        return {'directory': 'ANALYTICAL_IN_MEMORY_ONLY',
                'config': {'steps_per_cycle': steps, 'resolved_native_dt_s': 1/(25*steps),
                           'stiffness_scale': 4.285714285714286},
                'manifest': {'schema': analysis.CASE_SCHEMA,
                    'coupling': 'same-time-test-identity', 'numericalCouplingPolicySha256': analysis.POLICY_SHA,
                    'sourceBindings': {'analytical-placeholder': {'sha256': 'same-test-source', 'bytes': 1}}},
                'summary': {'finalThreeCycleSignedMeans': {'total': {axis: mean if axis == 'Fz_N' else 0. for axis in analysis.AXES}},
                            'waveforms': {'total': vectors}, 'phase': phase, 'finalPeriodicityPassed': True}}

    def test_only_declared_time_changes_are_compatible(self):
        a, b = self.pair_case(160), self.pair_case(320)
        self.assertTrue(analysis.compatibility(a, b)['compatible'])
        b['config']['stiffness_scale'] = 9.
        self.assertFalse(analysis.compatibility(a, b)['compatible'])
        b = self.pair_case(320);b['manifest']['numericalCouplingPolicySha256'] = 'different-policy'
        self.assertFalse(analysis.compatibility(a, b)['compatible'])
        b = self.pair_case(320);b['manifest']['sourceBindings']['extra'] = {'sha256': 'changed', 'bytes': 1}
        self.assertFalse(analysis.compatibility(a, b)['compatible'])

    def test_frozen_mean_and_waveform_floors_keep_signed_lift(self):
        a, b = self.pair_case(160, -.01), self.pair_case(320, -.0101)
        result = analysis.assess_pair(a, b, self.stats, self.criteria)
        self.assertAlmostEqual(result['meanDifferenceN'], .0001, places=14)
        self.assertAlmostEqual(result['meanLimitN'], .02*.0101, places=14)
        self.assertTrue(result['meanPassed'] and result['waveformPassed'])
        a, b = self.pair_case(160, .00009), self.pair_case(320, 0.)
        result = analysis.assess_pair(a, b, self.stats, self.criteria)
        self.assertEqual(result['meanLimitN'], .0001)
        self.assertEqual(result['waveformLimitN'], .0001)
        self.assertTrue(result['meanPassed'] and result['waveformPassed'])

    def test_phase_comparison_never_fits_shift(self):
        phase = np.linspace(0, 1, 161)
        a = self.pair_case(160, 0., np.sin(2*np.pi*phase))
        b = self.pair_case(320, 0., np.cos(2*np.pi*phase))
        result = analysis.assess_pair(a, b, self.stats, self.criteria)
        self.assertTrue(result['meanPassed'])
        self.assertFalse(result['waveformPassed'])
        self.assertGreater(result['waveformRmsDifferenceN'], .99)

    def test_closed_gate_rejects_running_failed_prefix_and_unobserved_tool_exit(self):
        # These are deliberately in-memory gate inputs, not recording receipts.
        r = {'schema': analysis.CAMPAIGN_SCHEMA, 'status': 'completed', 'actualDriverExitCode': 0,
             'ownershipReleased': True, 'endedUtc': 'ANALYTICAL_TEST_ONLY', 'nativeLaunched': True,
             'numericalCouplingPolicySha256': analysis.POLICY_SHA,
             'numericalRuntime': str(analysis.NUMERICAL_RUNTIME), 'originalConfigurationWallBudgetS': 3600.,
             'operationalWallBudgetsS': {'160': 10800., '320': 21600., '640': 43200.},
             'queue': [{'label': label, 'stepsPerCycle': n, 'cycles': 12,
                        'effectiveOperationalWallBudgetS': {160: 10800., 320: 21600., 640: 43200.}[n]}
                       for n, label in analysis.EXPECTED_LABELS.items()]}
        t = {'exit_code': 0}
        analysis.validate_closed_metadata(r, t)
        for key, value in [('status', 'running'), ('actualDriverExitCode', 1),
                           ('ownershipReleased', False), ('schema', 'old-proof-schema'), ('endedUtc', None)]:
            modified = deepcopy(r);modified[key] = value
            with self.assertRaises(ValueError): analysis.validate_closed_metadata(modified, t)
        with self.assertRaises(ValueError): analysis.validate_closed_metadata(r, {'exit_code': None, 'session_id': 123})
        with self.assertRaises(ValueError): analysis.validate_closed_metadata(r, {'exit_code': 1})

    def test_operational_guard_matches_admitted_driver_budget_without_changing_original_config(self):
        cfg = {'wall_budget_s': 3600.}
        receipt = {'originalConfigurationWallBudgetS': 3600., 'operationalWallBudgetsS': {'320': 21600.}}
        entry = {'operationalWallBudgetS': 21600.}
        manifest = {'originalConfigurationWallBudgetS': 3600., 'effectiveOperationalWallBudgetS': 21600.,
                    'operationalWallBudgetOverrideS': 21600., 'numericalRuntimeRoot': str(analysis.NUMERICAL_RUNTIME),
                    'operationalOverrideScope': analysis.OPERATIONAL_SCOPE}
        result = analysis.validate_operational_guard(manifest, entry, cfg, receipt, 320)
        self.assertEqual(result['originalConfigurationWallBudgetS'], 3600.)
        self.assertEqual(result['effectiveOperationalWallBudgetS'], 21600.)
        for key, value in [('effectiveOperationalWallBudgetS', 43200.),
                           ('operationalWallBudgetOverrideS', None), ('operationalOverrideScope', 'different physics')]:
            changed = deepcopy(manifest);changed[key] = value
            with self.assertRaises(ValueError): analysis.validate_operational_guard(changed, entry, cfg, receipt, 320)
        with self.assertRaises(ValueError): analysis.validate_operational_guard(manifest, entry, {'wall_budget_s': 21600.}, receipt, 320)

    def test_nonfinite_negative_boolean_operational_budget_is_rejected(self):
        for value in (0., -1., float('nan'), float('inf'), True, '21600'):
            with self.assertRaises(ValueError): analysis.positive_budget(value)
        self.assertEqual(analysis.positive_budget(21600), 21600.)

    def test_different_operational_wall_guards_do_not_relax_physical_compatibility(self):
        a, b = self.pair_case(160), self.pair_case(320)
        a['operationalGuard'] = {'effectiveOperationalWallBudgetS': 10800.}
        b['operationalGuard'] = {'effectiveOperationalWallBudgetS': 21600.}
        self.assertTrue(analysis.compatibility(a, b)['compatible'])
        self.assertFalse(analysis.compatibility(a, b)['operationalWallGuardAffectsNumericalCriteria'])
        b['config']['wall_budget_s'] = 21600.
        self.assertFalse(analysis.compatibility(a, b)['compatible'])

    def test_original_933_timeout_stays_failed_and_native_failures_cannot_be_reclassified(self):
        m = {'status': 'failed', 'resolvedConfig': {'steps_per_cycle':320,'cycle_count':3,'wall_budget_s':3600.},
             'metrics': {'acceptedPhysicalIntervals':933,'acceptedRecordedFrames':934,'requestedExecutedIntervals':960,
                         'maximumAcceptedEndpointCouplingIterations':4},
             'failure': {'type':'TimeoutError','message':analysis.TIMEOUT_MESSAGE,'attachedFailureEvidence':None,
                         'lastControllerResult':{'iterations':4,'diagnostics':{'converged':True},
                             'finalTrial':{'completed':True},'raw':{'step':933},
                             'nativeStates':{s:{'step':3732,'structuralGuard':{'nativeStepReturned':True,
                                 'finiteArraysPassed':True,'nativeFailureMarkerObserved':False}} for s in ('left','right')}}}}
        analysis.validate_original_timeout_manifest(m)
        self.assertEqual(m['status'],'failed')
        changed=deepcopy(m);changed['failure']['type']='NativeSolverError'
        with self.assertRaises(ValueError):analysis.validate_original_timeout_manifest(changed)
        changed=deepcopy(m);changed['failure']['lastControllerResult']['nativeStates']['right']['structuralGuard']['nativeFailureMarkerObserved']=True
        with self.assertRaises(ValueError):analysis.validate_original_timeout_manifest(changed)

    def test_replacement_short_gate_requires_own_actual_exit0_full_horizon_and_7200_guard(self):
        r={'schema':analysis.SHORT_GATE_SCHEMA,'status':'completed','actualDriverExitCode':0,'ownershipReleased':True,
           'endedUtc':'ANALYTICAL_TEST_ONLY','priorPhysicalStateResumed':False,'operationalWallBudgetS':7200.,
           'originalConfigurationWallBudgetS':3600.}
        m={'schema':analysis.CASE_SCHEMA,'status':'completed','failure':None,'explicitLimitedPrefix':False,
           'metrics':{'acceptedPhysicalIntervals':960,'acceptedRecordedFrames':961,'completeRequestedExecutedHorizon':True},
           'resolvedConfig':{'steps_per_cycle':320,'cycle_count':3,'wall_budget_s':3600.},
           'effectiveOperationalWallBudgetS':7200.,'operationalWallBudgetOverrideS':7200.,
           'numericalCouplingPolicySha256':analysis.POLICY_SHA}
        analysis.validate_replacement_gate_header(r,{'exit_code':0},m)
        with self.assertRaises(ValueError):analysis.validate_replacement_gate_header(r,{'exit_code':1},m)
        changed=deepcopy(m);changed['metrics']['acceptedPhysicalIntervals']=933
        with self.assertRaises(ValueError):analysis.validate_replacement_gate_header(r,{'exit_code':0},changed)
        changed=deepcopy(r);changed['priorPhysicalStateResumed']=True
        with self.assertRaises(ValueError):analysis.validate_replacement_gate_header(changed,{'exit_code':0},m)

    def test_native_engines_not_imported(self):
        self.assertFalse(any(n == 'sharpy' or n.startswith('sharpy.') for n in sys.modules))
        self.assertFalse(any(n == 'pterasoftware' or n.startswith('pterasoftware.') for n in sys.modules))


if __name__ == '__main__':
    unittest.main(verbosity=2)
