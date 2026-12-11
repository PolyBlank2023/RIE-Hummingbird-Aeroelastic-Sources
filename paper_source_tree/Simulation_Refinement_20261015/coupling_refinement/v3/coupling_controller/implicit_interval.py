"""Engine-free, prospective fixed-point controller for one native FSI interval.

The helper owns begin_endpoint() exactly once, after the first structural trial.
The caller must supply an accepted aerodynamic transaction, a fresh checkpointed
structural interval and exact accepted-start loads/states. On success the native
engines remain at the final UNACCEPTED trial. Only the caller may aero.accept()
once and retain that structural endpoint. No native force is relaxed or replaced.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import traceback

import numpy as np

SIDES = ('left', 'right')
POLICY_PATH = Path(__file__).resolve().parents[1] / 'coupling_policy.json'
POLICY_SHA256 = '2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f'


class CouplingFailure(RuntimeError):
    """Terminal unaccepted interval; evidence is JSON-safe and remains attached."""
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


def load_policy():
    content = POLICY_PATH.read_bytes()
    if hashlib.sha256(content).hexdigest() != POLICY_SHA256:
        raise ValueError('Prospective coupling policy changed; prepare a separate version.')
    policy = json.loads(content)
    required = {'maximumIterationsPerInterval': 40,
                'generalizedLoadAbsoluteToleranceN': 1e-9,
                'generalizedLoadRelativeTolerance': 1e-6,
                'interfaceGeometryAbsoluteToleranceM': 1e-9,
                'interfaceGeometryRelativeTolerance': 1e-6,
                'initialRelaxation': .2, 'minimumRelaxation': .01, 'maximumRelaxation': 1.}
    if any(policy.get(k) != value for k, value in required.items()):
        raise ValueError('Unsupported prospective numerical coupling policy.')
    if policy.get('geometryRelativeScale') != 'full wing coordinates relative to fixed reference CG; absolute differences unchanged; relative criterion invariant to common world translation':
        raise ValueError('Geometry relative tolerance must use the fixed CG reference.')
    return policy


def json_ready(value):
    """Serialize evidence, including an immutable MeshFrame, without altering it."""
    if hasattr(value, 'left_world_m') and hasattr(value, 'right_world_m'):
        return {'timestampS': float(value.timestamp_s), 'phaseRad': float(value.phase_rad),
                'meshesWorldM': {side: json_ready(getattr(value, side + '_world_m')) for side in SIDES},
                'cgWorldM': json_ready(value.cg_world_m)}
    if isinstance(value, np.ndarray):
        return json_ready(value.tolist())
    if isinstance(value, np.generic):
        return json_ready(value.item())
    if isinstance(value, dict):
        return {str(k): json_ready(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return 'NaN' if math.isnan(value) else ('+Infinity' if value > 0 else '-Infinity')
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError('Cannot preserve coupling evidence type: ' + type(value).__name__)


def _loads(loads, shapes=None):
    if not isinstance(loads, dict) or set(loads) != set(SIDES):
        raise ValueError('Independent left and right nodal loads are required.')
    result = {}
    for side in SIDES:
        value = np.array(loads[side], dtype=float, copy=True)
        if value.ndim != 2 or value.shape[0] < 2 or value.shape[1] != 6 or not np.isfinite(value).all():
            raise ValueError('Finite nodal A-frame six-vectors required for ' + side)
        if shapes is not None and value.shape != shapes[side]:
            raise ValueError('Generalized-load node topology changed for ' + side)
        if np.any(value[:, (0, 1, 3, 4, 5)] != 0.):
            raise ValueError('Nonzero load outside retained material beam-Z coordinates; refusing silent projection.')
        result[side] = value
    return result


def _vector(loads):
    return np.concatenate([loads[side][:, 2] for side in SIDES])


def _frame_mesh(frame):
    meshes = {}
    for side in SIDES:
        mesh = np.array(getattr(frame, side + '_world_m'), dtype=float, copy=True)
        if mesh.ndim != 3 or mesh.shape[-1] != 3 or not np.isfinite(mesh).all():
            raise ValueError('Actual full finite endpoint mesh required for ' + side)
        meshes[side] = mesh
    cg = np.array(frame.cg_world_m, dtype=float, copy=True)
    if cg.shape != (3,) or not np.isfinite(cg).all():
        raise ValueError('Finite three-component fixed reference CG required.')
    return meshes, cg


def _residual_summary(current, previous, atol, rtol, *, relative_current=None, relative_previous=None):
    """World/force differences stay actual; optional references scale tolerance."""
    residual = current - previous
    if (relative_current is None) != (relative_previous is None):
        raise ValueError('Both relative reference coordinate arrays are required.')
    current_scale = current if relative_current is None else relative_current
    previous_scale = previous if relative_previous is None else relative_previous
    tolerance = atol + rtol * np.maximum(np.abs(current_scale), np.abs(previous_scale))
    if not np.isfinite(residual).all() or not np.isfinite(tolerance).all():
        raise FloatingPointError('Nonfinite numerical interface residual.')
    ratio = np.abs(residual) / tolerance
    return residual, {'passed': bool(np.all(ratio <= 1.)),
                      'maxAbsoluteResidual': float(np.max(np.abs(residual))),
                      'maxComponentwiseToleranceRatio': float(np.max(ratio)),
                      'componentsExceedingTolerance': int(np.count_nonzero(ratio > 1.)),
                      'componentCount': int(residual.size), 'absoluteTolerance': atol,
                      'relativeTolerance': rtol,
                      'minimumComponentwiseTolerance': float(np.min(tolerance)),
                      'maximumComponentwiseTolerance': float(np.max(tolerance)),
                      'relativeScaleDefinition': ('max(abs(current_component),abs(previous_component))'
                          if relative_current is None else
                          'max(abs(current_world_component-fixed_reference_CG_component),abs(previous_world_component-fixed_reference_CG_component))')}


def _terminal_invalidate(interval, aero):
    """Set terminal flags only. Never restore or make a new native evaluation."""
    errors = []
    try:
        interval.failed = True
        if hasattr(interval, 'session') and hasattr(interval.session, 'failed'):
            interval.session.failed = True
    except Exception as exc:
        errors.append('structural invalidation: ' + str(exc))
    try:
        # TransactionalAero.abort only marks history owners terminal; it does
        # not restore clocks, advance wake or evaluate a native kernel.
        aero.abort()
    except Exception as exc:
        errors.append('aerodynamic abort: ' + str(exc))
    return errors


def solve_interval(interval, aero, interface, acceptedStates, startLoads, on_trial=None):
    """Iterate one endpoint under the unchanged prospective numerical policy.

    interval.trial(Qguess) must restore its accepted checkpoint and return a
    dict with nativeStates, frame, structuralSubsteps and full request/state
    evidence. aero must be accepted at entry; this helper begins its endpoint
    after trial 1, then evaluates every geometry at that same pending endpoint.

    on_trial(event) is called before each structural trial, after its structural
    return (before a native aero call), after each complete load/geometry residual,
    and on failure. Events are JSON-safe and contain the
    actual trial request/state record, frame, raw native aerodynamic snapshot,
    mapped loads and residuals whenever available. Persist them in the callback;
    the helper retains only compact iteration summaries plus the last evidence.

    Returns finalTrial, nativeStates, Qnew, raw, transferProof, iterations and
    diagnostics. Qnew is the unchanged mapped final native aerodynamic load;
    native aerodynamic raw is returned untouched. No aero.accept() is called.
    Any error/exhaustion invalidates the interval and aerodynamic transaction;
    no further trial or structural restore is performed after failure.
    """
    diagnostics = {'schema': 'same-time-implicit-interval-controller-1',
                   'policySha256': POLICY_SHA256, 'iterations': [], 'converged': False,
                   'aerodynamicEndpointCommitted': False,
                   'nativeAerodynamicLoadsRelaxed': False,
                   'positiveStructuralConvergenceEstablished': False,
                   'physicalValidationEstablished': False}
    last_event = None
    trial = raw = transfer = None
    active_iteration = 0
    began = False
    try:
        policy = load_policy()
        if getattr(interval, 'failed', False) or getattr(getattr(interval, 'session', None), 'failed', False):
            raise ValueError('A failed structural interval cannot be reused.')
        if getattr(aero, 'state', 'accepted') != 'accepted':
            raise ValueError('solve_interval owns begin_endpoint; supply an accepted aerodynamic transaction.')
        qstart = _loads(startLoads)
        shapes = {side: qstart[side].shape for side in SIDES}
        if hasattr(interface, 'validate_states'):
            interface.validate_states(acceptedStates, interval.timestamp, interval.native_step)
        if hasattr(interval, 'start_loads'):
            existing = _loads(interval.start_loads, shapes)
            if any(not np.array_equal(existing[side], qstart[side]) for side in SIDES):
                raise ValueError('Interval checkpoint loads differ from supplied accepted start loads.')
        qguess = {side: value.copy() for side, value in qstart.items()}
        previous_meshes = None
        previous_cg = None
        previous_residual = None
        omega = policy['initialRelaxation']
        # One canonical clock, matching the native worker's integer quarter-step
        # product and the structural endpoint frame. No accumulated t+dt clock.
        if type(interval.native_step) is not int or interval.native_step < 0 or interval.native_step % 4:
            raise ValueError('Accepted checkpoint requires a nonnegative integer full-interval native quarter-step.')
        timestamp = (interval.native_step + 4) * (float(interface.dt) / 4)
        diagnostics.update(intervalStartS=float(interval.timestamp), intervalEndS=timestamp,
                           endpointPhaseRad=float(interface.phase_rate) * timestamp,
                           endpointClockPolicy='(accepted_native_quarter_step+4)*(native_aero_dt/4); single native-step product',
                           firstTrialGeometryCanPass=False,
                           relaxationScope='Next endpoint generalized-load guess only; no accepted native loads are edited.')

        def emit(event):
            nonlocal last_event
            last_event = json_ready(event)
            if on_trial is not None:
                on_trial(last_event)

        for iteration in range(1, policy['maximumIterationsPerInterval'] + 1):
            active_iteration = iteration
            trial = raw = transfer = None
            emit({'stage': 'trial_start', 'iteration': iteration,
                  'intervalStartS': diagnostics['intervalStartS'], 'intervalEndS': timestamp,
                  'endpointPhaseRad': diagnostics['endpointPhaseRad'],
                  'QacceptedStart': qstart, 'Qguess': qguess,
                  'acceptedStartNativeStates': acceptedStates})
            trial = interval.trial(qguess)
            if not trial.get('completed'):
                raise ValueError('Structural interval did not complete all four requested quarters.')
            frame = trial['frame']
            if not math.isclose(float(frame.timestamp_s), timestamp, rel_tol=0, abs_tol=1e-10):
                raise ValueError('Structural endpoint frame clock differs from pending physical interval.')
            if not math.isclose(float(frame.phase_rad) / float(interface.phase_rate), timestamp, rel_tol=0, abs_tol=1e-10):
                raise ValueError('Structural endpoint frame phase differs from its recorded clock.')
            current_meshes, current_cg = _frame_mesh(frame)
            if previous_cg is not None and not np.array_equal(current_cg, previous_cg):
                raise ValueError('Fixed reference CG changed between same-endpoint geometry trials.')
            # Persist all quarter requests/states before the next native engine
            # call. A host-level native crash may bypass Python exception code.
            emit({'stage': 'structural_trial_returned', 'iteration': iteration,
                  'intervalEndS': timestamp, 'endpointPhaseRad': float(frame.phase_rad),
                  'Qguess': qguess, 'structuralTrial': trial})
            if not began:
                aero.begin_endpoint(frame)
                began = True
            raw = aero.evaluate_trial(frame)
            mapped, transfer = interface.loads_from_raw(raw, trial['nativeStates'], timestamp)
            qnew = _loads(mapped, shapes)
            residual, force_gate = _residual_summary(_vector(qnew), _vector(qguess),
                policy['generalizedLoadAbsoluteToleranceN'], policy['generalizedLoadRelativeTolerance'])
            mesh_residuals = {}
            if previous_meshes is None:
                geometry_gate = {'passed': False, 'firstTrialHasNoPreviousMesh': True,
                                 'maxAbsoluteResidual': None, 'maxComponentwiseToleranceRatio': None,
                                 'absoluteTolerance': policy['interfaceGeometryAbsoluteToleranceM'],
                                 'relativeTolerance': policy['interfaceGeometryRelativeTolerance']}
            else:
                gates = {}
                for side in SIDES:
                    if current_meshes[side].shape != previous_meshes[side].shape:
                        raise ValueError('Actual full wing mesh topology changed between endpoint trials.')
                    mesh_residuals[side], gates[side] = _residual_summary(current_meshes[side], previous_meshes[side],
                        policy['interfaceGeometryAbsoluteToleranceM'], policy['interfaceGeometryRelativeTolerance'],
                        relative_current=current_meshes[side] - current_cg,
                        relative_previous=previous_meshes[side] - previous_cg)
                geometry_gate = {'passed': all(gates[side]['passed'] for side in SIDES),
                                 'firstTrialHasNoPreviousMesh': False, 'perWing': gates,
                                 'maxAbsoluteResidual': max(gates[side]['maxAbsoluteResidual'] for side in SIDES),
                                 'maxComponentwiseToleranceRatio': max(gates[side]['maxComponentwiseToleranceRatio'] for side in SIDES)}
            converged = force_gate['passed'] and geometry_gate['passed']
            relaxation = {'usedForCurrentGuess': None if iteration == 1 else diagnostics['iterations'][-1]['nextGuessRelaxation'],
                          'rawAitkenProposal': None, 'aitkenDenominator': None,
                          'boundedNextGuessRelaxation': None, 'reason': None}
            if not converged:
                reason = 'initial declared relaxation'
                if previous_residual is not None:
                    difference = residual - previous_residual
                    denominator = float(np.dot(difference, difference))
                    numerator = float(np.dot(previous_residual, difference))
                    if not math.isfinite(denominator) or not math.isfinite(numerator):
                        raise FloatingPointError('Aitken dot products overflowed; no guessed fallback admitted.')
                    relaxation['aitkenDenominator'] = denominator
                    if denominator > 0.:
                        proposal = -omega * numerator / denominator
                        if not math.isfinite(proposal):
                            raise FloatingPointError('Nonfinite Aitken relaxation proposal.')
                        relaxation['rawAitkenProposal'] = proposal
                        omega = min(policy['maximumRelaxation'], max(policy['minimumRelaxation'], proposal))
                        reason = 'vector Aitken with declared relaxation bounds'
                    else:
                        reason = 'identical residual vectors; retain previous numerical relaxation'
                relaxation.update(boundedNextGuessRelaxation=omega, reason=reason)
            summary = {'iteration': iteration, 'generalizedLoadGate': force_gate,
                       'actualFullMeshChangeGate': geometry_gate, 'converged': converged,
                       'nextGuessRelaxation': None if converged else omega,
                       'relaxationDiagnostics': relaxation}
            diagnostics['iterations'].append(summary)
            emit({'stage': 'trial_complete', **summary, 'intervalEndS': timestamp,
                  'endpointPhaseRad': float(frame.phase_rad), 'Qguess': qguess, 'Qnew': qnew,
                  'generalizedZResidualVectorN': residual,
                  'actualFullMeshResidualM': mesh_residuals,
                  'structuralTrial': trial, 'rawNativeAerodynamics': raw, 'transferProof': transfer})
            if converged:
                diagnostics.update(converged=True, completedIterations=iteration,
                                   aerodynamicEndpointBeganExactlyOnce=began,
                                   endpointRemainsUnaccepted=True)
                return {'finalTrial': trial, 'nativeStates': trial['nativeStates'],
                        'Qnew': qnew, 'QguessUsed': {side: value.copy() for side, value in qguess.items()},
                        'raw': raw, 'transferProof': transfer, 'iterations': iteration,
                        'diagnostics': diagnostics}
            if iteration == policy['maximumIterationsPerInterval']:
                raise RuntimeError('Same-time coupling did not satisfy both declared residual gates in 40 iterations.')
            # This relaxation changes only the NEXT trial input, never Qnew/raw.
            for side in SIDES:
                qguess[side][:, 2] += omega * (qnew[side][:, 2] - qguess[side][:, 2])
                if not np.isfinite(qguess[side]).all():
                    raise FloatingPointError('Next numerical generalized-load guess became nonfinite.')
            previous_residual = residual.copy()
            previous_meshes = current_meshes
            previous_cg = current_cg
    except Exception as exc:
        failure = {'stage': 'interval_failed', 'iteration': active_iteration,
                   'failure': {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()},
                   'diagnostics': diagnostics, 'lastCompletedOrStartedEvent': last_event,
                   'lastStructuralTrial': trial if trial is not None else getattr(interval, 'last_trial', None),
                   'lastRawNativeAerodynamics': raw if raw is not None else getattr(aero, 'last_trial', None),
                   'lastTransferProof': transfer, 'aerodynamicEndpointBegan': began,
                   'nativeEndpointCommitted': False}
        safe = json_ready(failure)
        if on_trial is not None:
            try:
                on_trial(safe)
            except Exception as callback_exc:
                safe['failureEvidenceCallbackError'] = type(callback_exc).__name__ + ': ' + str(callback_exc)
        safe['terminalInvalidationErrors'] = _terminal_invalidate(interval, aero)
        raise CouplingFailure(str(exc), safe) from exc
