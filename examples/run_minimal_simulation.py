"""Run a short genuine two-wing UVLM example, optionally coupled to SHARPy.

This separate portable demonstrator reuses frozen mathematical kernels without
altering the paper source. It does not reproduce the paper's complete accepted
reference case, same-time iteration or resolution studies.
"""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import csv
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[1]
REVISION = ROOT/'paper_source_tree/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision'
DONOR = REVISION/'01_sources/donor_native'
PORT = REVISION/'02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native'
CASE = REVISION/'03_cases/native_inputs/S6_C1_baseline/case.dat'
WING_CASES = {
    'S6_C1_baseline': CASE,
    'Curve_Example_105_SpanOnly': DONOR/'fixtures/v2/Curve_Example_105_SpanOnly/case.dat',
}


class CancelledError(RuntimeError):
    """The owner requested a stop at a safe native boundary."""


def check_cancelled(cancel_file):
    if cancel_file is not None and cancel_file.exists():
        raise CancelledError('Calculation cancelled; completed native output is retained.')


def configured_case(case, args):
    """Change motion only, retaining every source-bound planform coordinate."""
    changes = {field: value for field, value in (
        ('flapping_rate_hz', args.frequency_hz),
        ('flapping_angle_deg', args.flap_amplitude_deg),
        ('twist_angle_deg', args.twist_amplitude_deg)) if value is not None}
    return replace(case, **changes)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('rigid', 'coupled'), default='rigid',
                        help='rigid: genuine UVLM with prescribed geometry; coupled: UVLM plus two live SHARPy beams')
    parser.add_argument('--steps', type=int, default=12, help='recorded native frames including the initial state (2 to 128)')
    parser.add_argument('--output', type=Path, default=ROOT/'outputs/minimal',
                        help='new output directory; an existing directory is never overwritten')
    parser.add_argument('--wall-budget-s', type=float, default=300.0)
    parser.add_argument('--wing-case', choices=tuple(WING_CASES), default='S6_C1_baseline',
                        help='source-bound planform fixture; preserves all control points and lengths')
    parser.add_argument('--frequency-hz', type=float, default=None,
                        help='flapping frequency, 1 to 40 Hz; omitted uses the fixture value')
    parser.add_argument('--flap-amplitude-deg', type=float, default=None,
                        help='flapping angular amplitude, 1 to 85 degrees; omitted uses the fixture value')
    parser.add_argument('--twist-amplitude-deg', type=float, default=None,
                        help='twist amplitude, 0 to 85 degrees; omitted uses the fixture value')
    parser.add_argument('--camber-scale', type=float, default=.35,
                        help='reference membrane camber multiplier, 0.01 to 1 (not a material property)')
    parser.add_argument('--stiffness-scale', type=float, default=4.285714285714286,
                        help='effective SHARPy beam stiffness scale, 0.1 to 20; coupled mode only')
    parser.add_argument('--cancel-file', type=Path, default=None,
                        help='stop at a safe native boundary if this owner-created marker exists')
    parser.add_argument('--debug', action='store_true', help='print traceback details when setup or native execution fails')
    args = parser.parse_args(argv)
    if not 2 <= args.steps <= 128:
        parser.error('--steps must be between 2 and 128')
    if not math.isfinite(args.wall_budget_s) or args.wall_budget_s <= 0:
        parser.error('--wall-budget-s must be positive and finite')
    for flag, value, low, high in (
        ('--frequency-hz', args.frequency_hz, 1., 40.),
        ('--flap-amplitude-deg', args.flap_amplitude_deg, 1., 85.),
        ('--twist-amplitude-deg', args.twist_amplitude_deg, 0., 85.),
        ('--camber-scale', args.camber_scale, .01, 1.),
        ('--stiffness-scale', args.stiffness_scale, .1, 20.)):
        if value is not None and (not math.isfinite(value) or not low <= value <= high):
            parser.error(f'{flag} must be finite and between {low:g} and {high:g}')
    return args


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def run(args):
    output = args.output.resolve()
    if output.is_relative_to(ROOT/'paper_source_tree'):
        raise ValueError('Output must not be inside the frozen scientific source tree.')
    output.mkdir(parents=True, exist_ok=False)
    args._output_created = True
    check_cancelled(args.cancel_file)
    cache = output/'.cache'
    cache.mkdir()
    os.environ['NUMBA_CACHE_DIR'] = str(cache/'numba')
    os.environ['MPLCONFIGDIR'] = str(cache/'matplotlib')
    os.environ['MPLBACKEND'] = 'Agg'
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    for name in ('NUMBA_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[name] = '1'
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(DONOR), str(DONOR/'experiments/ptera_mujoco'), str(PORT)]

    # Native/numerical imports deliberately occur after argparse and cache setup.
    import numpy as np
    import modern_external_finite_core_prescribed_transport as aero_adapter
    from v5_app import geometry as material_geometry
    from v5_app.actuation import L0Command, constrained_l0
    from v5_app.frames import wing_point_to_body
    from v5_app.structural import ReferenceMembraneAdapter
    from v5_app.load_transfer import reduced_mesh_jacobian, transfer_reduced_loads
    from fixed_kinematics import FixedRigState, state_rotation, moving_material_transform, rig_points_in_world, moving_hinge_motion

    # Same parser relocation seam used by the retained fixed-vehicle backend.
    # Only a runtime directory variable changes; the source file is untouched.
    case_path = WING_CASES[args.wing_case]
    material_geometry.FIXTURE_ROOT = case_path.parent.parent
    case = configured_case(material_geometry.load_v2_case(case_path.parent.name), args)
    material_geometry.validate_case(case)
    dt, span_panels, chord_panels, elements = .001, 4, 2, 2
    flexibility, stiffness, mount_height = args.camber_scale, args.stiffness_scale, .025
    reference = material_geometry.planform_area(case)/case.semi_span_m
    phase_rate = 2*math.pi*case.flapping_rate_hz
    cg = np.zeros(3)
    rig = FixedRigState(0., (0., 0., .2), (1., 0., 0., 0.))
    reconstruction = ReferenceMembraneAdapter(span_panels+1, chord_panels+1)
    native_states = {}
    rows, quarters = [], []
    started = time.perf_counter()
    configuration = {
        'schema': 'rie-portable-minimal-example-1', 'mode': args.mode,
        'wingCase': args.wing_case,
        'case': case_path.relative_to(ROOT).as_posix(), 'caseSha256': hashlib.sha256(case_path.read_bytes()).hexdigest(),
        'semiSpanM': case.semi_span_m, 'rootChordM': case.root_chord_m, 'tipChordM': case.tip_chord_m,
        'nativeDtS': dt, 'structuralDtS': dt/4, 'nativeFramesRequested': args.steps,
        'spanPanels': span_panels, 'chordPanels': chord_panels, 'beamElements': elements,
        'frequencyHz': case.flapping_rate_hz, 'flapAmplitudeDeg': case.flapping_angle_deg,
        'twistAmplitudeDeg': case.twist_angle_deg, 'physicalAmbientWorldMps': [0., 0., 0.],
        'prescribedWakeMarkerVelocityWorldMps': [0., 0., -2.], 'wakeMaxRows': 16,
        'membraneCamberScale': flexibility, 'effectiveBeamStiffnessScale': stiffness,
        'structuralFeedbackEnabled': args.mode == 'coupled', 'vehicleFixed': True,
        'coupling': 'causal current native load held for four actual structural substeps; successor beam-Z geometry',
        'notFullSameTimeIterativeReferenceReproduction': True,
        'numericalConvergenceEstablished': False, 'physicalValidationEstablished': False,
        'flightOrHoverClaim': False, 'python': platform.python_version(), 'numpy': np.__version__,
        'sourceRootResolved': str(DONOR), 'startedUtc': datetime.now(timezone.utc).isoformat(),
    }
    write_json(output/'configuration.json', configuration)

    def budget():
        check_cancelled(args.cancel_file)
        if time.perf_counter()-started > args.wall_budget_s:
            raise TimeoutError('Minimal example wall budget exceeded; partial output retained.')

    def root_boundary(side, phase):
        return constrained_l0(case, side, L0Command(0., 0.), case.flapping_angle_deg*math.sin(phase))

    def motion(side, phase, state):
        return moving_hinge_motion(case, side, phase, phase_rate, 0., state, cg, mount_height, 9.80665)

    def geometry_frame():
        phase = phase_rate*rig.time_s
        meshes = []
        for side in ('left', 'right'):
            if args.mode == 'coupled':
                state = native_states[side]
                if not math.isclose(state['timestampS'], rig.time_s, abs_tol=1e-10, rel_tol=0):
                    raise ValueError('Native beam and geometry clocks differ.')
                delta = np.asarray(state['nodesAM'])[:, 2]-np.asarray(state['referenceNodesAM'])[:, 2]
            else:
                delta = np.zeros(2*elements+1)
            shape = reconstruction.solve(case, side, root_boundary(side, phase), phase, None,
                beam_delta_z_m=tuple(delta), membrane_flexibility=flexibility)
            points = [[wing_point_to_body(side, p, case.wing_gap_m, mount_height, case.root_upper_m)
                       for p in row] for row in shape.mesh.points]
            meshes.append(rig_points_in_world(points, rig, cg))
        return aero_adapter.MeshFrame(rig.time_s, phase, *meshes, cg_world_m=rig.position_world_m)

    def transfer(raw):
        loads, receipts = {}, {}
        phase = raw['unwrappedPhaseRad']
        rotation = state_rotation(rig)
        for side in ('left', 'right'):
            jacobian = reduced_mesh_jacobian(case, side, root_boundary(side, phase), phase,
                span_panels+1, chord_panels+1, len(native_states[side]['nodesAM']), flexibility, mount_height)
            world_jacobian = np.einsum('ab,ijbn->ijan', rotation, jacobian)
            transform = moving_material_transform(case, side, phase, rig, cg, mount_height)
            loads[side], receipts[side] = transfer_reduced_loads(raw['wings'][side]['panels'],
                raw['meshesWorldM'][side], world_jacobian, native_states[side]['nodesAM'],
                transform, np.asarray(rig.position_world_m))
        return loads, receipts

    session_context = nullcontext(None)
    budget()
    if args.mode == 'coupled':
        from scripts.experimental_bounded_sharpy_session import ExperimentalBoundedSharpySession
        from v5_app.sharpy_bridge import image_available, SHARPY_IMAGE
        if not image_available():
            raise RuntimeError('The pinned SHARPy Docker image/engine is unavailable. See SETUP.md; rigid mode needs no Docker.')
        configuration['sharpyImage'] = SHARPY_IMAGE
        write_json(output/'configuration.json', configuration)
        session_context = ExperimentalBoundedSharpySession(timeout_s=90)

    status = 'failed'
    failure = None
    worker = None
    try:
        budget()
        with session_context as session, (output/'frames.jsonl').open('w', encoding='utf-8') as stream:
            worker = session
            budget()
            if session is not None:
                beam = {'dtS': dt/4, 'numSteps': (args.steps-1)*4, 'spanM': case.semi_span_m,
                        'meanChordM': reference, 'elements': elements, 'stiffnessScale': stiffness,
                        'thicknessM': .001}
                native_states = session.request({'command': 'initialize', **{
                    side: {**beam, 'initialFrameMotion': motion(side, 0., rig)} for side in ('left', 'right')}})

            def next_geometry(raw):
                nonlocal rig, native_states
                budget()
                start = rig.time_s
                if session is not None:
                    loads, receipt = transfer(raw)
                    interval = {'sourceNativeStep': raw['step'], 'loadTransfer': receipt, 'completedSubsteps': []}
                    quarters.append(interval)
                    for substep in range(1, 5):
                        budget()
                        stage = replace(rig, time_s=start+substep*dt/4)
                        phase = raw['unwrappedPhaseRad']+phase_rate*substep*dt/4
                        solved = session.request({'command': 'advance', **{side: {
                            'loadsA': np.asarray(loads[side]).tolist(), **motion(side, phase, stage)}
                            for side in ('left', 'right')}})
                        for side in ('left', 'right'):
                            if solved[side]['step'] != raw['step']*4+substep or not math.isclose(
                                    solved[side]['timestampS'], stage.time_s, rel_tol=0, abs_tol=1e-10):
                                raise ValueError('Paired native structural substep clock mismatch.')
                        native_states = solved
                        interval['completedSubsteps'].append({'index': substep, 'timestampS': stage.time_s})
                rig = replace(rig, time_s=start+dt)
                return geometry_frame()

            def on_frame(raw):
                budget()
                if raw['step'] != len(rows) or not math.isclose(raw['timestampS'], rig.time_s, rel_tol=0, abs_tol=1e-10):
                    raise ValueError('Accepted native frame sequence/clock mismatch.')
                maximum = 0.
                if session is not None:
                    maximum = max(float(np.max(np.abs(np.asarray(native_states[s]['nodesAM'])[:, 2]
                        -np.asarray(native_states[s]['referenceNodesAM'])[:, 2]))) for s in ('left', 'right'))
                    raw['liveStructuralStates'] = native_states
                raw['minimalExampleMode'] = args.mode
                raw['maximumElasticBeamZM'] = maximum
                stream.write(json.dumps(raw, separators=(',', ':'), allow_nan=False)+'\n')
                stream.flush()
                rows.append({'step': raw['step'], 'time_s': raw['timestampS'], 'phase_rad': raw['unwrappedPhaseRad'],
                    'wrench': [*raw['forceWorldN'], *raw['momentAboutCgWorldNm']],
                    'left': raw['wings']['left']['forceWorldN'], 'right': raw['wings']['right']['forceWorldN'],
                    'maximumElasticBeamZM': maximum, 'linearResidual': raw['numericalDiagnostics']['relativeLinearResidual']})

            aero = aero_adapter.ModernExternalPteraStreamingSession(reference_chord_m={'left': reference, 'right': reference},
                wake_marker_velocity_world_mps=(0., 0., -2.), dt_s=dt, num_steps=args.steps,
                max_wake_rows=16, ambient_world_mps=(0., 0., 0.), prescribed_wake=False,
                diagnostics_stride=1, wake_output_stride=1)
            aero.run(geometry_frame(), next_geometry, on_frame)
            status = 'completed' if len(rows) == args.steps else 'failed'
    except Exception as exc:
        if isinstance(exc, CancelledError):
            status = 'cancelled'
        failure = {'type': type(exc).__name__, 'message': str(exc)}
        if args.debug:
            failure['traceback'] = traceback.format_exc()
            traceback.print_exc()
    finally:
        if worker is not None:
            write_json(output/'worker_ownership.json', {'containerName': worker.name,
                'dockerClientPid': worker.process.pid, 'actualClientExitCode': worker.process.poll(),
                'createdByThisExample': True, 'closed': worker.process.poll() is not None})
        write_json(output/'structural_intervals.json', quarters)
        with (output/'loads.csv').open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['step', 'time_s', 'phase_rad', 'Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm',
                             'left_Fx_N', 'left_Fy_N', 'left_Fz_N', 'right_Fx_N', 'right_Fy_N', 'right_Fz_N',
                             'maximum_elastic_beam_z_m', 'linear_residual'])
            for row in rows:
                writer.writerow([row['step'], row['time_s'], row['phase_rad'], *row['wrench'],
                                 *row['left'], *row['right'], row['maximumElasticBeamZM'], row['linearResidual']])
        if args.mode == 'coupled' and status == 'completed':
            if sum(len(v['completedSubsteps']) for v in quarters) != 4*(args.steps-1):
                status = 'failed'
                failure = {'type': 'IncompleteStructure', 'message': 'Not all paired native structural quarters completed.'}
            elif worker is None or worker.process.poll() != 0:
                status = 'failed'
                failure = {'type': 'WorkerClosure', 'message': 'The owned SHARPy worker did not close with exit code zero.'}
        summary = {**configuration, 'status': status, 'completedNativeFrames': len(rows),
            'completedDurationS': rows[-1]['time_s'] if rows else 0., 'elapsedWallS': time.perf_counter()-started,
            'completedPairedStructuralSubsteps': sum(len(v['completedSubsteps']) for v in quarters),
            'solver': 'archived patched PteraSoftware UVLM', 'failure': failure,
            'actualNativeSignedSixLoadsUsed': bool(rows), 'leftAndRightSolvedIndependently': bool(rows),
            'structuralWorkerExitCode': worker.process.poll() if worker is not None else None,
            'supportBodyIntegratorUsed': False, 'controllerEnabled': False}
        write_json(output/'summary.json', summary)
    if rows:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7.2, 4.0))
        for key, label in (('left', 'Left wing'), ('right', 'Right wing')):
            ax.plot([r['time_s'] for r in rows], [r[key][2] for r in rows], label=label)
        ax.plot([r['time_s'] for r in rows], [r['wrench'][2] for r in rows], label='Pair total', linestyle='--')
        ax.set(xlabel='Simulation time (s)', ylabel='Signed WORLD Fz (N)',
               title='Cold-start native UVLM example ('+args.mode+')')
        ax.legend(); fig.tight_layout(); fig.savefig(output/'loads.png', dpi=150); plt.close(fig)
    print(json.dumps({'status': status, 'mode': args.mode, 'output': str(output),
        'completedNativeFrames': len(rows), 'completedDurationS': summary['completedDurationS'], 'failure': failure}))
    return 0 if status == 'completed' else 130 if status == 'cancelled' else 1


