"""Source-bound extraction only; no native/Fluent execution or protected write."""
from pathlib import Path
from datetime import datetime,timezone
import csv,gzip,hashlib,io,json,math,os,shutil
import numpy as np
OUT=Path(__file__).resolve().parent
RUN=Path(r'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1/runs/l_5faaf4fb26764c8d/c_878f71703d0e40c5')
OLD=Path(r'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/fluent_recovery')
SIDES=('left','right');NT=7681;NS=21;NC=9
RAW=RUN/'raw_outputs/accepted_frames.jsonl.gz'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def bind(p):
 p=Path(p);s=p.stat();return {'path':str(p),'bytes':s.st_size,'mtime_ns':s.st_mtime_ns,'sha256':sha(p)}
class HashReader:
 def __init__(self,f):self.f=f;self.h=hashlib.sha256()
 def read(self,n=-1):b=self.f.read(n);self.h.update(b);return b
 def seekable(self):return False
assert OUT.drive.upper()=='D:' and shutil.disk_usage(OUT).free>50*1024**3
assert not (OUT/'export_manifest.json').exists(),'Never replace a completed packet'
man=load(RUN/'run_manifest.json');exe=load(RUN.parent/'execution_receipt.json');term=load(RUN.parent/'actual_retained_tool_terminal.json');own=load(RUN/'worker_ownership.json')
assert man['status']=='completed' and man['metrics']['acceptedPhysicalIntervals']==7680
assert exe['status']=='completed' and exe['actualDriverExitCode']==0 and exe['ownershipReleased'] is True
assert term['exit_code']==0 and term.get('session_id') is None
assert own['nativeClosed'] is True and own['actualDockerClientExitCode']==0
assert man['resolvedConfig']['steps_per_cycle']==640 and man['resolvedConfig']['cycle_count']==12
inputs=[RUN/'run_manifest.json',RUN.parent/'execution_receipt.json',RUN.parent/'actual_retained_tool_terminal.json',RUN/'case.json',RUN/'resolved_config.json',RUN/'initialize_request.json',RUN/'worker_ownership.json',OLD/'prepare_matched_udf.py',OLD/'verify_udf_probe.py',OLD/'compile_matched_udf.py',OLD/'matched_udf_v1/recorded_surface_grid_motion_v1.c',OLD/'matched_udf_v1/register_surface_nodes_original.py',OLD/'matched_udf_v1/compiled_probe_verification.json']
for p in (RUN/'case.json',RUN/'resolved_config.json',RUN/'initialize_request.json',RUN/'worker_ownership.json'):assert sha(p)==man['outputs'][str(p.relative_to(RUN)).replace('\\','/')]['sha256']
bindings=[bind(p) for p in inputs]
raw_stat=(RAW.stat().st_size,RAW.stat().st_mtime_ns)
(OUT/'recorded').mkdir();(OUT/'source_snapshots').mkdir();(OUT/'tests').mkdir()
for p in inputs:
 if p.name.endswith('.py') or p.name in ['recorded_surface_grid_motion_v1.c','compiled_probe_verification.json']:shutil.copy2(p,OUT/'source_snapshots'/p.name)
