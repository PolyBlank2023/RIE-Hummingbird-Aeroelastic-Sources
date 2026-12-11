"""Offline-only closed 250us/40 versus100us/100 startup comparison.

No solver/process controls, source changes, live raw reads or publication.

Default: source/hash preflight. --reference-check audits only the closed control.

--analyze requires actual new owned closure plus retained sequence child exit0.

"""

from pathlib import Path

import argparse,copy,csv,datetime,hashlib,io,json,math,os,re,types,uuid

HERE=Path(__file__).resolve().parent

CONFIG=HERE/'comparison_inputs.json'

PARTS=('pressure','viscous','total');AXES=('x','y','z');WINGS=('left','right','pair');KINDS=('forces','moments')

def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()

def binding(p):

 p=Path(p).resolve();h=hashlib.sha256()

 with p.open('rb')as f:

  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)

 return dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest())

def require(v,text):

 if not v:raise ValueError(text)

def save(p,v):Path(p).write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf-8')

class Inputs:

 def __init__(self):self.bindings={}

 def track(self,p):

  b=binding(p);old=self.bindings.setdefault(b['path'],b);require(old==b,'Input changed within analysis: '+b['path']);return b

 def text(self,p):self.track(p);return Path(p).read_text(encoding='utf-8-sig')

 def json(self,p):return json.loads(self.text(p))

 def verify(self,b):require(self.track(b['path'])==b,'Bound input changed: '+b['path'])

 def final(self):

  for b in self.bindings.values():require(binding(b['path'])==b,'Input changed before final seal: '+b['path'])

def module(b,inputs,name):

 inputs.verify(b);m=types.ModuleType(name);m.__file__=b['path'];exec(compile(inputs.text(b['path']),b['path'],'exec'),m.__dict__);return m

def flatten(loads):return {f'{wing}_{kind}_{part}_{axis}':float(loads[kind][wing][pi][ai])for wing in WINGS for kind in KINDS for pi,part in enumerate(PARTS)for ai,axis in enumerate(AXES)}

def exact_time(value,step,dt):require(math.isfinite(value)and abs(value-step*dt)<=1e-12,'Actual completed clock differs')

def same_wing_membership(actual,expected):
 # Zone enumeration order has no mechanical meaning. Preserve exact unique
 # parent/shadow membership, side assignment and cardinality; reject duplicates.
 return (isinstance(actual,dict)and set(actual)==set(expected)=={'left','right'}
  and all(isinstance(actual[w],list)and len(actual[w])==len(set(actual[w]))==2
   and sorted(actual[w])==sorted(expected[w])for w in ('left','right')))
def signed_reports(directory,sides,parser,inputs):

 result={};receipt=inputs.json(directory/'actual_report_receipt.json');require(receipt['momentCenterWorldM']==[0,0,.2],'Moment origin changed')

 require(same_wing_membership(receipt['wallsByWing'],{wing:[name for name in sides if sides[name]==wing]for wing in ('left','right')}),'Actual report wing membership changed')

 for kind in KINDS:

  for axis in AXES:

   p=directory/f'{kind}_{axis}.txt';inputs.track(p);parts=parser.parse(p,sides);vec=next(x for x in parts if x['vectorSection']);proj=next(x for x in parts if not x['vectorSection']);value,checks=parser.arithmetic(vec,proj,sides)

   require(all(x['passed']for x in checks),'Signed decomposition/native Net arithmetic failed')

   require(all(math.isfinite(v)for w in value.values()for part in w for v in part),'Nonfinite signed load')

   if kind in result:require(result[kind]==value,'Native vectors changed across projection reports')

   else:result[kind]=value

 return flatten(result),receipt



def residual(text,step,dt,parser):

 a=parser.analyze_text(text,target=1e-5);require(len(a['completedSteps'])==1 and a['inProgressResidualRowsAfterLastFlowTime']==0,'Require one complete returned native call')

 r=a['completedSteps'][0];require(r['timeStep']==step and r['lastResidualsFinite'],'Completed residual identity/nonfinite failure');exact_time(r['flowTimeS'],step,dt)

 return r



