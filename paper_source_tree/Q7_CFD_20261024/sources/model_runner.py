"""Fresh conditional SST/Intermittency startup control; dry by default.

Requires a closed finite Q7 laminar baseline and source-bound diagnostic admission.
No import-time engine work; baseline runner remains frozen/read-only.
"""
from pathlib import Path
import argparse,copy,json,math,re,sys,time
import runner as r
import active_residuals as ar
import flow_model_control as model
import wall_fields
import closed_baseline

HERE=Path(__file__).resolve().parent
CORE=['solver','air','dynamicMesh','timeStepS','transientType','transientMethod']

def allowed_model_difference(path):
    # Every exception is the declared addition of model/transport settings.
    if path[:2]==('models','viscous'):return True
    if len(path)>=4 and path[0]=='boundaries' and path[1] in ('pressure_outlet','wall') and path[3]=='turbulence':return True
    transport={'k','omega','intermit','intermittency','turb-kinetic-energy','specific-diss-rate'}
    if len(path)>=2 and path[0]=='residualEquations' and path[1] in transport:return True
    if len(path)>=4 and path[:3]==('methods','spatial_discretization','discretization_scheme') and path[3] in transport:return True
    if len(path)>=3 and path[:2]==('controls','under_relaxation') and path[2] in transport|{'turbulent-viscosity','turbulent_viscosity'}:return True
    return False

def allowed_installed_transport_addition(path,value):
    # Exact additions observed in the closed, zero-fluid 2026R1 T0 probe.
    # They never permit changing a pre-existing mean-flow setting.
    defaults={
      ('controls','equations','kw'):True,
      ('controls','limits','max_turb_visc_ratio'):100000.,
      ('controls','limits','min_omega'):1e-20,
      ('controls','limits','min_tke'):1e-14,
      ('controls','under_relaxation','turb-viscosity'):1.,
      ('methods','poor_mesh_numerics','turbulence_production_term'):True,
      ('models','discrete_phase','physical_models','twoway_turb_coupl_enabled'):False,
    }
    if path in defaults:return value==defaults[path]
    if len(path)==5 and path[:4]==('controls','advanced','multi_grid','mg_controls') and path[4] in ('k','omega','intermit'):
        return value==dict(cycle_type='flexible-cycle',termination_criteria=.1,residual_reduction_tolerance=.7)
    return False

def verify_declared_model_delta(before,after,path=()):
    if before==after:return []
    if allowed_model_difference(path):return [dict(path='.'.join(path),before=before,after=after)]
    if not isinstance(before,dict) or not isinstance(after,dict):
        raise ValueError('Undeclared mean-flow/physical setting change: '+'.'.join(path))
    result=[]
    for key in sorted(set(before)|set(after)):
        p=path+(key,)
        if key not in before or key not in after:
            if not (allowed_model_difference(p) or (key not in before and allowed_installed_transport_addition(p,after[key]))):raise ValueError('Undeclared added/deleted setting: '+'.'.join(p))
            result.append(dict(path='.'.join(p),before=before.get(key),after=after.get(key)))
        else:result.extend(verify_declared_model_delta(before[key],after[key],p))
    return result

def normalized(settings,owner):
    x=copy.deepcopy(settings)
    c=x['dynamicMesh']['options']['in_cylinder']
    assert c['enabled'] is False and c['write_in_cylinder_ouput']['enabled'] is False
    node=c['write_in_cylinder_ouput'];assert node['file_name'] in owner.allowedSaveNames
    node['file_name']='EXACT_DISABLED_SAVE_METADATA'
    return x

def admission(a,p,kind):
    assert a['schema']=='authorized-q7-conditional-model-startup-v1'
    for k,path in [('runnerSource',Path(r.__file__)),('modelRunnerSource',Path(__file__)),('configurationSource',Path(model.__file__)),('residualParserSource',Path(ar.__file__))]:assert a[k]==r.bind(path)
    assert a['wallDiagnosticsSource']==r.bind(wall_fields.__file__)
    assert a['baselineValidatorSource']==r.bind(closed_baseline.__file__)
    assert a['model']==kind and a['steps']==100 and a['dtS']==.0001 and a['maxInnerIterations']==600
    assert a['rootAuthorizedFluidPilot'] is True and a['profile']==r.bind(r.PROFILE)
    for k in ['baselineEnd','baselineOwnerExit']:r.verify(a[k])
    assert a['diagnosticOnly'] is True and a['longerHorizonAdmitted'] is False
    return closed_baseline.validate(a['baselineEnd'],a['baselineOwnerExit'])

