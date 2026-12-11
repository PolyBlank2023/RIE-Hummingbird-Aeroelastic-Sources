"""Prepare-only by default: NEW 400ms all-supported live native settling check.

The separate engineering model imposes untuned marker transport [0,0,-2]m/s
while physical ambient is zero. Both live SHARPy beams remain independent.
No controller, transferred calibration, body release or hover claim exists.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import gzip
import importlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np

try:
    from . import rigid_native_finite_core_convergence as frozen
    from . import rigid_native_constant_transport_diagnostic_20261001 as transport_record
    from .supported_constant_transport_interval_20261001 import body_state, advance_supported_interval
except ImportError:
    import rigid_native_finite_core_convergence as frozen
    import rigid_native_constant_transport_diagnostic_20261001 as transport_record
    from supported_constant_transport_interval_20261001 import body_state, advance_supported_interval

HERE, ROOT = frozen.HERE, frozen.ROOT
PLAN = HERE / "supported_constant_transport_settling_plan_20261001.json"
AUDITOR = HERE / "analyze_supported_constant_transport_settling_20261001.py"
RIGID_GATE = HERE / "constant_transport_runs/world_minus2_dt1000us_two_wingbeats_20261001"
METHOD = "modern_external_finite_core_prescribed_transport"
MARKER_VELOCITY = [0., 0., -2.]
BOUND_POLICY = transport_record.BOUND_CORE_POLICY
WAKE_POLICY = transport_record.WAKE_POLICY
sha, write_json = frozen.sha, frozen.write_json


def effective_commands(values=None):
    baseline_spec = frozen.RunSpec(end_s=.4, wingbeats=7, wall_budget_s=600.).validate()
    _, original, _ = frozen.fixture_configuration(baseline_spec)
    q = original["initialQuaternionBodyToWorld"]
    cg = original["cgOffsetFromRigOriginBodyM"]
    defaults = {"frequencyHz": baseline_spec.frequency_hz, "sharedRootMm": 0.,
        "pitchDeg": math.degrees(2*math.atan2(q[2], q[0])), "cgXmm": cg[0]*1000., "cgYmm": cg[1]*1000.}
    supplied = {k: v for k, v in (values or {}).items() if v is not None}
    if set(supplied)-set(defaults):
        raise ValueError("Only explicit frequency/root/pitch/CG physical commands are supported.")
    result = {**defaults, **{k: float(v) for k, v in supplied.items()}}
    if not all(math.isfinite(v) for v in result.values()) or not (14 <= result["frequencyHz"] <= 25
            and abs(result["sharedRootMm"]) <= 4 and abs(result["pitchDeg"]) <= 30
            and abs(result["cgXmm"]) <= 15 and abs(result["cgYmm"]) <= 15):
        raise ValueError("Declared fixed physical commands exceed the existing numerical experiment envelope.")
    return result


def spec(commands=None):
    values = effective_commands(commands)
    f = values["frequencyHz"]
    return frozen.RunSpec(dt_s=.001, end_s=.4, wingbeats=math.floor(.4*f+1e-10), frequency_hz=f, wall_budget_s=600.).validate()


def configuration(commands=None):
    values = effective_commands(commands)
    current_spec = spec(values)
    _, fixture, reference = frozen.fixture_configuration(current_spec)
    # Preserve the original quaternion exactly for the initial neutral case.
    if values["pitchDeg"] != effective_commands()["pitchDeg"]:
        p = math.radians(values["pitchDeg"])/2
        fixture["initialQuaternionBodyToWorld"] = [math.cos(p), 0., math.sin(p), 0.]
    fixture["cgOffsetFromRigOriginBodyM"] = [values["cgXmm"]/1000., values["cgYmm"]/1000., 0.]
    last_cycles = list(range(current_spec.wingbeats-2, current_spec.wingbeats+1))
    return {"nativeDtS": .001, "supportedDurationS": .4, "numNativeFrames": 401,
        "numSupportedBodyIntervals": 400, "releasedDurationS": 0., "releaseIntervalCount": 0,
        "structuralSubsteps": 4, "structuralDtS": .00025,
        "pairedStructuralAdvanceRequests": 1600, "nativeBeamAdvances": 3200,
        "spanPanels": 20, "chordPanels": 8, "maxWakeRows": 64, "wakeRetentionHorizonS": .064,
        "fixedFrequencyHz": current_spec.frequency_hz, "fixedSharedRootMm": values["sharedRootMm"],
        "fixedPhysicalCommands": values, "fixture": fixture,
        "initialQuaternionBodyToWorld": fixture["initialQuaternionBodyToWorld"],
        "rigOriginToCgBodyM": fixture["cgOffsetFromRigOriginBodyM"],
        "physicalAmbientWorldMps": [0., 0., 0.], "prescribedMarkerVelocityWorldMps": MARKER_VELOCITY,
        "coreReferenceChordM": {s: reference for s in ("left", "right")},
        "boundCoreModelPolicy": BOUND_POLICY, "boundCoreFraction": .03,
        "wakeConvectionPolicy": WAKE_POLICY, "massKg": .033,
        "gravityWorldMps2": [0., 0., -9.80665], "initialPositionWorldM": [0., 0., .2],
        "lastThreeCycleIndices": last_cycles,
        "lastThreeExactCycleWindowsS": [[(i-1)/current_spec.frequency_hz, i/current_spec.frequency_hz] for i in last_cycles],
        "paddingWindowS": [current_spec.wingbeats/current_spec.frequency_hz, .4], "caseWallCeilingS": 600.,
        "resourceThreads": {"NUMBA_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "1", "SHARPY_EXECUTION_THREADS": 1},
        "independentLiveLeftRightGeometry": True, "inputOrLoadMirroring": False,
        "feedbackEnabled": False, "calibrationApplied": False, "releasedBodyIntegration": False,
        "wrenchComponentOrder": ["Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm"],
        "perWingOrder": ["left", "right"]}


def source_paths():
    settings, _, _ = frozen.fixture_configuration(spec())
    return list(dict.fromkeys([Path(__file__), AUDITOR,
        HERE / "supported_constant_transport_interval_20261001.py",
        ROOT / "tests/test_supported_constant_transport_settling.py",
        ROOT / "tests/test_supported_constant_transport_saved_audit.py",
        Path(frozen.__file__), Path(transport_record.__file__),
        HERE / "analyze_rigid_native_constant_transport_diagnostic_20261001.py",
        HERE / "analyze_rigid_native_finite_core_convergence.py", HERE / (METHOD+".py"),
        HERE / "modern_external_finite_material_core.py", HERE / "modern_external_objective.py",
        HERE / "modern_external_streaming.py", HERE / "modern_external_bridge.py",
        HERE / "modern_mujoco_body.py", HERE / "modern_kinematics.py",
        frozen.BASELINE, settings.case.source_path, ROOT / ".cursor/rules/flapping-wing-physics.mdc",
        *[ROOT / "scripts" / f for f in ("experimental_bounded_sharpy_session.py", "experimental_bounded_sharpy_worker.py", "experimental_bounded_beam_state.py")],
        *[ROOT / "v5_app" / f for f in ("actuation.py", "averaged_mass_properties.py", "vehicle_properties.py",
            "structural.py", "geometry.py", "frames.py", "moving_frame_motion.py", "load_transfer.py",
            "simulation_inputs.py", "dynamics.py", "scientific_contract.py", "sharpy_bridge.py", "sharpy_worker.py", "kinematics.py")],
        *[HERE / "upstream/pterasoftware" / f for f in ("unsteady_ring_vortex_lattice_method.py", "_aerodynamics_functions.py", "_core.py", "_panel.py", "_functions.py")]]))


def rigid_gate():
    # The prior rigid receipt remains evidence about a different structural model.
    receipt_path = RIGID_GATE / "independent_receipt_20261001.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("independentAuditPassed") is not True or receipt.get("completeMatchedTwoWingbeatComparisonAvailable") is not True:
        raise ValueError("Require the completed independently audited rigid two-cycle prerequisite.")
    config = json.loads((RIGID_GATE / "configuration.json").read_text(encoding="utf-8"))
    bound = {b["path"]: b["sha256"] for b in config["sourceBindings"]}
    for p in (HERE / (METHOD+".py"), HERE / "modern_external_finite_material_core.py",
              HERE / "upstream/pterasoftware/_aerodynamics_functions.py",
              HERE / "upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py"):
        if bound.get(p.relative_to(ROOT).as_posix()) != sha(p):
            raise ValueError("Rigid prerequisite's native transport/core/kernel source changed.")
    return {"configuration": {"path": (RIGID_GATE/"configuration.json").relative_to(ROOT).as_posix(), "sha256": sha(RIGID_GATE/"configuration.json")},
        "independentReceipt": {"path": receipt_path.relative_to(ROOT).as_posix(), "sha256": sha(receipt_path)},
        "summary": {"path": (RIGID_GATE/"summary.json").relative_to(ROOT).as_posix(), "sha256": sha(RIGID_GATE/"summary.json")},
        "scope": "Completed rigid prerequisite only; does not qualify the new live elastic coupling or physical hover."}


def make_plan(commands=None):
    from v5_app.sharpy_bridge import SHARPY_IMAGE
    return {"schema": "supported-constant-transport-live-settling-plan-1", "createdUtc": datetime.now(timezone.utc).isoformat(),
        "preparedOnly": True, "nativeLaunchAuthorizedByPreparation": False, "configuration": configuration(commands),
        "sourceBindings": [{"path": p.relative_to(ROOT).as_posix(), "sha256": sha(p)} for p in source_paths()],
        "rigidPrerequisite": rigid_gate(), "pinnedSharpyImage": SHARPY_IMAGE,
        "transportAssumption": "Untuned imposed marker vector, separate from physical ambient; no inferred/calibrated downwash, load fitting or force balance.",
        "coupling": "One native Gamma/all-six load solve per1ms; current native panel loads held over four0.25ms live SHARPy substeps; next native geometry uses both independent accepted beam states. Explicit lag, no converged FSI.",
        "support": "Every native frame is supported. MuJoCo adapter manually holds pose/time and records algebraic jig reaction -(native aero+mg), -native moment; no independent contact/support solve or body release.",
        "gravity": "MuJoCo engine gravity zero, explicit whole-vehicle mg once. SHARPy engine gravity disabled; gravity-equivalent prescribed hinge acceleration affects beam deformation, with no returned structural reaction added to body.",
        "recording": "All401 native snapshots with signed independent panel/per-wing6loads, Gamma, cores, wake/mesh, actual body/beam states, four native substep requests/results, transfer residuals and unrepresented constraint loads. Flush gzip accepted prefix; preserve failed interval proof.",
        "settlingAssessment": "Report all-six signed means/impulses for the last three complete cycles and final padding, with exact windows in configuration. The initial neutral case uses cycles5,6,7 and padding[7/f,0.4]. No predeclared physical repeatability or trim qualification from this single check.",
        "cost": {"caseWallCeilingS": 600., "priorLiveObjective402FrameWallS": [406.478969999996, 401.183615200003],
            "currentRigidConstant114FrameWallS": 27.7844380000006,
            "ceilingScope": "Solver execution from body construction through structural initialization, native run and worker cleanup; native library imports and preparation precede the timer.",
            "note": "Minutes-scale preparation estimate only. Rigid result omits1600 live structural requests; sustained64row influence/load fields remain. Native calls/request timeout are not interruptible; refuse late completion on return."},
        "limits": ["Supported diagnostic only; no released integration/controller/gains/calibration transfer.",
            "Retained beam-Z response drives the existing reduced membrane, not a connected loaded shell.",
            "Full native body wrench retained; unrepresented structural force/moment remains recorded as prescribed constraint load.",
            "Lumped33g mass and cycle-average inertia are estimates; wing recoil and paired root reactions remain omitted.",
            "Single dt/mesh/horizon/vector; no time/wake/mesh convergence, settled trim or physical hover claim."],
        "stableHoverClaim": False, "nativeResponseQualified": False, "settlingQualified": False}


def verify_plan(plan_path=PLAN, commands=None):
    from v5_app.sharpy_bridge import SHARPY_IMAGE
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    if plan.get("schema") != "supported-constant-transport-live-settling-plan-1" or plan.get("preparedOnly") is not True or plan.get("nativeLaunchAuthorizedByPreparation") is not False or plan.get("pinnedSharpyImage") != SHARPY_IMAGE:
        raise ValueError("Prepared plan schema or pinned SHARPy image differs.")
    if plan["configuration"] != configuration(commands) or plan["rigidPrerequisite"] != rigid_gate():
        raise ValueError("Supported fixture or rigid prerequisite changed.")
    if {b["path"] for b in plan["sourceBindings"]} != {p.relative_to(ROOT).as_posix() for p in source_paths()}:
        raise ValueError("Source binding set differs from the declared implementation.")
    for binding in plan["sourceBindings"]:
        if sha(ROOT / binding["path"]) != binding["sha256"]:
            raise ValueError("A declared source changed; freeze a new plan before any launch.")
    return plan


def persist_accepted_frame(stream, encoded, compact, rows, check_budget):
    """A late callback cannot enter the accepted prefix; flushed rows survive later failures."""
    check_budget("after diagnostics/encoding, before accepted-prefix persistence")
    stream.write(encoded)
    stream.flush()
    rows.append(compact)
    check_budget("after native callback acceptance")


def signed_windows(rows, commands=None):
    cfg = configuration(commands)
    cycles = frozen.cycle_means(rows, spec(commands)) if len(rows) >= 2 else []
    def with_impulses(entry):
        result = deepcopy(entry)
        a, b = result["nativeWindowS"]
        result["signedCycleImpulse"] = {frame: {side: (np.asarray(value)*(b-a)).tolist()
            for side, value in wings.items()} for frame, wings in result["signedMeanWrench"].items()}
        return result
    last = [with_impulses(c) for c in cycles if c["cycleIndex"] in cfg["lastThreeCycleIndices"]]
    padding = None
    a, b = cfg["paddingWindowS"]
    if a == b:
        padding = {"nativeWindowS": [a, b], "durationS": 0., "scope": "No final padding; exact complete-cycle endpoint."}
    elif rows and rows[-1]["nativeTimeS"] >= b-1e-12:
        times = [r["nativeTimeS"] for r in rows]
        means, impulses = {}, {}
        for frame in ("WorldAboutCg", "BodyAboutCg", "BodyAboutRigOrigin"):
            value = frozen.exact_window_mean(times, [r["perWing"+frame+"Wrench"] for r in rows], a, b)
            means[frame] = {"left": value[0].tolist(), "right": value[1].tolist(), "total": value.sum(axis=0).tolist()}
            impulses[frame] = {side: (np.asarray(v)*(b-a)).tolist() for side, v in means[frame].items()}
        padding = {"nativeWindowS": [a, b], "signedMeanWrench": means, "signedIntervalImpulse": impulses,
                   "scope": "Incomplete final wingbeat padding, never treated as a complete cycle."}
    return {"completedExactCycleCount": len(cycles), "lastThreeExactCycles": last,
        "allRequestedLastThreeCyclesAvailable": [c["cycleIndex"] for c in last] == cfg["lastThreeCycleIndices"], "padding": padding}


def run(output, plan_path=PLAN, commands=None):
    plan_path = Path(plan_path).resolve()
    plan = verify_plan(plan_path, commands)
    for key in ("NUMBA_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        if os.environ.get(key) != configuration()["resourceThreads"][key]:
            raise ValueError("Set declared native resource threads before importing solvers.")
    output = Path(output).resolve(); output.mkdir(parents=True, exist_ok=False)
    settings, _, reference = frozen.fixture_configuration(spec(commands))
    cfg = configuration(commands)
    fixture = cfg["fixture"]
    cfg["sourceBindings"] = []
    for p in source_paths()+[plan_path]:
        rel = p.relative_to(ROOT); dest = output / "source_snapshots" / rel
        dest.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, dest)
        cfg["sourceBindings"].append({"path": rel.as_posix(), "sha256": sha(p)})
    # Native engines are imported only after planning/source/resource checks.
    module = importlib.import_module(METHOD)
    from modern_mujoco_body import ModernMujocoBody
    from modern_kinematics import state_rotation, moving_material_transform, moving_hinge_motion, rig_points_in_world
    from scripts.experimental_bounded_sharpy_session import ExperimentalBoundedSharpySession
    from v5_app.actuation import L0Command, constrained_l0
    from v5_app.averaged_mass_properties import coherent_cycle_averaged_mass
    from v5_app.frames import wing_point_to_body
    from v5_app.geometry import planform_area
    from v5_app.load_transfer import reduced_mesh_jacobian, transfer_reduced_loads
    from v5_app.structural import ReferenceMembraneAdapter
    from v5_app.vehicle_properties import vehicle_design
    case, frequency = settings.case, cfg["fixedFrequencyHz"]
    shared_root_mm = cfg["fixedSharedRootMm"]
    cg = np.asarray(fixture["cgOffsetFromRigOriginBodyM"])
    mass = coherent_cycle_averaged_mass(case, .033, cg, .025,
        vehicle_design()["inertiaEstimateBoxDimensionsM"], .001, 256, frequency_hz=frequency)
    started = time.perf_counter()
    def check_budget(stage):
        if time.perf_counter()-started > 600.:
            raise TimeoutError("600s native case ceiling crossed "+stage+"; preserve prefix and refuse full completion.")
    body = ModernMujocoBody(mass_kg=.033, inertia_body_kg_m2=mass["inertiaBodyKgM2"], dt_s=.001,
        gravity_world_mps2=(0., 0., -9.80665), position_world_m=(0., 0., .2),
        quaternion_body_to_world=fixture["initialQuaternionBodyToWorld"])
    cfg.update(massModel=mass, bodyProvenance=body.provenance(), aerodynamicProvenance=module.provenance(),
        pinnedSharpyImage=plan["pinnedSharpyImage"],
        predeclaredPlan={"path": plan_path.relative_to(ROOT).as_posix(), "sha256": sha(plan_path)},
        supportReactionPolicy="Algebraic declared jig reaction; no independent contact solve.")
    write_json(output / "configuration.json", cfg)
    reconstruction = ReferenceMembraneAdapter(21, 9)
    native_states, phase, previous_interval, attempted_interval = {}, 0., None, None
    rows, failure, aero = [], None, None
    beam_cfg = {"dtS": .00025, "numSteps": 1600, "spanM": case.semi_span_m,
        "meanChordM": planform_area(case)/case.semi_span_m, "elements": 10,
        "stiffnessScale": settings.stiffness_scale, "thicknessM": .001}
    def geometry():
        state = body_state(body.state())
        values = []
        for side in ("left", "right"):
            native = native_states[side]
            if not math.isclose(native["timestampS"], state.time_s, abs_tol=1e-10, rel_tol=0):
                raise ValueError("Current native body/SHARPy geometry clocks differ.")
            root = constrained_l0(case, side, L0Command(shared_root_mm, 0.), case.flapping_angle_deg*math.sin(phase))
            delta = np.asarray(native["nodesAM"])[:, 2]-np.asarray(native["referenceNodesAM"])[:, 2]
            shape = reconstruction.solve(case, side, root, phase, None, beam_delta_z_m=tuple(delta),
                membrane_flexibility=settings.membrane_flexibility)
            rig = [[wing_point_to_body(side, point, case.wing_gap_m, .025, case.root_upper_m) for point in row]
                   for row in shape.mesh.points]
            values.append(rig_points_in_world(rig, state, cg))
        return module.MeshFrame(state.time_s, phase, *values, cg_world_m=state.position_world_m)
    def nodal_loads(snapshot, state):
        loads, evidence = {}, {}
        rotation = state_rotation(state)
        for side in ("left", "right"):
            root = constrained_l0(case, side, L0Command(shared_root_mm, 0.), case.flapping_angle_deg*math.sin(phase))
            jac = reduced_mesh_jacobian(case, side, root, phase, 21, 9, len(native_states[side]["nodesAM"]),
                settings.membrane_flexibility, .025)
            world_jac = np.einsum("ab,ijbn->ijan", rotation, jac)
            material = moving_material_transform(case, side, phase, state, cg, .025)
            loads[side], evidence[side] = transfer_reduced_loads(snapshot["wings"][side]["panels"],
                snapshot["meshesWorldM"][side], world_jac, native_states[side]["nodesAM"], material,
                np.asarray(state.position_world_m))
        return loads, evidence
    def motion(side, stage_phase, rate, state):
        return moving_hinge_motion(case, side, stage_phase, rate, 0., state, cg, .025)
    with gzip.open(output / "frames.jsonl.gz", "wt", encoding="utf-8", compresslevel=1) as stream:
        def record(snapshot):
            check_budget("before native callback acceptance")
            step = snapshot["step"]
            if step != len(rows) or not math.isclose(snapshot["timestampS"], body.state()["timeS"], abs_tol=1e-10, rel_tol=0):
                raise ValueError("Accepted native/body recording clocks differ.")
            transport_record.validate_transport_advance(snapshot, 20, 8, .03*reference)
            if not snapshot["numericalDiagnostics"]["linearSolveCompleted"] or snapshot["numericalDiagnostics"]["relativeLinearResidual"] > 1e-10:
                raise ValueError("Native signed-load solve failed its linear backward-error guard.")
            cores = np.asarray(snapshot["boundCoreModel"]["actualBoundInitialCoreArrayM"])
            if cores.shape != (320, 4) or not np.all(cores == .03*reference):
                raise ValueError("Actual1280 all-bound material cores differ.")
            state = body_state(body.state()); rotation = state_rotation(state)
            world, body_cg, body_rig = [], [], []
            for side in ("left", "right"):
                wing = snapshot["wings"][side]
                force, moment = np.asarray(wing["forceWorldN"]), np.asarray(wing["momentAboutCgWorldNm"])
                if not np.isfinite(np.r_[force, moment]).all():
                    raise ValueError("Nonfinite independently resolved native wrench.")
                world.append(np.r_[force, moment]); f, m = force@rotation, moment@rotation
                body_cg.append(np.r_[f, m]); body_rig.append(np.r_[f, m+np.cross(cg, f)])
                rows_wake = wing["wake"]["rows"]
                ages = np.asarray(wing["wake"]["ageS"])
                if not np.allclose(ages, np.repeat(np.arange(1, rows_wake+1)*.001, 20), rtol=0, atol=1e-12):
                    raise ValueError("Native wake age law changed.")
            snapshot.update(supportJigActive=True, released=False, supportedBodyState=body.state(),
                liveStructuralStates=deepcopy(native_states), previousSupportedInterval=previous_interval)
            snapshot["rigidConvergenceDiagnostics"] = {"note": "Live elastic geometry is independent; no rigid mirror guard or output symmetry enforcement."}
            encoded = json.dumps(snapshot, separators=(",", ":"), allow_nan=False)+"\n"
            compact = {"step": step, "nativeTimeS": snapshot["timestampS"], "phaseRad": snapshot["unwrappedPhaseRad"],
                "perWingWorldAboutCgWrench": np.asarray(world).tolist(),
                "perWingBodyAboutCgWrench": np.asarray(body_cg).tolist(),
                "perWingBodyAboutRigOriginWrench": np.asarray(body_rig).tolist(),
                "supportJigActive": True, "released": False,
                "relativeLinearResidual": snapshot["numericalDiagnostics"]["relativeLinearResidual"],
                "maxBeamDeltaZM": max(float(np.max(np.abs(np.asarray(native_states[s]["nodesAM"])[:, 2]-
                    np.asarray(native_states[s]["referenceNodesAM"])[:, 2]))) for s in ("left", "right"))}
            persist_accepted_frame(stream, encoded, compact, rows, check_budget)
            if step % 20 == 0 or step == 400:
                print(json.dumps({"nativeStep": step, "nativeTimeS": snapshot["timestampS"],
                    "supported": True, "elapsedWallS": time.perf_counter()-started,
                    "forceWorldN": snapshot["forceWorldN"], "momentAboutCgWorldNm": snapshot["momentAboutCgWorldNm"]}), flush=True)
        try:
            with ExperimentalBoundedSharpySession() as structural_session:
                state = body_state(body.state())
                native_states = structural_session.request({"command": "initialize", **{s: {**beam_cfg,
                    "initialFrameMotion": motion(s, 0., 2*math.pi*frequency, state)} for s in ("left", "right")}})
                check_budget("after native SHARPy initialization")
                def advance(snapshot):
                    nonlocal native_states, phase, previous_interval, attempted_interval
                    attempted_interval = {}
                    native_states = advance_supported_interval(snapshot, body=body, structural_session=structural_session,
                        make_nodal_loads=nodal_loads, make_motion=motion, frequency_hz=frequency,
                        check_budget=check_budget, receipt=attempted_interval)
                    previous_interval = attempted_interval
                    phase = 2*math.pi*frequency*body.state()["timeS"]
                    return geometry()
                aero = module.ModernExternalPteraStreamingSession(reference_chord_m=cfg["coreReferenceChordM"],
                    wake_marker_velocity_world_mps=MARKER_VELOCITY, dt_s=.001, num_steps=401,
                    max_wake_rows=64, ambient_world_mps=(0., 0., 0.), prescribed_wake=False,
                    diagnostics_stride=20, wake_output_stride=1)
                aero.run(geometry(), advance, record)
                check_budget("after final native return")
            check_budget("after native structural worker cleanup")
        except Exception as exc:
            failure = {"type": type(exc).__name__, "message": str(exc), "attemptedSupportedInterval": attempted_interval,
                "actualBodyStateAtFailure": body.state(),
                "lastActualWakeCommit": getattr(getattr(aero, "solver", None), "last_wake_convection", None)}
    drift = [b["path"] for b in cfg["sourceBindings"] if sha(ROOT/b["path"]) != b["sha256"]]
    result = {"schema": "supported-constant-transport-live-settling-result-1", "configuration": cfg,
        "completedNativeFrames": len(rows), "completedSupportedDurationS": rows[-1]["nativeTimeS"] if rows else 0.,
        "fullSupportedDurationCompleted": failure is None and len(rows) == 401 and not drift,
        "releasedDurationS": 0., "releaseIntervalCount": 0, "frames": rows, **signed_windows(rows, commands),
        "failure": failure, "sourceDriftDuringRun": drift, "elapsedWallS": time.perf_counter()-started,
        "files": {"frames.jsonl.gz": {"sha256": sha(output/"frames.jsonl.gz"), "bytes": (output/"frames.jsonl.gz").stat().st_size}},
        "supportedBodyProvenance": body.provenance(),
        "stableHoverClaim": False, "nativeResponseQualified": False, "settlingQualified": False,
        "interpretation": "Explicit imposed transport/live retained-beam engineering diagnostic. Last-three-cycle loads are measurements, not trim/control/physical-hover qualification."}
    write_json(output/"summary.json", result)
    print(json.dumps({"output": str(output), "completedNativeFrames": len(rows),
        "completedSupportedDurationS": result["completedSupportedDurationS"], "fullSupportedDurationCompleted": result["fullSupportedDurationCompleted"],
        "elapsedWallS": result["elapsedWallS"], "failure": None if failure is None else {k: failure[k] for k in ("type", "message")}}), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("plan"); prepare.add_argument("--output", type=Path, default=PLAN)
    execute = sub.add_parser("run"); execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--plan", type=Path, default=PLAN)
    for p in (prepare, execute):
        p.add_argument("--frequency-hz", type=float)
        p.add_argument("--shared-root-mm", type=float)
        p.add_argument("--pitch-deg", type=float)
        p.add_argument("--cg-x-mm", type=float); p.add_argument("--cg-y-mm", type=float)
    args = parser.parse_args()
    commands = {"frequencyHz": args.frequency_hz, "sharedRootMm": args.shared_root_mm,
        "pitchDeg": args.pitch_deg, "cgXmm": args.cg_x_mm, "cgYmm": args.cg_y_mm}
    if args.command == "plan":
        if args.output.exists():
            raise FileExistsError("Preserve prior prepared plans; use a new path for revisions.")
        write_json(args.output, make_plan(commands))
        print(json.dumps({"path": str(args.output), "sha256": sha(args.output), "preparedOnly": True}))
    else:
        run(args.output, args.plan, commands)


if __name__ == "__main__":
    main()
