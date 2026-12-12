"""GUI regression checks without native solver execution or Docker."""
from __future__ import annotations

import copy
import unittest

from gui.rendering import mesh_cells, signed_color

try:
    import tkinter as tk
    from gui.app import Application, CASES
except ImportError:
    tk = None


def recorded_frame():
    """Tiny explicit snapshot with reversed native panel order on each wing."""
    frame = {'step': 0, 'timestampS': 0.0, 'unwrappedPhaseRad': 0.0,
             'meshesWorldM': {}, 'wings': {}, 'forceWorldN': [0.0, 0.0, -0.002],
             'momentAboutCgWorldNm': [0.0, 0.0, 0.0], 'cgWorldM': [0.0, 0.0, 0.2]}
    for side, sign in (('left', -1), ('right', 1)):
        frame['meshesWorldM'][side] = [[[0.0, sign*i*.01, .2], [.005, sign*i*.01, .2]]
                                       for i in range(3)]
        frame['wings'][side] = {
            'panels': [
                {'spanIndex': 1, 'chordIndex': 0, 'centerWorldM': [.0025, sign*.015, .2],
                 'signedPteraNormalPressurePa': 20.0},
                {'spanIndex': 0, 'chordIndex': 0, 'centerWorldM': [.0025, sign*.005, .2],
                 'signedPteraNormalPressurePa': -5.0}],
            'forceWorldN': [0.0, 0.0, -0.001],
            'wake': {'verticesWorldM': []}}
    return frame


class RecordedFieldTests(unittest.TestCase):
    def test_reversed_native_panel_order_uses_matching_world_cell(self):
        cells = mesh_cells(recorded_frame())
        self.assertEqual(len(cells), 4)
        for side, corners, pressure in cells:
            centre_y = sum(p[1] for p in corners)/4
            expected = 20.0 if abs(centre_y) > .01 else -5.0
            self.assertEqual(pressure, expected, side)

    def test_unmatched_load_is_not_assigned_to_another_cell(self):
        frame = recorded_frame()
        frame['wings']['left']['panels'][0]['centerWorldM'] = [99.0, 99.0, 99.0]
        cells = [cell for cell in mesh_cells(frame) if cell[0] == 'left']
        self.assertEqual(sorted(cell[2] for cell in cells if cell[2] is not None), [-5.0])
        self.assertEqual(sum(cell[2] is None for cell in cells), 1)

    def test_signed_colour_preserves_zero_and_distinguishes_sign(self):
        self.assertEqual(signed_color(0.0, 20.0), '#f7f7f7')
        self.assertEqual(signed_color(100.0, 20.0), signed_color(20.0, 20.0))
        self.assertNotEqual(signed_color(-20.0, 20.0), signed_color(20.0, 20.0))


class FakeManager:
    def environment_status(self, refresh=False):
        return {'ready_rigid': True, 'ready_coupled': False}

    def status(self):
        return {'stage': 'idle'}

    def cancel(self):
        pass


@unittest.skipIf(tk is None, 'Tkinter is not installed; pure rendering checks still run.')
class TkApplicationTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Tk display unavailable: {exc}')
        self.root.withdraw()
        self.app = Application(self.root, FakeManager())
        self.root.update_idletasks()

    def tearDown(self):
        if hasattr(self, 'root'):
            self.root.destroy()

    def test_real_widget_construction_and_fixture_defaults(self):
        self.assertTrue(self.app.run_button.winfo_exists())
        self.assertEqual(self.app._params()['wing_case'], 'S6_C1_baseline')
        self.app.variables['frequency_hz'].set('18')
        self.app.variables['wing_case'].set(list(CASES)[1])
        self.app._case_changed()
        params = self.app._params()
        self.assertEqual(params['wing_case'], 'Curve_Example_105_SpanOnly')
        self.assertEqual(params['flap_amplitude_deg'], 80.0)
        self.assertEqual(params['frequency_hz'], 25.0)

    def _result(self):
        return {'output_dir': 'outputs/gui/saved-one', 'job': {'id': 'saved-one'},
                'configuration': {'mode': 'rigid', 'frequencyHz': 25.0,
                                  'flapAmplitudeDeg': 55.0, 'twistAmplitudeDeg': 24.0},
                'summary': {'status': 'completed', 'completedDurationS': .001,
                            'elapsedWallS': 2.0, 'completedNativeFrames': 2},
                'frames': [recorded_frame(), copy.deepcopy(recorded_frame())]}

    def test_saved_result_identity_does_not_follow_edited_form(self):
        self.app._display_result(self._result())
        self.app.variables['frequency_hz'].set('18')
        self.assertEqual(self.app.loaded_job, 'saved-one')
        self.assertEqual(self.app.result['configuration']['frequencyHz'], 25.0)
        self.assertIn('25.0 Hz', self.app.result_info['text'])
        self.assertTrue(self.app.viewer.canvas.find_all())

    def test_output_check_failure_overrides_native_completed_label(self):
        result = self._result()
        result['job'].update(stage='failed', error='Native frame clocks differ.')
        self.app._display_result(result)
        self.assertTrue(self.app.result_title['text'].startswith('Failed'))
        self.assertIn('Native frame clocks differ.', self.app.details.get('1.0', 'end'))

    def test_pause_and_new_recording_cancel_the_replay_callback(self):
        frames = self._result()['frames']
        viewer = self.app.viewer
        viewer.load(frames)
        viewer.toggle()
        self.assertIsNotNone(viewer._play_after)
        viewer.toggle()
        self.assertIsNone(viewer._play_after)
        viewer.toggle()
        callback = viewer._play_after
        viewer.load(frames)
        self.assertIsNone(viewer._play_after)
        self.assertFalse(viewer.playing)
        self.assertNotIn(callback, self.root.tk.call('after', 'info'))


if __name__ == '__main__':
    unittest.main()
