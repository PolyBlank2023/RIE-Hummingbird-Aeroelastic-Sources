"""Offline signed-force reintegration only; no simulator imports/launches."""
from pathlib import Path
from datetime import datetime,timezone
import csv,json,hashlib,math,shutil,sys
ROOT=Path(__file__).resolve().parent
REV=Path('D:/A_paper_revision_RIE/Rev38_INTEGRATED_UNCERTAINTY_20261020T214933Z_2c9038')
SIM=REV/'analysis/completed_R1_06/simulation'
REF=Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015')
SOURCES={
 'compact_signed_force_histories.csv':SIM/'compact_signed_force_histories.csv',
 'all_recorded_cycle_means.csv':SIM/'all_recorded_cycle_means.csv',
 'deterministic_variation_analysis.json':SIM/'deterministic_variation_analysis.json',
 'fine640_full_signed_history.csv':REF/'coupling_refinement/elastic_velocity_v1/runs/l_5faaf4fb26764c8d/c_878f71703d0e40c5/history.csv',
 'coarse320_full_signed_history.csv':REF/'coupling_refinement/elastic_velocity_v1/runs/t_105dcbb94b77/c_c0eb570d03ea/history.csv',
 'same_time_FD640_full_signed_history.csv':REF/'coupling_refinement/family_ops_v1/runs/f_810927821fe14190/n640_bdb7f0300b034c00/history.csv',
 'feedback_1ms_signed_history.csv':REF/'manuscript_integration/fresh_illustrations_v1/recordings/feedback/history.csv',
 'no_feedback_1ms_signed_history.csv':REF/'manuscript_integration/fresh_illustrations_v1/recordings/zero_feedback/history.csv',
 'historical_C1_frames.json':Path('D:/A_paper_revision_RIE/complete_version_interactcadlatex_v8 Elsevier/Elsevier_Tamplate/els-cas-templates/revision_output/data_release/release_v1.0/uvlm_results/s6/C1_baseline_frames.json'),
 'prior_elastic_rate_assessment.json':REF/'coupling_refinement/elastic_velocity_v1/runs/l_5faaf4fb26764c8d/c_878f71703d0e40c5/analysis_long/assessment.json',
 'prior_feedback_result_text.tex':REV/'07_manuscript/revision/feedback_comparison_results.tex',
 'prior_elastic_rate_result_text.tex':REV/'07_manuscript/revision/elastic_velocity_results.tex',
}
def bind(p):
 p=Path(p);h=hashlib.sha256()
 with p.open('rb')as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest())