def main():
    args = arguments()
    output = args.output.resolve()
    try:
        return run(args)
    except Exception as exc:
        # Only this invocation's newly created output may receive a failure
        # summary. An existing output is never overwritten, even on error.
        if getattr(args, '_output_created', False) and output.is_dir():
            path = output/'summary.json'
            summary = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {
                'schema': 'rie-portable-minimal-example-1', 'mode': args.mode,
                'nativeFramesRequested': args.steps, 'completedNativeFrames': 0,
                'completedDurationS': 0., 'actualNativeSignedSixLoadsUsed': False,
                'leftAndRightSolvedIndependently': False, 'flightOrHoverClaim': False,
            }
            summary['nativeRecordingCompletedBeforeOutputError'] = summary.get('status') == 'completed'
            summary['status'] = 'cancelled' if isinstance(exc, CancelledError) else 'failed'
            summary['failure'] = {'type': type(exc).__name__, 'message': str(exc)}
            if args.debug:
                summary['failure']['traceback'] = traceback.format_exc()
            write_json(path, summary)
        print(type(exc).__name__+': '+str(exc), file=sys.stderr)
        if args.debug:
            traceback.print_exc()
        return 130 if isinstance(exc, CancelledError) else 1


if __name__ == '__main__':
    raise SystemExit(main())
