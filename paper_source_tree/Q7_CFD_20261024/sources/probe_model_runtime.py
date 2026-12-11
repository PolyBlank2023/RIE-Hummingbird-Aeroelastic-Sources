"""One owned installed-model setup probe, no mesh advance and no fluid solve."""
from pathlib import Path
import argparse,json
import runner as r
import flow_model_control as model
from model_runner import verify_declared_model_delta

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--probe',action='store_true');a=parser.parse_args()
    p=r.planned_profile(100)
    if not a.probe:print(json.dumps(dict(sourcePreflightPassed=True,solverLaunched=False,source=r.bind(__file__))));return
    mods={k:r.load('q7probe_'+k,b) for k,b in p['unchangedSourceDependencies'].items()}
    guard=mods['compilerGuard'].closed_guard();compiler=guard.compiler16_closed(p['compilerRun'],p['compilerSession'])
    with r.Owner(p,compiler) as o:
        case=next(x for x in p['referenceInitialCaseData'] if x['path'].endswith('.cas.h5'))
        o.session.settings.file.read(file_type='case-data',file_name=case['path'])
        assert mods['settingsReader'].completed_time_steps(o.session)==0
        baseline=mods['settingsReader'].actual_settings(o.session);o.record('actual_probe_input_settings',baseline)
        for kind in ['sst','sst-intermittency']:
            o.session.settings.file.read(file_type='case-data',file_name=case['path'])
            s=o.session
            v=s.settings.setup.models.viscous;assert 'k-omega' in v.model.allowed_values();v.model='k-omega'
            o.record('actual_active_model_allowed_values_'+kind,dict(model=v.model.get_state(),kOmega=list(v.k_omega_model.allowed_values()),transitionModule=list(v.transition_module.allowed_values()),initialDefaults=s.settings.solution.initialization.defaults.get_state(),pressureOutlets=s.settings.setup.boundary_conditions.pressure_outlet.get_state()))
            configuration=model.configure(s,kind);o.record('actual_probe_configuration_'+kind,configuration)
            observed=mods['settingsReader'].actual_settings(s);o.record('actual_probe_settings_'+kind,observed)
            try:delta=verify_declared_model_delta(baseline,observed);o.record('actual_probe_declared_delta_'+kind,dict(passed=True,delta=delta))
            except ValueError as error:o.record('actual_probe_declared_delta_'+kind,dict(passed=False,error=str(error)))
            assert mods['settingsReader'].completed_time_steps(s)==0 and abs(float(s.scheme.eval("(rpgetvar 'flow-time)")))<1e-14
        r.save(o.out/'actual_setup_probe_end.json',dict(source=r.bind(__file__),configurationSource=r.bind(model.__file__),fluidStepsExecuted=0,meshAdvances=0,forceResultProduced=False,installedModelsConfigured=True))
    r.source_preflight()
if __name__=='__main__':main()
