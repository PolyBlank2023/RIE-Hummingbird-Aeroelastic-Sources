"""Portable CLI parameter/cancellation checks; no numerical dependencies needed."""
from __future__ import annotations

from contextlib import redirect_stderr
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT/'examples/run_minimal_simulation.py'
spec = importlib.util.spec_from_file_location('rie_minimal_parameter_test', EXAMPLE)
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)

# The archived geometry/parser and frame algebra use only the standard library.
# Load them as a private package so a different simulator on sys.path cannot win.
package_spec = importlib.util.spec_from_file_location(
    'rie_test_geometry_package', example.DONOR/'v5_app/__init__.py',
    submodule_search_locations=[str(example.DONOR/'v5_app')])
package = importlib.util.module_from_spec(package_spec)
sys.modules[package_spec.name] = package
package_spec.loader.exec_module(package)
geometry_spec = importlib.util.spec_from_file_location(
    package_spec.name+'.geometry', example.DONOR/'v5_app/geometry.py')
geometry = importlib.util.module_from_spec(geometry_spec)
sys.modules[geometry_spec.name] = geometry
geometry_spec.loader.exec_module(geometry)


class ExampleParametersTests(unittest.TestCase):
    def test_legacy_defaults_and_selected_fixture_values(self):
        args = example.arguments([])
        self.assertEqual((args.mode, args.steps, args.wing_case), ('rigid', 12, 'S6_C1_baseline'))
        self.assertEqual((args.camber_scale, args.stiffness_scale), (.35, 4.285714285714286))
        for name, expected_span, expected_stroke in (
                ('S6_C1_baseline', .07, 55.), ('Curve_Example_105_SpanOnly', .105, 80.)):
            source = example.WING_CASES[name]
            geometry.FIXTURE_ROOT = source.parent.parent
            baseline = geometry.load_v2_case(name)
            configured = example.configured_case(baseline, args)
            geometry.validate_case(configured)
            self.assertEqual(configured, baseline)
            self.assertAlmostEqual(configured.semi_span_m, expected_span)
            self.assertEqual(configured.flapping_angle_deg, expected_stroke)

    def test_motion_overrides_preserve_all_planform_coordinates_and_source(self):
        args = example.arguments(['--wing-case', 'Curve_Example_105_SpanOnly',
                                  '--frequency-hz', '22', '--flap-amplitude-deg', '60',
                                  '--twist-amplitude-deg', '18', '--camber-scale', '.5',
                                  '--stiffness-scale', '3'])
        source = example.WING_CASES[args.wing_case]
        before = source.read_bytes()
        geometry.FIXTURE_ROOT = source.parent.parent
        baseline = geometry.load_v2_case(args.wing_case)
        configured = example.configured_case(baseline, args)
        geometry.validate_case(configured)
        self.assertEqual((configured.flapping_rate_hz, configured.flapping_angle_deg,
                          configured.twist_angle_deg), (22., 60., 18.))
        for attribute in ('control_points', 'semi_span_m', 'root_chord_m', 'tip_chord_m',
                          'wing_gap_m', 'membrane_peak_m', 'source_path', 'source_sha256'):
            self.assertEqual(getattr(configured, attribute), getattr(baseline, attribute))
        self.assertEqual(geometry.planform_area(configured), geometry.planform_area(baseline))
        self.assertEqual(source.read_bytes(), before)

    def test_invalid_values_are_rejected_before_native_imports(self):
        for flag, bad_values in (
                ('--wing-case', ('../S6_C1_baseline', 'unknown')),
                ('--frequency-hz', ('0', '41', 'nan', 'inf')),
                ('--flap-amplitude-deg', ('0', '86', '-inf')),
                ('--twist-amplitude-deg', ('-1', '86', 'nan')),
                ('--camber-scale', ('0', '1.01', 'nan')),
                ('--stiffness-scale', ('0', '21', 'inf'))):
            for bad in bad_values:
                with self.subTest(flag=flag, bad=bad), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as rejected:
                        example.arguments([flag, bad])
                    self.assertEqual(rejected.exception.code, 2)

    def test_pre_cancelled_job_writes_truthful_summary_without_native_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root/'cancel.request'
            marker.write_text('stop', encoding='utf-8')
            output = root/'result'
            process = subprocess.run([sys.executable, '-I', '-B', str(EXAMPLE),
                                      '--cancel-file', str(marker), '--output', str(output)],
                                     capture_output=True, text=True, timeout=15)
            self.assertEqual(process.returncode, 130, process.stderr)
            summary = json.loads((output/'summary.json').read_text(encoding='utf-8'))
            self.assertEqual(summary['status'], 'cancelled')
            self.assertEqual(summary['completedNativeFrames'], 0)
            self.assertFalse(summary['actualNativeSignedSixLoadsUsed'])
            self.assertEqual(summary['failure']['type'], 'CancelledError')
            self.assertFalse((output/'.cache').exists())

    def test_existing_output_is_never_overwritten_even_on_cancel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root/'result'
            output.mkdir()
            saved = output/'summary.json'
            saved.write_text('{"original":true}\n', encoding='utf-8')
            original = saved.read_bytes()
            marker = root/'cancel.request'
            marker.touch()
            process = subprocess.run([sys.executable, '-I', '-B', str(EXAMPLE),
                                      '--cancel-file', str(marker), '--output', str(output)],
                                     capture_output=True, text=True, timeout=15)
            self.assertEqual(process.returncode, 1)
            self.assertEqual(saved.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