for p in [RUN/'case.json',RUN/'resolved_config.json',RUN/'initialize_request.json',RUN/'worker_ownership.json',RUN.parent/'actual_retained_tool_terminal.json']:shutil.copy2(p,OUT/'source_snapshots'/p.name)
pos=np.lib.format.open_memmap(OUT/'recorded/positions_world_m.npy',mode='w+',dtype='<f8',shape=(NT,2,NS,NC,3))
elastic=np.lib.format.open_memmap(OUT/'recorded/elastic_mesh_world_m.npy',mode='w+',dtype='<f8',shape=pos.shape)
rate=np.lib.format.open_memmap(OUT/'recorded/elastic_rate_world_mps.npy',mode='w+',dtype='<f8',shape=pos.shape)
times=np.empty(NT,dtype='<f8');cgs=np.empty((NT,3),dtype='<f8');phases=np.empty(NT,dtype='<f8')
first=None;minimum_jacobian_norm=float('inf');max_patch_triangle_reversal=0;coupled=0
with RAW.open('rb') as rf, (OUT/'recorded/frame_vertex_hashes.csv').open('w',encoding='utf8',newline='') as hashes, gzip.open(OUT/'derived_reference.jsonl.gz','wt',encoding='utf8',compresslevel=3) as ref:
 h=HashReader(rf);stream=io.TextIOWrapper(gzip.GzipFile(fileobj=h,mode='rb'),encoding='utf8')
 writer=csv.writer(hashes);writer.writerow(['step','timestamp_s','positions_float64_c_order_sha256','elastic_float64_c_order_sha256','elastic_rate_float64_c_order_sha256'])
 for n,line in enumerate(stream):
  row=json.loads(line);assert n<NT and row['step']==n
  t=float(row['timestampS']);times[n]=t;phases[n]=row['unwrappedPhaseRad'];cgs[n]=row['cgWorldM']
  xyz=np.asarray([row['meshesWorldM'][s] for s in SIDES],dtype='<f8');e=np.asarray([row['elasticMotionInput']['elasticMeshWorldM'][s] for s in SIDES],dtype='<f8');v=np.asarray([row['elasticMotionInput']['elasticRateWorldMps'][s] for s in SIDES],dtype='<f8')
  assert xyz.shape==(2,NS,NC,3) and e.shape==xyz.shape and v.shape==xyz.shape and np.isfinite(xyz).all() and np.isfinite(e).all() and np.isfinite(v).all()
  assert row['elasticMotionInput']['timestampS']==t
  if n:
   assert times[n]>times[n-1]
   assert row['sameTimeCoupling']['converged'] is True and row['endpointTransaction']['accepted'] is True
   coupled+=1
  pos[n]=xyz;elastic[n]=e;rate[n]=v
  if first is None:first={'step':0,'timestampS':t,'meshesWorldM':row['meshesWorldM'],'cgWorldM':row['cgWorldM']}
  dspan=xyz[:,1:,:-1]-xyz[:,:-1,:-1];dchord=xyz[:,:-1,1:]-xyz[:,:-1,:-1]
  norms=np.linalg.norm(np.cross(dspan,dchord),axis=-1);minimum_jacobian_norm=min(minimum_jacobian_norm,float(norms.min()))
  assert norms.min()>1e-16
  writer.writerow([n,repr(t),hashlib.sha256(xyz.tobytes()).hexdigest(),hashlib.sha256(e.tobytes()).hexdigest(),hashlib.sha256(v.tobytes()).hexdigest()])
  json.dump({'step':n,'timestampS':t,'meshesWorldM':row['meshesWorldM'],'cgWorldM':row['cgWorldM']},ref,separators=(',',':'),allow_nan=False);ref.write('\n')
  if n%1280==0:print(json.dumps({'phase':'extract','frame':n,'timeS':t}),flush=True)
 assert n+1==NT
 compressed_hash=h.h.hexdigest()
assert compressed_hash==man['outputs']['raw_outputs/accepted_frames.jsonl.gz']['sha256']
assert raw_stat==(RAW.stat().st_size,RAW.stat().st_mtime_ns)
assert times[0]==0 and times[-1]==.48 and np.all(np.diff(times)>0) and np.all(cgs==[0,0,.2])
assert np.max(np.abs(np.diff(times)-.04/640))<1e-15
for x in (pos,elastic,rate):x.flush()
np.save(OUT/'recorded/times_s.npy',times);np.save(OUT/'recorded/cg_world_m.npy',cgs);np.save(OUT/'recorded/unwrapped_phase_rad.npy',phases)
with (OUT/'recorded_surface_table.h').open('w',encoding='ascii',newline='\n') as f:
 f.write('/* Actual closed elastic-rate12cycle accepted meshes, SI WORLD; no wrap/extrapolation/rigid fit. */\n#define HB_NT 7681\n#define HB_NS 21\n#define HB_NC 9\n')
 f.write('static const double hb_times[HB_NT]='+json.dumps(times.tolist(),separators=(',',':')).replace('[','{').replace(']','}')+';\n')
 f.write('static const double hb_positions[HB_NT][2][HB_NS][HB_NC][3]={\n')
 for n in range(NT):
  f.write(json.dumps(pos[n].tolist(),separators=(',',':'),allow_nan=False).replace('[','{').replace(']','}'));f.write(',\n' if n<NT-1 else '\n};\n')
