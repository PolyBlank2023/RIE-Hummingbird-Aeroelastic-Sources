"""Matched laminar physics on new zones; no launch, old-node registration or solve.

Read the actual frozen original T0 physics in the fresh owner before loading
the new geometry. Only actual zone names/internal dynamic-zone keys and disabled
save metadata may differ. Initialize the new volume to the same quiescent state.
"""
from pathlib import Path
import copy,json,math
from refined_geometry import HERE,binding,require

def remap(value,names):
    if isinstance(value,dict):return {names.get(k,k):remap(v,names) for k,v in value.items()}
    if isinstance(value,list):return [remap(v,names) for v in value]
    return names.get(value,value) if isinstance(value,str) else value

def canonical_settings(value,allowed_save_names):
    x=copy.deepcopy(value);c=x['dynamicMesh']['options']['in_cylinder']
    require(c['enabled'] is False and c['write_in_cylinder_ouput']['enabled'] is False,'Disabled save metadata is the only permitted path exception')
    f=c['write_in_cylinder_ouput'];require(f['file_name'] in allowed_save_names,'Unknown disabled save path')
    f['file_name']='EXACT_DISABLED_SAVE_METADATA'
    zones=x['dynamicMesh']['dynamic_zones'];semantic={}
    for key,row in zones.items():
        require(row['name']==key and row['zone'] not in semantic,'Dynamic zone identity must be unique')
        row['name']='DYNAMIC_FOR:'+row['zone'];semantic[row['zone']]=row
    x['dynamicMesh']['dynamic_zones']=semantic
    return x

def name_map(reference,classification,fluid_name):
    require(len(classification)==5 and sum(r['side']=='outer' for r in classification)==1,'Four wing sides and one outer boundary required')
    mapping={};old=reference['dynamicMesh']['dynamic_zones']
    for side,word in enumerate(('left','right')):
        actual=[x['name'] for x in classification if x['side']==side]
        expected=[v['zone'] for v in old.values() if v.get('motion',{}).get('motion_def')=='hb_baffle_'+word+'_parallel16_v1::motion16']
        require(len(actual)==len(expected)==2,'Full wall/shadow pair required for name mapping')
        for shadow in (False,True):
            aa=[n for n in actual if n.endswith('-shadow')==shadow];ee=[n for n in expected if n.endswith('-shadow')==shadow]
            require(len(aa)==len(ee)==1,'Actual paired shadow nomenclature must be explicit')
            mapping[ee[0]]=aa[0]
    outlets=list(reference['boundaries']['pressure_outlet']);volumes=[v['zone'] for v in old.values() if v['type']=='deforming']
    require(len(outlets)==len(volumes)==1,'One original outer boundary/fluid zone required')
    mapping[outlets[0]]=next(x['name'] for x in classification if x['side']=='outer');mapping[volumes[0]]=fluid_name
    require(len(set(mapping.values()))==6,'Actual semantic names alias')
    return mapping

