"""Independent open-loop native structural replay; never runs aerodynamics."""
from copy import deepcopy
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from common import ROOT, V4, absent, sha, utc, write, load


def validate_interval(interval, index, dt, initial_loads=None):
    """Validate the actual saved endpoint ramp before any native mutation."""
    import numpy as np
    if (interval['sourceNativeStep'] != index or interval['sourceEndpointNativeStep'] != index + 1
            or len(interval['structuralSubsteps']) != 4
            or interval['endpointLoadPolicy'] != 'Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint; four native h/4 advances'):
        raise ValueError('Fresh aerodynamic endpoint drive clocks/topology/policy changed')
    start, endpoint = interval['startEndpoint'], interval['endEndpoint']
    if start['sourceNativeStep'] != index or endpoint['sourceNativeStep'] != index + 1:
        raise ValueError('Endpoint-native source indexing differs')
    if (interval['intervalStartS'] != (4*index)*(dt/4)
            or interval['intervalEndS'] != (4*index+4)*(dt/4)):
        raise ValueError('Endpoint ramp interval clock differs')
    if initial_loads is not None and any(not np.array_equal(np.asarray(start['generalizedLoadsA'][s]),
            np.asarray(initial_loads[s])) for s in ('left','right')):
        raise ValueError('Initial or consecutive endpoint generalized loads changed')
    for j, quarter in enumerate(interval['structuralSubsteps'], 1):
        fraction = j/4
        t = (4*index+j)*(dt/4)
        if quarter['index'] != j or quarter['loadFraction'] != fraction or quarter['timestampS'] != t:
            raise ValueError('Structural quarter must retain canonical clock and ramp fraction')
        for side in ('left','right'):
            expected = (1-fraction)*np.asarray(start['generalizedLoadsA'][side])+fraction*np.asarray(endpoint['generalizedLoadsA'][side])
            actual = np.asarray(quarter['request'][side]['loadsA'])
            if expected.shape != (21,6) or not np.isfinite(expected).all() or not np.array_equal(actual, expected):
                raise ValueError('Actual saved generalized quarter load differs from endpoint ramp')
            if quarter['request'][side]['phaseRad'] != 2*math.pi*25*t:
                raise ValueError('Structural quarter phase differs from the canonical clock')
    return endpoint['generalizedLoadsA']


