"""Fresh actual new-surface registration, trueT0 restoration and mesh-only proof.

No engine launch or fluid iteration. Uses original motion tables at fractional
material coordinates; all new faces/nodes must pass the independent union proof.
"""
from pathlib import Path
import json,re,shutil,time
import numpy as np
from refined_geometry import HERE,binding,require
import capture_refined_boundary as capture
import refined_physical as physical

def unload_runtime_libraries(o):
    loaded=o.session.settings.setup.user_defined.unload.udf_library_name.allowed_values()
    for name in ('q7capture1','motion16','capture16'):
        if name in loaded:o.session.settings.setup.user_defined.unload(udf_library_name=[name])
    o.record('actual_unloaded_runtime_mapping_caches',dict(names=[x for x in ('q7capture1','motion16','capture16') if x in loaded]))

def preserve_runtime(o,label):
    """Move only this owner's transient copies; immutable route inputs stay put."""
    names=['wing_zone_membership.csv']+[f'baffle_capture_{kind}_rank_{rank}.csv' for rank in range(16) for kind in ('nodes','complete')]
    names += [f'{stem}_parallel16_rank_{rank}.csv' for rank in range(16) for stem in ('node_bindings','node_thread_membership','wing_threads')]
    names += [f'parallel16_ready_rank_{rank}.csv' for rank in range(16)]
    dest=o.out/(label+'_prior_runtime');dest.mkdir();records=[]
    for name in names:
        p=o.runtime/name
        if p.exists():
            old=binding(p);new=dest/name;p.rename(new);require(binding(new)['sha256']==old['sha256'],'Owned runtime preservation changed bytes')
            records.append(dict(prior=old,preserved=binding(new)))
    (dest/'preservation.json').write_text(json.dumps(records,indent=2)+'\n')

def register16(o,r,helper,serial,label):
    preserve_runtime(o,label);unload_runtime_libraries(o)
    pc=capture.prepare(o.session,o.record,o.runtime,o.out,compute_nodes=16,capture_library='D:/RIEudf/p16_499dbd57/capture16',
        capture_symbol='hb_capture_baffle_membership_parallel16_v1::capture16',compiled_source_binding=binding(capture.PARALLEL_SOURCE))
    require(binding(o.runtime/'wing_zone_membership.csv')['sha256']==binding(serial['assignment'])['sha256'],'Actual new serial/partition wing assignment differs; preserve and diagnose')
    helper.mesh_quality(o,label+'_quality')
    snap=o.out/(label+'_immutable_capture');snap.mkdir()
    names=['wing_zone_membership.csv']+[f'baffle_capture_{kind}_rank_{rank}.csv' for rank in range(16) for kind in ('nodes','complete')]
    for name in names:shutil.copy2(o.runtime/name,snap/name)
    paths=[serial[k] for k in ('assignment','capture','complete','case')]
    paths += [serial['output']/'node_bindings.csv',serial['output']/'registration_manifest.json',serial['context'],Path(pc['partitionedCase']['path'])]
    for rank in range(16):paths += [snap/f'baffle_capture_nodes_rank_{rank}.csv',snap/f'baffle_capture_complete_rank_{rank}.csv']
    pc['inputBindings']=[binding(x) for x in paths];pc['actualCaptureBindings']=[binding(snap/n) for n in names]
    context=o.out/(label+'_complete_context.json');r.save(context,pc)
    folder=o.out/(label+'_routes')
    args=['--assignment',serial['assignment'],'--serial-capture',serial['capture'],'--serial-complete',serial['complete'],
        '--serial-bindings',serial['output']/'node_bindings.csv','--serial-registration',serial['output']/'registration_manifest.json',
        '--serial-context',serial['context'],'--serial-case',serial['case'],'--partitioned-case',pc['partitionedCase']['path'],
        '--capture-directory',snap,'--context',context,'--output',folder]
    helper.run_cli('prepare_refined16_routes.py',args,o.out/(label+'_actual_registration_exit.json'))
    manifest,bindings,members,routes=helper.route_model(folder)
    for b in manifest['outputs']:
        target=o.runtime/Path(b['path']).name;require(not target.exists(),'A new route target already exists')
        shutil.copy2(b['path'],target);require(binding(target)['sha256']==b['sha256'],'Installed new route bytes differ')
    o.record(label+'_actual_load_motion16',o.session.settings.setup.user_defined.load(udf_library_name='D:/RIEudf/p16_499dbd57/motion16'))
    return dict(context=pc,manifest=binding(folder/'parallel16_route_manifest.json'),folder=folder,bindings=bindings,members=members,routes=routes)

