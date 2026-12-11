"""Controlled aerodynamic-only replay over frozen current UVLM/elastic-rate code.

No solver is launched on import, --prepare, or --check. run_replay is called only
by the parent's freshly owned command. Changed loads never re-drive SHARPy.
The fixed structural response is an explicit conditional diagnostic, not FSI.
"""
from __future__ import annotations

import argparse
import copy
import csv
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
import traceback
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
FROZEN = Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1')
CASE = FROZEN/'runs/l_5faaf4fb26764c8d/c_878f71703d0e40c5'
SOURCE_RESOLUTION = 640
SIDES = ('left','right')
SOURCE_FILES = (FROZEN/'elastic_interface.py', FROZEN/'elastic_aero.py',
                FROZEN/'coupled_backend_elastic.py',
                FROZEN.parent/'v3/transactional_aero/transactional_aero.py',
                FROZEN.parent/'v3/structural_interface/fixed_rig_interface.py',
                CASE/'case.json', CASE/'resolved_config.json',
                CASE/'run_manifest.json', CASE.parent/'execution_receipt.json',
                CASE.parent/'actual_retained_tool_terminal.json')


def bind(path):
    path=Path(path); raw=path.read_bytes()
    return {'path':str(path.resolve()),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def utc():
    return datetime.now(timezone.utc).isoformat()


def write(path, value):
    Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def verify_bindings(values):
    for item in values:
        if bind(item['path'])!=item:
            raise RuntimeError('Immutable source binding changed: '+item['path'])


def imports():
    """Import exact source-bound adapters; does not solve aero or structure."""
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(FROZEN))
    import elastic_interface as interface
    import elastic_aero as aero
    if Path(interface.__file__).resolve()!=FROZEN/'elastic_interface.py':
        raise RuntimeError('Wrong elastic interface module already imported')
    if Path(aero.__file__).resolve()!=FROZEN/'elastic_aero.py':
        raise RuntimeError('Wrong elastic aero module already imported')
    return interface,aero


def closed_source():
    terminal=json.loads((CASE.parent/'actual_retained_tool_terminal.json').read_text(encoding='utf-8-sig'))
    manifest=json.loads((CASE/'run_manifest.json').read_text(encoding='utf-8-sig'))
    receipt=json.loads((CASE.parent/'execution_receipt.json').read_text(encoding='utf-8-sig'))
    if terminal.get('exit_code')!=0 or terminal.get('session_id') is not None:
        raise RuntimeError('Reference retained terminal is not closed exit0')
    if manifest.get('status')!='completed' or receipt.get('status')!='completed':
        raise RuntimeError('Reference full research recording is not complete')
    if manifest['metrics']['acceptedRecordedFrames']!=7681:
        raise RuntimeError('Wrong reference recording horizon')
    return manifest


