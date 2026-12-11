"""NEW supported interval coordinator; imports no native solver or worker.

Current signed aerodynamic loads are held over four structural substeps.
The body remains on an explicitly supported rig. The existing MuJoCo adapter
records the algebraic reaction cancelling the measured six-component wrench
and explicit gravity; no independent support/contact reaction is solved.
"""
from copy import deepcopy
from dataclasses import replace
import math

import numpy as np

from v5_app.dynamics import RigidBodyState


def body_state(raw):
    return RigidBodyState(time_s=float(raw["timeS"]),
        position_world_m=tuple(raw["positionWorldM"]), velocity_world_mps=tuple(raw["velocityWorldMps"]),
        acceleration_world_mps2=tuple(raw.get("accelerationWorldMps2", (0., 0., 0.))),
        quaternion_body_to_world=tuple(raw["quaternionBodyToWorld"]),
        angular_velocity_body_radps=tuple(raw["angularVelocityBodyRadps"]),
        angular_acceleration_body_radps2=tuple(raw.get("angularAccelerationBodyRadps2", (0., 0., 0.))))


def advance_supported_interval(snapshot, *, body, structural_session, make_nodal_loads, make_motion,
        frequency_hz, native_dt_s=.001, structural_substeps=4, final_native_step=400,
        check_budget=lambda _stage: None, receipt=None):
    """One causal supported body/structure interval; no release branch exists.

Dependencies are injected for solver-free scheduling tests. Partial attempts
are retained in the supplied receipt; a failed interval never returns geometry.
"""
    step = snapshot["step"]
    if structural_substeps != 4 or native_dt_s != .001 or not 0 <= step < final_native_step:
        raise ValueError("Only an in-range 1ms supported interval with four structural substeps is declared.")
    if not math.isfinite(frequency_hz) or frequency_hz <= 0:
        raise ValueError("Fixed finite positive physical frequency required.")
    if not math.isfinite(snapshot["unwrappedPhaseRad"]):
        raise ValueError("Finite accepted unwrapped native phase required.")
    state0 = body_state(body.state())
    if not math.isclose(snapshot["timestampS"], state0.time_s, abs_tol=1e-10, rel_tol=0) or not math.isclose(
            state0.time_s, step*native_dt_s, abs_tol=1e-10, rel_tol=0):
        raise ValueError("Accepted native/body interval clocks differ.")
    force = np.asarray(snapshot["forceWorldN"], float)
    moment = np.asarray(snapshot["momentAboutCgWorldNm"], float)
    if force.shape != (3,) or moment.shape != (3,) or not np.isfinite(np.r_[force, moment]).all():
        raise ValueError("Current native signed six-component wrench required.")
    if not np.allclose(snapshot["cgWorldM"], state0.position_world_m, rtol=0, atol=1e-10):
        raise ValueError("Native moment source CG differs from supported body CG.")
    evidence = receipt if receipt is not None else {}
    evidence.update(sourceNativeStep=step, sourceNativeTimeS=state0.time_s,
        intervalEndS=(step+1)*native_dt_s, supported=True, releaseAttempted=False,
        sourceForceWorldN=force.tolist(), sourceMomentAboutCgWorldNm=moment.tolist(),
        structuralSubsteps=[], intervalCompleted=False)
    nodal, transfer = make_nodal_loads(snapshot, state0)
    if set(nodal) != {"left", "right"}:
        raise ValueError("Separate live left/right structural nodal loads required.")
    for side in ("left", "right"):
        values = np.asarray(nodal[side], float)
        if values.ndim != 2 or values.shape[1] != 6 or not np.isfinite(values).all():
            raise ValueError("Native transferred structural loads must be finite nodes×6.")
    evidence["loadTransfer"] = transfer
    check_budget("before supported body advance")
    body.advance(force, moment, supported=True, source_cg_world_m=snapshot["cgWorldM"])
    evidence["bodyIntervalReceipt"] = deepcopy(body.last_interval)
    state1 = body_state(body.state())
    if not math.isclose(state1.time_s, state0.time_s+native_dt_s, rel_tol=0, abs_tol=1e-10):
        raise ValueError("Supported MuJoCo body interval clock differs.")
    for name in ("position_world_m", "quaternion_body_to_world"):
        if getattr(state1, name) != getattr(state0, name):
            raise ValueError("A supported interval changed the actual body pose.")
    if np.any(state1.velocity_world_mps) or np.any(state1.angular_velocity_body_radps):
        raise ValueError("Supported MuJoCo body returned nonzero velocity/rate.")
    phase0 = snapshot["unwrappedPhaseRad"]
    rate = 2*math.pi*frequency_hz
    result = None
    for substep in range(1, structural_substeps+1):
        check_budget("before SHARPy structural substep")
        timestamp = state0.time_s+substep*native_dt_s/structural_substeps
        stage_state = replace(state0, time_s=timestamp)
        stage_phase = phase0+rate*substep*native_dt_s/structural_substeps
        payload = {"command": "advance"}
        for side in ("left", "right"):
            payload[side] = {"loadsA": np.asarray(nodal[side]).tolist(),
                **make_motion(side, stage_phase, rate, stage_state)}
        trial = {"index": substep, "timestampS": timestamp, "phaseRad": stage_phase,
                 "sourceNativeStep": step, "request": deepcopy(payload), "completed": False}
        evidence["structuralSubsteps"].append(trial)
        result = structural_session.request(payload)
        trial["nativeStates"] = deepcopy(result)
        for side in ("left", "right"):
            if result[side]["step"] != step*structural_substeps+substep or not math.isclose(
                    result[side]["timestampS"], timestamp, abs_tol=1e-10, rel_tol=0):
                raise ValueError("Both SHARPy clocks must match every declared structural substep.")
        trial["completed"] = True
    check_budget("after supported body/structure interval")
    evidence["intervalCompleted"] = True
    return result