def capture_baseline(o,r,reader):
    pair=o.p['referenceInitialCaseData'];case=next(b for b in pair if b['path'].endswith('.cas.h5'))
    for b in pair:require(binding(b['path'])==b,'Frozen original T0 changed')
    o.session.settings.file.read(file_type='case-data',file_name=case['path'])
    require(reader.completed_time_steps(o.session)==0 and abs(float(o.session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Actual original T0 required')
    actual=r.settings_match(o,reader,.00025)
    s=o.session.settings;fluid=s.setup.cell_zone_conditions.fluid.get_state()
    require(len(fluid)==1 and not s.setup.cell_zone_conditions.solid.get_state(),'Sole original fluid volume required')
    defaults=s.solution.initialization.defaults.get_state()
    for k in ('pressure','x-velocity','y-velocity','z-velocity'):
        require(k in defaults and float(defaults[k])==0.,'Original initialization is not the expected quiescent zero-gauge state')
    result=dict(schema='actual-original-T0-physical-template-v1',originalCaseData=pair,settings=actual,
        operating=s.setup.general.operating_conditions.get_state(),cellFluid=fluid,
        referenceValues=s.setup.reference_values.get_state(),initialDefaults=defaults,
        originalInitialFrame=s.solution.initialization.reference_frame.get_state(),flowTimeS=0,completedSteps=0)
    require(result['originalInitialFrame']=='absolute','Original initialization frame differs')
    o.record('actual_original_T0_physical_template',result)
    return result

def configure(o,r,mods,classification,template,*,initialize,label):
    s=o.session.settings;reader=mods['settingsReader'];ref=o.p['referenceSettings']
    require(template['settings']==ref,'Actual original template does not match frozen reference')
    fluids=list(s.setup.cell_zone_conditions.fluid.get_object_names());require(len(fluids)==1,'Actual new sole fluid volume required')
    names=name_map(ref,classification,fluids[0]);expected=remap(ref,names);expected['timeStepS']=.0001
    s.setup.general.solver.set_state(expected['solver']);s.setup.models.set_state(expected['models'])
    s.setup.materials.fluid['air'].set_state(expected['air'])
    s.setup.general.operating_conditions.set_state(template['operating'])
    for n,v in remap(template['cellFluid'],names).items():s.setup.cell_zone_conditions.fluid[n].set_state(v)
    s.setup.reference_values.set_state(template['referenceValues'])
    outer=next(x['name'] for x in classification if x['side']=='outer');bc=s.setup.boundary_conditions
    if outer in bc.wall.get_object_names():bc.set_zone_type(zone_list=[outer],new_type='pressure-outlet')
    require(list(bc.pressure_outlet.get_object_names())==[outer],'Actual single outer pressure outlet required')
    bc.set_state(expected['boundaries'])
    # Generic motion helper uses only the actual new wall IDs/names; old maps
    # are never consumed. Override its provisional PISO settings completely.
    wings=[x for x in classification if x['side'] in (0,1)]
    configured=mods['configure'].configure(o.session,o.record,o.runtime,wings,case_name=label+'_configured.cas.h5')
    o.allowedSaveNames.add(r.disabled_save_metadata(configured['case']))
    dm=s.setup.dynamic_mesh;actual_zones=dm.dynamic_zones.get_state();desired=expected['dynamicMesh']['dynamic_zones']
    require({v['zone'] for v in actual_zones.values()}=={v['zone'] for v in desired.values()},'Unexpected dynamic zone')
    for value in desired.values():
        keys=[k for k,v in actual_zones.items() if v['zone']==value['zone']];require(len(keys)==1,'Ambiguous dynamic zone')
        val=copy.deepcopy(value);val['name']=keys[0];dm.dynamic_zones[keys[0]].set_state(val)
    dm.methods.set_state(expected['dynamicMesh']['methods']);dm.options.set_state(expected['dynamicMesh']['options'])
    s.solution.methods.set_state(expected['methods']);s.solution.controls.set_state(expected['controls'])
    s.solution.monitor.residual.equations.set_state(expected['residualEquations']);s.solution.monitor.residual.options.set_state(expected['residualOptions'])
    s.solution.run_calculation.transient_controls.type='Fixed';s.solution.run_calculation.transient_controls.method='User-Specified'
    s.solution.run_calculation.parameters.time_step_size=.0001;s.solution.run_calculation.parameters.max_iter_per_time_step=600
    if r.hidden(o.session)!=o.p['referenceHiddenFlags']:
        require(o.p['referenceHiddenFlags']==dict(zip(r.FLAGS,(False,True))),'Unknown reconstruction flags')
        o.session.tui.solve.set.gradient_options.pressure_reconstruction_type('no')
    o.refinedExpected=expected;o.refinedPhysicalTemplate=template;o.refinedNameMap=names
    if initialize:
        init=s.solution.initialization;require(set(init.defaults.get_state())==set(template['initialDefaults']),'Active initial field set changed')
        init.initialization_type='standard';init.reference_frame='absolute';init.defaults.set_state(template['initialDefaults'])
        require(init.defaults.get_state()==template['initialDefaults'],'Initial defaults differ')
        init.standard_initialize()
        require(reader.completed_time_steps(o.session)==0 and abs(float(o.session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Initialization did not yield genuine T0')
    actual=settings_match(o,r,reader,.0001)
    o.record(label+'_matched_actual_physics',dict(settings=actual,nameMap=names,physicalTemplate=template,initializedHere=initialize,oldNodeMapperUsed=False))
    return actual

def settings_match(o,r,reader,dt):
    require(dt==.0001,'Only bounded100us refined comparison')
    actual=reader.actual_settings(o.session)
    require(canonical_settings(actual,o.allowedSaveNames)==canonical_settings(o.refinedExpected,o.allowedSaveNames),'Actual refined physics/numerics differ beyond explicit zone-name/internal-key/save metadata mapping')
    s=o.session.settings;t=o.refinedPhysicalTemplate
    require(s.setup.general.operating_conditions.get_state()==t['operating'],'Operating conditions changed')
    require(s.setup.cell_zone_conditions.fluid.get_state()==remap(t['cellFluid'],o.refinedNameMap),'Fluid material/frame/source settings changed')
    require(s.setup.reference_values.get_state()==t['referenceValues'],'Reference values changed')
    require(r.hidden(o.session)==o.p['referenceHiddenFlags'],'Pressure reconstruction flags changed')
    require(s.solution.run_calculation.parameters.max_iter_per_time_step.get_state()==600,'Inner cap changed')
    return actual

def closed_baseline(a):
    """A completed finite diagnostic may retain residual misses, never a pass."""
    for k in ('closedBaselineOwner','closedBaselineEnd'):
        require(binding(a[k]['path'])==a[k],'Baseline binding changed')
    owner=json.loads(Path(a['closedBaselineOwner']['path']).read_text());end=json.loads(Path(a['closedBaselineEnd']['path']).read_text())
    require(owner.get('normalNativeClosurePassed') is True and owner.get('success') is True and owner.get('processorCount')==16 and owner.get('actualLauncherExitCode')==0 and owner.get('actualRetainedPopenWaitReturned') is True and owner.get('ownershipReleased') is True,'Actual baseline normal closure0 required')
    require(Path(a['closedBaselineEnd']['path']).parent==Path(owner['output']).resolve(),'Baseline owner/end mismatch')
    require(end.get('schema')=='actual-q7-baseline100us600inner-result-v1' and end.get('requestedSteps')==end.get('completedSteps')==100 and end.get('maxInnerIterations')==600,'Complete600-inner100-step baseline required')
    require(end.get('source')==binding(HERE.parent/'runner.py'),'Baseline did not use the frozen owner/runner source')
    require(end.get('actualEndS')==.01 and binding(end['history']['path'])==end['history'],'Baseline history/window binding changed')
    require(Path(end['history']['path']).parent==Path(owner['output']).resolve(),'Baseline history belongs to another owner')
    rows=[json.loads(x) for x in Path(end['history']['path']).read_text().splitlines() if x.strip()]
    require(len(rows)==101 and [x['step'] for x in rows]==list(range(101)),'Baseline must include actualT0 and all100 returned steps')
    def finite(v):
        if isinstance(v,dict):return all(finite(x) for x in v.values())
        if isinstance(v,list):return all(finite(x) for x in v)
        return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)
    for i,row in enumerate(rows):
        require(abs(row['timeS']-i*.0001)<=1e-12 and set(row['signedLoads'])=={'forces','moments'} and finite(row['signedLoads']),'Baseline actual clock/signed loads invalid')
        if i:require(row['actualResidual']['lastResidualsFinite'] is True and row['minimumVolumeM3']>0 and row['minimumQuality']>=.01,'Baseline nonfinite residual or mesh gate failed')
    count=sum(row['strictResidualAndMarkerPassed'] is True for row in rows[1:])
    require(count==end['strictPassedSteps'] and end['strictPassedStepIds']==[x['step'] for x in rows[1:] if x['strictResidualAndMarkerPassed']] and 0<=count<=100,'Baseline strict count inconsistent')
    require(a.get('boundedDiagnosticDespiteResidualMisses') is True,'Explicit bounded diagnostic authorization required')
    return dict(actualCompletedSteps=100,strictPassedSteps=count,residualMissSteps=[x['step'] for x in rows[1:] if not x['strictResidualAndMarkerPassed']],
        baselineStrictPass=count==100,diagnosticOnly=True,thresholdUnchanged=1e-5,fullCycleAdmitted=False)