def prepare_recorded_prefix(destination, final_source_step=2560, stride=1):
    """Stream a bounded prefix once; retain actual states/meshes/rates/loads.

    Does not rehash or scan the full 4 GB source archive. The manifest's whole
    archive digest is identified as inherited, while every consumed source line
    is freshly hashed and before/after file metadata is checked.
    """
    if type(final_source_step)is not int or not 0<=final_source_step<=7680:
        raise ValueError('Explicit reference step between0 and7680 required')
    if type(stride)is not int or stride<1 or final_source_step%stride:
        raise ValueError('Positive exact source stride required')
    destination=Path(destination).resolve()
    if not destination.is_relative_to(HERE):
        raise ValueError('New extracted copies must stay under new_engine')
    manifest=closed_source()
    source=CASE/'raw_outputs/accepted_frames.jsonl.gz'
    source_meta=(source.stat().st_size,source.stat().st_mtime_ns)
    before=[bind(p) for p in SOURCE_FILES]
    destination.mkdir(parents=True,exist_ok=False)
    target=destination/'recorded_prefix.jsonl.gz'
    consumed=hashlib.sha256();kept=0;last=-1;read_bytes=0
    with gzip.open(source,'rb') as src,gzip.open(target,'wt',encoding='utf-8',compresslevel=1) as dst:
        for index,line in enumerate(src):
            consumed.update(line);read_bytes+=len(line)
            raw=json.loads(line)
            if raw['step']!=index:
                raise RuntimeError('Source prefix does not have monotonic recorded identities')
            if index%stride==0:
                motion=raw['elasticMotionInput']
                small={'sourceStep':index,'timeS':raw['timestampS'],
                       'phaseRad':raw['unwrappedPhaseRad'],
                       'sourceLineSha256':hashlib.sha256(line).hexdigest(),
                       'liveStructuralStates':raw['liveStructuralStates'],
                       'meshesWorldM':raw['meshesWorldM'],
                       'elasticMotionInput':motion,
                       'wings':{side:{key:raw['wings'][side][key] for key in
                                      ('forceWorldN','momentAboutCgWorldNm')} for side in SIDES}}
                dst.write(json.dumps(small,separators=(',',':'),allow_nan=False)+'\n')
                kept+=1
            last=index
            if index==final_source_step:
                break
    if last!=final_source_step:
        raise RuntimeError('Reference archive ended before requested bounded prefix')
    if source_meta!=(source.stat().st_size,source.stat().st_mtime_ns):
        raise RuntimeError('Reference archive metadata changed during extraction')
    verify_bindings(before)
    result={'schema':'bounded-actual-structural-response-prefix-v1','createdUtc':utc(),
            'sourceCase':str(CASE),'sourceBindingsBefore':before,'sourceBindingsAfter':before,
            'sourceArchive':{'path':str(source),'bytes':source_meta[0],
                'mtimeNsBeforeAfter':source_meta[1],
                'wholeArchiveSha256InheritedFromClosedManifest':manifest['outputs']['raw_outputs/accepted_frames.jsonl.gz']['sha256'],
                'wholeArchiveRehashedByThisExtraction':False},
            'consumedUncompressedPrefixSha256':consumed.hexdigest(),
            'consumedUncompressedBytes':read_bytes,'finalSourceStep':last,'sourceStride':stride,
            'keptFrames':kept,'referenceStepsPerCycle':640,'frequencyHz':25.,
            'arraysAreActualRetainedNativeStatesAndMeshes':True,
            'syntheticIntermediateFramesCreated':False,'aeroOrSHARPyExecuted':False,
            'data':bind(target),'script':bind(__file__)}
    write(destination/'prefix_manifest.json',result)
    return result


def read_prefix(manifest_path):
    manifest_path=Path(manifest_path)
    manifest=json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    verify_bindings(manifest['sourceBindingsBefore'])
    if bind(manifest['data']['path'])!=manifest['data']:
        raise RuntimeError('Extracted prefix bytes changed')
    with gzip.open(manifest['data']['path'],'rt',encoding='utf-8') as handle:
        rows={row['sourceStep']:row for row in map(json.loads,handle)}
    if len(rows)!=manifest['keptFrames']:
        raise RuntimeError('Extracted prefix row count differs')
    return manifest,rows