def old_control(cfg,inputs,mods):

 root=Path(cfg['referenceDirectory']);protocol=inputs.json(root/'frozen_diagnostic_protocol_before_flow.json');end=inputs.json(root/'actual_diagnostic_end_receipt.json');owner=inputs.json(cfg['bindings']['referenceOwnerExit']['path'])

 require(end['actualNativeCallsReturned']==40 and end['boundedDiagnosticCompleted']and end['actualStrictPassedSteps']==26,'Genuine completed40 control changed')

 cleanup=owner['cleanup'];require(owner['ownershipReleased']and cleanup['closureProven']and cleanup['ownedLauncherExited'],'Historical control owner not proven closed')

 require(cleanup['ownedTreeStop']['processExitCode']==1 and cleanup['sdkExitCalled']is False,'Preserve actual historical forced closure1')

 sides={n:wing for wing,names in protocol['wallsByWing'].items()for n in names};rows=[]

 csvrows=list(csv.DictReader(io.StringIO(inputs.text(root/'actual_signed_decomposed_load_history.csv'))));require(len(csvrows)==41,'Actual control CSV must includeT0+40')

 values,initial=signed_reports(root/'initial_actual_T0_reports/six_signed_reports',sides,mods['loadParser'],inputs);require(initial['flowTimeS']==0,'Control actualT0 missing');rows.append(dict(step=0,timeS=0.,loads=values))

 for step in range(1,41):

  folder=root/f'step_{step:04d}';record=inputs.json(folder/'actual_return_gates_and_loads.json');text=inputs.text(folder/'actual_native_transcript.log');r=residual(text,step,.00025,mods['residualParser'])

  require(record['nativeCallReturned']and record['observedCompletedSteps']==step,'Control actual return missing');exact_time(record['observedClockS'],step,.00025)

  require(record['actualNumericalGate']['strictGatePassed']==r['strictResidualAndExplicitMarkerPassed'],'Control independent residual audit differs')

  values,rr=signed_reports(folder/'actual_six_signed_reports',sides,mods['loadParser'],inputs);exact_time(rr['flowTimeS'],step,.00025)

  mesh=inputs.json(folder/'actual_mesh_check_quality.json')['gate'];require(mesh['passed']and mesh['minimumVolumeM3']>0 and mesh['minimumOrthogonalQuality']>=.01,'Control mesh gate failed')

  rows.append(dict(step=step,timeS=step*.00025,loads=values,residual=r,minimumVolumeM3=mesh['minimumVolumeM3'],minimumQuality=mesh['minimumOrthogonalQuality']))

 for row,c in zip(rows,csvrows):

  require(int(c['actual_step'])==row['step'],'Control CSV case/time mismatch');exact_time(float(c['actual_time_s']),row['step'],.00025)

  require(all(abs(float(c[k])-v)<=1e-12 for k,v in row['loads'].items()),'Independent original raw loads differ from stored CSV')

  if row['step']>0:require(bool(int(c['strict_residual_and_marker_passed']))==row['residual']['strictResidualAndExplicitMarkerPassed'],'Original stored residual flag differs')

 return dict(rows=rows,protocol=protocol,sides=sides,closure=dict(actualOwnerBinding=inputs.track(cfg['bindings']['referenceOwnerExit']['path']),actualOwnerProcessExitCode=1,operatorForcedClosure=True,normalOverallOwnerExitClaimed=False,normalNativeCallReturns=40),summary=screen_summary(rows))