def run(o,p,mods,zones,kind):
    s=o.session;reader=mods['settingsReader'];reports=mods['reports'];loads=mods['loadParser']
    baseline=normalized(reader.actual_settings(s),o)
    configuration=model.configure(s,kind);o.record('actual_model_configuration',configuration)
    initial=o.runtime/'model_initialized_T0.cas.h5'
    s.settings.file.write_case_data(file_name=str(initial));o.allowedSaveNames.add(r.disabled_save_metadata(initial))
    o.record('actual_model_initialized_T0_fields',[r.bind(initial),r.bind(initial.with_name('model_initialized_T0.dat.h5'))])
    expected=normalized(reader.actual_settings(s),o);flags=r.hidden(s)
    o.record('actual_candidate_model_settings_before_delta_check',expected)
    assert all(expected[k]==baseline[k] for k in CORE),'Core physical/time/motion settings changed with flow model'
    for k in ['p_v_coupling','transient_formulation']:
        assert expected['methods'][k]==baseline['methods'][k]
    declared_delta=verify_declared_model_delta(baseline,expected)
    o.record('actual_only_declared_model_settings_delta',declared_delta)
    assert flags==p['referenceHiddenFlags']
    active=configuration['activeResidualEquations'];o.record('actual_frozen_model_settings_before_flow',expected)
    for name in ['loads','mass_flux']:(o.out/name).mkdir(exist_ok=True)
    walls={wing:[x['name'] for x in zones if x['side']==side] for side,wing in enumerate(['left','right'])}
    sides={name:wing for wing,names in walls.items() for name in names}
    def signed(step):
        assert reader.completed_time_steps(s)==step
        at=float(s.scheme.eval("(rpgetvar 'flow-time)"));assert abs(at-step*.0001)<=1e-12
        dest=reports.capture_six_decomposed_reports(s,walls,o.out/'loads',f'step_{step:04d}');values={}
        for kind_ in ['forces','moments']:
            for axis in 'xyz':
                parsed=loads.parse(dest/(kind_+'_'+axis+'.txt'),sides)
                vec=next(x for x in parsed if x['vectorSection']);proj=next(x for x in parsed if not x['vectorSection'])
                val,checks=loads.arithmetic(vec,proj,sides);assert all(x['passed'] for x in checks)
                assert all(math.isfinite(x) for v in val.values() for a in v for x in a)
                if kind_ in values:assert r.canon(values[kind_])==r.canon(val)
                values[kind_]=val
        return dict(step=step,timeS=at,signedLoads=values)
    def mesh(step):
        dest=o.out/f'mesh_{step:04d}';dest.mkdir()
        f=(dest/'actual_mesh.log').open('x',encoding='utf-8')
        callback=s.transcript.register_callback(lambda text:(f.write(text),f.flush()),keep_new_lines=True)
        try:
            s.settings.mesh.check();s.settings.mesh.quality()
            for _ in range(20):
                txt=(dest/'actual_mesh.log').read_text(encoding='utf-8',errors='replace')
                if re.search(r'Minimum Orthogonal Quality\s*=',txt) and re.search(r'(?:Minimum Volume\s*=|minimum volume \(m3\):)',txt):break
                time.sleep(.1)
        finally:s.transcript.unregister_callback(callback);f.close()
        vol=[float(x) for x in re.findall(r'(?:Minimum Volume\s*=|minimum volume \(m3\):)\s*([\d.eE+-]+)',txt)]
        quality=[float(x) for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',txt)]
        assert vol and min(vol)>0 and quality and min(quality)>=.01 and not r.FATAL.search(txt)
        return dict(minimumVolumeM3=min(vol),minimumQuality=min(quality))
    initial=signed(0);r.save(o.out/'actual_initial_signed_loads.json',initial)
    r.capture_mass_report(o,reader,0)
    started=time.monotonic();observations=[];log=o.out/'actual_fluent_transcript.log'
    with (o.out/'pilot_history.jsonl').open('x',encoding='utf-8') as hist:
        hist.write(json.dumps(initial,allow_nan=False)+'\n');hist.flush()
        for step in range(1,101):
            resources=r.resources();assert resources['availableCommitGiB']>=12 and resources['DfreeGiB']>=50
            assert normalized(reader.actual_settings(s),o)==expected and r.hidden(s)==flags
            assert reader.completed_time_steps(s)==step-1
            offset=log.stat().st_size;native_start=time.monotonic()
            s.settings.solution.run_calculation.dual_time_iterate(time_step_count=1,max_iter_per_step=600)
            native_elapsed=time.monotonic()-native_start
            assert reader.completed_time_steps(s)==step and abs(float(s.scheme.eval("(rpgetvar 'flow-time)"))-step*.0001)<=1e-12
            for _ in range(21):
                with log.open('rb') as f:f.seek(offset);txt=f.read().decode('utf-8',errors='replace')
                analyzed=ar.analyze(txt,active)
                if len(analyzed['steps'])==1:break
                time.sleep(.1)
            assert not r.FATAL.search(txt) and len(analyzed['steps'])==1 and not analyzed['inProgressResidualRows']
            actual=analyzed['steps'][0]
            assert actual['allActiveFinite'] and actual['timeStep']==step and abs(actual['timeS']-step*.0001)<=1e-12
            value=signed(step);value.update(actualResidual=actual,strictResidualAndMarkerPassed=actual['strictPassed'],
                 elapsedS=time.monotonic()-started,nativeFluidCallWallS=native_elapsed,resourcesBeforeStep=resources,**mesh(step))
            observations.append(value);hist.write(json.dumps(value,allow_nan=False)+'\n');hist.flush()
            if step in p['checkpointSteps']:
                dest=o.out/f'checkpoint_{step:04d}';dest.mkdir();s.settings.file.write_case_data(file_name=str(dest/'actual_fields.cas.h5'))
                o.allowedSaveNames.add(str(dest/'actual_fields.txt'));r.capture_mass_report(o,reader,step)
                wall_fields.capture(s,o.out,[name for names in walls.values() for name in names],step)
            if step%20==0:print(json.dumps(dict(event='conditional_model_progress',model=kind,step=step,steps=100)),flush=True)
    r.save(o.out/'actual_model_end_receipt.json',dict(schema='actual-q7-conditional-model-startup-result-v1',model=kind,
        completedSteps=len(observations),requestedSteps=100,actualEndS=.01,maxInnerIterations=600,
        strictPassedSteps=sum(x['strictResidualAndMarkerPassed'] for x in observations),
        activeResidualEquations=active,allResidualMissesPreserved=True,history=r.bind(o.out/'pilot_history.jsonl'),
        source=r.bind(__file__),configurationSource=r.bind(model.__file__),residualSource=r.bind(ar.__file__),
        elapsedS=time.monotonic()-started,CFDQualified=False,physicalAccuracyQualified=False,
        nearWallIndependenceEstablished=False,settledPeriodicityQualified=False))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model',choices=['sst','sst-intermittency'],required=True)
    parser.add_argument('--run',action='store_true');parser.add_argument('--admission',type=Path);args=parser.parse_args()
    p=r.planned_profile(100)
    if not args.run:
        print(json.dumps(dict(sourcePreflightPassed=True,model=args.model,source=r.bind(__file__),configuration=r.bind(model.__file__),residualParser=r.bind(ar.__file__),solverLaunched=False)));return
    assert args.admission;admission(r.read(args.admission),p,args.model)
    mods={k:r.load('q7model_'+k,b) for k,b in p['unchangedSourceDependencies'].items()}
    guard=mods['compilerGuard'].closed_guard();compiler=guard.compiler16_closed(p['compilerRun'],p['compilerSession'])
    with r.Owner(p,compiler) as o:
        r.save(o.out/'prospective_model_plan.json',dict(model=args.model,steps=100,dtS=.0001,innerCap=600,
            rootAdmission=r.bind(args.admission),source=r.bind(__file__),unmeasuredTurbulenceAssumptions=True))
        prepared,zones=r.prepare(o,p,mods);run(o,p,mods,zones,args.model);r.source_preflight()
if __name__=='__main__':main()
