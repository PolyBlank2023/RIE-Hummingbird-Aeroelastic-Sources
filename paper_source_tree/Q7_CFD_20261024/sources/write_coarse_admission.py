"""Root admission after an actually returned coarse mesh-only preparation."""
from pathlib import Path
import argparse,json
import coarse_runner as c
import runner as r
import closed_baseline as b

def main():
    p=argparse.ArgumentParser();p.add_argument('--preparation-run',type=Path,required=True)
    p.add_argument('--baseline-run',type=Path,required=True);p.add_argument('--actual-tool-session',type=int,required=True)
    p.add_argument('--actual-return-chunk',required=True);p.add_argument('--actual-tool-exit',type=int,required=True)
    a=p.parse_args();assert a.actual_tool_exit==0
    prep=a.preparation_run.resolve();base=a.baseline_run.resolve();assert prep.parent==c.ROOT/'runs' and base.parent==r.ROOT/'runs'
    baseline=r.bind(base/'actual_pilot_end_receipt.json');owner=r.bind(base/'actual_owner_exit.json');assessment=b.validate(baseline,owner)
    d=dict(schema='authorized-q7-coarse145303-startup-v1',source=c.bind(c.__file__),baselineImplementation=c.bind(c.BASELINE),
       rootAuthorizedFluidPilot=True,fluidSteps=100,ranks=16,maxInnerIterations=600,physicalWindowS=[0,.01],flowModel='laminar',
       coarseSourceCaseData=[c.verify(x) for x in c.COARSE],inputCheck=c.bind(c.PACKET/'analysis/coarse_T0_input_check_v2.json'),
       preparation=c.bind(prep/'actual_coarse_preparation_receipt.json'),preparationOwnerExit=c.bind(prep/'actual_owner_exit.json'),
       baselineResult=baseline,baselineOwnerExit=owner,actualBaselineAssessment=assessment,diagnosticOnly=True,longerHorizonAdmitted=False)
    module=c.baseline_module();profile=c.profile(module);c.validate_admission(module,profile,d)
    witness=prep/'root_actual_preparation_exit.json';assert not witness.exists()
    r.save(witness,dict(schema='root-observed-q7-coarse-preparation-exit-v1',actualToolSession=a.actual_tool_session,
       actualToolReturnChunk=a.actual_return_chunk,actualToolExitCode=0,preparation=d['preparation'],owner=d['preparationOwnerExit']))
    d['actualPreparationToolExit']=r.bind(witness)
    out=r.ROOT/'analysis/ROOT_COARSE100_ADMISSION.json';assert not out.exists();r.save(out,d);print(json.dumps(r.bind(out)))
if __name__=='__main__':main()
