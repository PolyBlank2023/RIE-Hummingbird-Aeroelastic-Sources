"""Meaningful protocol tests; these do not run native engines."""
import unittest

from transaction_ordering_prototype import CouplingFailure, Trial, solve_interval


class FakeNativeTransaction:
    def __init__(self, response, converged=True):
        self.response = response
        self.converged = converged
        self.events = []
        self.clock = 4

    def begin(self, target):
        self.clock = target
        self.events.append(("begin", target))

    def restore(self):
        self.events.append(("restore_structure", self.clock))

    def replay(self, qn, guess, target, iteration):
        self.events.append(("structure", target, iteration, qn, guess))
        return Trial(target, iteration, tuple(0.001*q for q in guess), self.converged)

    def aero(self, trial):
        self.events.append(("aero", trial.step, trial.iteration))
        return self.response(trial)

    def commit(self, *args):
        self.events.append(("commit", self.clock))

    def abort(self):
        self.events.append(("abort", self.clock))

    def run(self, **changes):
        args = dict(accepted_step=4, accepted_loads_n=(1.,), initial_load_guess=(1.,),
                    begin=self.begin, restore_structure=self.restore,
                    replay_structure=self.replay, evaluate_aero=self.aero,
                    commit=self.commit, abort=self.abort, maximum_iterations=8,
                    relaxation=1., load_absolute_tolerance_n=1e-8,
                    load_relative_tolerance=0., geometry_absolute_tolerance_m=1e-8,
                    geometry_relative_tolerance=0.)
        args.update(changes)
        return solve_interval(**args)


class TransactionTests(unittest.TestCase):
    def test_same_clock_replays_commit_once_after_consistency(self):
        engine = FakeNativeTransaction(lambda trial: (2.,))
        trial, loads, diagnostics = engine.run()
        self.assertEqual(trial.iteration, 3)
        self.assertEqual(loads, (2.,))
        self.assertEqual(sum(e[0] == "commit" for e in engine.events), 1)
        self.assertFalse(any(e[0] == "abort" for e in engine.events))
        self.assertTrue(all(e[1] == 5 for e in engine.events))
        self.assertTrue(all(e[3] == (1.,) for e in engine.events if e[0] == "structure"))
        self.assertEqual(diagnostics[-1]["geometryChangeScaled"], 0.)

    def test_finite_state_without_confirmed_native_convergence_is_rejected(self):
        engine = FakeNativeTransaction(lambda trial: (1.,), converged=False)
        with self.assertRaises(CouplingFailure):
            engine.run()
        self.assertEqual(engine.events[-1][0], "abort")
        self.assertFalse(any(e[0] in ("aero", "commit") for e in engine.events))

    def test_divergent_map_never_publishes_or_shifts_accepted_history(self):
        engine = FakeNativeTransaction(
            lambda trial: (trial.interface_coordinates_m[0]*1000 + 1.,))
        with self.assertRaises(CouplingFailure):
            engine.run(maximum_iterations=3)
        self.assertEqual(engine.events[-1][0], "abort")
        self.assertFalse(any(e[0] == "commit" for e in engine.events))

    def test_failed_second_wing_or_trial_exception_aborts(self):
        def failure(_):
            raise RuntimeError("Actual native pair failed.")
        engine = FakeNativeTransaction(failure)
        with self.assertRaisesRegex(RuntimeError, "pair failed"):
            engine.run()
        self.assertEqual(engine.events[-1][0], "abort")
        self.assertFalse(any(e[0] == "commit" for e in engine.events))

    def test_signed_component_cancellation_cannot_hide_residual(self):
        engine = FakeNativeTransaction(lambda trial: (-1., 1.))
        with self.assertRaises(CouplingFailure):
            engine.run(accepted_loads_n=(1., -1.), initial_load_guess=(1., -1.),
                       maximum_iterations=2)
        self.assertFalse(any(e[0] == "commit" for e in engine.events))


if __name__ == "__main__":
    unittest.main(verbosity=2)
