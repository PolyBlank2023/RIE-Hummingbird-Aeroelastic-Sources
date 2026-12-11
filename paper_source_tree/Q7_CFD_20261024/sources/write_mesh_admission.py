"""Root-only source-bound diagnostic admissions; no solver/mesher launch."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,socket,sys
import runner as r
HERE=Path(__file__).resolve().parent/'mesh_refine'
sys.path.insert(0,str(HERE))
import run_prime_refined as prime
import run_refined_registration as registration

def main():
    p=argparse.ArgumentParser();p.add_argument('--stage',choices=['prime','registration','fluid'],required=True)
    p.add_argument('--baseline-run',type=Path,required=True);p.add_argument('--review',type=Path,required=True)
    p.add_argument('--prime-receipt',type=Path);p.add_argument('--preparation',type=Path);p.add_argument('--preparation-owner',type=Path)
    args=p.parse_args();folder=args.baseline_run.resolve();assert folder.parent==r.ROOT/'runs'
    d=dict(checkedUtc=datetime.now(timezone.utc).isoformat(),computerName=socket.gethostname(),
       sourceReadiness=r.bind(HERE/'SOURCE_READY.json'),independentSourceReview=r.bind(args.review),
       closedBaselineOwner=r.bind(folder/'actual_owner_exit.json'),closedBaselineEnd=r.bind(folder/'actual_pilot_end_receipt.json'),
       boundedDiagnosticDespiteResidualMisses=True,rootAuthorizedMeshOnly=True,
       authorization='Explicit user ATT-Q7 mesh/flow sensitivity request; diagnostic scope with original residual screen and all misses retained.')
    if args.stage=='prime':
        d.update(schema='authorized-q7-refined-material-mesh-only-v2',driverSource=r.bind(prime.__file__))
        prime.check_admission(d);prime.check_independent_review(d)
    elif args.stage=='registration':
        assert args.prime_receipt
        d.update(schema='authorized-q7-refined-registration-preview-v2',driverSource=r.bind(registration.__file__),
           primeReceipt=r.bind(args.prime_receipt),steps=100,dtS=.0001)
    else:
        import refined_fluid_runner as fluid
        assert args.preparation and args.preparation_owner
        d.update(schema='authorized-q7-refined-fluid-startup-diagnostic-v2',driverSource=r.bind(fluid.__file__),
          rootAuthorizedFluidPilot=True,steps=100,dtS=.0001,maxInnerIterations=600,
          preparationReceipt=r.bind(args.preparation),preparationOwnerExit=r.bind(args.preparation_owner))
    out=r.ROOT/'analysis'/('ROOT_REFINED_'+args.stage.upper()+'_ADMISSION_'+datetime.now(timezone.utc).strftime('%H%M%S')+'.json')
    assert not out.exists();r.save(out,d);print(json.dumps(r.bind(out)))
if __name__=='__main__':main()
