"""Independent algebraic FSI tests; imports no aerodynamic/structural engine."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from implicit_interval import CouplingFailure, solve_interval, SIDES


def loads(vector):
    result = {}
    for side, value in zip(SIDES, vector):
        a = np.zeros((2, 6))
        a[1, 2] = value
        result[side] = a
    return result


def vector(q):
    return np.array([q[side][1, 2] for side in SIDES])


class ToyFrame:
    def __init__(self, q, timestamp, phase_rate, drift=0.):
        self.timestamp_s = timestamp
        self.phase_rad = phase_rate * timestamp
        self.cg_world_m = (0., 0., .2)
        self.left_world_m = np.zeros((2, 2, 3))
        self.right_world_m = np.zeros((2, 2, 3))
        self.left_world_m[1, 1, 0] = q[0]
        self.right_world_m[1, 1, 0] = q[1]
        # A separate mesh component is intentionally independent of the load
        # residual. It detects implementations that gate only on Q or beam Z.
        self.right_world_m[0, 1, 1] = drift


class ToyInterface:
    dt = .04
    phase_rate = 2 * np.pi * 25

    def validate_states(self, states, timestamp, expected_step):
        for side in SIDES:
            if states[side]['step'] != expected_step or states[side]['timestampS'] != timestamp:
                raise ValueError('Wrong accepted structural clock.')

    def loads_from_raw(self, raw, states, timestamp):
        if raw['timestampS'] != timestamp:
            raise ValueError('Lagged aerodynamic load was supplied.')
        if any(states[side]['timestampS'] != timestamp for side in SIDES):
            raise ValueError('Lagged structural state was supplied.')
        return raw['mappedLoads'], {'exactSource': 'unchanged toy force function',
                                    'signedNativeWrench': raw['nativeSignedWrench']}


class ToyInterval:
    timestamp = .2
    native_step = 20

    def __init__(self, interface, qstart, *, drift=False, fail_trial=None):
        self.interface = interface
        self.start_loads = deepcopy(qstart)
        self.failed = False
        self.session = SimpleNamespace(failed=False)
        self.trials = []
        self.last_trial = None
        self.drift = drift
        self.fail_trial = fail_trial
        self.acceptedStates = {side: {'step': self.native_step, 'timestampS': self.timestamp,
                                      'nodesAM': np.zeros((2, 3)).tolist()} for side in SIDES}

    def trial(self, qguess):
        if self.failed:
            raise RuntimeError('Failed interval reused.')
        q = vector(qguess)
        self.trials.append(q.copy())
        endpoint = self.timestamp + self.interface.dt
        self.last_trial = {'completed': False, 'structuralSubsteps': [
            {'index': 1, 'completed': True, 'request': {'loadsA': deepcopy(qguess)},
             'nativeStates': {'left': {'step': self.native_step + 1}}},
            {'index': 2, 'completed': False, 'request': {'loadsA': deepcopy(qguess)}}]}
        if self.fail_trial == len(self.trials):
            self.failed = True
            self.session.failed = True
            raise RuntimeError('Manufactured native quarter failure.')
        states = {side: {'step': self.native_step + 4, 'timestampS': endpoint,
                         'nodesAM': [[0., 0., 0.], [0., .1, q[i]]]} for i, side in enumerate(SIDES)}
        frame = ToyFrame(q, endpoint, self.interface.phase_rate, .001 * len(self.trials) if self.drift else 0.)
        self.last_trial.update(completed=True, nativeStates=states, frame=frame)
        return self.last_trial


class ToyAero:
    def __init__(self, matrix, bias):
        self.matrix = np.asarray(matrix)
        self.bias = np.asarray(bias)
        self.state = 'accepted'
        self.accepted_step = 5
        self.begin_calls = self.evaluate_calls = self.accept_calls = self.abort_calls = 0
        self.last_trial = None
        self.raws = []
        self.nonretained = False
        self.fail_evaluation = None

    def begin_endpoint(self, frame):
        if self.state != 'accepted':
            raise RuntimeError('Endpoint begun twice.')
        self.begin_calls += 1
        self.state = 'pending'

    def evaluate_trial(self, frame):
        if self.state != 'pending':
            raise RuntimeError('No pending endpoint.')
        self.evaluate_calls += 1
        if self.fail_evaluation == self.evaluate_calls:
            raise RuntimeError('Manufactured native aerodynamic failure.')
        x = np.array([frame.left_world_m[1, 1, 0], frame.right_world_m[1, 1, 0]])
        q = self.bias + self.matrix @ x
        mapped = loads(q)
        if self.nonretained:
            mapped['right'][1, 0] = 1e-30
        self.last_trial = {'timestampS': frame.timestamp_s, 'unwrappedPhaseRad': frame.phase_rad,
                           'mappedLoads': mapped, 'nativeSignedWrench': [-.02, .03, -.04, .05, -.06, .07],
                           'endpointTransaction': {'accepted': False, 'acceptedStep': self.accepted_step}}
        self.raws.append(self.last_trial)
        return self.last_trial

    def accept(self):
        if self.state != 'pending':
            raise RuntimeError('No pending endpoint to accept.')
        self.accept_calls += 1
        self.accepted_step += 1
        self.state = 'accepted'
        return self.last_trial

    def abort(self):
        self.abort_calls += 1
        self.state = 'aborted'


class ControllerTests(unittest.TestCase):
    def setup_case(self, matrix=None, bias=None, qstart=None, **interval_options):
        interface = ToyInterface()
        q = loads([0., 0.] if qstart is None else qstart)
        interval = ToyInterval(interface, q, **interval_options)
        aero = ToyAero(np.zeros((2, 2)) if matrix is None else matrix,
                       [0., 0.] if bias is None else bias)
        return interface, interval, aero, q

    def test_independent_linear_fixed_point_matches_analytic_solution_with_signed_loads(self):
        # Q=b+A*x, x=Q. Plain Picard with A=-2I diverges. The exact
        # solution follows independently from (I-A)Q=b, without this controller.
        matrix = -2 * np.eye(2)
        bias = np.array([-.03, .02])
        expected = np.linalg.solve(np.eye(2) - matrix, bias)
        interface, interval, aero, q = self.setup_case(matrix, bias)
        events = []
        result = solve_interval(interval, aero, interface, interval.acceptedStates, q, events.append)
        np.testing.assert_allclose(vector(result['Qnew']), expected, rtol=0, atol=1e-10)
        self.assertTrue(result['diagnostics']['converged'])
        self.assertGreaterEqual(result['iterations'], 3)
        self.assertLess(result['iterations'], 10)
        self.assertEqual(aero.begin_calls, 1)
        self.assertEqual(aero.accept_calls, 0)
        self.assertEqual(aero.accepted_step, 5)
        self.assertEqual(aero.state, 'pending')
        self.assertIs(result['raw'], aero.raws[-1])
        self.assertEqual(result['raw']['nativeSignedWrench'], [-.02, .03, -.04, .05, -.06, .07])
        self.assertLess(result['Qnew']['left'][1, 2], 0.)
        self.assertGreater(result['Qnew']['right'][1, 2], 0.)
        for event in events:
            json.dumps(event, allow_nan=False)
        completed = [e for e in events if e['stage'] == 'trial_complete']
        self.assertEqual(len(completed), result['iterations'])
        self.assertFalse(completed[0]['actualFullMeshChangeGate']['passed'])
        self.assertTrue(all(e['endpointPhaseRad'] == completed[0]['endpointPhaseRad'] for e in completed))
        self.assertIn('nativeStates', completed[0]['structuralTrial'])
        self.assertIn('request', completed[0]['structuralTrial']['structuralSubsteps'][0])
        self.assertTrue(all(e['structuralTrial']['nativeStates']['left']['step'] == 24 for e in completed))
        self.assertEqual(interval.acceptedStates['left']['step'], 20)
        self.assertEqual(interval.acceptedStates['left']['timestampS'], .2)
        # Every native evaluation follows a persisted structural-return event
        # at this same endpoint; no previous-trial force/state is substituted.
        stages = [e['stage'] for e in events]
        self.assertEqual(stages, ['trial_start', 'structural_trial_returned', 'trial_complete'] * result['iterations'])
        # The caller alone commits exactly once, after both gates passed.
        aero.accept()
        self.assertEqual((aero.accept_calls, aero.accepted_step), (1, 6))

    def test_zero_residual_still_requires_second_actual_geometry_trial(self):
        interface, interval, aero, q = self.setup_case()
        result = solve_interval(interval, aero, interface, interval.acceptedStates, q)
        self.assertEqual(result['iterations'], 2)
        self.assertEqual(len(interval.trials), 2)
        self.assertFalse(result['diagnostics']['iterations'][0]['actualFullMeshChangeGate']['passed'])
        self.assertTrue(result['diagnostics']['iterations'][1]['actualFullMeshChangeGate']['passed'])

    def test_positive_feedback_exhaustion_is_terminal_without_commit_or_retry(self):
        interface, interval, aero, q = self.setup_case(2 * np.eye(2), [.01, -.02])
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q)
        self.assertEqual(len(interval.trials), 40)
        self.assertEqual(aero.evaluate_calls, 40)
        self.assertEqual(aero.accept_calls, 0)
        self.assertTrue(interval.failed and interval.session.failed)
        self.assertEqual(aero.state, 'aborted')
        self.assertEqual(caught.exception.evidence['iteration'], 40)
        self.assertIn('lastStructuralTrial', caught.exception.evidence)
        original_count = len(interval.trials)
        with self.assertRaises(CouplingFailure):
            solve_interval(interval, aero, interface, interval.acceptedStates, q)
        self.assertEqual(len(interval.trials), original_count)

    def test_geometry_gate_uses_entire_mesh_even_when_force_residual_is_zero(self):
        interface, interval, aero, q = self.setup_case(drift=True)
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q)
        summaries = caught.exception.evidence['diagnostics']['iterations']
        self.assertEqual(len(summaries), 40)
        self.assertTrue(all(s['generalizedLoadGate']['passed'] for s in summaries))
        self.assertFalse(summaries[-1]['actualFullMeshChangeGate']['passed'])

    def test_nonretained_force_rejected_exactly_without_silent_projection(self):
        interface, interval, aero, q = self.setup_case()
        aero.nonretained = True
        events = []
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q, events.append)
        self.assertIn('outside retained', str(caught.exception))
        self.assertEqual(aero.evaluate_calls, 1)
        self.assertEqual(aero.accept_calls, 0)
        self.assertEqual(events[-1]['stage'], 'interval_failed')
        self.assertEqual(events[-1]['lastRawNativeAerodynamics']['mappedLoads']['right'][1][0], 1e-30)

    def test_partial_structural_failure_preserves_requests_without_restore_or_next_trial(self):
        interface, interval, aero, q = self.setup_case(fail_trial=1)
        events = []
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q, events.append)
        self.assertEqual(len(interval.trials), 1)
        self.assertEqual(aero.evaluate_calls, 0)
        self.assertEqual(aero.begin_calls, 0)
        partial = caught.exception.evidence['lastStructuralTrial']
        self.assertEqual([s['completed'] for s in partial['structuralSubsteps']], [True, False])
        self.assertEqual(events[-1]['lastStructuralTrial'], partial)

    def test_aerodynamic_failure_preserves_current_structural_endpoint_and_aborts(self):
        interface, interval, aero, q = self.setup_case()
        aero.fail_evaluation = 1
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q)
        self.assertEqual(len(interval.trials), 1)
        self.assertTrue(caught.exception.evidence['lastStructuralTrial']['completed'])
        self.assertEqual(aero.accept_calls, 0)
        self.assertEqual(aero.abort_calls, 1)

    def test_caller_begun_endpoint_is_rejected_before_structural_trial(self):
        interface, interval, aero, q = self.setup_case()
        aero.state = 'pending'
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q)
        self.assertIn('owns begin_endpoint', str(caught.exception))
        self.assertEqual(interval.trials, [])

    def test_callback_failure_is_terminal_and_retains_serialized_actual_trial(self):
        interface, interval, aero, q = self.setup_case()
        def callback(event):
            if event['stage'] == 'trial_complete':
                raise OSError('Cannot persist trial evidence.')
        with self.assertRaises(CouplingFailure) as caught:
            solve_interval(interval, aero, interface, interval.acceptedStates, q, callback)
        self.assertEqual(len(interval.trials), 1)
        self.assertEqual(aero.accept_calls, 0)
        self.assertIn('Cannot persist', str(caught.exception))
        json.dumps(caught.exception.evidence, allow_nan=False)

    def test_load_input_mismatch_rejects_before_native_mutation(self):
        interface, interval, aero, q = self.setup_case()
        q['left'][1, 2] = -.01
        with self.assertRaises(CouplingFailure):
            solve_interval(interval, aero, interface, interval.acceptedStates, q)
        self.assertEqual(interval.trials, [])

    def test_no_native_engine_modules_imported(self):
        self.assertFalse(any(name == 'sharpy' or name.startswith('sharpy.') for name in sys.modules))
        self.assertFalse(any(name == 'pterasoftware' or name.startswith('pterasoftware.') for name in sys.modules))


if __name__ == '__main__':
    unittest.main(verbosity=2)
