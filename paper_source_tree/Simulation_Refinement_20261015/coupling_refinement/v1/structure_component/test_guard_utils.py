"""Source/mock diagnostics tests; these do not invoke a native beam solver."""

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from guard_utils import finite_nested, json_safe, native_failure_markers


class DiagnosticTests(unittest.TestCase):
    def test_actual_nonconvergence_message(self):
        self.assertEqual(native_failure_markers(" Solver did not converge in          151  iterations.\n")[0]["kind"], "nonconvergence")

    def test_actual_linear_failure(self):
        self.assertEqual(native_failure_markers(" Info in DGESV =          120\n")[0]["info"], 120)

    def test_zero_info_is_not_failure(self):
        self.assertEqual(native_failure_markers("Info in DGESV = 0\n"), [])

    def test_negative_info_rejected(self):
        self.assertEqual(native_failure_markers("Info in DGESV = -4")[0]["info"], -4)

    def test_case_and_multiline(self):
        self.assertEqual(len(native_failure_markers("SOLUTION DID NOT CONVERGE\nInfo in dgesv = 120")), 2)

    def test_routine_settings_messages_are_not_failures(self):
        self.assertEqual(native_failure_markers("Variable min_delta has no assigned value; will default to 1e-9"), [])

    def test_acceleration_nan_is_nonfinite(self):
        self.assertFalse(finite_nested({"pos": [[0., 1., 2.]], "acceleration": [[math.nan, 0., 0.]]}))

    def test_infinite_generalized_acceleration_is_nonfinite(self):
        self.assertFalse(finite_nested({"dqddt": [math.inf]}))

    def test_large_finite_is_not_false_convergence_certificate(self):
        self.assertTrue(finite_nested({"acceleration": [1.684e33]}))

    def test_failed_state_json_preserves_nonfinite_explicitly(self):
        value = json_safe({"x": [math.nan, math.inf, -math.inf, 1.25]})
        self.assertEqual(value["x"], ["NaN", "+Infinity", "-Infinity", 1.25])
        json.dumps(value, allow_nan=False)

    @unittest.skipUnless(os.name == "posix", "OS-fd capture is exercised only in a Linux worker")
    def test_actual_os_writes_captured_and_stdout_restored(self):
        code = """from guard_utils import NativeFlusher,capture_native_fds
import os,sys
with capture_native_fds(sys.argv[1],NativeFlusher(require_fortran=False)) as evidence:
    os.write(1,b'Solver did not converge in 151 iterations.\\n')
    os.write(2,b'Info in DGESV = 120\\n')
assert len(evidence['failureMarkers']) == 2
print('RESTORED_PROTOCOL_STDOUT',flush=True)
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "native.log"
            result = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, text=True, check=True)
            self.assertIn("RESTORED_PROTOCOL_STDOUT", result.stdout)
            self.assertNotIn("Solver did not converge", result.stdout)
            self.assertIn("DGESV = 120", path.read_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