def save(p,d):p.write_text(json.dumps(d,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def readcsv(p):
 with p.open(newline='',encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def writecsv(p,rows):
 with p.open('w',newline='',encoding='utf-8')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def mean(samples,a,b):
 assert a<b and samples[0][0]<=a+1e-13 and samples[-1][0]>=b-1e-13
 terms=[]
 for (t0,y0),(t1,y1)in zip(samples,samples[1:]):
  assert t1>t0 and all(math.isfinite(x)for x in [t0,y0,t1,y1])
  lo=max(t0,a);hi=min(t1,b)
  if hi<=lo:continue
  yl=y0+(y1-y0)*(lo-t0)/(t1-t0);yh=y0+(y1-y0)*(hi-t0)/(t1-t0)
  terms.append((hi-lo)*(yl+yh)/2)
 return math.fsum(terms)/(b-a)
def mean_independent(samples,a,b):
 def interp(t):
  for (x0,y0),(x1,y1)in zip(samples,samples[1:]):
   if x0-1e-13<=t<=x1+1e-13:return y0+(y1-y0)*(t-x0)/(x1-x0)
  raise ValueError(t)
 p=[(a,interp(a))]+[(t,y)for t,y in samples if a<t<b]+[(b,interp(b))]
 return math.fsum((t1-t0)*(y0+y1)/2 for(t0,y0),(t1,y1)in zip(p,p[1:]))/(b-a)
def main():
 started=datetime.now(timezone.utc).isoformat();inputs=ROOT/'inputs';inputs.mkdir(exist_ok=True);results=ROOT/'results';results.mkdir(exist_ok=True)
 before={k:bind(p)for k,p in SOURCES.items()}
 for name,p in SOURCES.items():
  q=inputs/name
  if q.exists():assert bind(q)['sha256']==before[name]['sha256']
  else:shutil.copyfile(p,q)
  assert bind(q)['sha256']==before[name]['sha256']
 save(ROOT/'input_bindings.json',{'originals':before,'byte_identical_copies':{n:bind(inputs/n)for n in SOURCES}})
 rows=readcsv(inputs/'compact_signed_force_histories.csv');series={}
 for r in rows:series.setdefault(r['case'],[]).append((float(r['time_s']),float(r['signed_pair_lift_N'])))
 old=json.loads((inputs/'historical_C1_frames.json').read_text());oldseries=[(float(r['timeS']),-float(r['forceW'][2]))for r in old]
 assert oldseries==series['C1_baseline']
 requested=[('C1_baseline','cycle4',.12,.16),('native_elastic_rate_640','cycle4',.12,.16),('native_elastic_rate_640','cycles10_12',.36,.48),('native_elastic_rate_320','cycle4',.12,.16),('native_elastic_rate_320','cycles10_12',.36,.48),('Fluent_original_total','cycle4',.12,.16),('Fluent_original_total','cycles10_12',.36,.48)]
 out=[];independent_errors=[]
 for case,label,a,b in requested:
  m=mean(series[case],a,b);ind=mean_independent(series[case],a,b);independent_errors.append(abs(m-ind))
  out.append(dict(case=case,window=label,start_s=a,end_s=b,signed_mean_N=m,signed_mean_mN=1000*m,signed_mean_gf=m/.00980665,axis='legacy_WORLD_minus_Z'if case=='C1_baseline'else'WORLD_plus_Z',sampling_replicate=False))
 lookup={(r['case'],r['window']):r['signed_mean_mN']for r in out}
 archived=lookup['C1_baseline','cycle4'];current4=lookup['native_elastic_rate_640','cycle4'];late=lookup['native_elastic_rate_640','cycles10_12']
 prior=json.loads((inputs/'deterministic_variation_analysis.json').read_text());table={r['case']:r for r in prior['allSeries']}
 assert abs(archived-table['C1_baseline']['reported_signed_mean_mN'])<1e-10
 assert abs(late-table['native_elastic_rate_640']['reported_signed_mean_mN'])<1e-10
 cycledata=readcsv(inputs/'all_recorded_cycle_means.csv');expected=next(float(r['signed_mean_mN'])for r in cycledata if r['case']=='native_elastic_rate_640'and r['cycle']=='4');assert abs(current4-expected)<1e-10
 # Integrate all18available signed load channels without assuming legacy fields.
 components=[];account=[];channel_provenance=[];currentseries={}
 for case,name in [('native_elastic_rate_640','fine640_full_signed_history.csv'),('native_elastic_rate_320','coarse320_full_signed_history.csv'),('same_time_FD640','same_time_FD640_full_signed_history.csv'),('feedback_1ms','feedback_1ms_signed_history.csv'),('no_feedback_1ms','no_feedback_1ms_signed_history.csv')]:
  a=readcsv(inputs/name);keys=[k for k in a[0]if k in ['Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm']or k.startswith(('left_F','left_M','right_F','right_M'))]
  assert len(keys) in [6,18]
  channels={k:[(float(r['time_s']),float(r[k]))for r in a]for k in keys};currentseries[case]=channels
  channel_provenance.append(dict(case=case,channels=keys,channel_count=len(keys),source=before[name],local_copy=bind(inputs/name),no_missing_channel_invented=True))
  if len(keys)==18:
   for k in ['Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm']:
    err=max(abs(float(r[k])-float(r['left_'+k])-float(r['right_'+k]))for r in a)
    account.append(dict(case=case,channel=k,max_abs_pair_minus_left_right=err,unit='N'if k[0]=='F'else'N_m'))
  for label,a0,b0 in [('cycle4',.12,.16),('cycles10_12',.36,.48),('cycle12',.44,.48)]:
   for k,s in channels.items():components.append(dict(case=case,window=label,start_s=a0,end_s=b0,channel=k,signed_mean_SI=mean(s,a0,b0),unit='N'if'_F'in k or k.startswith('F')else'N_m',source_file=name))
   if k=='Fz_N' and (case,label)in lookup:assert abs(mean(channels['Fz_N'],a0,b0)*1000-lookup[case,label])<1e-10
 # Old frame export has only totalXYZforces, not moments or separatewings.
 for label,a,b in [('cycle4',.12,.16)]:
  for j,k in enumerate(['forceW_X_N','forceW_Y_N','forceW_Z_N']):
   components.append(dict(case='C1_baseline',window=label,start_s=a,end_s=b,channel=k,signed_mean_SI=mean([(float(r['timeS']),float(r['forceW'][j]))for r in old],a,b),unit='N',source_file='historical_C1_frames.json'))
 channel_provenance.append(dict(case='C1_baseline',channels=['forceW_X_N','forceW_Y_N','forceW_Z_N'],channel_count=3,source=before['historical_C1_frames.json'],lift_definition='-forceW_Z_N from historical source; no retrofit signchange to currentnative',missing='Separateleft/right and allmoments are not present in this archived81framepayload.',no_missing_channel_invented=True))
 feedback_on=mean(currentseries['feedback_1ms']['Fz_N'],.44,.48)*1000;feedback_off=mean(currentseries['no_feedback_1ms']['Fz_N'],.44,.48)*1000
 fd=mean(currentseries['same_time_FD640']['Fz_N'],.36,.48)*1000
 existing=[dict(study='Pairedfeedback1ms',window='cycle12 [.44,.48]s',control_mN=feedback_off,candidate_mN=feedback_on,candidate_minus_control_mN=feedback_on-feedback_off,percent_of_control=100*(feedback_on-feedback_off)/abs(feedback_off),meaning='Existingpairreintegratedoffline; different1msmethod/discretizationfromlatest640. Not a contributionthatcanbeaddedtoold/newgap.'),dict(study='Elasticratevssame_time_FD640',window='cycles10_12 [.36,.48]s',control_mN=fd,candidate_mN=late,candidate_minus_control_mN=late-fd,percent_of_control=100*(late-fd)/abs(fd),meaning='Existingmatchedsame-timecomparatorreintegratedoffline; forcekernels/geometrysame; notnewrun.'),dict(study='Temporal320vs640',window='cycles10_12 [.36,.48]s',control_mN=lookup['native_elastic_rate_320','cycles10_12'],candidate_mN=late,candidate_minus_control_mN=late-lookup['native_elastic_rate_320','cycles10_12'],percent_of_fine=100*(late-lookup['native_elastic_rate_320','cycles10_12'])/abs(late),meaning='Existingtwotimelevelsreintegratedoffline. NoGCI/Richardson/physicalerrororindependentcausalpercentage.')]
 derived=dict(archived_C1_cycle4_mN=archived,current640_cycle4_mN=current4,current640_cycles10_12_mN=late,descriptive_common_cycle4_gap_mN=current4-archived,descriptive_reported_window_gap_mN=late-archived,current_late_minus_cycle4_mN=late-current4,window_replacement_share_of_reported_gap_percent=100*(late-current4)/(late-archived),common_cycle4_difference_percent_of_archived=100*(current4-archived)/abs(archived),meaning='Exactarithmeticdecompositionofdescriptivecomparison: lateCurrent-old4=(current4-old4)+(lateCurrent-current4). Physicalcase/engine/axesdiffer; no causal fractionorerrorattribution.')
 assert abs(existing[0]['percent_of_control']-.288641)<1e-5
 assert abs(existing[2]['percent_of_fine']-1.172190)<1e-5
 assert max(independent_errors)<1e-13
 writecsv(results/'window_means.csv',out);writecsv(results/'signed_component_window_means.csv',components)
 save(results/'component_provenance.json',channel_provenance);save(results/'existing_studies_reintegrated.json',existing)
 after={k:bind(p)for k,p in SOURCES.items()};assert before==after
 summary=dict(schema='closed-old-new-offline-window-reintegration-v1',startedUtc=started,finishedUtc=datetime.now(timezone.utc).isoformat(),source=bind(Path(__file__)),primaryWindowResults=out,descriptiveWindowAccounting=derived,existingStudies=existing,all18CurrentLoadChannelsAvailableIn=['native_elastic_rate_640','native_elastic_rate_320','same_time_FD640'],legacyAvailableForceChannels=3,legacyMissingPerWingAndMomentChannelsNotInvented=True,pairSumChecks=account,maximumIndependentQuadratureDifference_N=max(independent_errors),oldC1DirectRawForceAndPortableSeriesExact=True,allPublishedMeansAndStoredCycle4Reproduced=True,inputBindingsUnchanged=before==after,nativeOrCFDEngineInvoked=False,PDFMarkerOrPDFAuthoringInvoked=False,experimentalCIComputed=False,heterogeneousEffectsAdded=False,physicalOrCausalGapExplained=False,limitation='OldC1andcurrentNativeF5aremismatchedmotion/forceauthority/enginebranches; resultsareaconvention-preservingdescriptivereintegration. OldC1cycle4stillfailsoriginalsettlingcriterion. Existingcomponentstudiescannotbeadditivelyattributedtothefullgap.')
 save(results/'analysis.json',summary)
 text=('CLOSED OFFLINE REINTEGRATION - NO NEW SIMULATION\n\nArchived C1 cycle4 [0.12,0.16]s: %.12f mN\nCurrent640 SAME cycle4: %.12f mN\nCurrent640 late cycles10-12 [0.36,0.48]s: %.12f mN\nCommon cycle4 descriptive difference: %.12f mN\nLate-minus-cycle4 current window change: %.12f mN\nThis window replacement equals %.9f%% of the descriptive reported-window gap.\n\nThis is an arithmetic identity, NOT a causal attribution oraccuracy claim.\nHistorical lift=-forceW_Z; current lift=+WORLD_Z. Physical motion/installations\nand engine/force authority are not established identical. OldC1 is notsettled.\n\nAlreadycompleted separate studies reintegrated here:\nFeedback1ms delta %.12f mN (%.9f%% ofoffcontrol).\nElasticrate versus same-timeFD640 delta %.12f mN.\nFine640 minus coarse320 delta %.12f mN (%.9f%% offine).\nThese heterogeneous effects are NOT summed. No simulation,CI,thresholdchange\norPDFauthoring occurred. Sources and portable bytecopies are hashbound.\n')%(archived,current4,late,current4-archived,late-current4,derived['window_replacement_share_of_reported_gap_percent'],existing[0]['candidate_minus_control_mN'],existing[0]['percent_of_control'],existing[1]['candidate_minus_control_mN'],existing[2]['candidate_minus_control_mN'],existing[2]['percent_of_fine'])
 (results/'FINDINGS.txt').write_text(text,encoding='utf-8')
 outputs=[bind(p)for p in results.iterdir()if p.is_file()]
 receipt=dict(schema='actual-closed-offline-analysis-execution-v1',source=bind(Path(__file__)),argv=sys.argv,outputs=outputs,sourceInputsBefore=before,sourceInputsAfter=after,allSourceHashesUnchanged=True,nativeOrCFDOrPDFInvoked=False,completed=True)
 save(ROOT/'closed_analysis_receipt.json',receipt)
 print(json.dumps({'analysisRoot':str(ROOT),'receipt':bind(ROOT/'closed_analysis_receipt.json'),'results':derived,'existingStudies':existing,'primaryRows':len(out),'componentWindowRows':len(components)}))
if __name__=='__main__':main()
