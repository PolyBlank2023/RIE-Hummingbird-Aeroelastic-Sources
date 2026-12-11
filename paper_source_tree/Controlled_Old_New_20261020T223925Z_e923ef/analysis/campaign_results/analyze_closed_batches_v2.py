"""Independently assess CLOSED aerodynamic-factor runs; never imports a solver."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,bisect,csv,hashlib,json,math

HERE=Path(__file__).resolve().parent
CAMPAIGN=HERE.parents[1]
CHANNELS=[s+'_'+k for s in ('left','right','total')for k in ('Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm')]
START,END=.12,.16

def bind(p):
 p=Path(p);h=hashlib.sha256()
 with p.open('rb')as f:
  for v in iter(lambda:f.read(1024*1024),b''):h.update(v)
 return dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=h.hexdigest())
def verify(d):
 got=bind(d['path']);assert got['bytes']==d['bytes']and got['sha256']==d['sha256'],d['path'];return got
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,x):Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def csvwrite(p,rows):
 if not rows:return
 with Path(p).open('w',newline='',encoding='utf-8')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def interpolate(t,y,x):
 assert t[0]<=x<=t[-1],('Extrapolation rejected',x,t[0],t[-1])
 if x==t[-1]:return y[-1]
 i=max(0,bisect.bisect_right(t,x)-1)
 return y[i]+(y[i+1]-y[i])*(x-t[i])/(t[i+1]-t[i])
def integrate(t,y,a=START,b=END):
 assert a<b and t[0]<=a and t[-1]>=b
 terms=[]
 for i in range(len(t)-1):
  lo=max(t[i],a);hi=min(t[i+1],b)
  if hi<=lo:continue
  u=(lo-t[i])/(t[i+1]-t[i]);v=(hi-t[i])/(t[i+1]-t[i]);yl=y[i]+(y[i+1]-y[i])*u;yh=y[i]+(y[i+1]-y[i])*v
  terms.append((hi-lo)*(yl+yh)/2)
 return math.fsum(terms)/(b-a)
def rms_difference(ta,ya,tb,yb,a=START,b=END):
 # Exact integral of the squared difference between two saved piecewise-linear traces.
 knots=sorted({a,b}|{t for t in ta if a<t<b}|{t for t in tb if a<t<b})
 d=[interpolate(ta,ya,t)-interpolate(tb,yb,t)for t in knots]
 z=[interpolate(tb,yb,t)for t in knots]
 square=lambda v:math.fsum((knots[i+1]-knots[i])*(v[i]*v[i]+v[i]*v[i+1]+v[i+1]*v[i+1])/3 for i in range(len(knots)-1))/(b-a)
 return math.sqrt(max(0.,square(d))),math.sqrt(max(0.,square(z))),len(knots)
def operator_checks():
 assert integrate([0.,.5,1.],[2.,2.,2.],0.,1.)==2.
 assert abs(integrate([0.,.3,1.],[0.,.6,2.],0.,1.)-1.)<1e-15
 d,base,n=rms_difference([0.,1.],[0.,2.],[0.,.3,1.],[0.,0.,0.],0.,1.)
 assert abs(d-math.sqrt(4/3))<1e-15
 return dict(constantMean=True,linearMean=True,linearDifferenceRMS=True,notASimulationOrFabricatedPlot=True)
def closed_receipt(path):
 d=load(path);assert d['schema']=='controlled-old-new-closed-campaign-v1'
 assert d['status']in('completed','completed_with_failures')and d['ownershipReleased']is True
 assert type(d['parentActualExitCode'])is int and d['parentActualExitCode']==0
 assert type(d['newNativeAerodynamicRunsCompleted'])is int and d['newNativeAerodynamicRunsCompleted']>=1
 assert d['physicalValidationEstablished']is False
 terminal=verify(d['terminal']);raw=load(terminal['path'])
 exits=[raw[k]for k in ('exit_code','actualExitCode','exitCode','parentActualExitCode')if k in raw]
 assert exits and all(type(x)is int and x==0 for x in exits)
 bindings=[verify(x)for x in d['resultBindings']]
 return d,bindings,terminal

def read_case(path,allowed):
 m=load(path);assert m['schema']=='controlled-current-aerodynamic-only-replay-v1'
 assert m['status']in('completed','failed')and m['protectedSourcesUnchanged']is True
 assert m['SHARPyRecomputed']is False and m['aerodynamicLoadsFeedBackToRecordedGeometry']is False
 assert m['allSignedLoadsRetainedInCommonWORLDFrame']is True
 src=[verify(x)for x in m['sourceBindings']];verify(m['protocol'])
 outs={Path(x['path']).name:verify(x)for x in m['outputs']}
 for name in ('metrics.json','history.csv'):assert name in outs
 metrics=load(outs['metrics.json']['path']);assert metrics['status']==m['status']
 assert metrics['numericalThresholdsChanged']is False and metrics['physicalValidationEstablished']is False
 with Path(outs['history.csv']['path']).open(newline='',encoding='utf-8')as f:
  reader=csv.DictReader(f);assert set(CHANNELS)<=set(reader.fieldnames);rows=list(reader)
 assert len(rows)==metrics['acceptedAerodynamicFrames']
 times=[float(r['time_s'])for r in rows];values={k:[float(r[k])for r in rows]for k in CHANNELS}
 assert times and all(math.isfinite(x)for x in times)
 assert all(times[i+1]>times[i]for i in range(len(times)-1))
 assert all(math.isfinite(x)for y in values.values()for x in y)
 freq=float(m['resolvedGeometryConfiguration']['frequency_hz']);spc=m['stepsPerCycle'];assert type(spc)is int and spc>=4
 for i,(r,t)in enumerate(zip(rows,times)):
  assert int(r['step'])==i and abs(t-i/(freq*spc))<=1e-10
 pair_errors={k:max(abs(values['total_'+k][i]-values['left_'+k][i]-values['right_'+k][i])for i in range(len(rows)))for k in ('Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm')}
 assert max(pair_errors.values())<1e-10
 if m['status']=='completed':assert len(rows)==m['requestedIntervals']+1
 eligible=m['status']=='completed'and times[0]<=START and times[-1]>=END
 raw=dict(caseId=Path(path).parent.name,directory=str(Path(path).parent.resolve()),factor=m['factor'],factorValue=m['factorValue'],explicitChanges=m['explicitChanges'],status=m['status'],acceptedFrames=len(rows),stepsPerCycle=spc,requestedCycles=m['requestedCycles'],lastTimeS=times[-1],spanPanels=m['resolvedGeometryConfiguration']['span_panels'],chordPanels=m['resolvedGeometryConfiguration']['chord_panels'],elapsedWallS=metrics['elapsedWallS'],hasCompleteCycle4=eligible,SHARPyRecomputed=False,physicalValidationEstablished=False,nativeConvergenceEstablished=metrics['nativeConvergenceEstablished'],pairSummationMaximumErrorsSI=pair_errors,manifest=bind(path),metrics=outs['metrics.json'],history=outs['history.csv'],sourceBindings=src,failure=metrics.get('failure'),storedCycleMeanCheck=None)
 if eligible:
  means={k:integrate(times,v)for k,v in values.items()};stored=next((x for x in metrics['completeCycleMeans']if x['cycle']==4),None)
  assert stored is not None and stored['windowS']==[START,END]
  diffs=[abs(means[k]-stored['signedMean18ComponentsSI'][j])for j,k in enumerate(CHANNELS)]
  assert max(diffs)<1e-10
  assert abs(1000*means['total_Fz_N']-stored['signedPairLiftMeanMN'])<1e-8
  raw['storedCycleMeanCheck']=dict(maximumAbsolute18ComponentDifferenceSI=max(diffs),pairLiftDifference_mN=abs(1000*means['total_Fz_N']-stored['signedPairLiftMeanMN']))
  raw['means18SI']=means
 return raw,times,values

def main(receipt_paths,baseline_case,output,baseline_map_path=None):
 operator=operator_checks();closed=[];closedbindings=[];terminals=[];before_all=[]
 for receipt_path in receipt_paths:
  d,bindings,terminal=closed_receipt(receipt_path);closed.append(d);closedbindings.extend(bindings);terminals.append(terminal);before_all.append(bind(receipt_path))
 assert len({x['path']for x in before_all})==len(before_all)
 d=dict(status='completed'if all(x['status']=='completed'for x in closed)else'completed_with_failures',newNativeAerodynamicRunsCompleted=sum(x['newNativeAerodynamicRunsCompleted']for x in closed))
 manifests=[Path(x['path'])for x in closedbindings if Path(x['path']).name=='run_manifest.json']
 assert manifests,'Closed resultBindings must include every final run_manifest.json'
 loaded={};casebindings=[]
 for path in manifests:
  raw,t,y=read_case(path,closedbindings);assert raw['caseId']not in loaded,'Duplicate case ID'
  loaded[raw['caseId']]=(raw,t,y);casebindings.append(raw)
 lookup={str(Path(v[0]['directory']).resolve()):k for k,v in loaded.items()}
 baseline=baseline_case if baseline_case in loaded else lookup.get(str(Path(baseline_case).resolve()))
 assert baseline in loaded and loaded[baseline][0]['hasCompleteCycle4'],'Declared baseline lacks completed cycle 4'
 mapping=load(baseline_map_path)if baseline_map_path else {}
 table=[];components=[];waveforms=[]
 for case,(raw,t,y)in loaded.items():
  base=mapping.get(case,baseline);assert base in loaded and loaded[base][0]['hasCompleteCycle4']
  br,bt,by=loaded[base]
  if not raw['hasCompleteCycle4']:continue
  means=raw['means18SI'];bmeans=br['means18SI'];lift=1000*means['total_Fz_N'];blift=1000*bmeans['total_Fz_N']
  rms,base_rms,knots=rms_difference(t,y['total_Fz_N'],bt,by['total_Fz_N'])
  factors=raw['factor'];temporal=(raw['stepsPerCycle']!=br['stepsPerCycle']);grid=(raw['spanPanels'],raw['chordPanels'])!=(br['spanPanels'],br['chordPanels'])
  classification=('compound_reconstructed_geometry'if factors=='legacy_reconstructed_geometry'else'coordinate_covariance_diagnostic'if factors=='fixture_covariant'else'numerical_temporal_resolution'if temporal else'numerical_aerodynamic_grid'if grid else'control'if case==base else'conditional_input_diagnostic')
  table.append(dict(case=case,baseline=base,comparison_class=classification,factor=factors,factor_value=json.dumps(raw['factorValue']),start_s=START,end_s=END,signed_mean_mN=lift,baseline_mean_mN=blift,conditional_delta_mN=lift-blift,conditional_delta_percent_of_abs_baseline=100*(lift-blift)/abs(blift)if blift else None,waveform_rms_difference_mN=1000*rms,baseline_waveform_rms_mN=1000*base_rms,waveform_rms_difference_percent=100*rms/base_rms if base_rms else None,comparison_union_clock_knots=knots,steps_per_cycle=raw['stepsPerCycle'],span_panels=raw['spanPanels'],chord_panels=raw['chordPanels'],temporal_resolution_differs=temporal,aerodynamic_grid_differs=grid,structural_response_held_recorded=True,full_coupled_SHARPy_rerun=False,physical_validation=False,numerical_qualification=False))
  for k in CHANNELS:
   rr,bb,nn=rms_difference(t,y[k],bt,by[k])
   components.append(dict(case=case,baseline=base,channel=k,unit='N'if'_F'in k else'N_m',start_s=START,end_s=END,signed_mean=means[k],baseline_signed_mean=bmeans[k],conditional_signed_difference=means[k]-bmeans[k],unshifted_waveform_rms_difference=rr,baseline_waveform_rms=bb))
  for i,tt in enumerate(t):
   if START<=tt<=END:waveforms.append(dict(case=case,time_s=tt,cycle4_phase_deg=360*(tt-START)/(END-START),signed_pair_lift_mN=1000*y['total_Fz_N'][i]))
 out=Path(output).resolve();assert out.is_relative_to(HERE)and not out.exists();out.mkdir(parents=True)
 csvwrite(out/'cycle4_conditional_effects.csv',table);csvwrite(out/'cycle4_signed18_components.csv',components);csvwrite(out/'cycle4_actual_waveforms.csv',waveforms)
 assert [bind(x['path'])for x in before_all]==before_all
 for x in closedbindings:verify(x)
 for case in casebindings:
  for binding in case['sourceBindings']:
   verify(binding)
  verify(case['manifest']);verify(case['metrics']);verify(case['history'])
 summary=dict(schema='independent-closed-controlled-factor-analysis-v2',createdUtc=datetime.now(timezone.utc).isoformat(),closedCampaign=before_all[0],closedCampaigns=before_all,closedCampaignStatus=d['status'],terminals=terminals,terminal=terminals[0],newNativeAerodynamicRunsCompleted=d['newNativeAerodynamicRunsCompleted'],caseCount=len(loaded),completeCycle4Cases=len(table),failedOrNoFullCycle4Cases=[x['caseId']for x in casebindings if not x['hasCompleteCycle4']],baseline=baseline,baselineMap=mapping,windowS=[START,END],caseResults=table,caseProvenance=casebindings,operatorChecks=operator,source=bind(__file__),resultBindings=[bind(p)for p in out.iterdir()if p.is_file()],waveformMethod='Exact piecewise-linear signed history difference and squared integral on the union of actual clocks; no phase shift, filtering or force fit.',fixedRecordedStructure=True,newSHARPySolveByAnalysis=False,physicalValidationEstablished=False,allCasesPhysicallyOrNumericallyQualified=False,conditionalEffectsAdditive=False,confidenceIntervalCalculated=False,scope='Conditional aerodynamic changes on the current native engine with recorded structural response held fixed. Not exact old-archive reproduction, new fully coupled FSI, a CI or a causal allocation of the old/new gap.')
 cycle_rows=[];cycle_components=[];periodic_rows=[]
 for case,(raw,t,y)in loaded.items():
  stored=load(raw['metrics']['path'])['completeCycleMeans'];observed=[]
  for cm in stored:
   cycle=int(cm['cycle']);a,b=map(float,cm['windowS']);freq=1/(b-a)
   if t[0]>a or t[-1]<b:continue
   means=[integrate(t,y[k],a,b)for k in CHANNELS]
   assert max(abs(u-v)for u,v in zip(means,cm['signedMean18ComponentsSI']))<1e-10
   lift=1000*means[14];assert abs(lift-cm['signedPairLiftMeanMN'])<1e-8
   cycle_rows.append(dict(case=case,cycle=cycle,start_s=a,end_s=b,signed_pair_lift_mean_mN=lift,steps_per_cycle=raw['stepsPerCycle']))
   for j,k in enumerate(CHANNELS):cycle_components.append(dict(case=case,cycle=cycle,start_s=a,end_s=b,channel=k,unit='N'if'_F'in k else'N_m',signed_mean=means[j]))
   observed.append((cycle,a,b,lift))
  if len(observed)>=2:
   pc,pa,pb,pm=observed[-2];lc,la,lb,lm=observed[-1];assert pc+1==lc and abs((pb-pa)-(lb-la))<1e-12
   # Shift the PREVIOUS ACTUAL clock by exactly one period; no best-fit phase alignment.
   shift=la-pa;prevtime=[x+shift for x in t];rms,denom,n=rms_difference(t,y['total_Fz_N'],prevtime,y['total_Fz_N'],la,lb)
   late=[x[3]for x in observed[-3:]];spread=max(late)-min(late);late_mean=math.fsum(late)/len(late)
   periodic_rows.append(dict(case=case,previous_cycle=pc,last_cycle=lc,previous_mean_mN=pm,last_mean_mN=lm,absolute_mean_change_mN=abs(lm-pm),relative_change_percent_of_abs_last_mean=100*abs(lm-pm)/abs(lm)if lm else None,relative_change_percent_of_abs_previous_mean=100*abs(lm-pm)/abs(pm)if pm else None,last_three_cycle_mean_mN=late_mean,last_three_cycle_range_mN=spread,last_three_cycle_range_percent_of_abs_mean=100*spread/abs(late_mean)if late_mean else None,last_vs_previous_unshifted_periodic_waveform_RMS_difference_mN=1000*rms,previous_waveform_RMS_mN=1000*denom,waveform_difference_percent_of_previous_RMS=100*rms/denom if denom else None,acceptance_gate_applied=False))
 csvwrite(out/'all_complete_cycle_means.csv',cycle_rows);csvwrite(out/'all_complete_cycle_signed18_components.csv',cycle_components);csvwrite(out/'descriptive_last_cycle_periodicity.csv',periodic_rows)
 summary['cycleMeans']=cycle_rows;summary['descriptivePeriodicity']=periodic_rows;summary['periodicityMethod']='Final two complete cycle means and exact piecewise-linear waveform comparison after shifting the previous actual clock by one declared period. Last-three-cycle range is deterministic variation. No acceptance gate, CI, stationarity or independent-repeat claim.'
 summary['compoundGeometryIsOneFactor']=False;summary['resultBindings']=[bind(x)for x in out.iterdir()if x.is_file()]
 for x in closedbindings:verify(x)
 assert [bind(x['path'])for x in before_all]==before_all
 save(out/'analysis.json',summary)
 print(json.dumps(dict(output=str(out),analysis=bind(out/'analysis.json'),caseCount=len(loaded),completeCycle4Cases=len(table),failedOrNoCycle4=summary['failedOrNoFullCycle4Cases'])))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--closed-receipt',required=True,type=Path,action='append');p.add_argument('--baseline-case',required=True);p.add_argument('--out',required=True,type=Path);p.add_argument('--baseline-map',type=Path)
 a=p.parse_args();main(a.closed_receipt,a.baseline_case,a.out,a.baseline_map)