def closed_new_guard(new,sequence,inputs,cfg):

 # These small actual closure receipts are checked before any new raw history.

 require((new/'actual_owner_exit.json').is_file()and(new/'actual_pilot_end_receipt.json').is_file(),'New pilot closure/end receipts absent; no new raw history admitted')

 owner=inputs.json(new/'actual_owner_exit.json');end=inputs.json(new/'actual_pilot_end_receipt.json')

 require(owner['normalNativeClosurePassed']and owner['actualLauncherExitCode']==0 and owner['actualRetainedPopenWaitReturned']and owner['ownershipReleased']and owner['allFreshHostSolversConfirmedAbsent'],'New owner actual normal closure is required')

 require(owner.get('success')is True and end['completedSteps']==100 and end['requestedSteps']==100,'Incomplete/failed new pilot cannot enter full comparison')

 require(Path(owner['output']).resolve()==new,'New owner path differs');inputs.verify(end['source']);inputs.verify(end['profile']);require(end['source']==cfg['bindings']['pilotSource']and end['profile']==cfg['bindings']['pilotProfile'],'Unexpected new pilot source/profile')

 # Sequence metadata may advance to Native. Freeze the actual CLOSED Fluent entry

 # as a historical observation, without treating whole mutable sequence as final.

 raw=(sequence/'execution_receipt.json').read_bytes();seq=json.loads(raw.decode('utf-8-sig'));children=[x for x in seq['children']if x['name']=='fluent100pilot'];require(len(children)==1,'Unique retained Fluent child required');child=children[0]

 require(child.get('actualExitCode')==0 and child.get('actualRetainedPopenWaitReturned')is True,'Retained parent child exit0 required')

 require(Path(child['command'][2]).resolve()==Path(cfg['bindings']['pilotSource']['path']).resolve()and '--run-pilot'in child['command'],'Retained command differs')

 for key in ('stdout','stderr'):inputs.verify(child[key])

 events=[]

 for line in inputs.text(child['stdout']['path']).splitlines():

  try:event=json.loads(line)

  except (ValueError,TypeError):continue

  if isinstance(event,dict):events.append(event)

 starts=[e for e in events if e.get('event')=='fresh16_ready'];closed=[e for e in events if e.get('event')=='fresh16_closed']

 require(len(starts)==len(closed)==1 and Path(starts[0]['output']).resolve()==new and Path(closed[0]['output']).resolve()==new and closed[0]['normalNativeClosurePassed']is True,'Actual retained child events do not identify this closed owner')

 return owner,end,dict(sequencePath=str(sequence),observedUtc=utc(),sourceMetadataBytes=len(raw),sourceMetadataSHA256=hashlib.sha256(raw).hexdigest(),actualClosedFluentChild=child,wholeSequenceClosureClaimed=False)



