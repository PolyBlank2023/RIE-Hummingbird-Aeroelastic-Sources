"""Independent re-integration of complete actual grid records; no solver calls."""
from pathlib import Path
import argparse,csv,json,math
import numpy as np
from owned_fluent import ROOT,bind,save,utc
CASES=[f'r{r:03d}_f{f}'for r in (60,70,80)for f in (20,25,30)]
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def rows(p):
 with Path(p).open(newline='')as f:return list(csv.DictReader(f))
def mean(t,y,a,b):
 x=np.r_[a,t[(t>a)&(t<b)],b];z=np.interp(x,t,y);return float(np.trapezoid(z,x)/(b-a))
def truth(x):return str(x).lower()in ('true','1')
def assess(case):
 mdir=ROOT/'motion'/case;motion=read(mdir/'export_manifest.json');verify=read(mdir/'readback_verification.json');assert verify['verificationPassed']
 loc=read(ROOT/'analysis'/(case+'_latest.json'));out=Path(loc['output']);summary=read(out/'summary.json');assert summary['completed']
 expected=round(3/motion['frequencyHz']/.00025);f=motion['frequencyHz'];a=2/f;b=3/f
 if case=='r070_f25':
  assert summary['reusedExistingCurrentCFD'] and not summary['newCFDRun'];rr=rows(summary['loads']['path']);rr=[x for x in rr if x['wing_or_pair']=='pair'and x['part']=='total'];t=np.array([float(x['actual_time_s'])for x in rr]);y=np.array([float(x['Fz_N'])for x in rr]);steps=[int(x['absolute_step'])for x in rr];rs=rows(summary['residuals']['path'])
  residual=[dict(step=int(x['time_step']),time=float(x['flow_time_s']),met=truth(x['last_residuals_met_target']),strict=truth(x['strict_both_passed']),finite=all(math.isfinite(float(x[k]))for k in ('continuity','x_velocity','y_velocity','z_velocity')))for x in rs]
  owner_binding=None;gate=None;driver_binding=None
 else:
  owner=read(out/'owner.json');assert owner['ownershipReleased']and owner['actualLauncherExitCode']==0 and owner.get('sdkExitReturned')is True and 'ownedTreeStopExitCode'not in owner,'Normal actual native closure required'
  rr=rows(out/'signed_loads.csv');t=np.array([float(x['time_s'])for x in rr]);y=np.array([float(x['pair_forces_total_z'])for x in rr]);steps=[int(x['step'])for x in rr]
  for x in rr:assert all(math.isfinite(float(v))for k,v in x.items()if k not in ('step','time_s'))
  cr=read(out/'actual_convergence.json');residual=[dict(step=x['timeStep'],time=x['flowTimeS'],met=x['allFourLastResidualsAtOrBelowTarget'],strict=x['strictResidualAndExplicitMarkerPassed'],finite=x['lastResidualsFinite'])for x in cr['completedSteps']]
  gate=read(out/'actual_mesh_gate.json');assert gate['passed']and gate['minVolumeM3']>0 and gate['minOrthogonalQuality']>=.01
  # Independent full-preview completeness check also covers first-case v1.
  import re
  text=(out/'mesh_preview.log').read_text(errors='replace');assert len(re.findall(r'Minimum Orthogonal Quality\s*=',text))==expected
  owner_binding=bind(out/'owner.json')
  driver_path=ROOT/'logs'/(case+'_flow_execution.json');driver=read(driver_path)
  assert driver['actualExitCode']==0,'Actual retained Python driver must also return normally'
  driver_binding=bind(driver_path)
  decision_path=ROOT/'case_start_decisions'/(case+'.json');external_proof=None
  if decision_path.exists()and read(decision_path)['method']=='external':
   from parallel_capacity import verify_external_result
   external_proof=verify_external_result(case,read(decision_path))
   wrapper=read(ROOT/'logs/resource_boost'/(case+'_canonical_wait_receipt.json'))
   assert wrapper['output']==str(out)and wrapper['externalExecution']==external_proof['externalExecution']and wrapper['summary']==external_proof['summary']and wrapper['owner']==external_proof['owner']
 assert steps==list(range(expected+1))and len(t)==expected+1 and np.isfinite(y).all()
 assert np.max(np.abs(t-np.arange(expected+1)*.00025))<1e-12
 assert len(residual)==expected and [x['step']for x in residual]==list(range(1,expected+1))and all(x['finite']for x in residual)
 assert all(abs(x['time']-x['step']*.00025)<1e-12 for x in residual)
 native_path=next(Path(x['path'])for x in motion['sourceBindings']if Path(x['path']).name=='history.csv');nr=rows(native_path);nt=np.array([float(x['time_s'])for x in nr]);ny=np.array([float(x['Fz_N'])for x in nr]);assert len(nt)==1921 and np.isfinite(ny).all()
 native=mean(nt,ny,a,b)*1000;fluid=mean(t,y,a,b)*1000;assert abs(fluid-summary['signedThirdCycleMeanLiftMilliN'])<1e-8
 late=[x for x in residual if x['time']>a+1e-12 and x['time']<=b+1e-12]
 cycles=[mean(t,y,k/f,(k+1)/f)*1000 for k in range(3)]
 result=dict(case=case,semiSpanMm=int(case[1:4]),frequencyHz=f,comparisonWindowS=[a,b],nativeMeanMilliN=native,fluentMeanMilliN=fluid,fluentMinusNativeMilliN=fluid-native,fluentOverNative=fluid/native if native else None,completedFluidSteps=expected,allStepResidualPass=sum(x['met']for x in residual),allStepStrictPass=sum(x['strict']for x in residual),thirdCycleFluidEndpoints=len(late),thirdCycleResidualPass=sum(x['met']for x in late),thirdCycleStrictPass=sum(x['strict']for x in late),cycleMeansMilliN=cycles,lastCycleMeanRelativeChange=abs(cycles[-1]-cycles[-2])/max(abs(cycles[-2]),.1),meshGate=gate,normalNativeClosure=owner_binding,actualDriverExit=driver_binding,extraCoordinatorProof=external_proof if case!='r070_f25'else None,existingBaselinePrefixReused=case=='r070_f25',sourceNativeHistory=bind(native_path),sourceSummary=bind(out/'summary.json'),sourceMotion=bind(mdir/'export_manifest.json'),sourceReadback=bind(mdir/'readback_verification.json'),allExpectedClocksFiniteAndComplete=True,physicalValidationEstablished=False)
 return result
