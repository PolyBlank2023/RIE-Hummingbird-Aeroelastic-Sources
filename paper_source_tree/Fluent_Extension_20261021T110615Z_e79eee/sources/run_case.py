"""One actual three-cycle Fluent case, fresh owner and preserved failure records."""
from pathlib import Path
import argparse,csv,hashlib,importlib.util,json,math,re,shutil,sys,time
from owned_fluent import Owner,ROOT,BASE_CASE,BASE_DATA,PYFLUENT,save,bind,utc
from fresh_routes import capture,prepare,compare_capture
from parallel_capacity import admitted_owner,dispatch
HELPER=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/source_only_transient_pilot_20261020/transient_reports_actual261_v2.py')
PARSER=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/offline_force_analysis/parse_actual_fluent_loads.py')
RESIDUAL=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/offline_force_analysis/analyze_actual_fluent_residuals.py')
BASE_POS=Path('D:/A_paper_revision_RIE/ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d/recorded/positions_world_m.npy')
DT=.00025
FATAL=re.compile(r'\bError:|\bError Object:|floating.point.exception|received.a.fatal.signal|Divergence detected|negative cell volume',re.I)
def module(p,name):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def preview(o,steps):
 s=o.session;path=o.out/'mesh_preview.log';f=path.open('x',encoding='utf-8')
 callback=s.transcript.register_callback(lambda text:(f.write(text),f.flush()),keep_new_lines=True)
 try:
  s.settings.setup.dynamic_mesh.mesh_motion(dt=DT,steps=steps,display_grid=False,display_frequency=1,save_picture=False,enable_autosave=False,update_mesh_interfaces=False,update_overset_interfaces=False,update_monitors=False)
  for _ in range(30):
   text=path.read_text(encoding='utf-8',errors='replace');clocks=[float(x)for x in re.findall(r'Updating mesh to time\s*([\d.eE+-]+)',text)]
   if len(clocks)>=steps:break
   time.sleep(.1)
  volumes=[float(x)for x in re.findall(r'Minimum Volume\s*=\s*([\d.eE+-]+)',text)];qualities=[float(x)for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',text)]
  passed=len(clocks)==steps and all(abs(t-(i+1)*DT)<1e-12 for i,t in enumerate(clocks))and len(volumes)==steps and min(volumes)>0 and len(qualities)==steps and min(qualities)>=.01 and not FATAL.search(text)
  result=dict(passed=bool(passed),actualMeshPreviewSteps=len(clocks),requestedSteps=steps,minVolumeM3=min(volumes)if volumes else None,minOrthogonalQuality=min(qualities)if qualities else None,minimumQualityCriterion=.01,fluidForceResult=False)
  save(o.out/'actual_mesh_gate.json',result);assert passed,result
 finally:s.transcript.unregister_callback(callback);f.close()
def run(case):
 sys.path.insert(0,str(PYFLUENT))
 import numpy as np
 mdir=ROOT/'motion'/case;compiled=json.loads((mdir/'compiled_motion.json').read_text());manifest=mdir/'export_manifest.json'
 assert compiled['motionExport']==bind(manifest)
 for b in compiled['libraries']:assert bind(b['path'])==b
 times=np.load(mdir/'times_s.npy');pos=np.load(mdir/'positions_world_m.npy',mmap_mode='r');initial=pos[0].tolist()
 frequency=int(case.split('_f')[1]);final=float(times[-1]);assert abs(final-3/frequency)<1e-12
 steps=round(final/DT);assert abs(steps*DT-final)<1e-12
 assert times[0]==0 and np.all(np.diff(times)>0)
 mesh_record=mdir/'initial_mesh.json'
 if np.array_equal(pos[0],np.load(BASE_POS,mmap_mode='r')[0]):case_path=BASE_CASE
 else:
  assert mesh_record.exists(),'Different planform requires actual new T0 volume geometry before flow'
  mr=json.loads(mesh_record.read_text());case_path=Path(mr['case']['path']);assert bind(case_path)==mr['case']
 h=module(HELPER,'retained_report_helper');parser=module(PARSER,'retained_report_parser');residual=module(RESIDUAL,'retained_residual_parser')
 with admitted_owner(case)as o:
  snapshot=o.out/'source_snapshot';snapshot.mkdir()
  for name in ('run_case.py','owned_fluent.py','fresh_routes.py','parallel_capacity.py'):shutil.copy2(ROOT/'sources'/name,snapshot/name)
  save(snapshot/'manifest.json',dict(files=[bind(p)for p in snapshot.glob('*.py')]))
  s=o.session
  save(o.out/'prospective_protocol.json',dict(case=case,cycles=3,frequencyHz=frequency,CFDdtS=DT,targetTimeS=final,steps=steps,comparisonWindowS=[2/frequency,3/frequency],initialMaxInnerIterations=300,initialStepsAt300=64,remainingMaxInnerIterations=100,residualTarget=1e-5,signedForcesAndMoments=True,actualMotionExport=bind(manifest),initialCase=bind(case_path),convergenceLimitationsAllowed=True,stopConditions=['nonfinite load','nonpositive volume','fatal solver error or divergence'],noPeriodicMotionWrapping=True))
  s.settings.file.read(file_type='case-data',file_name=str(case_path))
  p=s.settings.parallel
  if p.load_balance.dynamic_mesh.auto.is_active():p.load_balance.dynamic_mesh.auto=False
  p.load_balance.dynamic_mesh.use=False;p.load_balance.mesh_adaption.use=False;p.partition.auto.case_file=False
  assert s.scheme.eval("(rpgetvar 'flow-time)")==0
  assert s.settings.setup.models.viscous.model.get_state()=='laminar'
  air=s.settings.setup.materials.fluid['air'].get_state();assert air['density']['value']==1.225 and air['viscosity']['value']==1.7894e-5
  first=capture(o,'initial_capture');prepare(o,first,initial)
  library=compiled['libraryPath'].replace('\\','/');s.execute_tui('/define/user-defined/compiled-functions load "'+library+'"')
  dm=s.settings.setup.dynamic_mesh;dm.enabled=True;dm.methods.smoothing.enabled=True;dm.methods.remeshing.enabled=False;dm.methods.layering.enabled=False
  for row in o.classified:
   keys=[k for k,v in dm.dynamic_zones.get_state().items()if v['zone']==row['name']];assert len(keys)==1
   entry=dm.dynamic_zones[keys[0]];entry.type='user-defined';hook=('hb_ext_left'if row['side']==0 else'hb_ext_right')+'::motion_ext'
   assert hook in entry.motion.motion_def.allowed_values();entry.motion.motion_def=hook;entry.motion.relative_motion.enabled=False;entry.motion.exclude_motion_bc=False
  s.settings.setup.general.solver.time='transient'
  methods=s.settings.solution.methods;assert methods.p_v_coupling.flow_scheme.get_state()=='PISO'
  assert methods.transient_formulation.get_state()=='unsteady-2nd-order'
  params=s.settings.solution.run_calculation.parameters;params.time_step_size=DT
  for eq in ('continuity','x-velocity','y-velocity','z-velocity'):
   r=s.settings.solution.monitor.residual.equations[eq];r.monitor=True;r.check_convergence=True;r.absolute_criteria=1e-5
  s.settings.solution.monitor.residual.options.print=True;s.settings.solution.monitor.residual.options.n_save=200000
  # Preserve case-specific hooks in a private T0 snapshot; preview has no fluid solve.
  configured=o.runtime/'configured_t0.cas.h5';s.settings.file.write_case(file_name=str(configured))
  print(json.dumps(dict(event='full_motion_preview_started',case=case,steps=steps)),flush=True)
  preview(o,steps)
  s.settings.file.read(file_type='case',file_name=str(configured));restored=capture(o,'restored_capture');assert compare_capture(first,restored)
  assert abs(float(s.scheme.eval("(rpgetvar 'flow-time)")))<1e-14
  s.settings.solution.initialization.reference_frame='absolute';s.settings.solution.initialization.standard_initialize()
  s.settings.file.write(file_type='case-data',file_name=str(o.runtime/'initialized_t0.cas.h5'))
  walls={wing:[r['name']for r in o.classified if r['side']==side]for side,wing in enumerate(('left','right'))};sides={r['name']:('left'if r['side']==0 else'right')for r in o.classified}
  save(o.out/'actual_flow_setup.json',dict(air=air,solver=s.settings.setup.general.solver.get_state(),methods=methods.get_state(),controls=s.settings.solution.controls.get_state(),parameters=params.get_state(),dynamicMesh=dm.get_state(),walls=walls,residuals=s.settings.solution.monitor.residual.equations.get_state(),boundaryConditions=s.settings.setup.boundary_conditions.get_state()))
  loads=o.out/'loads';loads.mkdir();field=o.out/'fields';field.mkdir()
  columns=['time_s','step']+[f'{wing}_{kind}_{part}_{axis}'for wing in ('left','right','pair')for kind in ('forces','moments')for part in ('pressure','viscous','total')for axis in ('x','y','z')]
  output=o.out/'signed_loads.csv';f=output.open('x',newline='');writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader()
  def report(step):
   target=h.capture_six_decomposed_reports(s,walls,loads,f'step_{step:04d}');values={}
   for kind in ('forces','moments'):
    for axis in ('x','y','z'):
     sections=parser.parse(target/(kind+'_'+axis+'.txt'),sides);vec=next(v for v in sections if v['vectorSection']);proj=next(v for v in sections if not v['vectorSection']);v,checks=parser.arithmetic(vec,proj,sides)
     assert all(c['passed']for c in checks),'Actual report arithmetic failed'
     if axis=='x':values[kind]=v
   t=float(s.scheme.eval("(rpgetvar 'flow-time)"));row=dict(time_s=t,step=step)
   for wing in ('left','right','pair'):
    for kind in ('forces','moments'):
     for ip,part in enumerate(('pressure','viscous','total')):
      for ia,axis in enumerate(('x','y','z')):
       value=values[kind][wing][ip][ia];assert math.isfinite(value);row[f'{wing}_{kind}_{part}_{axis}']=value
   writer.writerow(row);f.flush();return row
  transcript=o.out/'actual_transcript.log';logpos=transcript.stat().st_size;save(o.out/'flow_start_offset.json',dict(byte=logpos,utc=utc()))
  checkpoints={round((2+q/10)/frequency/DT)for q in range(11)}|{round(1/frequency/DT),round(2/frequency/DT),steps}
  elapsed=time.monotonic();report(0);latest=None
  try:
   print(json.dumps(dict(event='actual_fluid_started',case=case,steps=steps,output=str(o.out))),flush=True)
   for step in range(1,steps+1):
    cap=300 if step<=64 else 100;params.max_iter_per_time_step=cap
    s.settings.solution.run_calculation.dual_time_iterate(time_step_count=1,max_iter_per_step=cap)
    actual=float(s.scheme.eval("(rpgetvar 'flow-time)"));assert abs(actual-step*DT)<1e-12
    latest=report(step)
    with transcript.open('rb')as log:log.seek(logpos);chunk=log.read();logpos+=len(chunk)
    assert not FATAL.search(chunk.decode('utf-8',errors='replace')),'Solver fatal/divergence reported'
    if step in checkpoints:
     dest=field/f'step_{step:04d}';dest.mkdir();s.settings.mesh.check();s.settings.mesh.quality();s.settings.file.write(file_type='case-data',file_name=str(dest/'actual_state.cas.h5'))
     s.settings.solution.monitor.residual.write(file_name=str(dest/'actual_residuals.out'))
     save(dest/'clock.json',dict(step=step,actualTimeS=actual,actualPhaseDeg=(actual*frequency%1)*360))
    if step%40==0 or step==steps:
     save(o.out/'progress.json',dict(case=case,step=step,steps=steps,timeS=actual,lastSignedLiftN=latest['pair_forces_total_z'],elapsedS=time.monotonic()-elapsed,completed=False))
     print(json.dumps(dict(event='case_progress',case=case,step=step,steps=steps,timeS=actual,wallS=round(time.monotonic()-elapsed,1))),flush=True)
   s.settings.solution.monitor.residual.write(file_name=str(o.out/'actual_all_residuals.out'))
  except BaseException as e:
   save(o.out/'actual_failure.json',dict(case=case,errorType=type(e).__name__,error=str(e),lastReport=latest,elapsedS=time.monotonic()-elapsed));raise
  finally:f.close()
  raw=transcript.read_bytes();offset=json.loads((o.out/'flow_start_offset.json').read_text())['byte'];assessment=residual.analyze_text(raw[offset:].decode('utf-8',errors='replace'),1e-5)
  assessment.pop('selectedActualLines',None);save(o.out/'actual_convergence.json',assessment)
  actual_steps=assessment['completedSteps']
  assert len(actual_steps)==steps and all(x['timeStep']==i+1 and abs(x['flowTimeS']-(i+1)*DT)<1e-12 and x['lastResidualsFinite']for i,x in enumerate(actual_steps)),'Incomplete or nonfinite actual residual logging; preserve recording without complete-comparison claim'
  data=np.genfromtxt(output,delimiter=',',names=True);tt=data['time_s'];lift=data['pair_forces_total_z'];a=2/frequency;b=3/frequency;inside=tt[(tt>a)&(tt<b)];xx=np.r_[a,inside,b];yy=np.interp(xx,tt,lift);mean=float(np.trapz(yy,xx)/(b-a))
  summary=dict(case=case,completed=True,actualFluidSteps=steps,recordedCycles=3,actualFinalTimeS=float(tt[-1]),signedThirdCycleMeanLiftMilliN=mean*1000,comparisonWindowS=[a,b],residualTarget=1e-5,actualConvergenceSteps=len(assessment['completedSteps']),residualTargetMetSteps=sum(x['allFourLastResidualsAtOrBelowTarget']for x in assessment['completedSteps']),strictResidualAndMarkerPassSteps=sum(x['strictResidualAndExplicitMarkerPassed']for x in assessment['completedSteps']),elapsedS=time.monotonic()-elapsed,loads=bind(output),physicalAccuracyEstablished=False,gridTimeDomainIndependenceEstablished=False)
  save(o.out/'summary.json',summary);save(ROOT/'analysis'/(case+'_latest.json'),dict(output=str(o.out),summary=bind(o.out/'summary.json')))
  print(json.dumps(dict(event='case_complete',**summary)),flush=True)
 return summary
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('case');p.add_argument('--external-claim-token');a=p.parse_args()
 if dispatch(a.case,a.external_claim_token):run(a.case)