def make_provider(prefix_manifest, factor='baseline',value=None):
    """Fixed *recorded* structural response with one declared geometry/input factor.

    'membrane_flexibility' affects the frozen reconstruction/J map and is not
    described as pure camber. 'fixture_quaternion' is a physical fixture probe,
    not an established legacy installation. Forces always remain WORLD axes.
    """
    interface_module,_=imports()
    manifest,rows=read_prefix(prefix_manifest)
    cfg_values=json.loads((CASE/'case.json').read_text(encoding='utf-8-sig'))
    cfg_values.update(steps_per_cycle=640,cycle_count=12)
    change={}
    allowed={'baseline','ambient_world_mps','grid','twist_amplitude_deg',
             'twist_phase_deg','membrane_flexibility','fixture_quaternion','zero_elastic'}
    if factor not in allowed:
        raise ValueError('Unsupported factor; no implicit source-law replacement')
    if factor=='baseline' and value is not None:
        raise ValueError('Baseline has no altered factor value')
    if factor=='grid':
        if not isinstance(value,(tuple,list)) or len(value)!=2 or any(type(x)is not int or x<1 for x in value):
            raise ValueError('Grid must be explicit [span_panels,chord_panels]')
        change=dict(zip(('span_panels','chord_panels'),value));cfg_values.update(change)
    elif factor=='fixture_quaternion':
        change={'quaternion_body_to_world':value};cfg_values.update(change)
    elif factor in ('ambient_world_mps',):
        change={'physical_ambient_world_mps':value};cfg_values.update(change)
    elif factor in ('twist_amplitude_deg','twist_phase_deg','membrane_flexibility'):
        change={factor:value};cfg_values.update(change)
    elif factor=='zero_elastic':
        if value not in (None,True):raise ValueError('Zero elastic factor is explicitly true')
        change={'recorded_beam_displacement_and_rate':'set to zero in geometry provider only'}
    cfg=interface_module.FixedWingConfig.from_dict(cfg_values)
    interface=interface_module.ElasticRigInterface(cfg,cfg.resolved())
    import numpy as np

    def frame(source_step):
        if source_step not in rows:
            raise ValueError('Requested time lacks an actual stored structural state')
        row=rows[source_step];native=row['liveStructuralStates']
        if factor=='zero_elastic':
            native=copy.deepcopy(native)
            for side in SIDES:
                s=native[side];s['nodesAM']=copy.deepcopy(s['referenceNodesAM'])
                for key in ('velocityAMps','accelerationAMps2'):
                    s[key]=np.zeros_like(s[key],dtype=float).tolist()
        result=interface.frame_at(row['timeS'],native)
        # Exact input-equivalence check only for the unchanged reference map.
        if factor in ('baseline','ambient_world_mps'):
            for side in SIDES:
                if not np.array_equal(getattr(result,side+'_world_m'),np.asarray(row['meshesWorldM'][side])):
                    raise RuntimeError('Unchanged geometry regeneration differs from actual accepted vertices')
                for key,attr in [('elasticMeshWorldM','elastic_mesh_world_m'),('elasticRateWorldMps','elastic_rate_world_mps')]:
                    if not np.array_equal(getattr(result,attr)[side],np.asarray(row['elasticMotionInput'][key][side])):
                        raise RuntimeError('Unchanged elastic displacement/rate differs from recorded actual input')
        return result
    return {'frame':frame,'cfg':cfg,'interface':interface,'rows':rows,'prefix':manifest,
            'factor':factor,'value':value,'changes':change,
            'scope':'conditional aerodynamic replay with fixed recorded structural response; no re-solved SHARPy',
            'sourceStructuralStepResolution':640,
            'geometryFactorLegacyEquivalenceEstablished':False}


def six_loads(raw,side):
    return [*raw['wings'][side]['forceWorldN'],*raw['wings'][side]['momentAboutCgWorldNm']]


