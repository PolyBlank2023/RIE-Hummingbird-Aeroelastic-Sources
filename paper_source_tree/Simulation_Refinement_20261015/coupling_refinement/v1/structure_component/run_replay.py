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
from common import V4, absent, sha, utc, write, load


def run(output, aerodynamic_output, mode='full_drive', *, checkpoint_probes=True):
    import numpy as np
    donor=V4/'01_sources/donor_native'
    sys.path[:0]=[str(donor),str(HERE)]
    from guarded_session import GuardedSharpySession
    source=Path(aerodynamic_output).resolve()
    meta=load(source/'drive_metadata.json')
    aero_manifest=load(source/'run_manifest.json')
    if mode not in ('full_drive','bounded_cycle2','zero_aerodynamic_load'):
        raise ValueError('Explicit structural component mode required')
    if aero_manifest['status']!='completed' and mode=='full_drive':
        raise ValueError('Full structural replay needs a completed fresh aerodynamic source')
    drive_path=source/'structural_drive.jsonl.gz'
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    count=meta['requestedIntervals'];dt=meta['intervalDtS'];subdt=dt/4
    steps_per_cycle=round(1/(25*dt))
    if count!=12*steps_per_cycle or steps_per_cycle!=320 or meta['structuralSubsteps']!=4:
        raise ValueError('This initial isolation uses the exact failed 320-step/12-cycle/four-quarter case')
    source_binding={str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in (source/'drive_metadata.json',source/'run_manifest.json',drive_path)}
    manifest=dict(schema='native-open-loop-structural-component-v1',startedUtc=utc(),status='initializing',mode=mode,
        sourceBindings=source_binding,initializeRequest=meta['initializeRequest'],requestedIntervals=count,
        structuralDtS=subdt,fixedVehicle=True,aerodynamicEngineLaunched=False,feedbackToAerodynamics=False,
        beamOrDampingChanged=False,positiveNativeConvergenceFlagAvailable=False,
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
                for index in range(count):
                    original=json.loads(next(drive))
                    if original['sourceNativeStep']!=index or len(original['structuralSubsteps'])!=4:
                        raise ValueError('Fresh aerodynamic drive clocks/topology changed')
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
                        if checkpoint_probes and expected_step in (1,1281):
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
                            if not g or g['nativeFailureMarkerObserved'] or not g['finiteArraysPassed']:
                                raise ValueError('Native failure diagnostic or nonfinite structural state')
                            compact.extend([float(np.max(np.abs(np.asarray(s['nodesAM'])-reference))),
                                float(np.max(np.abs(np.asarray(s['nodesAM'])[:,2]-reference[:,2]))),
                                float(np.max(np.abs(s['velocityAMps']))),float(np.max(np.abs(s['accelerationAMps2']))),
                                float(np.max(np.abs(s['q']))),float(np.max(np.abs(s['dqdt']))),float(np.max(np.abs(s['dqddt']))),
                                float(np.max(np.abs(s['appliedNodalWrenchA'])))])
                        states.write(json.dumps(dict(acceptedNativeStep=expected_step,sourceAeroStep=index,quarter=j+1,states=returned),separators=(',',':'),allow_nan=False)+'\n')
                        rows.append([expected_step,expected_step*subdt,*compact]);completed+=1
                    if (index+1)%steps_per_cycle==0:
                        print(json.dumps(dict(component='structure_only',mode=mode,completedCycles=(index+1)//steps_per_cycle,
                            nativeQuarterSteps=completed,lastMaxBeamZ=rows[-1][3],wallS=time.perf_counter()-started)),flush=True)
                    if time.perf_counter()-started>3600:raise TimeoutError('Structural component wall guard exceeded')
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
        w=csv.writer(stream);w.writerow(['native_step','time_s']+[s+'_'+f for s in ('left','right') for f in ('max_displacement_m','max_beam_z_m','max_velocity_mps','max_acceleration_mps2','max_q','max_dqdt','max_dqddt','max_applied_nodal_component')]);w.writerows(rows)
    ok=failure is None and completed==count*4 and ownership and ownership['nativeClosed'] and ownership['ownedContainerFinalCheck']['confirmedAbsent']
    manifest.update(status='completed' if ok else 'failed',endedUtc=utc(),elapsedWallS=time.perf_counter()-started,
        acceptedNativeQuarterSteps=completed,requestedNativeQuarterSteps=count*4,
        checkpointProbesPassed=len(probes),failure=failure,ownership=ownership)
    manifest['outputs']={p.name:dict(sha256=sha(p),bytes=p.stat().st_size) for p in output.iterdir() if p.is_file() and p.name!='run_manifest.json'}
    write(output/'run_manifest.json',manifest)
    return dict(status=manifest['status'],output=str(output),acceptedNativeQuarterSteps=completed,failure=failure)
