"""Root-only, after an observed actual preparation exit; never launches Fluent."""
from pathlib import Path
import argparse,json,datetime
import runner as r
def main():
    p=argparse.ArgumentParser();p.add_argument('--preparation-run',type=Path,required=True)
    p.add_argument('--actual-tool-session',type=int,required=True);p.add_argument('--actual-return-chunk',required=True)
    p.add_argument('--actual-tool-exit',type=int,required=True);a=p.parse_args();assert a.actual_tool_exit==0
    folder=a.preparation_run.resolve();assert folder.parent==(r.ROOT/'runs').resolve()
    prep=folder/'actual_preparation_receipt.json';owner=folder/'actual_owner_exit.json'
    x=r.read(prep);e=r.read(owner)
    assert x['source']==r.bind(r.__file__) and x['prepared'] is True and x['fluidStepsExecuted']==0
    assert x['steps']==100 and x['maxInnerIterations']==600
    assert e['success'] is True and e['normalNativeClosurePassed'] is True and e['actualLauncherExitCode']==0
    assert e['actualRetainedPopenWaitReturned'] is True and e['allFreshHostSolversConfirmedAbsent'] is True
    proof=dict(schema='root-observed-q7-preparation-command-exit-v1',actualToolSession=a.actual_tool_session,
       actualToolReturnChunk=a.actual_return_chunk,actualToolExitCode=0,preparation=r.bind(prep),ownerExit=r.bind(owner),
       observedUtc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    r.save(folder/'root_actual_preparation_exit.json',proof)
    out=r.ROOT/'analysis'/'ROOT_BASELINE100_ADMISSION.json';assert not out.exists()
    admission=dict(schema='authorized-q7-baseline-laminar-100us600inner-v1',source=r.bind(r.__file__),
       profile=r.bind(r.PROFILE),rootAuthorizedFluidPilot=True,fluidSteps=100,ranks=16,maxInnerIterations=600,
       physicalWindowS=[0,.01],flowModel='laminar',preparation=r.bind(prep),preparationOwnerExit=r.bind(owner),
       actualPreparationCommandExit=r.bind(folder/'root_actual_preparation_exit.json'),
       authorization='Explicit user request to run remaining ATT-Q7 CFD sensitivity controls, 24 October 2026.')
    r.validate_admission(admission,r.planned_profile(100));r.save(out,admission);print(json.dumps(r.bind(out)))
if __name__=='__main__':main()