def run_replay(destination, *, prefix_manifest, owner_guard, protocol_path,
               factor='baseline',value=None,steps_per_cycle=80,cycles=4,
               interval_limit=None,wall_budget_s=7200.,provider_factory=None):
    """One native-aerodynamic command; no automatic next case or coupled engine.

    owner_guard(stage:str) must verify the parent's current fresh ownership and
    resource state; this module does not adopt old locks or own external PIDs.
    provider_factory may be a separately source-bound legacy-law provider only
    after parent review. Its returned object must follow make_provider contract.
    """
    if not callable(owner_guard):raise ValueError('Fresh parent ownership guard is mandatory')
    if type(steps_per_cycle)is not int or steps_per_cycle<4 or 640%steps_per_cycle:
        raise ValueError('Time resolution must exactly subsample the actual640-step source')
    if type(cycles)is not int or not 1<=cycles<=12:
        raise ValueError('Explicit1..12cycles required')
    if not math.isfinite(wall_budget_s) or wall_budget_s<=0:
        raise ValueError('Explicit positive operational wall budget required')
    count=steps_per_cycle*cycles
    if interval_limit is not None:
        if type(interval_limit)is not int or not 1<=interval_limit<=count:raise ValueError('Invalid prefix limit')
        count=interval_limit
    destination=Path(destination).resolve()
    if not destination.is_relative_to(HERE):raise ValueError('Outputs must remain under independent new_engine')
    protocol=bind(protocol_path);owner_guard('before-import-or-solve')
    interface_module,aero_module=imports()
    provider=(provider_factory or make_provider)(prefix_manifest,factor,value)
    cfg=provider['cfg'];stride=640//steps_per_cycle
    required=range(0,count*stride+1,stride)
    if any(x not in provider['rows'] for x in required):
        raise ValueError('Actual extracted structural history does not cover every requested clock')
    bindings=[bind(p) for p in SOURCE_FILES]+[bind(__file__),bind(prefix_manifest)]
    destination.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();stamp=utc();failure=None;accepted=0;history=[];aero=None
    fields=['step','source_step','time_s','phase_rad']+[side+'_'+key for side in (*SIDES,'total')
             for key in ('Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm')]
    manifest={'schema':'controlled-current-aerodynamic-only-replay-v1','status':'admitted',
              'startedUtc':stamp,'protocol':protocol,'sourceBindings':bindings,
              'factor':factor,'factorValue':value,'explicitChanges':provider['changes'],
              'stepsPerCycle':steps_per_cycle,'requestedCycles':cycles,'requestedIntervals':count,
              'sourceStride':stride,'scope':provider['scope'],'SHARPyRecomputed':False,
              'aerodynamicLoadsFeedBackToRecordedGeometry':False,
              'allSignedLoadsRetainedInCommonWORLDFrame':True,
              'liftDefinition':'signed WORLD +Z; no force rescaling, sign correction or baseline fitting',
              'preservedNumerics':'exact source-bound ElasticTransactionalAero BDF2/startup/force/core/joint-wing/imposed-wake kernels',
              'ambientWorldMps':list(cfg.physical_ambient_world_mps),
              'wakeMarkerWorldMps':list(cfg.wake_marker_velocity_world_mps),
              'wakePeriods':cfg.wake_periods,'resolvedGeometryConfiguration':cfg.resolved(),
              'sourceResolvedStepsPerCycle':640,'nativeConvergenceEstablished':False,
              'physicalValidationEstablished':False,'fullOldArchiveReproductionEstablished':False}
    write(destination/'run_manifest.json',manifest)
    import numpy as np
    try:
        with (destination/'history.csv').open('w',newline='',encoding='utf-8') as out:
            writer=csv.writer(out);writer.writerow(fields)
            aero=aero_module.ElasticTransactionalAero(
                reference_chord_m={s:provider['interface'].reference_chord_m for s in SIDES},
                wake_marker_velocity_world_mps=cfg.wake_marker_velocity_world_mps,
                dt_s=1/(cfg.frequency_hz*steps_per_cycle),num_steps=count+1,
                max_wake_rows=cfg.wake_periods*steps_per_cycle,
                ambient_world_mps=cfg.physical_ambient_world_mps,
                diagnostics_stride=cfg.diagnostics_stride,include_wake=False)
            for i in range(count+1):
                if i%16==0:owner_guard('before-aerodynamic-step-'+str(i))
                if time.perf_counter()-started>wall_budget_s:raise TimeoutError('Replay wall budget exceeded')
                f=provider['frame'](i*stride)
                if i==0:raw=aero.initialize(f)
                else:
                    aero.begin_endpoint(f);aero.evaluate_trial(f);raw=aero.accept(include_wake=False)
                if raw['step']!=i or abs(raw['timestampS']-i/(cfg.frequency_hz*steps_per_cycle))>1e-10:
                    raise RuntimeError('Actual native returned clock differs')
                sides=[six_loads(raw,s) for s in SIDES];total=np.sum(sides,axis=0).tolist()
                values=[i,i*stride,raw['timestampS'],raw['unwrappedPhaseRad'],*sides[0],*sides[1],*total]
                if not np.isfinite(values).all():raise RuntimeError('Nonfinite actual force or clock')
                writer.writerow(values);out.flush();history.append(values);accepted+=1
            write(destination/'aerodynamic_diagnostics.json',aero.diagnostics())
        owner_guard('after-complete-aerodynamic-replay')
    except Exception as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        write(destination/'failure.json',failure)
    finally:
        verify_bindings(bindings)
        if bind(protocol_path)!=protocol:raise RuntimeError('Frozen protocol changed during replay')
    data=np.asarray(history,dtype=float);cycles_report=[]
    for c in range(1,cycles+1):
        lo=(c-1)*steps_per_cycle;hi=c*steps_per_cycle
        if len(data)<=hi:break
        mean=np.trapezoid(data[lo:hi+1,4:],data[lo:hi+1,2],axis=0)*cfg.frequency_hz
        cycles_report.append({'cycle':c,'windowS':[lo/(cfg.frequency_hz*steps_per_cycle),hi/(cfg.frequency_hz*steps_per_cycle)],
                              'signedMean18ComponentsSI':mean.tolist(),
                              'signedPairLiftMeanMN':float(mean[14]*1000)})
    comparison=None
    if factor=='baseline' and steps_per_cycle==640:
        errors=[]
        for values in history:
            row=provider['rows'][int(values[1])]
            recorded=[[*row['wings'][s]['forceWorldN'],*row['wings'][s]['momentAboutCgWorldNm']] for s in SIDES]
            errors.append(float(np.max(np.abs(np.asarray(values[4:16])-np.asarray(recorded).reshape(-1)))))
        comparison={'scope':'same recorded geometry/rates/time and frozen aero; implementation comparison only',
                    'maximumAbsoluteComponentDifferenceSI':max(errors,default=None),
                    'comparedFrames':len(errors),'thresholdOrPassClaimAdded':False}
    metrics={'status':'completed' if failure is None and accepted==count+1 else 'failed',
             'acceptedAerodynamicFrames':accepted,'elapsedWallS':time.perf_counter()-started,
             'completeCycleMeans':cycles_report,'baselineRecordedLoadComparison':comparison,
             'physicalValidationEstablished':False,'nativeConvergenceEstablished':False,
             'numericalThresholdsChanged':False,'failure':failure}
    write(destination/'metrics.json',metrics)
    manifest.update(status=metrics['status'],finishedUtc=utc(),metrics=metrics,
                    protectedSourcesUnchanged=True,outputs=[bind(p) for p in destination.iterdir()
                    if p.is_file() and p.name!='run_manifest.json'])
    write(destination/'run_manifest.json',manifest)
    return metrics


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',type=Path)
    mode.add_argument('--check',type=Path)
    parser.add_argument('--final-source-step',type=int,default=32)
    parser.add_argument('--stride',type=int,default=1)
    args=parser.parse_args()
    if args.prepare:
        result=prepare_recorded_prefix(args.prepare,args.final_source_step,args.stride)
        print(json.dumps({'prepared':result['data'],'keptFrames':result['keptFrames'],'nativeSolverExecuted':False}))
    else:
        provider=make_provider(args.check)
        for step in provider['rows']:provider['frame'](step)
        print(json.dumps({'checkedRecordedFrames':len(provider['rows']),
                          'actualVerticesAndElasticRatesBitwiseEqual':True,'nativeSolverExecuted':False}))


if __name__=='__main__':main()
