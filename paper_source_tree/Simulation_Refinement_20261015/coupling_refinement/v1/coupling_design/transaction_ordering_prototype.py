"""Engine-free ordering prototype, NOT a native strong-coupling adapter.

This checks the transaction order needed by a future copied-source adapter.
Callbacks must implement real SHARPy checkpoint/replay, same-clock native UVLM
trials, signed work-conjugate load transfer, and qualified convergence status.
Passing these tests does not qualify their native implementations or physics.
"""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Trial:
    step: int
    iteration: int
    interface_coordinates_m: tuple
    native_convergence_confirmed: bool
    payload: object = None


class CouplingFailure(RuntimeError):
    pass


def _vector(value):
    out = tuple(float(v) for v in value)
    if not out or not all(isfinite(v) for v in out):
        raise CouplingFailure("Nonfinite or empty interface vector.")
    return out


def _scaled_residual(actual, predicted, absolute, relative):
    if len(actual) != len(predicted):
        raise CouplingFailure("Interface topology changed during a transaction.")
    denominator = absolute + relative * max(*(abs(v) for v in actual),
                                           *(abs(v) for v in predicted))
    return max(abs(a-b) for a, b in zip(actual, predicted)) / denominator


def solve_interval(*, accepted_step, accepted_loads_n, initial_load_guess,
                   begin, restore_structure, replay_structure, evaluate_aero,
                   commit, abort, maximum_iterations, relaxation,
                   load_absolute_tolerance_n, load_relative_tolerance,
                   geometry_absolute_tolerance_m, geometry_relative_tolerance):
    """Order one fixed-endpoint transaction with explicit success/failure.

    The prototype operates on retained generalized beam-Z loads, not total
    force/moment magnitudes. The native six-component output remains separate.
    ``replay_structure`` receives both endpoint loads; its native implementation
    must use Q_j=(1-j/4)Q_n+(j/4)Q_end at quarter-step j, in the same material
    generalized coordinates, while frame motion uses the actual quarter clock.

    ``begin`` freezes accepted aerodynamic n and structural n, installs n+1
    once, and never advances aerodynamic time again during this transaction.
    ``evaluate_aero`` may replace current trial geometry/TE wake anchor, but
    must not capture points, shift Gamma history, or publish a frame.
    ``commit`` alone does those accepted-history actions, once. On failure the
    transaction is terminal; abort must never reuse an invalid native worker.
    """
    target = accepted_step + 1
    if (maximum_iterations < 2 or not 0 < relaxation <= 1
            or min(load_absolute_tolerance_n, geometry_absolute_tolerance_m) <= 0
            or min(load_relative_tolerance, geometry_relative_tolerance) < 0):
        raise ValueError("Explicit positive convergence controls are required.")
    qn, guess = _vector(accepted_loads_n), _vector(initial_load_guess)
    if len(qn) != len(guess):
        raise ValueError("Accepted and trial generalized loads have different topology.")
    previous_geometry = None
    diagnostics = []
    begun = False
    try:
        begin(target)
        begun = True
        for iteration in range(1, maximum_iterations + 1):
            restore_structure()
            trial = replay_structure(qn, guess, target, iteration)
            if (trial.step != target or trial.iteration != iteration
                    or trial.native_convergence_confirmed is not True):
                raise CouplingFailure("Unqualified or mismatched structural trial.")
            geometry = _vector(trial.interface_coordinates_m)
            actual = _vector(evaluate_aero(trial))
            lr = _scaled_residual(actual, guess, load_absolute_tolerance_n,
                                  load_relative_tolerance)
            gr = (None if previous_geometry is None else _scaled_residual(
                geometry, previous_geometry, geometry_absolute_tolerance_m,
                geometry_relative_tolerance))
            diagnostics.append({"iteration": iteration, "loadResidualScaled": lr,
                                "geometryChangeScaled": gr})
            # Require a second evaluated trial even when the first residual is zero.
            if lr <= 1 and gr is not None and gr <= 1:
                commit(trial, actual, tuple(diagnostics))
                return trial, actual, tuple(diagnostics)
            guess = tuple(p + relaxation*(a-p) for p, a in zip(guess, actual))
            previous_geometry = geometry
        raise CouplingFailure("Same-time coupling did not converge within its limit.")
    except Exception:
        if begun:
            abort()
        raise
