import unittest
from active_residuals import analyze
BASE=['continuity','x-velocity','y-velocity','z-velocity']
ALL=BASE+['k','omega','intermittency']
def sample(values=None,marker=12,header=True):
    values=values or ['1e-6']*7
    return ('iter continuity x-velocity y-velocity z-velocity k omega intermit time/iter\n' if header else '')+f"12 {' '.join(values)} 0:00:01 588\n! {marker} solution is converged\nFlow time = 0.0001s, time step = 1\n"
class Checks(unittest.TestCase):
    def test_all_equations_pass(self):self.assertTrue(analyze(sample(),ALL)['steps'][0]['strictPassed'])
    def test_gamma_miss_is_failure(self):self.assertFalse(analyze(sample(['1e-6']*6+['2e-5']),ALL)['steps'][0]['strictPassed'])
    def test_k_miss_is_failure(self):self.assertFalse(analyze(sample(['1e-6']*4+['2e-5','1e-6','1e-6']),ALL)['steps'][0]['strictPassed'])
    def test_old_marker_is_failure(self):self.assertFalse(analyze(sample(marker=11),ALL)['steps'][0]['strictPassed'])
    def test_missing_header_is_failure(self):self.assertFalse(analyze(sample(header=False),ALL)['steps'][0]['strictPassed'])
    def test_missing_active_equation_rejected(self):
        with self.assertRaises(ValueError):analyze(sample(),BASE)
    def test_nonfinite_is_failure(self):self.assertFalse(analyze(sample(['1e-6']*6+['nan']),ALL)['steps'][0]['strictPassed'])
    def test_negative_is_failure(self):self.assertFalse(analyze(sample(['1e-6']*6+['-1e-6']),ALL)['steps'][0]['strictPassed'])
    def test_repeated_clock_rejected(self):
        with self.assertRaises(ValueError):analyze(sample()+sample(),ALL)
    def test_incomplete_prefix_not_complete(self):self.assertEqual(analyze(sample().split('Flow time')[0],ALL)['steps'],[])
if __name__=='__main__':unittest.main()
