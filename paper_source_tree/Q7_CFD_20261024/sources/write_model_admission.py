"""Root-only same-window diagnostic admission from actual closed baseline."""
from pathlib import Path
import argparse,json
import runner as r
import model_runner as m
import flow_model_control as c
import active_residuals as a
import wall_fields as w
import closed_baseline as b

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['sst','sst-intermittency'],required=True)
    p.add_argument('--baseline-run',type=Path,required=True);p.add_argument('--runtime-probe',type=Path,required=True)
    args=p.parse_args();folder=args.baseline_run.resolve();assert folder.parent==r.ROOT/'runs'
    baseline=r.bind(folder/'actual_pilot_end_receipt.json');owner=r.bind(folder/'actual_owner_exit.json')
    validation=b.validate(baseline,owner)
    probe=r.read(args.runtime_probe);assert probe['fluidStepsExecuted']==0 and probe['installedModelsConfigured'] is True
    probe_owner=r.read(args.runtime_probe.parent/'actual_owner_exit.json')
    assert probe_owner['normalNativeClosurePassed'] is True and probe_owner['actualLauncherExitCode']==0
    assert probe['configurationSource']==r.bind(c.__file__)
    out=r.ROOT/'analysis'/('ROOT_MODEL_'+args.model.replace('-','_').upper()+'_ADMISSION.json');assert not out.exists()
    d=dict(schema='authorized-q7-conditional-model-startup-v1',runnerSource=r.bind(r.__file__),modelRunnerSource=r.bind(m.__file__),
       configurationSource=r.bind(c.__file__),residualParserSource=r.bind(a.__file__),wallDiagnosticsSource=r.bind(w.__file__),
       baselineValidatorSource=r.bind(b.__file__),profile=r.bind(r.PROFILE),model=args.model,steps=100,dtS=.0001,maxInnerIterations=600,
       rootAuthorizedFluidPilot=True,baselineEnd=baseline,baselineOwnerExit=owner,diagnosticOnly=True,longerHorizonAdmitted=False,
       actualBaselineValidation=validation,actualRuntimeProbe=r.bind(args.runtime_probe),actualRuntimeProbeOwner=r.bind(args.runtime_probe.parent/'actual_owner_exit.json'),
       authorization='User explicitly requested ATT-Q7 mesh/flow-model tests; this is a conditional same-horizon diagnostic retaining every convergence miss.')
    m.admission(d,r.planned_profile(100),args.model);r.save(out,d);print(json.dumps(r.bind(out)))
if __name__=='__main__':main()
