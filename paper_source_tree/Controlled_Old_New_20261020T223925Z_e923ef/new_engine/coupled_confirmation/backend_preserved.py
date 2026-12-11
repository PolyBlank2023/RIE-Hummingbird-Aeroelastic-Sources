"""Isolated elastic native-velocity candidate; caller owns admission.

run() neither acquires global leases nor changes runtime cache/resource policy.
The admitted driver supplies those and retains the process until its actual exit.
No native engine is launched by importing this file.
"""
from __future__ import annotations

from copy import deepcopy
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np

HERE = Path(__file__).resolve().parent
ORIGINAL_RUNTIME = Path('D:\\A_paper_revision_RIE\\Simulation_Refinement_20261015\\coupling_refinement\\elastic_velocity_v1')
NUMERICAL_RUNTIME = ORIGINAL_RUNTIME.parent / "v3"
for component in ("structural_interface", "transactional_aero", "coupling_controller"):
    sys.path.insert(0, str(NUMERICAL_RUNTIME / component))
from fixed_rig_interface import (V4, DONOR, FixedWingConfig, FixedRigInterface,
                                 FixedStructuralInterval, GuardedSharpySession, SIDES)
from transactional_aero import TransactionalAero
from implicit_interval import solve_interval, json_ready, POLICY_PATH, POLICY_SHA256
sys.path.insert(0, str(ORIGINAL_RUNTIME))
from elastic_interface import ElasticRigInterface
from elastic_aero import ElasticTransactionalAero


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(json_ready(value), indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _array_fields(state):
    result = {}
    for name, value in state.items():
        if not isinstance(value, (list, tuple, np.ndarray)):
            continue
        array = np.asarray(value)
        if array.dtype.kind in "biufc":
            result[name] = array
    return result


def compare_native_arrays(first, second):
    """All top-level returned numerical arrays, plus exact native step/time."""
    evidence = {}
    equal = True
    for side in SIDES:
        a, b = first[side], second[side]
        clocks = a["step"] == b["step"] and a["timestampS"] == b["timestampS"]
        left, right = _array_fields(a), _array_fields(b)
        same_fields = set(left) == set(right)
        arrays = {}
        for name in sorted(set(left) | set(right)):
            if name not in left or name not in right or left[name].shape != right[name].shape:
                arrays[name] = {"exactlyEqual": False, "maximumAbsoluteDifference": None, "shapeMismatch": True}
                continue
            x, y = left[name], right[name]
            finite = bool(np.isfinite(x).all() and np.isfinite(y).all())
            arrays[name] = {"exactlyEqual": finite and bool(np.array_equal(x, y)),
                           "maximumAbsoluteDifference": float(np.max(np.abs(x-y))) if finite and x.size else (0. if finite else None),
                           "shape": list(x.shape)}
        side_equal = clocks and same_fields and all(v["exactlyEqual"] for v in arrays.values())
        # Include scalar beam identity as well; guard/log metadata is deliberately
        # excluded because its actual capture byte offsets differ between calls.
        same_mass = a.get("massPerLengthKgM") == b.get("massPerLengthKgM")
        evidence[side] = {"nativeClocksExactlyEqual": clocks, "numericArrayFieldsEqual": same_fields,
                          "massPerLengthExactlyEqual": same_mass, "arrays": arrays,
                          "exactlyEqual": side_equal and same_mass}
        equal = equal and side_equal and same_mass
    return {"allReturnedNumericalArraysAndClocksExactlyEqual": equal, "perWing": evidence,
            "comparisonExcludes": "Observation/log metadata only; its capture offsets are different real calls."}


def four_quarter_replay_proof(interval, endpoint_loads):
    """Actual four-quarter repeat from one token, then restore accepted start."""
    proof = {"schema": "native-four-quarter-checkpoint-replay-proof-1",
             "acceptedStartTimeS": interval.timestamp, "acceptedStartNativeStep": interval.native_step,
             "endpointLoadPayload": deepcopy(endpoint_loads), "completed": False,
             "netAcceptedPhysicalIntervals": 0, "nativeConvergenceEstablished": False}
    try:
        first = interval.trial(endpoint_loads)
        proof["firstTrial"] = first
        second = interval.trial(endpoint_loads)
        proof["secondTrial"] = second
        if len(first["structuralSubsteps"]) != 4 or len(second["structuralSubsteps"]) != 4:
            raise ValueError("Checkpoint proof requires all four returned native quarters twice.")
        comparisons = [compare_native_arrays(a["nativeStates"], b["nativeStates"])
                       for a, b in zip(first["structuralSubsteps"], second["structuralSubsteps"])]
        proof["quarterComparisons"] = comparisons
        if not all(c["allReturnedNumericalArraysAndClocksExactlyEqual"] for c in comparisons):
            raise ValueError("Actual four-quarter checkpoint replay differs.")
        restored = interval.session.request({"command": "restore"})
        proof["restoredAcceptedStartNativeStates"] = restored
        interval.interface.validate_states(restored, interval.timestamp, interval.native_step)
        proof["acceptedStartRestoreComparison"] = compare_native_arrays(interval.accepted_states, restored)
        if not proof["acceptedStartRestoreComparison"]["allReturnedNumericalArraysAndClocksExactlyEqual"]:
            raise ValueError("Final checkpoint proof restore differs from accepted start state.")
        proof["completed"] = True
        return proof
    except Exception as exc:
        proof["failedTrial"] = interval.last_trial
        proof["failure"] = {"type": type(exc).__name__, "message": str(exc)}
        interval.failed = True
        if hasattr(interval.session, "failed"):
            interval.session.failed = True
        error = RuntimeError("Four-quarter native replay proof failed: " + str(exc))
        error.evidence = json_ready(proof)
        raise error from exc


def _owned_container_absence(name):
    if not name.startswith("v5-coupling-guard-"):
        raise ValueError("Only this fresh owned guard worker may be queried.")
    command = ["docker", "inspect", "--format", "{{json .State}}", name]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=20,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    lower = result.stderr.lower()
    absent = result.returncode == 1 and any(prefix + name in lower for prefix in ("no such object: ", "no such container: "))
    return {"command": command, "exitCode": result.returncode, "stdout": result.stdout,
            "stderr": result.stderr, "confirmedAbsent": absent}


def source_bindings(policy_path):
    files = sorted(ORIGINAL_RUNTIME.glob("*.py")) + [Path(__file__), HERE / "copy_provenance.json", Path(policy_path), V4 / "branch_manifest.json",
        DONOR / "snapshot_manifest.json", V4 / "03_cases/configs/bdf2_time_320_12cycles_bounded.json"]
    for component in ("transactional_aero", "structural_interface", "coupling_controller"):
        files.extend(sorted((NUMERICAL_RUNTIME / component).glob("*.py")))
    files.extend([NUMERICAL_RUNTIME / "coupled_backend.py", ORIGINAL_RUNTIME / "source_copy_receipt.json",
                  ORIGINAL_RUNTIME.parent / "family_ops_v1/coupled_backend_ops.py"])
    files.extend(sorted((ORIGINAL_RUNTIME.parent / "v1/structure_component").glob("*.py")))
    return {str(p): {"sha256": sha(p), "bytes": p.stat().st_size} for p in files}


def _wrench(raw, side=None):
    value = raw if side is None else raw["wings"][side]
    result = np.r_[value["forceWorldN"], value["momentAboutCgWorldNm"]]
    if result.shape != (6,) or not np.isfinite(result).all():
        raise ValueError("Actual native signed six-load vector is invalid.")
    return result


def operational_wall_budget(original_budget_s, override_s):
    """A host scheduling limit, independent of physical/numerical acceptance."""
    value = original_budget_s if override_s is None else override_s
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError("Operational wall budget must be an explicit finite positive number of seconds.")
    return float(value)


GENERATED_OUTPUT_RELATIVE_PATHS = (
    "raw_outputs/accepted_frames.jsonl.gz", "raw_outputs/all_trial_evidence.jsonl.gz",
    "native_diagnostics/initialization_native_fd_capture.log",
    "native_diagnostics/left_native_fd_capture.log", "native_diagnostics/right_native_fd_capture.log",
    "native_diagnostics/last_request.json", "native_diagnostics/failure_999999999.json",
    "four_quarter_checkpoint_replay_000320_FAILED.json", "initial_native_states.json",
    "source_change_failure.json", "worker_ownership.json", "run_manifest.json", "failure.json",
    "accepted_quarters.csv", "endpoint_replay_999999.json")


MOTION_FIELDS = [s + "_" + v for s in SIDES for v in
                 ("tip_z_m", "tip_velocity_z_mps", "tip_acceleration_z_mps2")]
QUARTER_FIELDS = ["native_step", "time_s", *MOTION_FIELDS]


def native_tip_values(native):
    """Actual signed nodal arrays, with no differentiation or envelope proxy."""
    values = []
    for side in SIDES:
        state = native[side]
        z = np.asarray(state["nodesAM"], dtype=float) - np.asarray(state["referenceNodesAM"], dtype=float)
        velocity = np.asarray(state["velocityAMps"], dtype=float)
        acceleration = np.asarray(state["accelerationAMps2"], dtype=float)
        if z.ndim != 2 or z.shape[1] != 3 or velocity.shape != z.shape or acceleration.shape != z.shape:
            raise ValueError("Actual native nodal Z/velocity/acceleration topology changed.")
        row = [float(z[-1, 2]), float(velocity[-1, 2]), float(acceleration[-1, 2])]
        if not np.isfinite(row).all():
            raise ValueError("Actual signed native tip telemetry is nonfinite.")
        values.extend(row)
    return values


def validate_generated_output_paths(output):
    """Project-only host path guard; does not change any native calculation."""
    paths = [Path(output)/relative for relative in GENERATED_OUTPUT_RELATIVE_PATHS]
    longest = max(len(str(path.resolve())) for path in paths)
    if longest > 240:
        raise ValueError("Generated host output path exceeds 240 characters; use a fresh short folder label.")
    return longest


def run(output, steps_per_cycle=320, cycles=12, interval_limit=None, policy_path=POLICY_PATH,
        wall_budget_s=None, config_overrides=None, owner_guard=None):
    """Execute admitted same-time research/prefix; no native success fabrication."""
    if not callable(owner_guard):
        raise ValueError("Fresh explicit parent ownership/resource guard required.")
    owner_guard("before-coupled-config")
    config_overrides = {} if config_overrides is None else dict(config_overrides)
    if set(config_overrides) - {"quaternion_body_to_world"}:
        raise ValueError("Only explicit fixture quaternion override admitted.")
    policy_path = Path(policy_path).resolve()
    if sha(policy_path) != POLICY_SHA256 or sha(POLICY_PATH) != POLICY_SHA256:
        raise ValueError("Only the source-bound unchanged prospective numerical coupling policy is admitted.")
    if type(steps_per_cycle) is not int or steps_per_cycle < 4 or type(cycles) is not int or cycles < 1:
        raise ValueError("Positive integer cycles and integration intervals per cycle required.")
    config_path = V4 / "03_cases/configs/bdf2_time_320_12cycles_bounded.json"
    inputs = json.loads(config_path.read_text(encoding="utf-8-sig"))
    inputs.update(steps_per_cycle=steps_per_cycle, cycle_count=cycles)
    inputs.update(config_overrides)
    cfg = FixedWingConfig.from_dict(inputs)
    resolved = cfg.resolved()
    effective_wall_budget_s = operational_wall_budget(cfg.wall_budget_s, wall_budget_s)
    full_intervals = resolved["num_intervals"]
    count = full_intervals if interval_limit is None else interval_limit
    if type(count) is not int or not 1 <= count <= full_intervals:
        raise ValueError("Explicit prefix interval count must be within the requested full research horizon.")
    prefix = interval_limit is not None and count < full_intervals
    output = Path(output).resolve()
    if not output.is_relative_to(HERE):
        raise ValueError("Independent coupling outputs must stay within this runtime directory on D:.")
    validate_generated_output_paths(output)
    output.mkdir(parents=True, exist_ok=False)
    (output / "raw_outputs").mkdir()
    bindings = source_bindings(policy_path)
    started = time.perf_counter()
    manifest = {"schema": "native-elastic-velocity-coupled-v1", "status": "initializing",
        "startedUtc": utc(), "sourceBindings": bindings, "resolvedConfig": resolved,
        "numericalCouplingPolicyPath": str(policy_path), "numericalCouplingPolicySha256": POLICY_SHA256,
        "requestedFullResearchIntervals": full_intervals, "requestedExecutedIntervals": count,
        "requestedFullResearchDurationS": full_intervals * resolved["resolved_native_dt_s"],
        "requestedExecutedDurationS": count * resolved["resolved_native_dt_s"],
        "explicitLimitedPrefix": prefix, "scope": "limited native implementation prefix" if prefix else "full requested coupled native research horizon",
        "fourQuarterCheckpointReplayIndicesRequested": [i for i in (0, 320) if i < count],
        "elasticRateReplayEndpointsRequested": [i for i in (1, 2, 1280, 1281) if i <= count],
        "forceAuthority": "native dimensional per-wing panel loads from joint interacting UVLM; six signed components retained",
        "coupling": "same-time endpoint trials; four actual native structural quarters with linearly interpolated generalized endpoint loads",
        "acceptedWakeExportStride": 20, "trialWakeGeometryExport": False,
        "internalNativeWakeRowLimit": resolved["max_wake_rows"],
        "physicalModelParametersChanged": bool(config_overrides), "explicitConfigOverrides": config_overrides,
        "preservedOriginalBackend": str(ORIGINAL_RUNTIME / "coupled_backend_elastic.py"),
        "controlledConfirmationScope": "Coarse four-cycle newly coupled confirmation; no old-source reproduction, convergence or physical qualification.",
        "nativePositiveStructuralConvergenceFlagAvailable": False,
        "endpointClockPolicy": "integer native quarter-step times native structural dt; committed map uses actual recorded timestamp",
        "priorV2NativeEquivalenceInherited": False,
        "candidate": "elastic-only nodal native-velocity correction; prescribed-point and Gamma BDF2 retained",
        "motionEvidence": "Actual immutable frame.motion_evidence() recorded before every aerodynamic trial and at accepted endpoints",
        "signedTipTelemetry": {"endpointCsv": "history.csv", "acceptedNativeQuarterCsv": "accepted_quarters.csv",
            "quarterColumns": QUARTER_FIELDS, "quarterRowsPolicy": "cold native state 0 once; four final accepted structural trial quarters once per accepted endpoint",
            "basis": "Actual nodesAM-referenceNodesAM, velocityAMps and accelerationAMps2 at last native node"},
        "numericalRuntimeRoot": str(NUMERICAL_RUNTIME),
        "originalConfigurationWallBudgetS": cfg.wall_budget_s,
        "effectiveOperationalWallBudgetS": effective_wall_budget_s,
        "operationalWallBudgetOverrideS": wall_budget_s,
        "operationalOverrideScope": "Elapsed host wall-time abort guard only; physical model, native numerical kernels and numerical acceptance policy unchanged",
        "nativeConvergenceEstablished": False, "physicalValidationEstablished": False,
        "fullCoupledSecondOrderEstablished": False, "PI_CFRPMembraneQualified": False,
        "globalOwnershipAndResourceAdmission": "external retained driver responsibility"}
    write(output / "run_manifest.json", manifest)
    write(output / "case.json", inputs)
    write(output / "resolved_config.json", resolved)
    interface = None
    session = aero = interval = None
    accepted_states = Qstart = raw = last_result = None
    failure = None
    recorded = native_accepted_intervals = trial_events = quarter_recorded = 0
    probe_indices = []
    rate_probe_indices = []
    iteration_counts = []
    ownership = None

    def budget(stage):
        owner_guard(stage)
        if time.perf_counter() - started > effective_wall_budget_s:
            raise TimeoutError("Coupled experiment wall guard exceeded " + stage)

    try:
        interface = ElasticRigInterface(cfg, resolved)
        with gzip.open(output / "raw_outputs/accepted_frames.jsonl.gz", "wt", encoding="utf-8", compresslevel=1) as accepted_stream, \
             gzip.open(output / "raw_outputs/all_trial_evidence.jsonl.gz", "wt", encoding="utf-8", compresslevel=1) as trial_stream, \
             (output / "history.csv").open("w", newline="", encoding="utf-8") as csv_stream, \
             (output / "accepted_quarters.csv").open("w", newline="", encoding="utf-8") as quarter_stream:
            writer = csv.writer(csv_stream)
            fields = ["step", "time_s", "phase_rad", "Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm"]
            fields += [s + "_" + v for s in SIDES for v in ("Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm", "max_beam_z_m", "max_acceleration_mps2")]
            fields += ["coupling_iterations", "linear_backward_error"]
            fields += MOTION_FIELDS
            writer.writerow(fields)
            quarter_writer = csv.writer(quarter_stream)
            quarter_writer.writerow(QUARTER_FIELDS)

            def record_quarter(native):
                nonlocal quarter_recorded
                expected_time = quarter_recorded * (interface.dt/4)
                interface.validate_states(native, expected_time, quarter_recorded)
                quarter_writer.writerow([quarter_recorded, expected_time, *native_tip_values(native)])
                quarter_stream.flush()
                quarter_recorded += 1

            def record(raw_record, native, transfer, iterations, diagnostics):
                nonlocal recorded
                budget("before accepted frame recording")
                expected_time = (4*recorded) * (interface.dt/4)
                if raw_record["step"] != recorded or not math.isclose(raw_record["timestampS"], expected_time, rel_tol=0., abs_tol=1e-10):
                    raise ValueError("Accepted raw recording clock skipped/repeated a native physical frame.")
                if not raw_record.get("endpointTransaction", {}).get("accepted"):
                    raise ValueError("Only committed native aerodynamic snapshots may be recorded as accepted.")
                interface.validate_states(native, expected_time, 4*recorded)
                body = {**raw_record, "liveStructuralStates": deepcopy(native), "loadTransfer": deepcopy(transfer),
                    "elasticMotionInput": interface.frame_at(raw_record["timestampS"], native).motion_evidence(),
                    "sameTimeCoupling": deepcopy(diagnostics), "sameTimeCouplingIterations": iterations,
                    "nativeConvergenceEstablished": False, "vehicleFixed": True,
                    "wakeExportPolicy": {"stride": 20, "internalRowsRetained": resolved["max_wake_rows"],
                                         "trialExportsWakeGeometry": False}}
                accepted_stream.write(json.dumps(json_ready(body), separators=(",", ":"), allow_nan=False) + "\n")
                accepted_stream.flush()
                values = [recorded, raw_record["timestampS"], raw_record["unwrappedPhaseRad"], *_wrench(raw_record)]
                for side in SIDES:
                    native_side = native[side]
                    beam_z = np.asarray(native_side["nodesAM"])[:, 2] - np.asarray(native_side["referenceNodesAM"])[:, 2]
                    acceleration = np.asarray(native_side["accelerationAMps2"])
                    values.extend([*_wrench(raw_record, side), float(np.max(np.abs(beam_z))), float(np.max(np.abs(acceleration)))])
                values.extend([iterations, raw_record["numericalDiagnostics"]["relativeLinearResidual"]])
                values.extend(native_tip_values(native))
                writer.writerow(values)
                csv_stream.flush()
                recorded += 1

            with GuardedSharpySession(output / "native_diagnostics") as session:
                write(output / "worker_ownership.json", {"containerName": session.name, "dockerClientPid": session.process.pid,
                    "createdByThisFreshBackend": True, "status": "running", "nativeClosed": False})
                initialize = interface.initialize_request(count)
                write(output / "initialize_request.json", initialize)
                accepted_states = session.request(initialize)
                interface.validate_states(accepted_states, 0., 0)
                write(output / "initial_native_states.json", accepted_states)
                aero = ElasticTransactionalAero(reference_chord_m={s: interface.reference_chord_m for s in SIDES},
                    wake_marker_velocity_world_mps=cfg.wake_marker_velocity_world_mps, dt_s=interface.dt,
                    num_steps=count+1, max_wake_rows=resolved["max_wake_rows"],
                    ambient_world_mps=cfg.physical_ambient_world_mps,
                    diagnostics_stride=cfg.diagnostics_stride, include_wake=False)
                raw = aero.initialize(interface.frame_at(0., accepted_states))
                Qstart, initial_transfer = interface.loads_from_raw(raw, accepted_states, 0.)
                record(raw, accepted_states, initial_transfer, 0, {"coldStart": True, "physicalIntervalAdvanced": False})
                record_quarter(accepted_states)
                for index in range(count):
                    budget("before new physical interval")
                    timestamp = (4*index) * (interface.dt/4)
                    interval = FixedStructuralInterval(interface, session, timestamp, accepted_states, Qstart)
                    if index in (0, 320):
                        try:
                            proof = four_quarter_replay_proof(interval, Qstart)
                        except Exception as exc:
                            write(output / ("four_quarter_checkpoint_replay_%06d_FAILED.json" % index), getattr(exc, "evidence", {}))
                            raise
                        write(output / ("four_quarter_checkpoint_replay_%06d.json" % index), proof)
                        probe_indices.append(index)

                    def on_trial(event):
                        nonlocal trial_events
                        budget("during endpoint trial evidence")
                        evidence = {"physicalIntervalIndex": index, **event}
                        if event.get("stage") == "structural_trial_returned":
                            evidence["elasticMotionInput"] = interval.last_trial["frame"].motion_evidence()
                        trial_stream.write(json.dumps(json_ready(evidence), separators=(",", ":"), allow_nan=False) + "\n")
                        trial_stream.flush()
                        trial_events += 1

                    aero.include_wake = False
                    last_result = solve_interval(interval, aero, interface, accepted_states, Qstart, on_trial=on_trial)
                    if not last_result["diagnostics"].get("converged"):
                        raise ValueError("Controller returned an endpoint without its prospective coupling residual gates.")
                    next_states = last_result["nativeStates"]
                    interface.validate_states(next_states, ((index+1)*4)*(interface.dt/4), (index+1)*4)
                    if index+1 in (1, 2, 1280, 1281):
                        replay = aero.pending_replay_proof(last_result["finalTrial"]["frame"])
                        write(output / ("endpoint_replay_%06d.json" % (index+1)), replay)
                        if replay.get("passed") is not True:
                            raise ValueError("Same-time elastic-rate A/B/A replay proof failed before acceptance.")
                        rate_probe_indices.append(index+1)
                    # Export geometry sparsely; all native wake rows remain active
                    # in every trial. accept does not rerun aerodynamic kernels.
                    aero.include_wake = ((index+1) % 20 == 0)
                    committed = aero.accept()
                    native_accepted_intervals += 1
                    aero.include_wake = False
                    for side in SIDES:
                        if not np.array_equal(_wrench(last_result["raw"], side), _wrench(committed, side)):
                            raise ValueError("Aerodynamic commit changed the native signed endpoint load.")
                    mapped, transfer = interface.loads_from_raw(committed, next_states, committed["timestampS"])
                    if any(not np.array_equal(mapped[s], last_result["Qnew"][s]) for s in SIDES):
                        raise ValueError("Aerodynamic commit changed native generalized endpoint loads.")
                    accepted_states, Qstart, raw = next_states, last_result["Qnew"], committed
                    iteration_counts.append(last_result["iterations"])
                    record(raw, accepted_states, transfer, last_result["iterations"], last_result["diagnostics"])
                    for quarter in last_result["finalTrial"]["structuralSubsteps"]:
                        record_quarter(quarter["nativeStates"])
                    if (index+1) % 20 == 0 or index+1 == count:
                        print(json.dumps({"component": "same_time_coupled", "acceptedIntervals": index+1,
                            "requestedExecutedIntervals": count, "timeS": (index+1)*interface.dt,
                            "lastCouplingIterations": last_result["iterations"],
                            "forceWorldN": committed["forceWorldN"], "elapsedWallS": time.perf_counter()-started}), flush=True)
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(),
            "attachedFailureEvidence": getattr(exc, "evidence", None),
            "lastAttemptedStructuralInterval": None if interval is None else interval.last_trial,
            "lastControllerResult": last_result, "lastAcceptedNativeStates": accepted_states,
            "lastAcceptedGeneralizedLoads": Qstart,
            "aerodynamicTransactionDiagnostics": None if aero is None else aero.diagnostics()}
        write(output / "failure.json", failure)
        if aero is not None and aero.state != "aborted":
            aero.abort()
    finally:
        # The nested native context closes before any ownership receipt is saved.
        if session is not None:
            ownership = {"containerName": session.name, "dockerClientPid": session.process.pid,
                "createdByThisFreshBackend": True, "status": "after_owned_context_close",
                "actualDockerClientExitCode": session.process.poll(), "nativeClosed": session.process.poll() is not None}
            try:
                ownership["ownedContainerFinalCheck"] = _owned_container_absence(session.name)
            except Exception as exc:
                ownership["ownedContainerFinalCheck"] = {"confirmedAbsent": False, "error": str(exc)}
            write(output / "worker_ownership.json", ownership)

    changed = [path for path, binding in bindings.items() if not Path(path).exists() or sha(path) != binding["sha256"]]
    if changed:
        failure = {"type": "SourceChangedDuringExecution", "message": "Admitted source changed while run was active.",
                   "paths": changed, "priorFailure": failure}
        write(output / "source_change_failure.json", failure)
    closed = bool(ownership and ownership["nativeClosed"] and ownership["actualDockerClientExitCode"] == 0
                  and ownership["ownedContainerFinalCheck"]["confirmedAbsent"])
    completed = (failure is None and native_accepted_intervals == count and recorded == count+1
                 and quarter_recorded == 4*count+1 and closed)
    diagnostics = None if aero is None else aero.diagnostics()
    metrics = {"acceptedPhysicalIntervals": native_accepted_intervals, "acceptedRecordedFrames": recorded,
        "acceptedRecordedNativeQuarterRows": quarter_recorded,
        "requestedExecutedIntervals": count, "requestedFullResearchIntervals": full_intervals,
        "acceptedDurationS": native_accepted_intervals * resolved["resolved_native_dt_s"],
        "explicitLimitedPrefix": prefix, "completeRequestedExecutedHorizon": completed,
        "completeFullResearchHorizon": completed and not prefix,
        "successfulFourQuarterReplayProbeIndices": probe_indices, "trialEvidenceEvents": trial_events,
        "successfulElasticRateReplayEndpoints": rate_probe_indices,
        "acceptedEndpointCouplingIterations": iteration_counts,
        "maximumAcceptedEndpointCouplingIterations": max(iteration_counts) if iteration_counts else None,
        "nativeConvergenceEstablished": False, "temporalRefinementEstablished": False,
        "nativeFSIStabilityEstablished": False, "physicalValidationEstablished": False,
        "aerodynamicTransactionDiagnostics": diagnostics}
    write(output / "metrics.json", metrics)
    manifest.update(status="completed" if completed else "failed", endedUtc=utc(),
        elapsedWallS=time.perf_counter()-started, metrics=metrics, failure=failure, workerOwnership=ownership)
    manifest["outputs"] = {p.relative_to(output).as_posix(): {"sha256": sha(p), "bytes": p.stat().st_size}
        for p in output.rglob("*") if p.is_file() and p.name != "run_manifest.json"}
    write(output / "run_manifest.json", manifest)
    return {"status": manifest["status"], "output": str(output), **metrics, "failure": failure}
