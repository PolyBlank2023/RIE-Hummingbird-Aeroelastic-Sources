"""Prospective closed-only640 component reader; never runs native engines.

Runtime contract will be pinned before readiness. Only this fresh component
suite can supply inputs. Coupled-family or historical results are not reused.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime,timezone
import gzip
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE))
import component_spectra as spectral
shared=spectral.shared
read,write,sha,binding,require=shared.read,shared.write,shared.sha,shared.binding,shared.require
AXES,GROUPS=shared.AXES,shared.GROUPS
ROOT_SCHEMA='components640-sequence-v1'
AERO_SCHEMA='true-aero-only-component640-v1'
STRUCTURE_SCHEMA='native-open-loop-structural-component640-v1'
RUNTIME_CONTRACT_READY=True
ENDPOINT_POLICY='Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint; four native h/4 advances'
INITIAL_CONVENTION='Q_0 is the mapped actual native cold-start aerodynamic frame 0; no zero-load replacement'
MATCHED_SOURCE=ROOT.parent/'v3/structural_interface/fixed_rig_interface.py'
READINESS_PATH=ROOT/'source_readiness.json'
READINESS_SHA='63d7d65b5c8dee78e82366b157036e649c9d479b981cc3f1786f91a2062d5704'


def closed_driver_metadata(receipt,terminal):
    require(receipt.get('schema')==ROOT_SCHEMA and receipt.get('status')=='completed'
            and receipt.get('actualDriverExitCode')==0 and receipt.get('ownershipReleased') is True
            and receipt.get('nativeLaunched') is True and bool(receipt.get('endedUtc'))
            and receipt.get('failure') is None,
            'Wait for the fresh640 component driver to actually complete and release ownership.')
    require(terminal.get('exit_code')==0 and terminal.get('session_id') is None,
            'Actual retained new640 component command has not been observed exitingzero.')


def validate_interpolation_metadata(meta,manifest,receipt):
    require(meta.get('schema')=='prescribed-native-aero-structural-drive640-v1'
            and meta.get('requestedIntervals')==7680 and meta.get('stepsPerCycle')==640
            and meta.get('structuralSubsteps')==4 and meta.get('frequencyHz')==25
            and meta.get('intervalDtS')==1/16000
            and meta.get('initialLoadSourceNativeStep')==0,
            'Fresh endpoint drive metadata has another resolution/clock/initial frame.')
    require(meta.get('endpointLoadPolicy')==manifest.get('endpointLoadPolicy')==receipt.get('endpointLoadPolicy')==ENDPOINT_POLICY
            and meta.get('initialLoadConvention')==manifest.get('initialLoadConvention')==receipt.get('initialLoadConvention')==INITIAL_CONVENTION,
            'Actual structural replay must use the matched quarter-endpoint ramp and actual cold-startQ0.')


def _verify_file(directory,manifest,name):
    path=(directory/name).resolve()
    require(path.is_relative_to(directory) and path.is_file(),'Bound compact output escaped this fresh component.')
    require(not name.endswith('.gz') or name=='history.csv.gz','Raw native archives are not compact analysis inputs.')
    record=manifest['outputs'][name]
    require(path.stat().st_size==record['bytes'] and sha(path)==record['sha256'],
            'Compact recorded output differs from its completed manifest: '+name)
    return path


def _csv(path,required):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream);header=reader.fieldnames;rows=list(reader)
    require(header and len(header)==len(set(header)) and set(required)<=set(header),'Native compact CSV schema is incomplete.')
    arrays=np.asarray([[float(row[name]) for name in header] for row in rows],dtype=float)
    require(arrays.ndim==2 and np.isfinite(arrays).all(),'Native compact CSV contains invalid/nonfinite values.')
    return header,arrays,{name:arrays[:,i] for i,name in enumerate(header)}


def _closed_manifest(path,schema):
    manifest=read(path/'run_manifest.json')
    require(manifest.get('schema')==schema and manifest.get('status')=='completed'
            and manifest.get('failure') is None and bool(manifest.get('endedUtc')),
            'The selected fresh640 component is not actually completed.')
    return manifest


def require_new_closed_suite(sequence):
    require(RUNTIME_CONTRACT_READY,'Prospective analysis runtime contract is not yet frozen; no native-data read admitted.')
    sequence=Path(sequence).resolve(strict=True)
    require(sequence.parent==ROOT/'runs','Only a newly recorded components640_v1 suite is admissible.')
    receipt=read(sequence/'execution_receipt.json')
    terminal=read(sequence/'actual_retained_tool_terminal.json')
    closed_driver_metadata(receipt,terminal)
    require(Path(receipt['output']).resolve()==sequence,'Recorded fresh suite output differs from selected path.')
    shared.verify_sources(receipt['sourceBindings'])
    require(sha(READINESS_PATH)==READINESS_SHA,'Prospectively frozen640 runtime readiness source changed.')
    readiness=read(READINESS_PATH)
    require(receipt['sourceBindings']==readiness['sourceBindings'],
            'Actual new suite source bindings differ from the prospectively qualified runtime.')
    entries=receipt.get('components',[])
    require(len(entries)==2 and {entry.get('component') for entry in entries}=={'aero_only','structure_full_drive'},
            'Require exactly the fresh aero-only and fresh full-drive structural components.')
    paths={}
    for entry in entries:
        require(entry.get('status')=='completed' and entry.get('failure') is None,'A required new component failed.')
        path=Path(entry['output']).resolve(strict=True)
        require(path.parent==sequence,'New component output escaped its actual fresh suite.')
        key='aero' if entry['component']=='aero_only' else 'structure'
        require(Path(receipt['plannedComponentOutputs'][key]).resolve()==path
                and entry['caseIdentity']==receipt['caseIdentities'][entry['component']],
                'Actual output/full identity differs from fresh planned component.')
        paths[entry['component']]=path
    require(len(set(paths.values()))==2,'Independent components cannot share one output directory.')
    # Validate both compact closures before either history can be opened.
    am=_closed_manifest(paths['aero_only'],AERO_SCHEMA)
    sm=_closed_manifest(paths['structure_full_drive'],STRUCTURE_SCHEMA)
    own=read(_verify_file(paths['structure_full_drive'],sm,'worker_ownership.json'))
    require(own==sm.get('ownership') and own.get('actualDockerClientExitCode')==0
            and own.get('nativeClosed') is True and own.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is True,
            'Actual new structural worker closure must be confirmed before any history is read.')
    for entry in entries:
        if entry['component']=='aero_only':
            require(entry.get('completedNativeFrames')==am.get('completedNativeFrames')==7681
                    and entry.get('manifestSha256')==sha(paths['aero_only']/'run_manifest.json'),
                    'Fresh driver/aero manifest completion or identity differs.')
        else:
            require(entry.get('acceptedNativeQuarterSteps')==sm.get('acceptedNativeQuarterSteps')==30720,
                    'Fresh driver/structural manifest completion differs.')
    return sequence,receipt,terminal,paths


def _aero(path,receipt):
    manifest=_closed_manifest(path,AERO_SCHEMA)
    require(manifest.get('structuralEngineLaunched') is False and manifest.get('fixedVehicle') is True
            and manifest.get('controllerEnabled') is False,'Aero-only component unexpectedly ran live structure or a controller.')
    require(manifest.get('originalConfigurationWallBudgetS')==receipt.get('originalConfigurationWallBudgetS')==3600.
            and manifest.get('effectiveOperationalWallBudgetS')==receipt['operationalWallBudgetsS']['aero_only']
            and math.isfinite(manifest['effectiveOperationalWallBudgetS']) and manifest['effectiveOperationalWallBudgetS']>0,
            'Actual aerodynamic operational guard differs from admitted host budget.')
    aero_sources=manifest['sourceBindings']
    shared.verify_sources(aero_sources['files'])
    own_source=str((ROOT/'aero_component/run_aero_component.py').resolve())
    require(aero_sources['files'].get(own_source)==receipt['sourceBindings'].get(own_source),
            'Aerodynamic component source differs from its actual retained driver binding.')
    cfg=manifest['resolvedConfig']
    case_path=shared.V4/'03_cases/configs/bdf2_time_320_12cycles_bounded.json'
    raw=read(case_path);raw.update(steps_per_cycle=640,cycle_count=12,geometry_branch='prescribed_rigid_comparison')
    require(cfg==shared._resolved_from_case(raw),'Fresh aerodynamic physics differs beyond declared640time/prescribedgeometry.')
    require(manifest.get('completedNativeFrames')==7681 and cfg['num_intervals']==7680 and cfg['num_frames']==7681
            and cfg['max_wake_rows']==1280 and math.isclose(cfg['resolved_native_dt_s'],1/16000,rel_tol=0,abs_tol=1e-15),
            'Fresh640 aerodynamic horizon/nativeclock/wake row resolution differs.')
    files={name:_verify_file(path,manifest,name) for name in ['history.csv','drive_metadata.json','resolved_config.json']}
    require(read(files['resolved_config.json'])==cfg,'Aerodynamic completed manifest/resolved output differs.')
    required=['step','time_s','phase_rad','linear_backward_error']+[group+'_'+axis for group in GROUPS for axis in AXES]
    header,arrays,columns=_csv(files['history.csv'],required)
    require(len(arrays)==7681 and np.array_equal(columns['step'],np.arange(7681)), 'Aerodynamic native steps are missing/repeated.')
    require(np.max(np.abs(columns['time_s']-np.arange(7681)/16000))<=1e-10
            and np.max(np.abs(columns['phase_rad']-columns['time_s']*2*np.pi*25))<=1e-9,
            'Aerodynamic physical clocks/phases differ from the native640cycle.')
    require(np.all((columns['linear_backward_error']>=0)&(columns['linear_backward_error']<=1e-10)),
            'Existing aerodynamic native backward-error guard was not satisfied.')
    wrenches={group:np.column_stack([columns[group+'_'+axis] for axis in AXES]) for group in GROUPS}
    require(np.all(np.max(np.abs(wrenches['total']-wrenches['left']-wrenches['right']),axis=0)
                   <=1e-11+1e-10*np.max(np.abs(wrenches['total']),axis=0)),
            'Signed aerodynamic total differs from independent native wing sums.')
    imports=manifest.get('actualImportsAfterRun',{})
    require(imports.get('noSharpyImportsObserved') is True,'Actual aero-only imports do not exclude the structural engine.')
    for info in imports['files'].values():
        require(sha(info['path'])==info['sha256'],'Actual aerodynamic import source changed.')
    return {'directory':path,'manifest':manifest,'config':cfg,'files':files,'header':header,'arrays':arrays,
            'columns':columns,'wrenches':wrenches,'metadata':read(files['drive_metadata.json'])}


def _structure(path,aero,receipt):
    manifest=_closed_manifest(path,STRUCTURE_SCHEMA)
    meta=aero['metadata']
    require(manifest.get('mode')=='full_drive' and manifest.get('fixedVehicle') is True
            and manifest.get('aerodynamicEngineLaunched') is False and manifest.get('feedbackToAerodynamics') is False
            and manifest.get('beamOrDampingChanged') is False,
            'Structural component differs from the full fresh open-loop native drive.')
    validate_interpolation_metadata(meta,manifest,receipt)
    require(manifest.get('originalConfigurationWallBudgetS')==receipt.get('originalConfigurationWallBudgetS')==3600.
            and manifest.get('effectiveOperationalWallBudgetS')==receipt['operationalWallBudgetsS']['structure_full_drive']
            and math.isfinite(manifest['effectiveOperationalWallBudgetS']) and manifest['effectiveOperationalWallBudgetS']>0,
            'Actual structural operational guard differs from admitted host budget.')
    matched=str(MATCHED_SOURCE.resolve())
    require(Path(meta['matchedIntervalSource']).resolve()==MATCHED_SOURCE
            and Path(manifest['matchedIntervalSource']).resolve()==MATCHED_SOURCE
            and meta['matchedIntervalSourceSha256']==manifest['matchedIntervalSourceSha256']==sha(MATCHED_SOURCE)
            and receipt['sourceBindings'][matched]['sha256']==meta['matchedIntervalSourceSha256'],
            'Matched FixedStructuralInterval source identity differs from the admitted driver.')
    for side in ('left','right'):
        initial=np.asarray(meta['initialGeneralizedLoadsA'][side],dtype=float)
        require(initial.shape==(21,6) and np.isfinite(initial).all()
                and np.array_equal(initial[:,[0,1,3,4,5]],np.zeros((21,5))),
                'Initial native generalized loads must retain the exact finite material-Z contract.')
        initialize=meta['initializeRequest'][side]
        require(initialize['dtS']==1/64000 and initialize['numSteps']==30720
                and initialize['elements']==aero['config']['beam_elements']
                and initialize['stiffnessScale']==aero['config']['stiffness_scale']
                and initialize['thicknessM']==aero['config']['effective_beam_thickness_m'],
                'Native initialization differs from the fresh declared beam/quarter clock.')
    require(manifest['initializeRequest']==meta['initializeRequest']
            and manifest.get('requestedIntervals')==7680
            and manifest.get('requestedNativeQuarterSteps')==manifest.get('acceptedNativeQuarterSteps')==30720
            and manifest.get('structuralDtS')==1/64000,
            'Structural recording did not complete its full requested nativequarter horizon.')
    files={name:_verify_file(path,manifest,name) for name in ['history.csv','worker_ownership.json','initial_native_state.json']}
    ownership=read(files['worker_ownership.json'])
    require(manifest.get('ownership')==ownership and ownership.get('createdByThisSequence') is True
            and ownership.get('actualDockerClientExitCode')==0 and ownership.get('nativeClosed') is True
            and ownership.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is True,
            'Actual new owned native worker exit/closure/absence is unconfirmed.')
    require(manifest.get('nativeCheckpointProbeQuarterStepsRequested')==manifest.get('successfulCheckpointProbeQuarterSteps')==[1,2561]
            and manifest.get('checkpointProbesPassed')==2,'Actual requested native checkpoint probes are incomplete.')
    for step in (1,2561):
        name='checkpoint_probe_%05d.json'%step
        files[name]=_verify_file(path,manifest,name);probe=read(files[name])
        require(probe['beforeRequestedNativeStep']==step and probe['result']['netPhysicalStepsAccepted']==0
                and probe['result']['comparison']['allObservedArraysExactlyEqual'] is True,
                'Actual native checkpoint replay did not reproduce returned arrays exactly.')
    large={}
    expected_sources={str((aero['directory']/name).resolve()):name
                      for name in ['drive_metadata.json','run_manifest.json','structural_drive.jsonl.gz']}
    require(set(manifest['sourceBindings'])==set(expected_sources),'Structural drive contains unbound or historical sourcepaths.')
    for source,record in manifest['sourceBindings'].items():
        name=expected_sources[source];source_path=Path(source)
        if name=='structural_drive.jsonl.gz':
            require(record==aero['manifest']['outputs'][name] and source_path.is_file() and source_path.stat().st_size==record['bytes'],
                    'Actual fresh native drive binding/byte size differs between components.')
            large[source]={**record,'verificationScope':'Matching fresh aero-output and structural-source hashes plus currentbytes; gzip contents not reread.'}
        else:
            require(sha(source_path)==record['sha256'] and source_path.stat().st_size==record['bytes'],
                    'Fresh structural-source metadata/manifest binding differs.')
    for case,name in [(aero,'native_component_frames.jsonl.gz')]:
        require(name in case['manifest']['outputs'],'Preserved native aerodynamic evidence is undeclared.')
    require('native_structure_states.jsonl.gz' in manifest['outputs'],'Preserved native structural evidence is undeclared.')
    for case_manifest,case_dir,name in [(aero['manifest'],aero['directory'],'native_component_frames.jsonl.gz'),
                                       (manifest,path,'native_structure_states.jsonl.gz')]:
        record=case_manifest['outputs'][name];archive=case_dir/name
        require(archive.is_file() and archive.stat().st_size==record['bytes'],'Preserved native archive is absent/changedbytes.')
        large[str(archive)]={**record,'verificationScope':'Completed manifest recorded hash and currentbytes; archive not reread.'}
    signed=['tip_displacement_z_m','tip_velocity_z_mps','tip_acceleration_z_mps2']
    envelopes=['max_displacement_m','max_beam_z_m','max_velocity_mps','max_acceleration_mps2',
               'max_q','max_dqdt','max_dqddt','max_applied_nodal_component']
    required=['native_step','time_s']+[side+'_'+name for side in ('left','right') for name in envelopes+signed]
    header,arrays,columns=_csv(files['history.csv'],required)
    require(len(arrays)==30720 and np.array_equal(columns['native_step'],np.arange(1,30721))
            and np.max(np.abs(columns['time_s']-np.arange(1,30721)/64000))<=1e-10,
            'Actual native quarter clocks do not cover exactly the full fresh640structural horizon.')
    for side in ('left','right'):
        require(all(np.all(columns[side+'_'+name]>=0) for name in envelopes),'Native absolute envelope has negativevalues.')
    contract={key:manifest[key] for key in ['endpointLoadPolicy','initialLoadConvention','matchedIntervalSource',
              'matchedIntervalSourceSha256','nativeCheckpointProbeQuarterStepsRequested','successfulCheckpointProbeQuarterSteps']}
    contract['initialGeneralizedLoadsSource']='Actual saved native cold-start frame0, retained in bound drive_metadata.json.'
    contract['rampValidationScope']='Source-bound runtime validates each recorded start/end index, continuity, exact four quarter loads and canonical clocks before native mutation; no huge drive archive pass repeated by analysis.'
    return {'directory':path,'manifest':manifest,'files':files,'header':header,'arrays':arrays,'columns':columns,
            'driveContract':contract,'declaredLargeArchivesNotReread':large}


def _spectra(aero,structure,output):
    result={'aerodynamics':{},'structure':{}}
    fields=['domain','wing_or_total','component','unit','cycle','native_samples_per_cycle','first_sample_offset_s',
            'frequency_hz','normalized_fft_real','normalized_fft_imag','one_sided_power','nyquist_hz']
    with gzip.open(output/'all_native_complete_cycle_fft.csv.gz','wt',encoding='utf-8',newline='',compresslevel=1) as stream:
        writer=csv.writer(stream);writer.writerow(fields)
        for group in GROUPS:
            result['aerodynamics'][group]={}
            for j,axis in enumerate(AXES):
                unit='N' if j<3 else 'N m'
                result['aerodynamics'][group][axis]=spectral.analyze_cycles(aero['wrenches'][group][:-1,j],640,16000.,
                    writer=writer,identity=['aerodynamics',group,axis,unit])
        for side in ('left','right'):
            result['structure'][side]={}
            for name,unit in [('tip_displacement_z_m','m'),('tip_velocity_z_mps','m/s'),('tip_acceleration_z_mps2','m/s²')]:
                result['structure'][side][name]=spectral.analyze_cycles(structure['columns'][side+'_'+name],2560,64000.,1/64000.,
                    writer=writer,identity=['structure',side,name,unit])
    write(output/'all_native_spectral_channels.json',result)
    return result


def _force_means(aero,stats):
    result=[];times=aero['columns']['time_s']
    for cycle in range(1,13):
        sl=slice((cycle-1)*640,cycle*640+1)
        groups={group:{axis:stats.exact_linear_mean(aero['wrenches'][group][sl,j],times[sl])
                       for j,axis in enumerate(AXES)} for group in GROUPS}
        result.append({'cycle':cycle,'signedPiecewiseLinearMeans':groups})
    final={group:{axis:float(np.mean([cycle['signedPiecewiseLinearMeans'][group][axis] for cycle in result[-3:]]))
                  for axis in AXES} for group in GROUPS}
    return {'cycles':result,'finalThreeCycleIndices':[10,11,12],'finalThreeCycleSignedMeans':final}


def _plots(aero,structure,channels,output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors={'total':'#243649','left':'#2364AA','right':'#D66B32'}
    cycles=np.arange(1,13)
    fig,axes=plt.subplots(2,2,figsize=(11,6.7),layout='constrained')
    for group in GROUPS:
        axes[0,0].plot(aero['columns']['time_s'],1000*aero['wrenches'][group][:,2],lw=.7,color=colors[group],label=group)
        rows=channels['aerodynamics'][group]['Fz_N']['cycleBands']
        axes[0,1].semilogy(cycles,[1000*r['diagnostic4000to8000HzClosedRms'] for r in rows],'-o',ms=3,lw=.8,color=colors[group],label=group)
    for side in ('left','right'):
        axes[1,0].plot(structure['columns']['time_s'],1000*structure['columns'][side+'_tip_displacement_z_m'],lw=.7,color=colors[side],label=side)
        rows=channels['structure'][side]['tip_displacement_z_m']['cycleBands']
        axes[1,1].semilogy(cycles,[1e6*r['diagnostic4000to8000HzClosedRms'] for r in rows],'-o',ms=3,lw=.8,color=colors[side],label=side)
    labels=[('Fresh prescribed-geometry native aerodynamics','Native time (s)','Signed Fz (mN)'),
            ('Aero time-resolved upper-band observations','Complete cycle','4–8 kHz Fz RMS (mN)'),
            ('Independent native structural replay','Native quarter time (s)','Signed A-frame tip displacement Z (mm)'),
            ('Native structural upper-band observations','Complete cycle','4–8 kHz tip Z RMS (µm)')]
    for ax,(title,x,y) in zip(axes.flat,labels):
        ax.set(title=title,xlabel=x,ylabel=y);ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('Fresh640 component isolation: matched endpoint ramp; descriptive observations only\n'
                 'Aero Nyquist8kHz; structural Nyquist32kHz; no coupled stability/causality qualification',fontsize=11)
    fig.savefig(output/'fresh640_component_observations.png',dpi=180);fig.savefig(output/'fresh640_component_observations.pdf');plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(12,6.4),layout='constrained')
    for j,axis in enumerate(AXES):
        ax=axes.flat[j]
        for group in GROUPS:
            rows=channels['aerodynamics'][group][axis]['cycleBands']
            values=np.array([r['diagnostic4000to8000HzClosedRms'] for r in rows])
            positive=values>0
            ax.semilogy(cycles[positive],values[positive],'-o',ms=2.5,lw=.8,color=colors[group],label=group)
        ax.set(title=axis,xlabel='Complete cycle',ylabel='4–8 kHz RMS ('+('N' if j<3 else 'N m')+')');ax.grid(alpha=.2)
        if j==0:ax.legend(fontsize=8)
    fig.suptitle('All six signed native aerodynamic channels: inclusive4–8kHz observations\n'
                 'Independent left/right retained; tiny cancelled totals require absolute magnitudes',fontsize=11)
    fig.savefig(output/'all_six_aero_upper_band_observations.png',dpi=180);fig.savefig(output/'all_six_aero_upper_band_observations.pdf');plt.close(fig)


def analyze_new_components(sequence):
    sequence,receipt,terminal,paths=require_new_closed_suite(sequence)
    aero=_aero(paths['aero_only'],receipt)
    structure=_structure(paths['structure_full_drive'],aero,receipt)
    closure=shared.verify_frozen_closure()
    output=sequence/'analysis640'
    require(not output.exists(),'Derived component analysis is append-only.')
    output.mkdir(exist_ok=False)
    for name,case in [('aerodynamics',aero),('structure',structure)]:
        np.savez_compressed(output/(name+'_all_numeric_history.npz'),header=np.asarray(case['header']),all_columns=case['arrays'])
    channels=_spectra(aero,structure,output)
    means=_force_means(aero,shared.statistics())
    observations={side:{name:float(np.max(np.abs(structure['columns'][side+'_'+name])))
                         for name in ['tip_displacement_z_m','tip_velocity_z_mps','tip_acceleration_z_mps2',
                                      'max_beam_z_m','max_velocity_mps','max_acceleration_mps2']}
                  for side in ('left','right')}
    _plots(aero,structure,channels,output)
    report={'schema':'fresh640-closed-components-descriptive-assessment-1','createdUtc':datetime.now(timezone.utc).isoformat(),
            'sequence':str(sequence),'actualRetainedTerminal':binding(sequence/'actual_retained_tool_terminal.json'),
            'closedExecutionReceipt':binding(sequence/'execution_receipt.json'),
            'analysisSource':binding(__file__),'spectralSource':binding(spectral.__file__),
            'canonicalScalarSpectralSource':binding(spectral.SHARED_PATH),
            'prospectiveRuntimeReadiness':binding(READINESS_PATH),
            'v1IsolationAnalysisAncestry':binding(ROOT.parent/'v1/analysis/analyze_components_v2.py'),
            'sourceClosureAtAssessment':closure,'inputBindings':{name:{k:binding(v) for k,v in case['files'].items()}
                                                                 for name,case in [('aero',aero),('structure',structure)]},
            'componentManifests':{name:binding(case['directory']/'run_manifest.json') for name,case in [('aero',aero),('structure',structure)]},
            'aeroNativeFrames':7681,'nativeStructuralQuarterSteps':30720,'completeCycles':12,
            'aeroNyquistHz':8000.,'structuralNyquistHz':32000.,'signedForceStatistics':means,
            'nativeStructuralObservations':observations,'structuralDriveContract':structure['driveContract'],
            'declaredLargeArchivesNotReread':structure['declaredLargeArchivesNotReread'],
            'definitions':{'aerodynamics':'Actual six signed native WORLD dimensional forces and moments about fixed reference CG, independent per-wing loads from the paired native solve; zero live beam feedback only.',
                           'structure':'Actual signed tip displacement/velocity/acceleration in material A-frame Z, measured from returned native nodal arrays; old maxima retained as envelopes only.',
                           'clocks':'Aero cycles use640samples from t0, final repeated endpoint excluded. Structural cycles use2560quarter endpoints startingh_s; actual offset retained.',
                           'spectra':'Exact unfiltered signed complex rFFT and one-sided Parseval power; all native-resolved bins and disjoint500Hzbands retained.4–8kHz half-open/inclusive diagnostics are separate overlapping measures, never added again to disjointbands.',
                           'growth':'Cycle3→12 differences/ratios descriptive only; absolute values accompany cancellation-sensitive net ratios.'},
            'newAcceptanceThresholdAdded':False,'freshIsolationComponentsCompleted':True,
            'causalityEstablished':False,'nativeFSIStabilityEstablished':False,'fullCoupledSecondOrderEstablished':False,
            'positiveNativeStructuralConvergenceEstablished':False,'physicalPI_CFRPWingQualified':False,
            'oldOrCoupledFamilyResultsReused':False,'rawNativeFrameOrStateArchivesRead':0,
            'derivedOutputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in output.iterdir() if p.is_file()}}
    write(output/'component_assessment.json',report)
    return {'output':str(output),'freshIsolationComponentsCompleted':True,'causalityEstablished':False,
            'nativeFSIStabilityEstablished':False,'nativeStructuralObservations':observations,
            'aeroFzUpperBandGrowth':channels['aerodynamics']['total']['Fz_N']['cycle3To12DescriptiveGrowth']['diagnostic4000to8000HzClosedRms']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('sequence',type=Path)
    print(json.dumps(analyze_new_components(parser.parse_args().sequence),indent=2))