def main(release):
 ready=[];pending=[];errors=[]
 for c in CASES:
  if not (ROOT/'analysis'/(c+'_latest.json')).exists():pending.append(c);continue
  try:ready.append(assess(c))
  except Exception as e:errors.append(dict(case=c,type=type(e).__name__,message=str(e)))
 if not release:print(json.dumps(dict(verifiedCompleteCases=[x['case']for x in ready],pending=pending,errors=errors)));return
 assert not pending and not errors and len(ready)==9,dict(pending=pending,errors=errors)
 p=ROOT/'analysis/final_grid_assessment.json';assert not p.exists();save(p,dict(schema='nine-case-actual-Fluent-UVLM-assessment-v1',completedUtc=utc(),allNineActualComparisonsAvailable=True,newCFDConfigurations=8,reusedExactBaselinePrefix=1,commonCycleWindow=3,residualThresholdUnchanged=1e-5,cases=ready,physicalValidationEstablished=False))
 target=ROOT/'analysis/final_grid_summary.csv';columns=['case','semiSpanMm','frequencyHz','nativeMeanMilliN','fluentMeanMilliN','fluentMinusNativeMilliN','fluentOverNative','completedFluidSteps','allStepStrictPass','thirdCycleFluidEndpoints','thirdCycleStrictPass','lastCycleMeanRelativeChange']
 with target.open('x',newline='')as f:w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore');w.writeheader();w.writerows(ready)
 print(json.dumps(dict(event='nine_case_assessment_released',assessment=bind(p),table=bind(target))))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--release',action='store_true');main(p.parse_args().release)