def save_T0(o,r,mods,name):
    reader=mods['settingsReader'];require(reader.completed_time_steps(o.session)==0 and abs(float(o.session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Genuine zero-time/zero-step initialized state required')
    target=o.runtime/(name+'.cas.h5');data=target.with_name(name+'.dat.h5')
    require(not target.exists() and not data.exists(),'Never replace T0 pair')
    o.session.settings.file.write_case_data(file_name=str(target));o.allowedSaveNames.add(r.disabled_save_metadata(target))
    physical.settings_match(o,r,reader,.0001)
    return [binding(target),binding(data)]

def preview(o,r,mods,registration,label):
    positions=np.load(o.p['recordedPositions']['path'],mmap_mode='r');times=np.load(o.p['recordedTimes']['path'],mmap_mode='r')
    smoke=mods['smoke'];bindings=registration['bindings'];members=registration['members'];route=registration['routes']
    geometry=[r.capture_geometry(o,smoke,np,positions,times,0,bindings,members,route,label+'_T0_geometry')];checks=[]
    for step in range(1,101):
        observed=r.resources();require(observed['availableCommitGiB']>=12 and observed['DfreeGiB']>=50,'Unchanged runtime resource floors failed')
        physical.settings_match(o,r,mods['settingsReader'],.0001)
        start=(o.out/'actual_fluent_transcript.log').stat().st_size
        o.session.settings.setup.dynamic_mesh.mesh_motion(dt=.0001,steps=1,display_grid=False,display_frequency=1,save_picture=False,enable_autosave=False,update_mesh_interfaces=False,update_overset_interfaces=False,update_monitors=False)
        text='';callback=None
        for _ in range(25):
            with (o.out/'actual_fluent_transcript.log').open('rb') as f:f.seek(start);text=f.read().decode('utf8',errors='replace')
            clocks=[float(x) for x in re.findall(r'Updating mesh to time\s*([\d.eE+-]+)',text)]
            vol=[float(x) for x in re.findall(r'Minimum Volume\s*=\s*([\d.eE+-]+)',text)]
            quality=[float(x) for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',text)]
            try:callback=smoke.callback_receipt(text,step*.0001,route,members)
            except ValueError:callback=None
            if clocks and vol and quality and callback:break
            time.sleep(.1)
        require(len(clocks)==len(vol)==len(quality)==1 and abs(clocks[0]-step*.0001)<1e-12 and vol[0]>0 and quality[0]>=.01 and not r.FATAL.search(text) and callback is not None,'Actual new-surface preview clock/mesh/64callback gate failed')
        checks.append(dict(step=step,timeS=clocks[0],minimumVolumeM3=vol[0],minimumQuality=quality[0],callback=callback))
        if step in o.p['offKnotCaptureSteps']:
            geometry.append(r.capture_geometry(o,smoke,np,positions,times,step*.0001,bindings,members,route,label+f'_geometry_{step:04d}'))
    path=o.out/(label+'_receipt.json')
    r.save(path,dict(schema='actual-refined-material16-mesh-preview-v2',passed=True,steps=100,dtS=.0001,endS=.01,meshOnly=True,fluidStepsExecuted=0,
        sourceReadiness=binding(HERE/'SOURCE_READY.json'),actualRegistration=registration['manifest'],stepReports=checks,geometryChecks=geometry,
        SIMPLEPhysicalSettingsMatched=True,CFDAllowed=False,notFullCyclePreview=True,physicalValidationEstablished=False))
    return binding(path)

def restore_T0(o,r,mods,pair,serial,template,helper,label):
    for b in pair:require(binding(b['path'])==b,'Genuine initial case/data changed')
    case=next(x for x in pair if x['path'].endswith('.cas.h5'))
    o.session.settings.file.read(file_type='case-data',file_name=case['path'])
    reader=mods['settingsReader'];require(reader.completed_time_steps(o.session)==0 and abs(float(o.session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Actual preview state was not restored to genuine T0')
    registration=register16(o,r,helper,serial,label)
    physical.configure(o,r,mods,registration['context']['actualAllWallClassification'],template,initialize=False,label=label)
    positions=np.load(o.p['recordedPositions']['path'],mmap_mode='r');times=np.load(o.p['recordedTimes']['path'],mmap_mode='r')
    proof=r.capture_geometry(o,mods['smoke'],np,positions,times,0,registration['bindings'],registration['members'],registration['routes'],label+'_restored_T0_geometry')
    helper.mesh_quality(o,label+'_restored_T0_quality')
    o.record(label+'_actual_T0_restored',dict(caseData=pair,newRegistration=registration['manifest'],actualGeometry=proof,actualTimeS=0,actualCompletedSteps=0,resetClockWithoutRestoringFields=False))
    return registration
