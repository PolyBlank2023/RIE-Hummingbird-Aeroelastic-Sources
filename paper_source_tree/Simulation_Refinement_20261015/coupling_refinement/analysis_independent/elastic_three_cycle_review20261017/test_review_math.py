"""Independent analytical tests only; no campaign files or native engines."""
import unittest
import numpy as np
import review_three_cycles as review


class ClosedReviewTests(unittest.TestCase):
    def test_active_failed_or_partial_metadata_cannot_admit_history(self):
        assessment = {'schema': 'closed-elastic-velocity-candidate-descriptive-analysis-v1',
            'completeRecordedIntervals': 1920, 'completeCycles': 3, 'partialCycleIntervals': 0,
            'nativeFSIStabilityEstablished': False, 'newAcceptanceThresholdAdded': False}
        for terminal in ({'exit_code': None, 'session_id': 42}, {'exit_code': 1},
                         {'exit_code': 0, 'session_id': 42}):
            with self.assertRaises(AssertionError): review.validate_analysis_completion(terminal, assessment)
        for changes in ({'completeRecordedIntervals': 1280}, {'completeCycles': 2}, {'partialCycleIntervals': 1}):
            with self.assertRaises(AssertionError):
                review.validate_analysis_completion({'exit_code': 0}, assessment | changes)
        review.validate_analysis_completion({'exit_code': 0}, assessment)

    def test_actual_quarter_decimation_conjugate_alias_with_phase_and_offset(self):
        t = np.arange(2560)/64000
        # Real 8300Hz tone aliases to -7700Hz: positive 7700 coefficient must
        # be conjugated, including native sample-time phase, not just amplitude.
        phase = .73
        for offset in (0., 1/64000):
            x = 2.4*np.cos(2*np.pi*8300*(t+offset)+phase)
            c, folded, error = review.exact_decimation(x)
            expected = 1.2*np.exp(-1j*(phase+2*np.pi*8300*offset))
            np.testing.assert_allclose(c[308], expected, rtol=0., atol=4.e-13)
            np.testing.assert_allclose(c, folded, rtol=0., atol=1.e-14)
            self.assertLess(error, 1.e-14)
        # Four resolved aliases combine algebraically; no filtered substitution.
        x = sum(a*np.cos(2*np.pi*f*t+p) for a, f, p in
                ((1.,7700,.2),(.8,8300,.4),(.6,23700,-.3),(.4,24300,.1)))
        c, folded, error = review.exact_decimation(x)
        self.assertLess(error, 1.e-14)
        self.assertGreater(abs(c[308]), .1)

    def test_signed_spectrum_nyquist_and_unresolved_bins(self):
        shared = review.module(review.CANONICAL, review.CANONICAL_SHA, 'frozen_math_synthetic_test')
        j = np.arange(640)
        x = -.031 + .004*np.cos(2*np.pi*308*j/640) + .002*(-1.)**j
        report, (f, c, p) = review.selected_spectrum(x, 16000., shared)
        self.assertAlmostEqual(c[0].real, -.031, places=16)
        self.assertAlmostEqual(p[-1], .002**2, places=17)
        self.assertAlmostEqual(report['selectedBins']['7700']['binRms'], .004/np.sqrt(2), places=15)
        self.assertIsNone(report['selectedBins']['8300']['binRms'])
        self.assertFalse(report['selectedBins']['8300']['resolved'])
        self.assertAlmostEqual(sum(b['rms']**2 for b in report['disjoint500HzBands']), np.mean(x*x), places=16)


if __name__ == '__main__': unittest.main(verbosity=2)