source=(OLD/'matched_udf_v1/recorded_surface_grid_motion_v1.c').read_text(encoding='utf8')
source=source.replace('Revision-owned Fluent 26.1 build.','Current elastic-rate12cycle source-owned Fluent26.1 packet; NOT compiled for this input yet.').replace('hb_recorded_','hb_elastic12_').replace('HB_RECORDED_PROBE_COMPLETE','HB_ELASTIC12_PROBE_COMPLETE').replace('verify_udf_probe.py','verify_current_replay.py')
(OUT/'recorded_surface_grid_motion_elastic12_v1.c').write_text(source,encoding='ascii',newline='\n')
shutil.copy2(OLD/'matched_udf_v1/register_surface_nodes_original.py',OUT/'register_surface_nodes_original.py')
(OUT/'wing_threads.TEMPLATE.csv').write_text('side,thread_id\n0,REPLACE_WITH_NEW_LEFT_WALL_ID\n1,REPLACE_WITH_NEW_RIGHT_WALL_ID\n',encoding='ascii')
(OUT/'node_bindings.TEMPLATE.csv').write_text('side,node_id,span_cell,chord_cell,span_weight,chord_weight,normal_offset_m\n',encoding='ascii')
with (OUT/'reference_surface_t0.obj').open('w',encoding='ascii',newline='\n') as obj,(OUT/'reference_vertices_t0.csv').open('w',encoding='ascii',newline='') as cv,(OUT/'reference_panel_connectivity.csv').open('w',encoding='ascii',newline='') as cf:
 w=csv.writer(cv);w.writerow(['side','span_row','chord_column','obj_vertex_id_1based','x_world_m','y_world_m','z_world_m']);faces=csv.writer(cf);faces.writerow(['side','span_cell','chord_cell','i_j','i1_j','i1_j1','i_j1'])
 obj.write('# Exact recorded t=0 mid-surface, metres, WORLD. Open wing sheets; no matched volume mesh.\n')
 for side in range(2):
  obj.write('o '+SIDES[side]+'_recorded_mid_surface\n')
  for i in range(NS):
   for j in range(NC):
    pt=pos[0,side,i,j];vid=side*NS*NC+i*NC+j+1;obj.write('v '+' '.join(format(z,'.17g') for z in pt)+'\n');w.writerow([side,i,j,vid,*pt])
  for i in range(NS-1):
   for j in range(NC-1):
    ids=[side*NS*NC+a*NC+b+1 for a,b in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]];obj.write('f '+' '.join(map(str,ids))+'\n');faces.writerow([side,i,j,*ids])
# These are proposed syntax-only continuation journals, not execution receipts.
(OUT/'compile_and_probe_NOT_RUN.jou').write_text('/define/user-defined/use-built-in-compiler? yes\n/define/user-defined/compiled-functions compile "libhb_elastic12_v1" yes "recorded_surface_grid_motion_elastic12_v1.c" "" "recorded_surface_table.h" ""\n/define/user-defined/compiled-functions load "libhb_elastic12_v1"\n/define/user-defined/execute-on-demand "hb_elastic12_probe_v1::libhb_elastic12_v1"\n/exit yes\n',encoding='ascii')
(OUT/'capture_nodes_AFTER_NEW_MESH_AND_IDS_NOT_RUN.jou').write_text('; Run only AFTER loading a new matched t=0 volume case and creating wing_threads.csv.\n; This arithmetic library must first be freshly compiled for this packet.\n/define/user-defined/execute-on-demand "hb_dump_registration_nodes_v1::libhb_elastic12_v1"\n',encoding='ascii')
for b in bindings:assert sha(b['path'])==b['sha256']
manifest={'schema':'current-elastic12-full-recorded-surface-export-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'sourceRun':str(RUN),'sourceRunStatus':man['status'],'sourceNativeTerminalExit':0,'rawSource':{'path':str(RAW),'sha256':compressed_hash,'bytes':raw_stat[0]},'sourceBindings':bindings,'exporterSha256':sha(Path(__file__)),'recordedFrames':NT,'nativeIntervals':7680,'timeWindowS':[float(times[0]),float(times[-1])],'timeStepS':.04/640,'positionsShape':list(pos.shape),'sides':['left','right'],'coordinateFrame':'Absolute SI WORLD, copied exactly; CG [0,0,0.2] metres retained without subtraction','topology':'20span x8chord panels;21x9vertices; root-to-tip and first-to-last chord index preserved on each recorded wing, no left reversal/rigidfit','minimumFirstCornerPatchJacobianNormM2':minimum_jacobian_norm,'prescribedInitialMotionAndNativeElasticDeformationRetained':True,'periodWrapping':False,'extrapolation':False,'externalStartupRampAdded':False,'forceDataOrWakePrescribedToFluent':False,'materialCalibrationClaimed':False,'matchedVolumeMeshAvailable':False,'actualNodeBindingsAvailable':False,'FluentCompiledForThisPacket':False,'FluentHookOrMeshMotionExecuted':False,'CFDFlowIterations':0,'priorCompileProbe':'9610tests apply only to older481frame baseline; not execution proof for current7681framepacket','acceptedSameTimeCouplingEndpoints':coupled,'frameHashCsvSha256':sha(OUT/'recorded/frame_vertex_hashes.csv')}
dump(OUT/'export_manifest.json',manifest)
print(json.dumps({'phase':'source_export_complete','output':str(OUT),'frames':NT,'rawSha256':compressed_hash,'tableBytes':(OUT/'recorded_surface_table.h').stat().st_size,'originalSourcesUnchanged':True}),flush=True)