def run(output, aerodynamic_output, mode='full_drive', *, checkpoint_probes=True, wall_budget_s=None):
    import numpy as np
    donor=V4/'01_sources/donor_native'
    sys.path[:0]=[str(donor),str(HERE)]
    from guarded_session import GuardedSharpySession
    source=Path(aerodynamic_output).resolve()
    meta=load(source/'drive_metadata.json')
    aero_manifest=load(source/'run_manifest.json')
    if mode not in ('full_drive','bounded_cycle2','zero_aerodynamic_load'):
        raise ValueError('Explicit structural component mode required')
    if aero_manifest['status']!='completed' or aero_manifest['schema']!='true-aero-only-component640-v1':
        raise ValueError('Full structural replay needs a completed fresh aerodynamic source')
    drive_path=source/'structural_drive.jsonl.gz'
    output=Path(output).resolve()
    if not output.is_relative_to(ROOT) or output.exists() or source.parent != output.parent:
        raise ValueError('Fresh structural output and its newly generated aero source must share this sequence folder')
    output.mkdir(parents=True,exist_ok=False)
    count=meta['requestedIntervals'];dt=meta['intervalDtS'];subdt=dt/4
    steps_per_cycle=round(1/(25*dt))
    if (count!=7680 or steps_per_cycle!=640 or dt!=.0000625 or meta['structuralSubsteps']!=4
            or meta['aeroSampleRateHz']!=16000 or meta['aeroNyquistHz']!=8000
            or aero_manifest['completedNativeFrames']!=7681):
        raise ValueError('This matched isolation requires640-step/12-cycle/four-quarter native drive')
    expected_drive=aero_manifest['outputs']['structural_drive.jsonl.gz']
    if sha(drive_path)!=expected_drive['sha256'] or drive_path.stat().st_size!=expected_drive['bytes']:
        raise ValueError('Fresh completed aerodynamic drive differs from its source manifest')
    original_budget=3600.
    effective_budget=original_budget if wall_budget_s is None else float(wall_budget_s)
    if not math.isfinite(effective_budget) or effective_budget<=0:
        raise ValueError('Finite positive operational structural wall budget required')
    source_binding={str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in (source/'drive_metadata.json',source/'run_manifest.json',drive_path)}
    manifest=dict(schema='native-open-loop-structural-component640-v1',startedUtc=utc(),status='initializing',mode=mode,
        sourceBindings=source_binding,initializeRequest=meta['initializeRequest'],requestedIntervals=count,
        structuralDtS=subdt,fixedVehicle=True,aerodynamicEngineLaunched=False,feedbackToAerodynamics=False,
        beamOrDampingChanged=False,positiveNativeConvergenceFlagAvailable=False,
        originalConfigurationWallBudgetS=original_budget,effectiveOperationalWallBudgetS=effective_budget,
        operationalOverrideScope='Elapsed host wall-time abort guard only; numerical and physical settings unchanged',
        endpointLoadPolicy=meta['endpointLoadPolicy'],initialLoadConvention=meta['initialLoadConvention'],
        matchedIntervalSource=meta['matchedIntervalSource'],matchedIntervalSourceSha256=meta['matchedIntervalSourceSha256'],
        nativeCheckpointProbeQuarterStepsRequested=[1,2561] if checkpoint_probes else [],
        aeroSampleRateHz=16000.,aeroNyquistHz=8000.,structuralSampleRateHz=64000.,structuralNyquistHz=32000.,
        completionMeaning='Requested native horizon returned, finite screen passed, no explicit native failure diagnostic observed. No positive native convergence proof.')
    write(output/'run_manifest.json',manifest)
    completed=0;failure=None;session=None;probes=[];last=None;started=time.perf_counter()
    rows=[]
    try:
        periodic=None
        if mode=='bounded_cycle2':
            with gzip.open(drive_path,'rt',encoding='utf-8') as stream:
                prefix=[json.loads(next(stream)) for _ in range(2*steps_per_cycle)]
            periodic=prefix[steps_per_cycle:2*steps_per_cycle]
            manifest['prescribedDriveDefinition']='Original first cycle, then the fresh aero second-cycle A-frame loads repeated. Root motion remains the supplied harmonic motion; no live feedback or smoothing.'
        with GuardedSharpySession(output/'native_diagnostics') as session:
            write(output/'worker_ownership.json',dict(containerName=session.name,dockerClientPid=session.process.pid,createdByThisSequence=True,status='running'))
            initial=session.request(deepcopy(meta['initializeRequest']))
            reference=np.asarray(meta['referenceNodesAM'])
            for side in ('left','right'):
                if not np.array_equal(np.asarray(initial[side]['referenceNodesAM']),reference):
                    raise ValueError('Native generated beam reference differs from prescribed-load projection reference')
            write(output/'initial_native_state.json',initial)
            with gzip.open(drive_path,'rt',encoding='utf-8') as drive, gzip.open(output/'native_structure_states.jsonl.gz','wt',encoding='utf-8',compresslevel=1) as states:
                previous_loads=meta['initialGeneralizedLoadsA']
                for index in range(count):
                    original=json.loads(next(drive))
                    previous_loads=validate_interval(original,index,dt,previous_loads)
                    interval=deepcopy(original)
                    if periodic is not None and index>=steps_per_cycle:
                        prescribed=periodic[(index-steps_per_cycle)%steps_per_cycle]
                        for quarter,pq in zip(interval['structuralSubsteps'],prescribed['structuralSubsteps']):
                            for side in ('left','right'):quarter['request'][side]['loadsA']=pq['request'][side]['loadsA']
                    for j,quarter in enumerate(interval['structuralSubsteps']):
                        request=deepcopy(quarter['request'])
                        if mode=='zero_aerodynamic_load':
                            for side in ('left','right'):request[side]['loadsA']=np.zeros_like(request[side]['loadsA'],dtype=float).tolist()
                        expected_step=index*4+j+1
                        if checkpoint_probes and expected_step in (1,2561):
                            probe=session.request({**deepcopy(request),'command':'checkpoint_probe'})
                            if probe['netPhysicalStepsAccepted']!=0 or not probe['comparison']['allObservedArraysExactlyEqual']:
                                raise ValueError('Actual native checkpoint replay was not exact')
                            probes.append(dict(beforeRequestedNativeStep=expected_step,result=probe))
                            write(output/('checkpoint_probe_%05d.json'%expected_step),probes[-1])
                        last=dict(intervalIndex=index,quarterIndex=j+1,expectedStep=expected_step,request=request)
                        returned=session.request(request)
                        compact=[]
                        for side in ('left','right'):
                            s=returned[side];g=s['structuralGuard']
                            if s['step']!=expected_step or not math.isclose(s['timestampS'],expected_step*subdt,abs_tol=1e-10,rel_tol=0):
                                raise ValueError('Actual structural clock differs from requested independent replay')
                            if not g or not g['nativeStepReturned'] or g['nativeFailureMarkerObserved'] or not g['finiteArraysPassed']:
                                raise ValueError('Native failure diagnostic or nonfinite structural state')
                            compact.extend([float(np.max(np.abs(np.asarray(s['nodesAM'])-reference))),
                                float(np.max(np.abs(np.asarray(s['nodesAM'])[:,2]-reference[:,2]))),
                                float(np.max(np.abs(s['velocityAMps']))),float(np.max(np.abs(s['accelerationAMps2']))),
                                float(np.max(np.abs(s['q']))),float(np.max(np.abs(s['dqdt']))),float(np.max(np.abs(s['dqddt']))),
                                float(np.max(np.abs(s['appliedNodalWrenchA']))),
                                float(np.asarray(s['nodesAM'])[-1,2]-reference[-1,2]),
                                float(np.asarray(s['velocityAMps'])[-1,2]),
                                float(np.asarray(s['accelerationAMps2'])[-1,2])])
                        states.write(json.dumps(dict(acceptedNativeStep=expected_step,sourceAeroStep=index,quarter=j+1,states=returned),separators=(',',':'),allow_nan=False)+'\n')
                        rows.append([expected_step,expected_step*subdt,*compact]);completed+=1
                    if (index+1)%steps_per_cycle==0:
                        print(json.dumps(dict(component='structure_only',mode=mode,completedCycles=(index+1)//steps_per_cycle,
                            nativeQuarterSteps=completed,lastMaxBeamZ=rows[-1][3],wallS=time.perf_counter()-started)),flush=True)
                    if time.perf_counter()-started>effective_budget:raise TimeoutError('Operational structural component wall guard exceeded')
                try:next(drive)
                except StopIteration:pass
                else:raise ValueError('Aerodynamic source contains unexpected extra intervals')
    except Exception as exc:
        failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),lastAttemptedQuarter=last)
        write(output/'failure.json',failure)
    if session is not None:
        ownership=dict(containerName=session.name,dockerClientPid=session.process.pid,createdByThisSequence=True,
            status='after_owned_close',actualDockerClientExitCode=session.process.poll(),nativeClosed=session.process.poll() is not None)
        ownership['ownedContainerFinalCheck']=absent(session.name)
        write(output/'worker_ownership.json',ownership)
    else:ownership=None
    with (output/'history.csv').open('w',newline='',encoding='utf-8') as stream:
        w=csv.writer(stream);w.writerow(['native_step','time_s']+[s+'_'+f for s in ('left','right') for f in ('max_displacement_m','max_beam_z_m','max_velocity_mps','max_acceleration_mps2','max_q','max_dqdt','max_dqddt','max_applied_nodal_component','tip_displacement_z_m','tip_velocity_z_mps','tip_acceleration_z_mps2')]);w.writerows(rows)
    ok=failure is None and completed==count*4 and ownership and ownership['actualDockerClientExitCode']==0 and ownership['nativeClosed'] and ownership['ownedContainerFinalCheck']['confirmedAbsent']
    manifest.update(status='completed' if ok else 'failed',endedUtc=utc(),elapsedWallS=time.perf_counter()-started,
        acceptedNativeQuarterSteps=completed,requestedNativeQuarterSteps=count*4,
        checkpointProbesPassed=len(probes),successfulCheckpointProbeQuarterSteps=[p['beforeRequestedNativeStep'] for p in probes],
        failure=failure,ownership=ownership)
    manifest['outputs']={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in output.iterdir() if p.is_file() and p.name!='run_manifest.json'}
    write(output/'run_manifest.json',manifest)
    return dict(status=manifest['status'],output=str(output),acceptedNativeQuarterSteps=completed,failure=failure)
