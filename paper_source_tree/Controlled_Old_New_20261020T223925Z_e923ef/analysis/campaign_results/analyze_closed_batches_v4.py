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
 raw['recordedCurrentStructuralResponseUsed']=m['factor']not in('zero_elastic','legacy_reconstructed_geometry')
 raw['structuralFieldMode']=('zero_elastic_q_and_qdot'if m['factor']=='zero_elastic'else'prescribed_legacy_geometry_zero_elastic_q_and_qdot'if m['factor']=='legacy_reconstructed_geometry'else'current_recorded_q_and_qdot_with_declared_geometry_mapping')
 raw['alteredAerodynamicLoadsReDriveStructuralState']=False
 if eligible:
  means={k:integrate(times,v)for k,v in values.items()};stored=next((x for x in metrics['completeCycleMeans']if x['cycle']==4),None)
  assert stored is not None and stored['windowS']==[START,END]
  diffs=[abs(means[k]-stored['signedMean18ComponentsSI'][j])for j,k in enumerate(CHANNELS)]
  assert max(diffs)<1e-10
  assert abs(1000*means['total_Fz_N']-stored['signedPairLiftMeanMN'])<1e-8
  raw['storedCycleMeanCheck']=dict(maximumAbsolute18ComponentDifferenceSI=max(diffs),pairLiftDifference_mN=abs(1000*means['total_Fz_N']-stored['signedPairLiftMeanMN']))
  raw['means18SI']=means
 return raw,times,values


