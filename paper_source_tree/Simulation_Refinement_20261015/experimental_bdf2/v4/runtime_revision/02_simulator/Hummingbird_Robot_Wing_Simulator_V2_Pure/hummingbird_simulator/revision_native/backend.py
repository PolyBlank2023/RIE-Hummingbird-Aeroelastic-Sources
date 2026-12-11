"""Headless native fixed-vehicle wing port; engines import only inside run().

Direct CLI: backend.py plan --config case.json; backend.py run --config case.json
--output revision/04_runs/new_id --native-authorized. The caller admits resources
and native execution. No auto fallback or vehicle/controller computation exists.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
from dataclasses import replace
from datetime import datetime,timezone
import gzip
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import sys
import time

if __package__:
    from .configuration import FixedWingConfig,DONOR_COPY,REVISION_ROOT
else:
    from configuration import FixedWingConfig,DONOR_COPY,REVISION_ROOT

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def utc():return datetime.now(timezone.utc).isoformat()
def write_json(path,value):
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def verify_snapshot():
    path=DONOR_COPY/'snapshot_manifest.json'
    value=json.loads(path.read_text(encoding='utf-8-sig'))
    for row in value['rows']:
        source=(DONOR_COPY/row['path']).resolve()
        if not source.is_relative_to(DONOR_COPY) or sha(source)!=row['sha256']:
            raise ValueError('Copied native donor source changed: '+row['path'])
    return value

def fingerprint(config,snapshot):
    inputs={'resolved_config':config,'experimental_branch_manifest_sha256':sha(REVISION_ROOT/'branch_manifest.json'),
            'donor_manifest_sha256':sha(DONOR_COPY/'snapshot_manifest.json'),
            'case_dat_sha256':sha(config['case_dat']),
            'port_sources':{p.name:sha(p) for p in Path(__file__).parent.glob('*.py')},
            'sharpy_image':snapshot['sharpyImage'],'ptera_commit':snapshot['pteraCommit']}
    return hashlib.sha256(json.dumps(inputs,sort_keys=True,allow_nan=False).encode()).hexdigest(),inputs

def load_adapter(storage_branch,dt,wake_rows):
    import modern_external_finite_core_prescribed_transport as original
    if storage_branch=='donor_eager_native':return original,False
    import native_bounded_transport_runtime_20261003 as bounded
    facade=bounded.load_adapter()
    if dt==.001 and wake_rows==64:return facade,False
    # Private v3 adapter explicitly guards the caller-declared dt/wake family.
    # No constructor, source hash, method inventory or lazy-array guard is bypassed.
    return facade,False

def cycle_metrics(rows,frequency):
    import numpy as np
    if len(rows)<2:return []
    times=np.asarray([r['nativeTimeS'] for r in rows])
    values=np.asarray([r['perWingWorldAboutReferenceWrench'] for r in rows])
    flat=values.reshape(len(times),-1);answer=[]
    for index in range(1,math.floor(times[-1]*frequency+1e-10)+1):
        a,b=(index-1)/frequency,index/frequency
        selected=np.r_[a,times[(times>a)&(times<b)],b]
        sampled=np.asarray([np.interp(selected,times,flat[:,i]) for i in range(flat.shape[1])]).T
        mean=(np.trapezoid(sampled,selected,axis=0)/(b-a)).reshape(2,6)
        total=sampled.reshape(-1,2,6).sum(axis=1)
        rms=np.sqrt(np.trapezoid(total**2,selected,axis=0)/(b-a))
        answer.append({'cycleIndex':index,'nativeWindowS':[a,b],
                       'perWingSignedMeanWrench':{'left':mean[0].tolist(),'right':mean[1].tolist(),'total':mean.sum(axis=0).tolist()},
                       'totalSignedRmsWrench':rms.tolist(),'coldStartCycle':index==1,
                       'meanLiftN':float(mean[:,2].sum()),'meanLiftGf':float(mean[:,2].sum()/.00980665),
                       'definition':'Signed WORLD fixed up +Z; exact integral of saved piecewise-linear interpolant.'})
    return answer

def run(config,output,*,native_authorized=False):
    if not native_authorized:raise PermissionError('Native resource/environment admission must precede explicit run authorization.')
    resolved=config.resolved();snapshot=verify_snapshot();model_hash,bindings=fingerprint(resolved,snapshot)
    output=Path(output).resolve()
    if not output.is_relative_to(REVISION_ROOT/'04_runs'):
        raise ValueError('New native output must remain under revision/04_runs.')
    output.mkdir(parents=True,exist_ok=False)
    (output/'raw_outputs').mkdir()
    sys.dont_write_bytecode=True
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    from runtime_paths import validate_storage_lease
    runtime_lease=validate_storage_lease(output.name,model_hash,sha(REVISION_ROOT/'branch_manifest.json'))
    cache=Path(runtime_lease['numbaCacheDir'])
    os.environ['NUMBA_CACHE_DIR']=str(cache)
    os.environ.setdefault('NUMBA_NUM_THREADS','4')
    os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
    sys.path[:0]=[str(DONOR_COPY),str(DONOR_COPY/'experiments/ptera_mujoco'),str(Path(__file__).parent)]
    write_json(output/'case.json',config.__dict__)
    write_json(output/'resolved_config.json',resolved)
    write_json(output/'run_manifest.json',{'schema':'rineng-fixed-wing-run-1','status':'initializing',
        'startedUtc':utc(),'modelFingerprint':model_hash,'sourceBindings':bindings,
        'output':str(output),'forceAuthority':'native PteraSoftware dimensional panel loads',
        'coupling':'current aerodynamic load held over four real SHARPy advances; successor beam-Z geometry feedback'})
    rows=[];previous_interval=None;attempted_interval=None;native_states={};aero=None;failure=None
    observed_completed_quarters=0;observed_completed_intervals=0;observed_nonzero_wake_use_frames=0
    structural_session=None
    started=time.perf_counter()
    try:
        import numpy as np
        from scripts.experimental_bounded_sharpy_session import ExperimentalBoundedSharpySession
        from v5_app import geometry as material_geometry
        from v5_app.actuation import L0Command,constrained_l0
        from v5_app.frames import wing_point_to_body
        from v5_app.structural import ReferenceMembraneAdapter
        from v5_app.load_transfer import reduced_mesh_jacobian,transfer_reduced_loads
        from fixed_kinematics import FixedRigState,state_rotation,moving_material_transform,rig_points_in_world,moving_hinge_motion
        if config.implementation_branch=='donor_fixed_oracle':
            # Independent unmodified donor kinematic functions, evaluated on the
            # same stationary record. The donor dynamics module supplies only its
            # quaternion helper here; no body integrator or MuJoCo is called.
            from modern_kinematics import state_rotation,moving_material_transform,rig_points_in_world,moving_hinge_motion
        # Only the file root of the copied material parser changes; formula bytes remain exact.
        dat=Path(resolved['case_dat']);material_geometry.FIXTURE_ROOT=dat.parent.parent
        source_case=material_geometry.load_v2_case(dat.parent.name)
        case=replace(source_case,flapping_rate_hz=config.frequency_hz,flapping_angle_deg=config.flap_amplitude_deg,
                     twist_angle_deg=config.twist_amplitude_deg,twist_phase_deg=config.twist_phase_deg)
        reference=material_geometry.planform_area(case)/case.semi_span_m
        cg=np.asarray(config.rig_origin_to_reference_body_m)
        dt=resolved['resolved_native_dt_s'];steps=resolved['num_frames'];phase_rate=2*math.pi*config.frequency_hz
        rig=FixedRigState(0.,tuple(config.position_world_m),tuple(config.quaternion_body_to_world))
        adapter,storage_extension=load_adapter(config.storage_branch,dt,resolved['max_wake_rows'])
        environment={'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
                     'sharpyImage':snapshot['sharpyImage'],'aerodynamicProvenance':adapter.provenance(),
                     'generalizedStorageExtension':storage_extension,'generalizedStorageEquivalenceEstablished':False,
                     'packages':{n:importlib.metadata.version(n) for n in ('numpy','numba','scipy','threadpoolctl')},
                     'threads':{n:os.environ.get(n) for n in ('NUMBA_NUM_THREADS','OPENBLAS_NUM_THREADS')},
                     'cacheDirectory':str(cache)}
        environment['externalRuntimeStorageLease']=runtime_lease
        environment['runtimePathPolicy']='fresh source-bound short D: NumBa cache/temp v4; no stale cache reuse'
        write_json(output/'environment.json',environment)
        from runtime_provenance import capture_actual_imports
        write_json(output/'actual_imports.json',capture_actual_imports(REVISION_ROOT,DONOR_COPY,config.storage_branch))
        reconstruction=ReferenceMembraneAdapter(config.span_panels+1,config.chord_panels+1)
        def check_budget(stage):
            if time.perf_counter()-started>config.wall_budget_s:raise TimeoutError('Native case wall guard crossed '+stage)
        def root(side,phase):
            value=constrained_l0(case,side,L0Command(config.shared_root_x_mm,config.shared_root_y_mm),
                                 case.flapping_angle_deg*math.sin(phase))
            if value.command_scale!=1.:raise ValueError('Root transverse cap would change requested input; reject instead of silent clipping.')
            return value
        def motion(side,phase,state):
            return moving_hinge_motion(case,side,phase,phase_rate,0.,state,cg,config.rig_mount_height_m,config.gravity_mps2)
        def geometry():
            phase=phase_rate*rig.time_s;values=[]
            for side in ('left','right'):
                native=native_states[side]
                if not math.isclose(native['timestampS'],rig.time_s,abs_tol=1e-10,rel_tol=0):raise ValueError('Paired native structure/rig clocks differ.')
                delta=np.asarray(native['nodesAM'])[:,2]-np.asarray(native['referenceNodesAM'])[:,2]
                if config.geometry_branch=='prescribed_rigid_comparison':delta=np.zeros_like(delta)
                shape=reconstruction.solve(case,side,root(side,phase),phase,None,
                    beam_delta_z_m=tuple(delta),membrane_flexibility=config.membrane_flexibility)
                points=[[wing_point_to_body(side,p,case.wing_gap_m,config.rig_mount_height_m,case.root_upper_m) for p in row] for row in shape.mesh.points]
                values.append(rig_points_in_world(points,rig,cg))
            return adapter.MeshFrame(rig.time_s,phase,*values,cg_world_m=tuple(rig.position_world_m))
        def nodal_loads(record):
            loads={};evidence={};phase=record['unwrappedPhaseRad'];rotation=state_rotation(rig)
            for side in ('left','right'):
                jac=reduced_mesh_jacobian(case,side,root(side,phase),phase,config.span_panels+1,config.chord_panels+1,
                    len(native_states[side]['nodesAM']),config.membrane_flexibility,config.rig_mount_height_m)
                if config.geometry_branch=='prescribed_rigid_comparison':jac=np.zeros_like(jac)
                world_jac=np.einsum('ab,ijbn->ijan',rotation,jac)
                transform=moving_material_transform(case,side,phase,rig,cg,config.rig_mount_height_m)
                loads[side],evidence[side]=transfer_reduced_loads(record['wings'][side]['panels'],record['meshesWorldM'][side],
                    world_jac,native_states[side]['nodesAM'],transform,np.asarray(rig.position_world_m))
            return loads,evidence
        previous_mesh=None
        with gzip.open(output/'raw_outputs/frames.jsonl.gz','wt',encoding='utf-8',compresslevel=1) as stream:
            def record(raw):
                nonlocal previous_mesh,observed_nonzero_wake_use_frames
                check_budget('before accepted frame')
                if raw['step']!=len(rows) or not math.isclose(raw['timestampS'],rig.time_s,abs_tol=1e-10,rel_tol=0):raise ValueError('Native accepted frame clock mismatch.')
                if not raw['numericalDiagnostics']['linearSolveCompleted'] or raw['numericalDiagnostics']['relativeLinearResidual']>1e-10:
                    raise ValueError('Native linear solve backward-error guard failed.')
                temporal=raw.get('experimentalTemporalDiagnostics',{})
                if temporal.get('branchId')!=resolved['temporal_algorithm_branch'] or temporal.get('step')!=raw['step'] or temporal.get('pointCacheLastCaptureStep')!=raw['step']:
                    raise ValueError('BDF2 actual derivative/cache recorder contract missing or mismatched.')
                if raw.get('actualNativeForceAssemblyParts',{}).get('step')!=raw['step']:
                    raise ValueError('Actual native force/moment assembly contribution recording missing.')
                raw['experimentalStorageDiagnostics']=(aero.storage_diagnostics() if hasattr(aero,'storage_diagnostics') else {'policy':'declared eager BDF2 native storage'})
                perwing=[]
                for side in ('left','right'):
                    wing=raw['wings'][side]
                    wrench=np.r_[wing['forceWorldN'],wing['momentAboutCgWorldNm']]
                    if not np.isfinite(wrench).all():raise ValueError('Nonfinite native independent signed wrench.')
                    perwing.append(wrench)
                    mesh=np.asarray(raw['meshesWorldM'][side])
                    velocity=np.zeros_like(mesh) if previous_mesh is None else (mesh-previous_mesh[side])/dt
                    raw.setdefault('surfaceVelocityWorldMps',{})[side]=velocity.tolist()
                previous_mesh={side:np.asarray(raw['meshesWorldM'][side]) for side in ('left','right')}
                # Runtime evidence of actual mutual-induction blocks, not inferred from names.
                matrix=aero.solver._currentGridWingWingInfluences__E
                count=config.span_panels*config.chord_panels
                if matrix.shape!=(2*count,2*count) or not np.isfinite(matrix).all():
                    raise ValueError('Actual native all-ring influence matrix topology differs from paired wing configuration.')
                airplanes=aero.solver.current_airplanes
                if len(airplanes)!=1 or [w.name for w in airplanes[0].wings]!=['left','right']:
                    raise ValueError('Exact donor single-airplane left/right native surface branch required.')
                current_wake=np.asarray(aero.solver._current_wake_vortex_strengths)
                wake_influence=np.asarray(aero.solver._currentStackWakeWingInfluences__E)
                nonzero_wake_used=raw['step']>0 and current_wake.size>0 and bool(np.any(current_wake!=0.))
                if nonzero_wake_used:observed_nonzero_wake_use_frames+=1
                blocks={'leftFromRightMaxAbs':float(np.max(np.abs(matrix[:count,count:]))),
                        'rightFromLeftMaxAbs':float(np.max(np.abs(matrix[count:,:count]))),
                        'matrixShape':list(matrix.shape),'singleAirplaneWingOrder':['left','right'],
                        'nativeInfluenceMatrixAttribute':'_currentGridWingWingInfluences__E',
                        'allWakeRingCount':len(current_wake),
                        'maxAbsNativeWakeCirculationM2ps':float(np.max(np.abs(current_wake))) if current_wake.size else 0.,
                        'maxAbsNativeWakeNormalInfluenceMps':float(np.max(np.abs(wake_influence))),
                        'nonzeroSolvedWakeStrengthsUsedInCurrentNativeStep':nonzero_wake_used}
                raw.update(fixedVehicle=True,referencePointWorldM=list(rig.position_world_m),
                           liveStructuralStates=deepcopy(native_states),previousFixedInterval=previous_interval,
                           aerodynamicInteractionDiagnostics=blocks,methodBranch=config.method_branch,
                           implementationBranch=config.implementation_branch,
                           elasticInterface='independent native beam-Z only; empirical reconstructed membrane')
                stream.write(json.dumps(raw,separators=(',',':'),allow_nan=False)+'\n');stream.flush()
                compact={'step':raw['step'],'nativeTimeS':raw['timestampS'],'phaseRad':raw['unwrappedPhaseRad'],
                    'perWingWorldAboutReferenceWrench':np.asarray(perwing).tolist(),
                    'totalWorldWrench':np.asarray(perwing).sum(axis=0).tolist(),
                    'linearBackwardError':raw['numericalDiagnostics']['relativeLinearResidual'],
                    'maxElasticBeamZM':max(float(np.max(np.abs(np.asarray(native_states[s]['nodesAM'])[:,2]-np.asarray(native_states[s]['referenceNodesAM'])[:,2]))) for s in ('left','right')),
                    'interactionDiagnostics':blocks}
                rows.append(compact)
                if raw['step']%20==0 or raw['step']==steps-1:
                    print(json.dumps({'step':raw['step'],'timeS':raw['timestampS'],'signedForceWorldN':raw['forceWorldN'],'wallS':time.perf_counter()-started}),flush=True)
            beam={'dtS':dt/4,'numSteps':resolved['num_intervals']*4,'spanM':case.semi_span_m,
                  'meanChordM':reference,'elements':config.beam_elements,'stiffnessScale':config.stiffness_scale,
                  'thicknessM':config.effective_beam_thickness_m}
            with ExperimentalBoundedSharpySession() as session:
                structural_session=session
                write_json(output/'worker_ownership.json',{'containerName':session.name,'dockerClientPid':session.process.pid,
                    'createdByThisFreshBackend':True,'status':'running','nativeClosed':False})
                native_states=session.request({'command':'initialize',**{s:{**beam,'initialFrameMotion':motion(s,0.,rig)} for s in ('left','right')}})
                def advance(raw):
                    nonlocal native_states,rig,previous_interval,attempted_interval
                    nonlocal observed_completed_quarters,observed_completed_intervals
                    check_budget('before structural interval')
                    nodal,transfer=nodal_loads(raw)
                    start=rig.time_s;phase0=raw['unwrappedPhaseRad']
                    attempted_interval={'sourceNativeStep':raw['step'],'intervalStartS':start,'intervalEndS':start+dt,
                        'loadTransfer':transfer,'structuralSubsteps':[],'completed':False,'vehicleFixed':True}
                    for j in range(1,5):
                        check_budget('before native structural substep')
                        stage=replace(rig,time_s=start+j*dt/4);phase=phase0+phase_rate*j*dt/4
                        payload={'command':'advance',**{s:{'loadsA':np.asarray(nodal[s]).tolist(),**motion(s,phase,stage)} for s in ('left','right')}}
                        trial={'index':j,'timestampS':stage.time_s,'request':deepcopy(payload),'completed':False}
                        attempted_interval['structuralSubsteps'].append(trial)
                        solved=session.request(payload);trial['nativeStates']=deepcopy(solved)
                        for s in ('left','right'):
                            if solved[s]['step']!=raw['step']*4+j or not math.isclose(solved[s]['timestampS'],stage.time_s,abs_tol=1e-10,rel_tol=0):raise ValueError('Independent SHARPy substep clocks differ.')
                        trial['completed']=True;native_states=solved;observed_completed_quarters+=1
                    rig=replace(rig,time_s=start+dt)
                    attempted_interval['completed']=True;previous_interval=attempted_interval
                    observed_completed_intervals+=1
                    return geometry()
                aero=adapter.ModernExternalPteraStreamingSession(reference_chord_m={'left':reference,'right':reference},
                    wake_marker_velocity_world_mps=config.wake_marker_velocity_world_mps,dt_s=dt,num_steps=steps,
                    max_wake_rows=resolved['max_wake_rows'],ambient_world_mps=config.physical_ambient_world_mps,
                    prescribed_wake=False,diagnostics_stride=config.diagnostics_stride,wake_output_stride=config.wake_output_stride)
                aero.run(geometry(),advance,record)
                check_budget('after final native return')
    except Exception as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'attemptedFixedInterval':attempted_interval}
        write_json(output/'failure.json',failure)
    if structural_session is not None:
        write_json(output/'worker_ownership.json',{'containerName':structural_session.name,
            'dockerClientPid':structural_session.process.pid,'createdByThisFreshBackend':True,
            'status':'after_owned_context_close','actualDockerClientExitCode':structural_session.process.poll(),
            'nativeClosed':structural_session.process.poll() is not None})
    completed=failure is None and len(rows)==resolved['num_frames']
    metrics={'completedNativeFrames':len(rows),'completedDurationS':rows[-1]['nativeTimeS'] if rows else 0.,
             'cycles':cycle_metrics(rows,config.frequency_hz) if rows else [],'numericalConvergenceEstablished':False,
             'physicalValidationEstablished':False,'sourceOrPortEquivalenceEstablished':False}
    write_json(output/'metrics.json',metrics)
    write_json(output/'quality_checks.json',{'status':'implementation_completed' if completed else 'failed',
        'completeRequestedNativeHorizon':completed,
        'fourNativeStructuralStepsPerInterval':completed and observed_completed_intervals==resolved['num_intervals'] and observed_completed_quarters==4*resolved['num_intervals'],
        'observedCompletedPairedStructuralQuarterAdvances':observed_completed_quarters,
        'observedCompletedFixedIntervals':observed_completed_intervals,
        'requestedFixedIntervals':resolved['num_intervals'],
        'structuralCompletionDefinition':'Count only paired returned advances after both native step/time checks; do not infer from scheduled requests.',
        'vehicleFixed':True,'controllerEnabled':False,'hardwareMaterialQualified':False,
        'rodMechanicsImplemented':False,'fullMembraneMechanicsImplemented':False,
        'nativeWakeUsed':observed_nonzero_wake_use_frames>0,
        'observedFramesUsingNonzeroSolvedWakeCirculation':observed_nonzero_wake_use_frames,
        'wakeUseDefinition':'Accepted native step>0 with a nonempty actual wake-strength array containing nonzero solved circulation; the source kernel evaluates all these wake rings. Initial zero wake does not qualify.',
        'actualSingleAirplaneFullRingMatrixObserved':bool(rows),
        'crossWingNonzeroInfluenceBlockObserved':any(r['interactionDiagnostics']['leftFromRightMaxAbs']>0 or r['interactionDiagnostics']['rightFromLeftMaxAbs']>0 for r in rows),
        'rawWakeExportStride':config.wake_output_stride,
        'temporalAlgorithmBranch':resolved['temporal_algorithm_branch'],
        'actualDerivativeReturnAndNativeContributionCaptureRequired':True,
        'fullCoupledSecondOrderQualified':False})
    with (output/'history.csv').open('w',encoding='utf-8',newline='') as stream:
        stream.write('step,time_s,phase_rad,Fx_N,Fy_N,Fz_N,Mx_Nm,My_Nm,Mz_Nm,max_elastic_beam_z_m,linear_backward_error\n')
        for row in rows:stream.write(','.join(str(v) for v in [row['step'],row['nativeTimeS'],row['phaseRad'],*row['totalWorldWrench'],row['maxElasticBeamZM'],row['linearBackwardError']])+'\n')
    manifest=json.loads((output/'run_manifest.json').read_text(encoding='utf-8'))
    manifest.update(status='completed' if completed else 'failed',endedUtc=utc(),elapsedWallS=time.perf_counter()-started,
                    completedNativeFrames=len(rows),failure=failure,
                    rawOutputs={p.relative_to(output).as_posix():{'sha256':sha(p),'bytes':p.stat().st_size} for p in (output/'raw_outputs').glob('*')})
    write_json(output/'run_manifest.json',manifest)
    return {'output':str(output),'status':manifest['status'],'modelFingerprint':model_hash,**metrics,'failure':failure}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=('plan','run'))
    p.add_argument('--config',type=Path);p.add_argument('--output',type=Path);p.add_argument('--native-authorized',action='store_true')
    args=p.parse_args();cfg=FixedWingConfig.from_dict(json.loads(args.config.read_text(encoding='utf-8-sig'))) if args.config else FixedWingConfig()
    if args.command=='plan':print(json.dumps(cfg.resolved(),indent=2));return 0
    if args.output is None:p.error('run requires --output')
    result=run(cfg,args.output,native_authorized=args.native_authorized);print(json.dumps(result,indent=2))
    return 0 if result['status']=='completed' else 1

if __name__=='__main__':raise SystemExit(main())
