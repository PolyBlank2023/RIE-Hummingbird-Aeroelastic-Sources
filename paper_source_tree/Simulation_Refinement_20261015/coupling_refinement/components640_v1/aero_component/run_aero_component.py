"""True aerodynamic-only component isolation, exact private BDF2 v4 source.

No native engine is imported at module import. The serial suite owns resource
admission and fresh D: cache/temp variables before calling run(). No SHARPy
worker is created. The sole physics ablation is zero live beam-Z feedback;
prescribed flap, feathering, camber and the paired all-ring aerodynamic solve stay.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import datetime, timezone
import gzip
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
FROZEN = Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision')
DONOR = FROZEN / '01_sources/donor_native'
PTERA = DONOR / 'experiments/ptera_mujoco'
PORT = FROZEN / '02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native'
CASE = FROZEN / '03_cases/configs/bdf2_time_320_12cycles_bounded.json'
BRANCH_SHA = '41243d6acf2ad36a1dcf907a54e9efe5d5930008eb10187ad86d921e09bdf017'
NATIVE_PYTHON = Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def source_bindings():
    """Read-only frozen runtime verification, without importing any native code."""
    manifest_path = FROZEN / 'branch_manifest.json'
    if sha(manifest_path) != BRANCH_SHA:
        raise ValueError('Frozen v4 branch manifest changed.')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    paths = [manifest_path, CASE, HERE / 'run_aero_component.py',
             EXPERIMENT.parent / 'v3/structural_interface/fixed_rig_interface.py',
             EXPERIMENT.parent / 'family_ops_v1/coupled_backend_ops.py']
    for relative, expected in manifest['runtimeSourceBindings'].items():
        path = (FROZEN / relative).resolve()
        if not path.is_relative_to(FROZEN) or sha(path) != expected['sha256']:
            raise ValueError('Frozen runtime source changed: ' + relative)
        paths.append(path)
    snapshot = json.loads((DONOR / 'snapshot_manifest.json').read_text(encoding='utf-8-sig'))
    # Match the original backend: every declared copied donor source is checked.
    for row in snapshot['rows']:
        path = (DONOR / row['path']).resolve()
        if not path.is_relative_to(DONOR) or sha(path) != row['sha256']:
            raise ValueError('Frozen donor snapshot changed: ' + row['path'])
    return {'branchManifestSha256': BRANCH_SHA,
            'donorSnapshotSha256': sha(DONOR / 'snapshot_manifest.json'),
            'allDonorSnapshotRowsVerified': len(snapshot['rows']),
            'files': {str(p): {'sha256': sha(p), 'bytes': p.stat().st_size} for p in dict.fromkeys(paths)}}


def setup_paths():
    sys.dont_write_bytecode = True
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    sys.path[:0] = [str(DONOR), str(PTERA), str(PORT)]


def resolved_configuration(steps_per_cycle=640, cycles=12):
    """The frozen schema validates inputs; only named ablation/time fields differ."""
    setup_paths()
    from configuration import FixedWingConfig
    if Path(sys.modules['configuration'].__file__).resolve() != PORT / 'configuration.py':
        raise ValueError('Configuration import escaped frozen port.')
    values = json.loads(CASE.read_text(encoding='utf-8-sig'))
    values.update(steps_per_cycle=steps_per_cycle, cycle_count=cycles,
                  geometry_branch='prescribed_rigid_comparison')
    config = FixedWingConfig.from_dict(values)
    return config, config.resolved()


def verify_runtime_environment():
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise ValueError('Use the retained native Python, not a copied virtual environment.')
    paths = {}
    for name in ('NUMBA_CACHE_DIR', 'TEMP', 'TMP'):
        value = os.environ.get(name)
        if not value:
            raise ValueError('Serial suite must declare fresh short D: ' + name)
        path = Path(value).resolve()
        if path.drive.lower() != 'd:' or not path.is_dir():
            raise ValueError('Runtime cache/temp must be existing D: directories: ' + name)
        paths[name] = str(path)
    return paths


def imported_sources():
    """Bind actual aero/geometry imports; structural adapter is geometry-only."""
    required = {'pterasoftware.unsteady_ring_vortex_lattice_method',
                'native_bounded_transport_runtime_20261003',
                'modern_external_finite_core_prescribed_transport',
                'v5_app.geometry', 'v5_app.frames', 'v5_app.structural', 'fixed_kinematics'}
    if required - set(sys.modules):
        raise ValueError('Actual private imports missing: ' + str(sorted(required - set(sys.modules))))
    forbidden = [name for name in sys.modules if name == 'sharpy' or name.startswith('sharpy.')
                 or name.endswith('experimental_bounded_sharpy_session')
                 or name == 'v5_app.sharpy_bridge']
    if forbidden:
        raise ValueError('Aero-only component imported forbidden structural transport: ' + str(forbidden))
    records = {}
    for name, module in list(sys.modules.items()):
        controlled = (name == 'pterasoftware' or name.startswith('pterasoftware.')
                      or name == 'v5_app' or name.startswith('v5_app.')
                      or name.startswith('modern_external_') or name.startswith('native_bounded_transport_')
                      or name in ('fixed_kinematics', 'configuration'))
        if controlled and getattr(module, '__file__', None):
            path = Path(module.__file__).resolve()
            if not (path.is_relative_to(DONOR) or path.is_relative_to(PORT)):
                raise ValueError('Actual import escaped frozen source: ' + name)
            records[name] = {'path': str(path), 'sha256': sha(path)}
    return {'files': records, 'noSharpyImportsObserved': True,
            'note': 'v5_app.structural supplies only the exact deterministic ReferenceMembraneAdapter geometry; no SHARPy adapter or worker is used.'}


def make_geometry(config, resolved, adapter):
    """Exact frozen geometry equation with a zero beam-Z feedback vector."""
    import numpy as np
    from v5_app import geometry as material_geometry
    from v5_app.actuation import L0Command, constrained_l0
    from v5_app.frames import wing_point_to_body
    from v5_app.structural import ReferenceMembraneAdapter
    from fixed_kinematics import (FixedRigState, rig_points_in_world, state_rotation,
                                  moving_material_transform, moving_hinge_motion)
    from v5_app.load_transfer import reduced_mesh_jacobian, transfer_reduced_loads
    dat = Path(resolved['case_dat'])
    material_geometry.FIXTURE_ROOT = dat.parent.parent
    case = replace(material_geometry.load_v2_case(dat.parent.name),
                   flapping_rate_hz=config.frequency_hz,
                   flapping_angle_deg=config.flap_amplitude_deg,
                   twist_angle_deg=config.twist_amplitude_deg,
                   twist_phase_deg=config.twist_phase_deg)
    reference = material_geometry.planform_area(case) / case.semi_span_m
    reconstruction = ReferenceMembraneAdapter(config.span_panels + 1, config.chord_panels + 1)
    cg = np.asarray(config.rig_origin_to_reference_body_m)
    zero_beam = (0.,) * (2 * config.beam_elements + 1)
    reference_nodes_a = np.zeros((len(zero_beam), 3))
    reference_nodes_a[:, 1] = np.linspace(0, case.semi_span_m, len(zero_beam))
    dt = resolved['resolved_native_dt_s']
    phase_rate = 2 * math.pi * config.frequency_hz

    def geometry(step, timestamp_s=None):
        # Match V3/OPS's integer native-quarter clock, never accumulated t+dt.
        timestamp = (4 * step) * (dt / 4)
        if timestamp_s is not None and timestamp_s != timestamp:
            raise ValueError('Prescribed endpoint must use the canonical native-quarter clock.')
        phase = phase_rate * timestamp
        rig = FixedRigState(timestamp, tuple(config.position_world_m), tuple(config.quaternion_body_to_world))
        meshes = []
        for side in ('left', 'right'):
            root = constrained_l0(case, side, L0Command(config.shared_root_x_mm, config.shared_root_y_mm),
                                  case.flapping_angle_deg * math.sin(phase))
            if root.command_scale != 1.:
                raise ValueError('Root command would be silently clipped.')
            shape = reconstruction.solve(case, side, root, phase, None,
                                         beam_delta_z_m=zero_beam,
                                         membrane_flexibility=config.membrane_flexibility)
            points = [[wing_point_to_body(side, p, case.wing_gap_m, config.rig_mount_height_m,
                                          case.root_upper_m) for p in row] for row in shape.mesh.points]
            meshes.append(rig_points_in_world(points, rig, cg))
        return adapter.MeshFrame(timestamp, phase, *meshes, cg_world_m=tuple(rig.position_world_m))
    def frame_motion(side, phase, rig):
        return moving_hinge_motion(case, side, phase, phase_rate, 0., rig, cg,
                                   config.rig_mount_height_m, config.gravity_mps2)

    beam = {'dtS': dt / 4, 'numSteps': resolved['num_intervals'] * 4,
            'spanM': case.semi_span_m, 'meanChordM': reference,
            'elements': config.beam_elements, 'stiffnessScale': config.stiffness_scale,
            'thicknessM': config.effective_beam_thickness_m}
    initial_rig = FixedRigState(0., tuple(config.position_world_m), tuple(config.quaternion_body_to_world))
    drive_metadata = {'schema': 'prescribed-native-aero-structural-drive640-v1',
                      'initializeRequest': {'command': 'initialize', **{
                          side: {**beam, 'initialFrameMotion': frame_motion(side, 0., initial_rig)}
                          for side in ('left', 'right')}},
                      'referenceNodesAM': reference_nodes_a.tolist(),
                      'referenceNodeDefinition': 'Exact worker generation: zero (2*elements+1,3), node[:,1]=linspace(0,spanM,nodes). No worker was started.',
                      'structuralSubsteps': 4, 'intervalDtS': dt,
                      'requestedIntervals': resolved['num_intervals'],
                      'stepsPerCycle': config.steps_per_cycle, 'frequencyHz': config.frequency_hz,
                      'aeroSampleRateHz': 1 / dt, 'aeroNyquistHz': .5 / dt,
                      'structuralSampleRateHz': 4 / dt,
                      'endpointClockPolicy': '(4*n)*(h/4); quarter (4*n+j)*(h/4)',
                      'endpointLoadPolicy': 'Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint; four native h/4 advances',
                      'initialLoadConvention': 'Q_0 is the mapped actual native cold-start aerodynamic frame 0; no zero-load replacement',
                      'matchedIntervalSource': str(EXPERIMENT.parent / 'v3/structural_interface/fixed_rig_interface.py'),
                      'matchedIntervalSourceSha256': sha(EXPERIMENT.parent / 'v3/structural_interface/fixed_rig_interface.py'),
                      'gravityTreatment': 'Unchanged analytic moving_hinge_motion includes transformed gravity; native worker must keep gravity_on=False.',
                      'loadTreatment': 'Exact native panels -> unchanged nonzero geometry-Jacobian transpose -> beam A-frame retained Z. Zero live elastic feedback does not zero Jacobian.',
                      'liveStructureIntegratedDuringAero': False}

    def endpoint_drive(raw):
        step = raw['step']
        if not 0 <= step <= resolved['num_intervals']:
            raise ValueError('Aerodynamic endpoint lies outside the requested drive horizon.')
        timestamp, phase = raw['timestampS'], raw['unwrappedPhaseRad']
        if timestamp != (4 * step) * (dt / 4) or phase != phase_rate * timestamp:
            raise ValueError('Generalized endpoint loads require the canonical recorded endpoint clock.')
        rig = FixedRigState(timestamp, tuple(config.position_world_m), tuple(config.quaternion_body_to_world))
        rotation = state_rotation(rig)
        loads = {}
        evidence = {}
        for side in ('left', 'right'):
            root = constrained_l0(case, side, L0Command(config.shared_root_x_mm, config.shared_root_y_mm),
                                  case.flapping_angle_deg * math.sin(phase))
            jac = reduced_mesh_jacobian(case, side, root, phase,
                                        config.span_panels + 1, config.chord_panels + 1,
                                        len(reference_nodes_a), config.membrane_flexibility,
                                        config.rig_mount_height_m)
            world_jac = np.einsum('ab,ijbn->ijan', rotation, jac)
            transform = moving_material_transform(case, side, phase, rig, cg, config.rig_mount_height_m)
            loads[side], evidence[side] = transfer_reduced_loads(
                raw['wings'][side]['panels'], raw['meshesWorldM'][side], world_jac,
                reference_nodes_a, transform, np.asarray(rig.position_world_m))
            evidence[side]['maxAbsNonzeroGeometryJacobian'] = float(np.max(np.abs(jac)))
            if evidence[side]['maxAbsNonzeroGeometryJacobian'] <= 0.:
                raise ValueError('Structural replay drive must retain the physical geometry Jacobian.')
        return {'sourceNativeStep': step, 'timestampS': timestamp, 'phaseRad': phase,
                'generalizedLoadsA': {side: loads[side].tolist() for side in ('left', 'right')},
                'loadTransfer': evidence,
                'independentNativePerWingSourceWrench': {
                    side: [*raw['wings'][side]['forceWorldN'], *raw['wings'][side]['momentAboutCgWorldNm']]
                    for side in ('left', 'right')}}

    def structural_drive(start, endpoint):
        step = start['sourceNativeStep']
        if endpoint['sourceNativeStep'] != step + 1:
            raise ValueError('A structural ramp requires consecutive fresh native endpoints.')
        quarters = []
        for j in range(1, 5):
            timestamp = (4 * step + j) * (dt / 4)
            quarter_rig = FixedRigState(timestamp, tuple(config.position_world_m), tuple(config.quaternion_body_to_world))
            quarter_phase = phase_rate * timestamp
            fraction = j / 4
            loads = {side: (1-fraction)*np.asarray(start['generalizedLoadsA'][side])
                     + fraction*np.asarray(endpoint['generalizedLoadsA'][side]) for side in ('left', 'right')}
            payload = {'command': 'advance', **{
                side: {'loadsA': loads[side].tolist(), **frame_motion(side, quarter_phase, quarter_rig)}
                for side in ('left', 'right')}}
            quarters.append({'index': j, 'timestampS': timestamp, 'loadFraction': fraction, 'request': payload})
        return {'sourceNativeStep': step, 'sourceEndpointNativeStep': step + 1,
                'intervalStartS': start['timestampS'], 'intervalEndS': endpoint['timestampS'],
                'startEndpoint': start, 'endEndpoint': endpoint, 'structuralSubsteps': quarters,
                'endpointLoadPolicy': drive_metadata['endpointLoadPolicy'],
                'structuralEngineLaunched': False}

    return geometry, reference, drive_metadata, endpoint_drive, structural_drive


def run(output, steps_per_cycle=640, cycles=12, *, raw_frames=False, wall_budget_s=None):
    """Execute once, only under a caller-owned serial native resource admission."""
    bindings = source_bindings()
    runtime_paths = verify_runtime_environment()
    config, resolved = resolved_configuration(steps_per_cycle, cycles)
    if steps_per_cycle != 640 or cycles != 12:
        raise ValueError('This independent sequence requires exactly640 intervals/cycle and12cycles.')
    original_budget = float(config.wall_budget_s)
    effective_budget = original_budget if wall_budget_s is None else float(wall_budget_s)
    if not math.isfinite(effective_budget) or effective_budget <= 0:
        raise ValueError('Finite positive operational aerodynamic wall budget required.')
    output = Path(output).resolve()
    if not output.is_relative_to(EXPERIMENT) or output.exists():
        raise ValueError('Use a fresh unique output beneath components640_v1.')
    output.mkdir(parents=True, exist_ok=False)
    manifest = {'schema': 'true-aero-only-component640-v1', 'status': 'initializing', 'startedUtc': utc(),
                'sourceBindings': bindings, 'resolvedConfig': resolved, 'runtimePaths': runtime_paths,
                'componentAblation': 'live beam-Z displacement feedback fixed exactly at zero; no structure is integrated',
                'prescribedGeometryNotGeometricallyRigid': True,
                'prescribedGeometryExplanation': 'Frozen analytic flap, feathering and empirical camber remain. Only live elastic beam-Z feedback is removed.',
                'fixedVehicle': True, 'structuralEngineLaunched': False, 'controllerEnabled': False,
                'gravityTreatment': 'No replacement gravity or support load enters aerodynamic loads; gravity belongs to the separate structural component.',
                'forceAuthority': 'Unchanged private BDF2 v4 native Ptera dimensional panel loads',
                'nativeWakeRows': resolved['max_wake_rows'], 'rawFullFramesRequested': raw_frames,
                'originalConfigurationWallBudgetS': original_budget,
                'effectiveOperationalWallBudgetS': effective_budget,
                'operationalOverrideScope': 'Elapsed host wall-time abort guard only; numerical and physical settings unchanged',
                'endpointLoadPolicy': 'Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint; four native h/4 advances',
                'output': str(output)}
    write_json(output / 'run_manifest.json', manifest)
    write_json(output / 'resolved_config.json', resolved)
    rows = []
    failure = None
    started = time.perf_counter()
    last_received = None
    aero = None
    try:
        import numpy as np
        import native_bounded_transport_runtime_20261003 as bounded
        adapter = bounded.load_adapter()
        geometry, reference, drive_metadata, endpoint_drive, structural_drive = make_geometry(config, resolved, adapter)
        drive_metadata.update(sourceCaseSha256=sha(CASE), sourceBindings=bindings)
        write_json(output / 'drive_metadata.json', drive_metadata)
        write_json(output / 'actual_imports.json', imported_sources())
        write_json(output / 'aerodynamic_provenance.json', adapter.provenance())
        # Export policy only: all native wake rings remain in the solve. Large
        # wake geometry is optional; compact telemetry is captured every frame.
        aero = adapter.ModernExternalPteraStreamingSession(
            reference_chord_m={'left': reference, 'right': reference},
            wake_marker_velocity_world_mps=config.wake_marker_velocity_world_mps,
            dt_s=resolved['resolved_native_dt_s'], num_steps=resolved['num_frames'],
            max_wake_rows=resolved['max_wake_rows'], ambient_world_mps=config.physical_ambient_world_mps,
            prescribed_wake=False, retain_snapshots=False, diagnostics_stride=config.diagnostics_stride,
            wake_output_stride=config.wake_output_stride if raw_frames else None)
        with gzip.open(output / 'native_component_frames.jsonl.gz', 'wt', encoding='utf-8', compresslevel=1) as stream, \
                gzip.open(output / 'structural_drive.jsonl.gz', 'wt', encoding='utf-8', compresslevel=1) as drive_stream:
            previous_endpoint = None
            def record(raw):
                nonlocal last_received, previous_endpoint
                last_received = {'step': raw.get('step'), 'timestampS': raw.get('timestampS')}
                step = raw['step']
                if step != len(rows) or not math.isclose(raw['timestampS'], step * resolved['resolved_native_dt_s'], abs_tol=1e-10, rel_tol=0):
                    raise ValueError('Native component recording clock differs from prescribed clock.')
                numerical = raw['numericalDiagnostics']
                if not numerical['linearSolveCompleted'] or numerical['relativeLinearResidual'] > 1e-10:
                    raise ValueError('Native aerodynamic solve did not pass existing backward-error guard.')
                temporal = raw['experimentalTemporalDiagnostics']
                parts = raw['actualNativeForceAssemblyParts']
                if (temporal['branchId'] != resolved['temporal_algorithm_branch'] or temporal['step'] != step
                        or temporal['pointCacheLastCaptureStep'] != step or parts['step'] != step):
                    raise ValueError('Actual derivative/native force telemetry clock mismatch.')
                movements = {name: np.asarray(value) for name, value in temporal['actualMovementReturnValuesPteraMps'].items()}
                gamma_dot = np.asarray(temporal['actualGammaDerivativeNumeratorM2ps']) / temporal['gammaDerivativeNumeratorDivisorS']
                perwing = {side: [*raw['wings'][side]['forceWorldN'], *raw['wings'][side]['momentAboutCgWorldNm']] for side in ('left', 'right')}
                wrench = np.sum(np.asarray(list(perwing.values())), axis=0)
                if not np.isfinite(wrench).all():
                    raise FloatingPointError('Native component produced nonfinite signed wrench.')
                panel_count = config.span_panels * config.chord_panels
                matrix = aero.solver._currentGridWingWingInfluences__E
                if matrix.shape != (2 * panel_count, 2 * panel_count):
                    raise ValueError('Unexpected paired-wing influence matrix shape.')
                if [w.name for w in aero.solver.current_airplanes[0].wings] != ['left', 'right']:
                    raise ValueError('Paired native wing order changed.')
                interactions = {'leftFromRightMaxAbs': float(np.max(np.abs(matrix[:panel_count, panel_count:]))),
                                'rightFromLeftMaxAbs': float(np.max(np.abs(matrix[panel_count:, :panel_count])))}
                contribution_sums = {}
                for group in ('forcesGP1N', 'momentsGP1AboutCgP1Nm'):
                    contribution_sums[group] = {}
                    for name, values in parts[group].items():
                        array = np.asarray(values)
                        contribution_sums[group][name] = {'left': array[:panel_count].sum(axis=0).tolist(),
                                                          'right': array[panel_count:].sum(axis=0).tolist(),
                                                          'total': array.sum(axis=0).tolist()}
                telemetry = {'maxAbsGammaDerivativeM2ps2': float(np.max(np.abs(gamma_dot))),
                             'maxAbsMovementReturnMps': max(float(np.max(np.abs(a))) for a in movements.values()),
                             'unsteadyNativeForceNormN': float(np.linalg.norm(np.asarray(parts['forcesGP1N']['unsteady']).sum(axis=0))),
                             'maxAbsBoundGammaM2ps': max(max(abs(x) for x in raw['wings'][side]['boundCirculationM2ps']) for side in ('left', 'right'))}
                row = {'step': step, 'timeS': raw['timestampS'], 'phaseRad': raw['unwrappedPhaseRad'],
                       'perWingWorldAboutReferenceWrench': perwing, 'totalWorldWrench': wrench.tolist(),
                       'linearBackwardError': numerical['relativeLinearResidual'], **telemetry}
                compact = {**row, 'experimentalTemporalDiagnostics': temporal,
                           'actualNativeForceContributionSums': contribution_sums,
                           'nativeContributionFrame': parts['frame'], 'numericalDiagnostics': numerical,
                           'boundCirculationM2ps': {side: raw['wings'][side]['boundCirculationM2ps'] for side in ('left', 'right')},
                           'nativeWakeRows': {side: raw['wings'][side]['wake']['rows'] for side in ('left', 'right')},
                           'aerodynamicInteractionDiagnostics': interactions,
                           'meshesWorldM': raw['meshesWorldM'],
                           'nativePanels': {side: raw['wings'][side]['panels'] for side in ('left', 'right')},
                           'liveBeamDisplacementFeedbackM': 0., 'structuralEngineLaunched': False}
                if raw_frames:
                    compact['fullNativeSnapshot'] = raw
                stream.write(json.dumps(compact, separators=(',', ':'), allow_nan=False) + '\n')
                stream.flush()
                current_endpoint = endpoint_drive(raw)
                if previous_endpoint is None:
                    drive_metadata['initialGeneralizedLoadsA'] = current_endpoint['generalizedLoadsA']
                    drive_metadata['initialLoadSourceNativeStep'] = step
                    write_json(output / 'drive_metadata.json', drive_metadata)
                else:
                    drive_stream.write(json.dumps(structural_drive(previous_endpoint, current_endpoint), separators=(',', ':'), allow_nan=False) + '\n')
                    drive_stream.flush()
                previous_endpoint = current_endpoint
                rows.append(row)
                if step % steps_per_cycle == 0 or step == resolved['num_frames'] - 1:
                    print(json.dumps({'component': 'aero_only', 'step': step, 'timeS': raw['timestampS'],
                                      'forceWorldN': wrench[:3].tolist(), 'wallS': time.perf_counter() - started}), flush=True)
                if time.perf_counter() - started > effective_budget:
                    raise TimeoutError('Operational aerodynamic component wall guard crossed.')

            aero.run(geometry(0), lambda raw: geometry(raw['step'] + 1), record)
    except Exception as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc(),
                   'lastReceivedNativeFrame': last_received, 'lastPersistedStep': rows[-1]['step'] if rows else None}
        write_json(output / 'failure.json', failure)
    completed = failure is None and len(rows) == resolved['num_frames']
    # Preserve all signed total/per-wing components in a small convenient CSV.
    with (output / 'history.csv').open('w', encoding='utf-8', newline='') as stream:
        fields = ['step', 'time_s', 'phase_rad']
        fields += [prefix + axis for prefix in ('total_', 'left_', 'right_') for axis in ('Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm')]
        fields += ['max_abs_gamma_derivative_m2ps2', 'max_abs_movement_return_mps', 'unsteady_native_force_norm_N', 'max_abs_bound_gamma_m2ps', 'linear_backward_error']
        stream.write(','.join(fields) + '\n')
        for row in rows:
            values = [row['step'], row['timeS'], row['phaseRad'], *row['totalWorldWrench']]
            values += row['perWingWorldAboutReferenceWrench']['left'] + row['perWingWorldAboutReferenceWrench']['right']
            values += [row[k] for k in ('maxAbsGammaDerivativeM2ps2', 'maxAbsMovementReturnMps', 'unsteadyNativeForceNormN', 'maxAbsBoundGammaM2ps', 'linearBackwardError')]
            stream.write(','.join(map(str, values)) + '\n')
    manifest.update(status='completed' if completed else 'failed', endedUtc=utc(),
                    elapsedWallS=time.perf_counter() - started, completedNativeFrames=len(rows),
                    completedDurationS=rows[-1]['timeS'] if rows else 0., failure=failure,
                    nativeConvergenceEstablished=False, physicalValidationEstablished=False,
                    actualImportsAfterRun=imported_sources() if aero is not None else None)
    if aero is not None and hasattr(aero, 'solver'):
        manifest['boundedStorageDiagnostics'] = aero.storage_diagnostics()
    manifest['outputs'] = {p.name: {'sha256': sha(p), 'bytes': p.stat().st_size}
                           for p in output.iterdir() if p.is_file() and p.name != 'run_manifest.json'}
    write_json(output / 'run_manifest.json', manifest)
    return {'output': str(output), 'status': manifest['status'], 'completedNativeFrames': len(rows),
            'completedDurationS': manifest['completedDurationS'], 'failure': failure,
            'manifestSha256': sha(output / 'run_manifest.json')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--steps-per-cycle', type=int, default=640)
    parser.add_argument('--cycles', type=int, default=12)
    parser.add_argument('--raw-frames', action='store_true')
    parser.add_argument('--wall-budget-s', type=float)
    args = parser.parse_args()
    result = run(args.output, args.steps_per_cycle, args.cycles, raw_frames=args.raw_frames, wall_budget_s=args.wall_budget_s)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