ROTATION_RY90=((0.,0.,1.),(0.,1.,0.),(-1.,0.,0.))
def covariance_comparison(case,base,loaded,a,b):
 raw,t,y=loaded[case];br,bt,by=loaded[base]
 assert raw['factor']=='fixture_covariant_ry90' and raw['stepsPerCycle']==br['stepsPerCycle']
 knots=sorted({a,b}|{x for x in t if a<x<b}|{x for x in bt if a<x<b})
 channel_rows=[];group_rows=[];trace=[]
 for wing in ('left','right','total'):
  for kind,unit in (('F','N'),('M','N_m')):
   channels=[wing+'_'+kind+q+('_N'if kind=='F'else'_Nm')for q in ('x','y','z')]
   actual=[[interpolate(t,y[k],x)for x in knots]for k in channels]
   original=[[interpolate(bt,by[k],x)for x in knots]for k in channels]
   expected=[[sum(ROTATION_RY90[i][j]*original[j][n]for j in range(3))for n in range(len(knots))]for i in range(3)]
   square=lambda z:math.fsum((knots[n+1]-knots[n])*(z[n]*z[n]+z[n]*z[n+1]+z[n+1]*z[n+1])/3 for n in range(len(knots)-1))/(b-a)
   means_actual=[integrate(knots,z,a,b)for z in actual];means_expected=[integrate(knots,z,a,b)for z in expected]
   error=[[actual[i][n]-expected[i][n]for n in range(len(knots))]for i in range(3)]
   rms_error=math.sqrt(max(0.,sum(square(z)for z in error)));rms_reference=math.sqrt(max(0.,sum(square(z)for z in expected)))
   maxnorm=max(math.sqrt(sum(error[i][n]**2 for i in range(3)))for n in range(len(knots)))
   group_rows.append(dict(case=case,baseline=base,group=wing+'_'+kind,unit=unit,start_s=a,end_s=b,vector_RMS_error=rms_error,rotated_reference_vector_RMS=rms_reference,relative_vector_RMS_error_percent=100*rms_error/rms_reference if rms_reference else None,max_vector_error_on_union_knots=maxnorm,rotated_reference_mean_vector_norm=math.sqrt(sum(z*z for z in means_expected)),mean_vector_error_norm=math.sqrt(sum((u-v)**2 for u,v in zip(means_actual,means_expected))),acceptance_threshold_applied=False))
   for i,k in enumerate(channels):
    max_i=max(range(len(knots)),key=lambda n:abs(error[i][n]))
    channel_rows.append(dict(case=case,baseline=base,channel=k,unit=unit,start_s=a,end_s=b,actual_mean=means_actual[i],rotated_reference_mean=means_expected[i],signed_mean_error=means_actual[i]-means_expected[i],waveform_RMS_error=math.sqrt(max(0.,square(error[i]))),maximum_absolute_component_error=abs(error[i][max_i]),maximum_error_time_s=knots[max_i]))
    for n,x in enumerate(knots):trace.append(dict(case=case,baseline=base,channel=k,unit=unit,window_start_s=a,window_end_s=b,time_s=x,actual=actual[i][n],rotated_reference=expected[i][n],signed_error=error[i][n]))
 return group_rows,channel_rows,trace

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
 if not baseline_map_path and 'baseline160'in loaded:
  for case,(raw,t,y)in loaded.items():
   if raw['stepsPerCycle']==160 and raw['factor']in('fixture_quaternion','chord_feather_weights'):mapping[case]='baseline160'
 table=[];components=[];waveforms=[]
 for case,(raw,t,y)in loaded.items():
  base=mapping.get(case,baseline);assert base in loaded and loaded[base][0]['hasCompleteCycle4']
  br,bt,by=loaded[base]
  if not raw['hasCompleteCycle4']:continue
  means=raw['means18SI'];bmeans=br['means18SI'];lift=1000*means['total_Fz_N'];blift=1000*bmeans['total_Fz_N']
  rms,base_rms,knots=rms_difference(t,y['total_Fz_N'],bt,by['total_Fz_N'])
  factors=raw['factor'];temporal=(raw['stepsPerCycle']!=br['stepsPerCycle']);grid=(raw['spanPanels'],raw['chordPanels'])!=(br['spanPanels'],br['chordPanels'])
  classification=('two_factor_combination'if factors=='uniform_chord_ry90'else'compound_reconstructed_geometry'if factors=='legacy_reconstructed_geometry'else'coordinate_covariance_diagnostic'if factors=='fixture_covariant_ry90'else'numerical_temporal_resolution'if temporal else'numerical_aerodynamic_grid'if grid else'control'if case==base else'conditional_input_diagnostic')
  table.append(dict(case=case,baseline=base,comparison_class=classification,factor=factors,factor_value=json.dumps(raw['factorValue']),start_s=START,end_s=END,signed_mean_mN=lift,baseline_mean_mN=blift,conditional_delta_mN=lift-blift,conditional_delta_percent_of_abs_baseline=100*(lift-blift)/abs(blift)if blift else None,waveform_rms_difference_mN=1000*rms,baseline_waveform_rms_mN=1000*base_rms,waveform_rms_difference_percent=100*rms/base_rms if base_rms else None,comparison_union_clock_knots=knots,steps_per_cycle=raw['stepsPerCycle'],span_panels=raw['spanPanels'],chord_panels=raw['chordPanels'],temporal_resolution_differs=temporal,aerodynamic_grid_differs=grid,structural_response_held_recorded=raw['recordedCurrentStructuralResponseUsed'],recorded_current_structural_response_used=raw['recordedCurrentStructuralResponseUsed'],structural_field_mode=raw['structuralFieldMode'],changed_loads_redrive_structure=False,full_coupled_SHARPy_rerun=False,physical_validation=False,numerical_qualification=False))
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
 summary=dict(schema='independent-closed-controlled-factor-analysis-v4',createdUtc=datetime.now(timezone.utc).isoformat(),closedCampaign=before_all[0],closedCampaigns=before_all,closedCampaignStatus=d['status'],terminals=terminals,terminal=terminals[0],newNativeAerodynamicRunsCompleted=d['newNativeAerodynamicRunsCompleted'],caseCount=len(loaded),completeCycle4Cases=len(table),failedOrNoFullCycle4Cases=[x['caseId']for x in casebindings if not x['hasCompleteCycle4']],baseline=baseline,baselineMap=mapping,windowS=[START,END],caseResults=table,caseProvenance=casebindings,operatorChecks=operator,source=bind(__file__),resultBindings=[bind(p)for p in out.iterdir()if p.is_file()],waveformMethod='Exact piecewise-linear signed history difference and squared integral on the union of actual clocks; no phase shift, filtering or force fit.',fixedRecordedStructure=True,newSHARPySolveByAnalysis=False,physicalValidationEstablished=False,allCasesPhysicallyOrNumericallyQualified=False,conditionalEffectsAdditive=False,confidenceIntervalCalculated=False,scope='Conditional aerodynamic changes on the current native engine with structural inputs prescribed independently of changed loads. Most cases reuse current recorded q/qdot through declared mappings; zero_elastic sets q/qdot to zero, and legacy geometry uses prescribed old-style geometry with zero elastic fields. Not exact old-archive reproduction, new fully coupled FSI, a CI or causal allocation of the old/new gap.')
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
 covariance_groups=[];covariance_channels=[];covariance_traces=[]
 for case,(raw,t,y)in loaded.items():
  if raw['factor']!='fixture_covariant_ry90' or not raw['hasCompleteCycle4']:continue
  base=mapping.get(case,baseline);br,bt,by=loaded[base]
  for a,b in ((START,END),(max(t[0],bt[0]),min(t[-1],bt[-1]))):
   groups,channels,traces=covariance_comparison(case,base,loaded,a,b);covariance_groups.extend(groups);covariance_channels.extend(channels);covariance_traces.extend(traces)
 csvwrite(out/'covariance_group_vector_errors.csv',covariance_groups);csvwrite(out/'covariance_signed18_channel_errors.csv',covariance_channels);csvwrite(out/'covariance_actual_vs_rotated_reference.csv',covariance_traces)
 sensitivity=[]
 for fine,coarse in (('baseline160','baseline'),('baseline','baseline20'),('fixture_ry90_160','fixture_ry90'),('uniform_chord160','uniform_chord80')):
  if fine not in loaded or coarse not in loaded:continue
  fr,ft,fy=loaded[fine];cr,ct,cy=loaded[coarse]
  if not fr['hasCompleteCycle4'] or not cr['hasCompleteCycle4']:continue
  assert fr['factor']==cr['factor']
  rms,denom,n=rms_difference(ft,fy['total_Fz_N'],ct,cy['total_Fz_N']);fm=1000*fr['means18SI']['total_Fz_N'];cm=1000*cr['means18SI']['total_Fz_N']
  sensitivity.append(dict(finer_case=fine,coarser_case=coarse,finer_intervals_per_cycle=fr['stepsPerCycle'],coarser_intervals_per_cycle=cr['stepsPerCycle'],start_s=START,end_s=END,finer_mean_mN=fm,coarser_mean_mN=cm,signed_finer_minus_coarser_mN=fm-cm,relative_difference_percent_of_abs_finer_mean=100*(fm-cm)/abs(fm)if fm else None,waveform_RMS_difference_mN=1000*rms,coarser_waveform_RMS_mN=1000*denom,waveform_difference_percent_of_coarser_RMS=100*rms/denom if denom else None,acceptance_gate_applied=False))
 csvwrite(out/'matched_temporal_sensitivity.csv',sensitivity)
 summary['covarianceRotationMatrix']=ROTATION_RY90;summary['covarianceGroups']=covariance_groups;summary['matchedTemporalSensitivity']=sensitivity
 summary['covarianceMethod']='Actual signed left/right/total force and common-CG moment vectors compared against proper Ry90 times baseline vectors, over both cycle4 and the full common record. Actual-clock piecewise-linear quadrature, no phase alignment or force fitting. Report errors without declaring a tolerance pass. WORLD+Z mean change of a coordinate-covariant case is not an aerodynamic input effect.'
 interaction=[];interaction_trace=[]
 cell_names=('baseline','fixture_ry90','uniform_chord80','uniform_chord_ry90_80')
 if all(x in loaded and loaded[x][0]['hasCompleteCycle4']for x in cell_names):
  assert all(loaded[x][0]['stepsPerCycle']==80 for x in cell_names)
  knots=sorted({START,END}|{tt for x in cell_names for tt in loaded[x][1]if START<tt<END})
  for k in CHANNELS:
   vectors=[[interpolate(loaded[x][1],loaded[x][2][k],tt)for tt in knots]for x in cell_names]
   A,B,C,D=vectors;z=[D[n]-B[n]-C[n]+A[n]for n in range(len(knots))]
   means=[integrate(knots,y,START,END)for y in vectors];contrast=integrate(knots,z,START,END)
   assert abs(contrast-(means[3]-means[1]-means[2]+means[0]))<1e-10
   rms=math.sqrt(max(0.,math.fsum((knots[n+1]-knots[n])*(z[n]**2+z[n]*z[n+1]+z[n+1]**2)/3 for n in range(len(knots)-1))/(END-START)))
   interaction.append(dict(channel=k,unit='N'if'_F'in k else'N_m',start_s=START,end_s=END,baseline_case=cell_names[0],fixture_case=cell_names[1],uniform_case=cell_names[2],combined_case=cell_names[3],baseline_mean=means[0],fixture_mean=means[1],uniform_mean=means[2],combined_mean=means[3],uniform_effect_given_identity=means[2]-means[0],uniform_effect_given_fixture=means[3]-means[1],difference_of_conditional_effects=contrast,interaction_waveform_RMS=rms,independent_replicate_CI_provided=False))
   for n,tt in enumerate(knots):interaction_trace.append(dict(channel=k,unit='N'if'_F'in k else'N_m',time_s=tt,baseline=A[n],fixture=B[n],uniform=C[n],combined=D[n],difference_of_conditional_effects=z[n]))
 csvwrite(out/'actual_2x2_conditional_interaction_signed18.csv',interaction);csvwrite(out/'actual_2x2_interaction_waveforms.csv',interaction_trace)
 summary['conditionalTwoByTwoInteraction']=interaction
 summary['interactionMethod']='Matched80-interval cycle4 finite contrast (combined-fixture)-(uniform-baseline), on actual signed18-channel clocks. It measures conditional interaction in this controlled aerodynamic replay, not an independent contribution to the archival gap or an experimental statistical effect.'
 summary['fixedRecordedStructureDefinition']='Structural inputs are prescribed independently of recomputed aerodynamic loads; this does not mean every variant reuses identical recorded q/qdot.'
 summary['zeroElasticAndLegacyGeometryRecordedResponseExceptionExplicit']=True;summary['alteredAerodynamicLoadsRedriveStructuralState']=False
 summary['compoundGeometryIsOneFactor']=False;summary['resultBindings']=[bind(x)for x in out.iterdir()if x.is_file()]
 for x in closedbindings:verify(x)
 assert [bind(x['path'])for x in before_all]==before_all
 save(out/'analysis.json',summary)
 print(json.dumps(dict(output=str(out),analysis=bind(out/'analysis.json'),caseCount=len(loaded),completeCycle4Cases=len(table),failedOrNoCycle4=summary['failedOrNoFullCycle4Cases'])))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--closed-receipt',required=True,type=Path,action='append');p.add_argument('--baseline-case',required=True);p.add_argument('--out',required=True,type=Path);p.add_argument('--baseline-map',type=Path)
 a=p.parse_args();main(a.closed_receipt,a.baseline_case,a.out,a.baseline_map)