def new_pilot(cfg,new,owner,end,inputs,mods,sides):

 prep=inputs.json(new/'actual_preparation_receipt.json');inputs.verify(prep['actualPreview']);preview=inputs.json(prep['actualPreview']['path']);require(prep['prepared']and prep['fluidStepsExecuted']==0 and preview['fluidStepsExecuted']==0,'Actual zero-fluid preparation missing')

 require(prep['source']==end['source']and prep['profile']==end['profile'],'Preparation execution source/profile differs')

 require(prep['referenceInitialState']==json.loads(Path(cfg['bindings']['pilotProfile']['path']).read_text())['referenceInitialCaseData'],'Physical initial case/data differ')

 require(len(preview['stepReports'])==100 and len(preview['geometryChecks'])==10,'Full100 mesh preview/capture proof missing')

 for step,row in enumerate(preview['stepReports'],1):exact_time(row['timeS'],step,.0001);require(row['all64CallbacksObserved']and row['minimumVolumeM3']>0 and row['minimumQuality']>=.01,'Preview callback/mesh failure')

 for c in preview['geometryChecks']:require(c['completeCurrentRankLocalNodeAndThreadCoverage']and c['strict1e12PositionGatePassed']and c['maximumPositionErrorM']<=1e-12,'Motion geometry gate failed')

 settings=copy.deepcopy(prep['actualSettings']);expected=copy.deepcopy(json.loads(Path(cfg['bindings']['pilotProfile']['path']).read_text())['referenceSettings']);expected['timeStepS']=.0001

 for b in prep['actualInitializedCaseData']:inputs.verify(b)

 saved=next(b for b in prep['actualInitializedCaseData']if b['path'].endswith('.cas.h5'))

 require(settings['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']==saved['path'][:-7]+'.txt','Only the exact observed disabled prepared-case filename may differ')

 for actual in (settings,expected):

  opt=actual['dynamicMesh']['options']['in_cylinder'];require(opt['enabled']is False and opt['write_in_cylinder_ouput']['enabled']is False,'Unexpected active save subsystem');opt['write_in_cylinder_ouput']['file_name']='EXACT_DISABLED_FILENAME_METADATA'

 require(settings==expected,'Branch settings differ beyond sole timestep/disabled filename');require(prep['hiddenFlags']==json.loads(Path(cfg['bindings']['pilotProfile']['path']).read_text())['referenceHiddenFlags'],'Pressure flags changed')

 inputs.verify(end['history']);history=[json.loads(line)for line in inputs.text(end['history']['path']).splitlines()if line.strip()];require(len(history)==101,'ActualT0+100 history required')

 inputs.verify(end['initialSignedLoads']);initial=inputs.json(end['initialSignedLoads']['path']);require(initial['step']==0 and initial['timeS']==0 and history[0]==initial,'ActualT0 history binding differs')

 text=inputs.text(new/'actual_fluent_transcript.log');analysis=mods['residualParser'].analyze_text(text,target=1e-5);actual=analysis['completedSteps'];require(len(actual)==100 and len(analysis['sequences'])==1 and analysis['inProgressResidualRowsAfterLastFlowTime']==0,'Closed full transcript must contain100 unique complete fluid steps')

 values,rr=signed_reports(new/'loads/step_0000',sides,mods['loadParser'],inputs);require(values==flatten(initial['signedLoads'])and rr['flowTimeS']==0,'T0 raw signed reports differ')

 inputs.verify(prep['actualNewRegistration']);routeDir=Path(prep['actualNewRegistration']['path']).parent;_,routeManifest,_,members,routes=mods['smoke'].route_model(routeDir)
 for bound in routeManifest.get('inputBindings',[])+routeManifest['outputs']:
  observed=inputs.track(bound['path']);require(observed['sha256']==bound['sha256']and('bytes'not in bound or observed['bytes']==bound['bytes']),'Bound current registration input/output changed')

 rows=[dict(step=0,timeS=0.,loads=values)];lines=text.splitlines();previous_flow_line=0

 for step,(row,r)in enumerate(zip(history[1:],actual),1):

  require(row['step']==r['timeStep']==step and r['lastResidualsFinite'],'New residual/history step differs');exact_time(row['timeS'],step,.0001);exact_time(r['flowTimeS'],step,.0001)

  require(row['strictResidualAndMarkerPassed']==r['strictResidualAndExplicitMarkerPassed'],'New independent residual screen differs');require(row['actualResidual']['lastResidualRow']['residuals']==r['lastResidualRow']['residuals'],'Stored final residuals differ from actual transcript')

  values,rr=signed_reports(new/f'loads/step_{step:04d}',sides,mods['loadParser'],inputs);require(values==flatten(row['signedLoads']),'New raw signed decomposition differs');exact_time(rr['flowTimeS'],step,.0001)

  chunk='\n'.join(lines[previous_flow_line:r['flowLineNumber']]);needle='Updating solution at time levels N and N-1.';start=chunk.rfind(needle);require(start>=0,'Actual fluid call start not found for callback separation');callbacks=mods['smoke'].callback_receipt(chunk[start:],step*.0001,routes,members);require(callbacks['all64ActualLocalCallbacksObserved'],'Actual flow callbacks incomplete');previous_flow_line=r['flowLineNumber']

  mesh=inputs.text(new/f'mesh_{step:04d}/actual_mesh.log');vol=[float(x)for x in re.findall(r'(?:Minimum Volume\s*=|minimum volume \(m3\):)\s*([\d.eE+-]+)',mesh)];quality=[float(x)for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',mesh)];require(vol and min(vol)>0 and quality and min(quality)>=.01,'Actual flow mesh failed')

  require(abs(row['minimumVolumeM3']-min(vol))<=1e-18 and abs(row['minimumQuality']-min(quality))<=1e-12,'Stored mesh differs from raw report')

  rows.append(dict(step=step,timeS=step*.0001,loads=values,residual=r,minimumVolumeM3=min(vol),minimumQuality=min(quality),all64FluidCallbacksVerified=True))

 require(sum(r['residual']['strictResidualAndExplicitMarkerPassed']for r in rows[1:])==end['strictPassedSteps'],'End strict count differs')

 return dict(rows=rows,summary=screen_summary(rows),actualMotionPreview=prep['actualPreview'],maximumGeometryPositionErrorM=max(c['maximumPositionErrorM']for c in preview['geometryChecks']),actualSameInitialCaseData=prep['referenceInitialState'],closure=dict(actualOwnerExit=inputs.track(new/'actual_owner_exit.json'),actualOwnerProcessExitCode=0,normalOverallOwnerExitClaimed=True,actualRetainedPopenWaitReturned=True),nativeFluidCallsWallSeconds=end['nativeFluidCallsWallSeconds'])



def screen_summary(rows):

 scored=rows[1:];passed=[r['step']for r in scored if r['residual']['strictResidualAndExplicitMarkerPassed']];failed=[r['step']for r in scored if not r['residual']['strictResidualAndExplicitMarkerPassed']]

 suffix=next((r['timeS']for i,r in enumerate(scored)if all(z['residual']['strictResidualAndExplicitMarkerPassed']for z in scored[i:])),None)

 return dict(completedSteps=len(scored),strictPassedSteps=passed,strictFailedSteps=failed,strictPassFraction=len(passed)/len(scored),finiteSuffixAllStrictFromTimeS=suffix,allStrictPassed=not failed,minVolumeM3=min(r['minimumVolumeM3']for r in scored),minQuality=min(r['minimumQuality']for r in scored),allFiniteSuffixIsNotPeriodicityEvidence=True)



def trap(times,values):return sum((b-a)*(x+y)/2 for a,b,x,y in zip(times[:-1],times[1:],values[:-1],values[1:]))

def compare(a,b):

 ta=[r['timeS']for r in a];tb=[r['timeS']for r in b];ca=a[::2];cb=b[::5];require(len(ca)==len(cb)==21,'Exact0.5ms common clock required');require(all(abs(x['timeS']-y['timeS'])<=1e-12 for x,y in zip(ca,cb)),'Never phase shift or pair unmatched times')

 metrics=[];common=[]

 for key in a[0]['loads']:

  ya=[r['loads'][key]for r in a];yb=[r['loads'][key]for r in b];d=[y['loads'][key]-x['loads'][key]for x,y in zip(ca,cb)];t=[x['timeS']for x in ca];rms=math.sqrt(trap(t,[v*v for v in d])/.01);reference_rms=math.sqrt(trap(t,[x['loads'][key]**2 for x in ca])/.01)

  ma=trap(ta,ya)/.01;mb=trap(tb,yb)/.01;metrics.append(dict(quantity=key,unit='N_m'if'_moments_'in key else'N',signedMean250us=ma,signedMean100us=mb,signedMeanDifference100Minus250=mb-ma,unshiftedCommonClockTemporalRMSDifference=rms,maximumAbsoluteCommonClockDifference=max(abs(v)for v in d),relativeRMSDifferenceToReferenceRMS=None if reference_rms==0 else rms/reference_rms,commonClockPoints=21,meanMethod='signed trapezoidal integral on each own actualclock /0.01s',RMSMethod='sqrt(trapz(unshifted squared difference at exactcommon0.5ms clock)/0.01s)'))

 for x,y in zip(ca,cb):common.append(dict(timeS=x['timeS'],**{k+'_250us':v for k,v in x['loads'].items()},**{k+'_100us':v for k,v in y['loads'].items()},**{k+'_difference':y['loads'][k]-v for k,v in x['loads'].items()}))

 return metrics,common



def csv_out(p,rows):

 with Path(p).open('x',encoding='utf-8',newline='')as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def plots(out,old,new,common):

 os.environ['MPLCONFIGDIR']=str(HERE/'render_cache');import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt

 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})

 blue='#2563eb';teal='#0f766e';orange='#d97706';a=old['rows'];b=new['rows']

 fig,axs=plt.subplots(2,2,figsize=(10.8,7.4),constrained_layout=True)

 for rows,color,label,marker in [(a,blue,'250 µs (40 steps)','o'),(b,teal,'100 µs (100 steps)','^')]:

  t=[r['timeS']*1e3 for r in rows[1:]];res=[r['residual']['lastResidualRow']['residuals']['continuity']for r in rows[1:]];axs[0,0].semilogy(t,res,color=color,label=label,marker=marker,markersize=3,markevery=max(1,len(t)//12))

  failed=[r for r in rows[1:]if not r['residual']['strictResidualAndExplicitMarkerPassed']];axs[0,0].scatter([r['timeS']*1e3 for r in failed],[r['residual']['lastResidualRow']['residuals']['continuity']for r in failed],facecolors='none',edgecolors=orange,s=23,zorder=5)

  axs[1,0].plot([r['timeS']*1e3 for r in rows],[r['loads']['pair_forces_total_z']*1e3 for r in rows],color=color,label=label,marker=marker,markersize=3,markevery=max(1,len(rows)//12))

 axs[0,0].axhline(1e-5,color='#64748b',ls=':',label='1e−5 criterion');axs[0,0].set(ylabel='Final continuity residual',title='(a) Actual inner residuals');axs[0,0].legend(fontsize=8)

 for idx,(rows,label)in enumerate([(a,'250 µs'),(b,'100 µs')]):

  dt=(rows[1]['timeS']-rows[0]['timeS'])*1e3

  for row in rows[1:]:axs[0,1].broken_barh([(row['timeS']*1e3-dt,dt)],(idx-.28,.56),facecolors=teal if row['residual']['strictResidualAndExplicitMarkerPassed']else orange)

 axs[0,1].set(yticks=[0,1],yticklabels=['250 µs','100 µs'],ylim=(-.6,1.6),title='(b) Residual + final-marker screen');axs[0,1].text(.02,.95,'Teal: passed; orange: missed',transform=axs[0,1].transAxes,va='top',fontsize=8)

 axs[1,0].set(ylabel='Signed pair $F_z$ (mN)',title='(c) Startup load, including actual T0');axs[1,0].legend(fontsize=8)

 axs[1,1].plot([r['timeS']*1e3 for r in common],[r['pair_forces_total_z_difference']*1e3 for r in common],color=teal,marker='o',markersize=3);axs[1,1].axhline(0,color='#64748b',ls=':');axs[1,1].set(ylabel='$F_z$(100 µs) − $F_z$(250 µs), mN',title='(d) Exact common clock; no phase shift')

 for ax in axs.flat:ax.set(xlabel='Startup time (ms)',xlim=(0,10));ax.grid(alpha=.16)

 fig.savefig(out/'time_control_summary.png',dpi=220);fig.savefig(out/'time_control_summary.svg');plt.close(fig)

 fig,axs=plt.subplots(3,2,figsize=(10.4,9),sharex=True,constrained_layout=True)

 for ai,axis in enumerate(AXES):

  for ki,kind in enumerate(KINDS):

   ax=axs[ai,ki];scale=1e3 if kind=='forces'else 1e6;unit='mN'if kind=='forces'else'mN mm'

   for rows,color,label,style in [(a,blue,'250 µs','-'),(b,teal,'100 µs','--')]:

    for part,alpha,width in [('total',1,1.6),('pressure',.65,1),('viscous',.4,.9)]:ax.plot([r['timeS']*1e3 for r in rows],[r['loads'][f'pair_{kind}_{part}_{axis}']*scale for r in rows],color=color,ls=style,alpha=alpha,lw=width,label=f'{label}, {part}')

   ax.set(ylabel=f'Signed pair {"F"if kind=="forces"else"M"}_{axis} ({unit})');ax.grid(alpha=.15)

 axs[0,0].legend(fontsize=7,ncol=2);axs[-1,0].set_xlabel('Startup time (ms)');axs[-1,1].set_xlabel('Startup time (ms)');fig.savefig(out/'all_six_pair_decompositions.png',dpi=200);fig.savefig(out/'all_six_pair_decompositions.svg');plt.close(fig)



def main():

 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--reference-check',action='store_true');ap.add_argument('--analyze',action='store_true');ap.add_argument('--new-run',type=Path);ap.add_argument('--sequence',type=Path);ap.add_argument('--output',type=Path);args=ap.parse_args();inputs=Inputs();cfg=inputs.json(CONFIG)

 for b in cfg['bindings'].values():inputs.verify(b)

 profile=inputs.json(cfg['bindings']['pilotProfile']['path'])

 for b in profile['referenceInitialCaseData']+[profile['recordedPositions'],profile['recordedTimes']]:inputs.verify(b)

 mods={k:module(cfg['bindings'][k],inputs,'offline_'+k)for k in ('loadParser','residualParser','smoke')}

 if not(args.reference_check or args.analyze):print(json.dumps(dict(sourcePreflightPassed=True,solverLaunched=False,newRawHistoryRead=False)));return 0

 require(not(args.reference_check and args.analyze),'Choose only one analysis mode')

 if args.analyze:

  require(args.new_run is not None and args.sequence is not None,'Actual closed new owner/sequence paths required');newroot=args.new_run.resolve();owner,end,witness=closed_new_guard(newroot,args.sequence.resolve(),inputs,cfg)

 old=old_control(cfg,inputs,mods)

 if args.reference_check:

  inputs.final();print(json.dumps(dict(actualReferenceAuditPassed=True,summary=old['summary'],closure=old['closure'],newRawHistoryRead=False,solverLaunched=False)));return 0

 new=new_pilot(cfg,newroot,owner,end,inputs,mods,old['sides']);metrics,common=compare(old['rows'],new['rows']);out=args.output or HERE/'outputs'/('a_'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]);require(not out.exists(),'Preserve previous analysis');out.mkdir(parents=True)

 save(out/'actual_closed_sequence_witness.json',witness);csv_out(out/'signed_mean_and_waveform_metrics_54_quantities.csv',metrics);csv_out(out/'exact_common_clock_21_samples.csv',common)

 for name,obj in [('control250us',old),('pilot100us',new)]:csv_out(out/(name+'_signed_history.csv'),[dict(step=r['step'],timeS=r['timeS'],**r['loads'])for r in obj['rows']]);save(out/(name+'_residual_mesh_summary.json'),obj['summary'])

 plots(out,old,new,common);fz=next(x for x in metrics if x['quantity']=='pair_forces_total_z')

 prose=(f'A matched startup control compared time steps of 250 µs and 100 µs over the same 0–10 ms interval, using the same initial fields, prescribed wing motion, mesh and SIMPLE settings. The 250 µs control passed {len(old["summary"]["strictPassedSteps"])}/40 strict residual-and-marker screens; the 100 µs pilot passed {len(new["summary"]["strictPassedSteps"])}/100. Signed trapezoidal startup means of vertical pair force were {fz["signedMean250us"]*1e3:.6g} and {fz["signedMean100us"]*1e3:.6g} mN, respectively. The unshifted temporal RMS difference at 21 exact common-clock samples was {fz["unshiftedCommonClockTemporalRMSDifference"]*1e3:.6g} mN. The historical console owner was intentionally force-closed later (exit 1); the new pilot closed normally (exit 0). These startup diagnostics do not establish temporal independence, periodic convergence or physical lift accuracy. All failed screens and signed pressure and viscous contributions are retained.')

 (out/'proposed_compact_text.txt').write_text(prose+'\n',encoding='utf-8')

 inputs.final();receipt=dict(schema='actual-closed-SIMPLE250us100us-startup-comparison-v1',createdUtc=utc(),source=binding(__file__),inputs=list(inputs.bindings.values()),newOwner=str(newroot),actualClosedSequenceWitness=binding(out/'actual_closed_sequence_witness.json'),control=old['summary'],pilot=new['summary'],controlClosure=old['closure'],pilotClosure=new['closure'],sameWindowS=[0,.01],exactCommonClockS=.0005,unshiftedComparison=True,initialLoadsActuallyRecorded=True,all54SignedDecomposedQuantityMetrics=metrics,geometryPositionMaximumErrorM=new['maximumGeometryPositionErrorM'],newActualFluidCallsWallSeconds=new['nativeFluidCallsWallSeconds'],newRawReadOnlyAfterActualClosure=True,outputs=[binding(p)for p in out.iterdir()if p.is_file()],solverLaunched=False,originalSourcesOrResultsChanged=False,CFDQualified=False,physicalValidationEstablished=False,periodicConvergenceQualified=False,whole12CycleAdmissionGranted=False,manuscriptEdited=False)

 save(out/'analysis_receipt.json',receipt);print(json.dumps(binding(out/'analysis_receipt.json')));return 0

if __name__=='__main__':

 try:raise SystemExit(main())

 except (ValueError,FileNotFoundError,AssertionError)as error:

  print(json.dumps(dict(analysisAdmitted=False,error=str(error),solverLaunched=False)));raise SystemExit(2)

