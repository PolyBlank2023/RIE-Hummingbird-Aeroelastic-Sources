"""Independent direct-source, table and compiled scalar-C verification; no Fluent."""
from pathlib import Path
from datetime import datetime,timezone
import csv,ctypes,gzip,hashlib,io,json,math,time
import numpy as np
OUT=Path(__file__).resolve().parent
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
class HashReader:
 def __init__(self,f):self.f=f;self.h=hashlib.sha256()
 def read(self,n=-1):b=self.f.read(n);self.h.update(b);return b
 def seekable(self):return False
manifest=load(OUT/'export_manifest.json');compile_receipt=load(OUT/'tests/offline_compile_receipt.json')
assert compile_receipt['actualExitCode']==0
assert compile_receipt['dllSha256']==sha(OUT/'tests/offline_position_sampler.dll')
times=np.load(OUT/'recorded/times_s.npy',mmap_mode='r')
pos=np.load(OUT/'recorded/positions_world_m.npy',mmap_mode='r')
elastic=np.load(OUT/'recorded/elastic_mesh_world_m.npy',mmap_mode='r')
rate=np.load(OUT/'recorded/elastic_rate_world_mps.npy',mmap_mode='r')
assert pos.shape==elastic.shape==rate.shape==(7681,2,21,9,3) and times.shape==(7681,)
assert pos.dtype==elastic.dtype==rate.dtype==np.dtype('<f8')
decoder=json.JSONDecoder()
def field(line,key):
 token='"'+key+'":';start=line.index(token)+len(token)
 while line[start].isspace():start+=1
 return decoder.raw_decode(line,start)[0]
# Read original source through an independent selective JSON decoder, not the exporter.
raw=Path(manifest['rawSource']['path']);before=(raw.stat().st_size,raw.stat().st_mtime_ns)
direct_frames=0;direct_scalars=0
with raw.open('rb') as rf,(OUT/'recorded/frame_vertex_hashes.csv').open(encoding='utf8',newline='') as hashes:
 h=HashReader(rf);stream=io.TextIOWrapper(gzip.GzipFile(fileobj=h,mode='rb'),encoding='utf8');hash_rows=csv.DictReader(hashes)
 for k,line in enumerate(stream):
  assert k<7681 and field(line,'step')==k and field(line,'timestampS')==times[k]
  meshes=field(line,'meshesWorldM');em=field(line,'elasticMotionInput')
  xyz=np.asarray([meshes[s] for s in ('left','right')],dtype='<f8')
  e=np.asarray([em['elasticMeshWorldM'][s] for s in ('left','right')],dtype='<f8')
  v=np.asarray([em['elasticRateWorldMps'][s] for s in ('left','right')],dtype='<f8')
  assert np.array_equal(xyz,pos[k]) and np.array_equal(e,elastic[k]) and np.array_equal(v,rate[k])
  hr=next(hash_rows);assert int(hr['step'])==k and float(hr['timestamp_s'])==times[k]
  for value,key in [(xyz,'positions_float64_c_order_sha256'),(e,'elastic_float64_c_order_sha256'),(v,'elastic_rate_float64_c_order_sha256')]:assert hashlib.sha256(value.tobytes()).hexdigest()==hr[key]
  direct_frames+=1;direct_scalars+=3*xyz.size
  if k%1280==0:print(json.dumps({'phase':'direct_source_verification','frame':k}),flush=True)
 assert direct_frames==7681 and next(hash_rows,None) is None
 assert h.h.hexdigest()==manifest['rawSource']['sha256']
assert before==(raw.stat().st_size,raw.stat().st_mtime_ns)
# Independently parse every emitted C numeric table row back to coordinates.
header_rows=0
with (OUT/'recorded_surface_table.h').open(encoding='ascii') as f:
 for line in f:
  if line.startswith('static const double hb_times'):
   actual=np.asarray(json.loads(line.split('=',1)[1].strip().rstrip(';').replace('{','[').replace('}',']')))
   assert np.array_equal(actual,times)
  if line.startswith('static const double hb_positions'):break
 for k in range(7681):
  line=f.readline().strip().rstrip(',')
  value=np.asarray(json.loads(line.replace('{','[').replace('}',']')),dtype=float)
  assert value.shape==(2,21,9,3) and np.array_equal(value,pos[k]);header_rows+=1
 assert f.readline().strip()=='};' and not f.read().strip()
text=(OUT/'recorded_surface_grid_motion_elastic12_v1.c').read_text(encoding='ascii')
body=text[text.index('static int hb_position('):text.index('static void hb_apply(')].strip()
assert hashlib.sha256(body.encode('ascii')).hexdigest()==compile_receipt['exactUdfPositionFunctionSha256']
dll=ctypes.CDLL(str(OUT/'tests/offline_position_sampler.dll'));pointer=ctypes.POINTER(ctypes.c_double)
dll.hb_probe_bind.argtypes=[ctypes.c_int,pointer,pointer];dll.hb_probe_bind.restype=None
dll.hb_probe_position.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_double,ctypes.c_double,ctypes.c_double,ctypes.c_double,pointer];dll.hb_probe_position.restype=ctypes.c_int
dll.hb_probe_frame_vertices.argtypes=[ctypes.c_int,pointer];dll.hb_probe_frame_vertices.restype=ctypes.c_int
dll.hb_probe_bind(len(times),times.ctypes.data_as(pointer),pos.ctypes.data_as(pointer))
out=np.empty(3);frame_out=np.empty((2,21,9,3))
def sample(side,i,j,u,v,offset,t):
 assert dll.hb_probe_position(side,i,j,u,v,offset,float(t),out.ctypes.data_as(pointer))==1
 return out.copy()
max_vertex_error=0.;vertices=0
for k in range(7681):
 assert dll.hb_probe_frame_vertices(k,frame_out.ctypes.data_as(pointer))==1
 max_vertex_error=max(max_vertex_error,float(np.max(np.abs(frame_out-pos[k]))));vertices+=2*21*9
assert max_vertex_error<=1e-12
def expected(side,i,j,u,v,offset,t):
 k=max(0,min(int(np.searchsorted(times,t,side='right'))-1,len(times)-2))
 a=(t-times[k])/(times[k+1]-times[k])
 corners=np.asarray([pos[k,side,i,j],pos[k,side,i+1,j],pos[k,side,i,j+1],pos[k,side,i+1,j+1]])*(1-a)+np.asarray([pos[k+1,side,i,j],pos[k+1,side,i+1,j],pos[k+1,side,i,j+1],pos[k+1,side,i+1,j+1]])*a
 p00,p10,p01,p11=corners
 p=(1-u)*(1-v)*p00+u*(1-v)*p10+(1-u)*v*p01+u*v*p11
 ds=(1-v)*(p10-p00)+v*(p11-p01);dc=(1-u)*(p01-p00)+u*(p11-p10);normal=np.cross(ds,dc);normal/=np.linalg.norm(normal)
 return p+offset*normal
probe_spec=[(0,0,0.,0.,0.),(0,7,.3,.7,.0005),(10,4,.5,.5,0.),(19,0,.7,.3,-.0005),(19,7,1.,1.,0.)]
max_probe_error=0.;queries=0;repeated=[]
for k in range(7680):
 ts=[float(times[k]),float(.5*(times[k]+times[k+1]))]
 if k==7679:ts.append(float(times[k+1]))
 for t in ts:
  for side in range(2):
   for i,j,u,v,off in probe_spec:
    actual=sample(side,i,j,u,v,off,t);want=expected(side,i,j,u,v,off,t)
    max_probe_error=max(max_probe_error,float(np.max(np.abs(actual-want))));queries+=1
    if k%1279==0:repeated.append((side,i,j,u,v,off,t,actual))
assert queries==153610 and max_probe_error<=1e-12
rng=np.random.default_rng(20261018);rng.shuffle(repeated)
for side,i,j,u,v,off,t,want in repeated:assert np.array_equal(sample(side,i,j,u,v,off,t),want)
# Exact finite-horizon refusal and declared 1e-12 endpoint-roundoff clamp.
for t in (-2e-12,.48+2e-12,float('nan'),float('inf')):assert dll.hb_probe_position(0,0,0,0.,0.,0.,t,out.ctypes.data_as(pointer))==0
assert np.array_equal(sample(0,0,0,0.,0.,0.,-5e-13),sample(0,0,0,0.,0.,0.,0.))
assert np.array_equal(sample(0,0,0,0.,0.,0.,.48+5e-13),sample(0,0,0,0.,0.,0.,.48))
continuity=[]
for c in range(1,13):
 k=c*640;t=float(times[k]);span_cycle={}
 for side,name in enumerate(('left','right')):
  reset=float(np.max(np.linalg.norm(pos[k,side]-pos[k-640,side],axis=-1)))
  at=sample(side,19,7,1.,1.,0.,t);assert np.array_equal(at,pos[k,side,-1,-1])
  left_eps=float((times[k]-times[k-1])*1e-5);left=sample(side,19,7,1.,1.,0.,t-left_eps)
  rec={'exactBoundaryKnotErrorM':float(np.max(np.abs(at-pos[k,side,-1,-1]))),'samePhaseDifferenceFromPreviousRecordedCycleMaxVertexM':reset,'leftLimitProbeDistanceM':float(np.linalg.norm(left-at)),'limitEpsilonS':left_eps}
  if k<7680:
   right=sample(side,19,7,1.,1.,0.,t+left_eps);rec['rightLimitProbeDistanceM']=float(np.linalg.norm(right-at))
  span_cycle[name]=rec
 continuity.append({'cycleEnd':c,'timeS':t,'wings':span_cycle})
# Quantify representation velocity discrepancy, not force/physics validation.
velocity={};jumps={}
for side,name in enumerate(('left','right')):
 sq=np.zeros(3);sq_mid=np.zeros(3);n=0;mx=np.zeros(3);mx_mid=np.zeros(3);full_vmax=0.;max_jump=0.
 previous=None
 for k in range(7680):
  dt=times[k+1]-times[k];sec=(elastic[k+1,side]-elastic[k,side])/dt
  d=sec-rate[k+1,side];dm=sec-.5*(rate[k+1,side]+rate[k,side])
  sq+=np.sum(d*d,axis=(0,1));sq_mid+=np.sum(dm*dm,axis=(0,1));n+=21*9;mx=np.maximum(mx,np.max(np.abs(d),axis=(0,1)));mx_mid=np.maximum(mx_mid,np.max(np.abs(dm),axis=(0,1)))
  full=(pos[k+1,side]-pos[k,side])/dt;full_vmax=max(full_vmax,float(np.max(np.linalg.norm(full,axis=-1))))
  if previous is not None:max_jump=max(max_jump,float(np.max(np.linalg.norm(full-previous,axis=-1))))
  previous=full
 velocity[name]={'samplesPerAxis':n,'elasticSecantMinusActualElasticRateAtRightKnotRmsMps':np.sqrt(sq/n).tolist(),'maximumAbsComponentDifferenceMps':mx.tolist(),'elasticSecantMinusMeanActualEndpointRatesRmsMps':np.sqrt(sq_mid/n).tolist(),'maximumAbsMeanEndpointComponentDifferenceMps':mx_mid.tolist(),'totalMidSurfaceIntervalSecantMaximumSpeedMps':full_vmax,'maximumTotalSecantVelocityJumpAtRecordedKnotMps':max_jump}
 assert np.any(mx>1e-12)
checks={'closedSourceAdmission':True,'all7681SourceMeshesAndElasticArraysVerified':direct_frames==7681,'sourceCompressedBytesMatchClosedManifest':True,'allEmittedCHeaderVerticesVerified':header_rows==7681,'exactUdfScalarCBodyCompiledStandalone':True,'allRecordedVerticesThroughCompiledC':vertices==2903418,'all153610TimePatchOffsetProbes':queries==153610,'geometryToleranceM':max(max_vertex_error,max_probe_error)<=1e-12,'repeatedArithmeticCallsIdempotent':True,'recordedCycleBoundaryKnotsPreservedWithoutReset':True,'outsideHorizonRejected':True,'elasticRateRepresentationDifferenceQuantified':True}
r={'schema':'current-elastic12-independent-offline-replay-verification-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'sourceManifestSha256':sha(OUT/'export_manifest.json'),'verificationScriptSha256':sha(Path(__file__)),'checks':checks,'allChecksPassed':all(checks.values()),'directSourceFrames':direct_frames,'directSourcePhysicalScalarsCompared':direct_scalars,'compiledVertexQueries':vertices,'compiledInterpolationQueries':queries,'maximumRecordedVertexComponentDifferenceM':max_vertex_error,'maximumIndependentInterpolationComponentDifferenceM':max_probe_error,'positionAbsoluteToleranceM':1e-12,'repeatQueries':len(repeated),'cycleBoundaryChecks':continuity,'piecewiseLinearVelocityVersusRecordedActualElasticRate':velocity,'representationLimit':'Only exact mid-surface positions at accepted knots and time-linear mid-surface interpolation are transferred. Any admitted offset also follows the normalized patch normal. Interval secant mid-surface velocity differs from the native analytic elastic-rate input; the total prescribed+elastic velocity and startup/corner derivative effects need a separate CFD motion/temporal study. No period wrapping/reset/extra warmup or rigid elastic discard.','sourceOriginalsWritten':False,'FluentStarted':False,'FluentUdfHostNodeCompileForThisInput':False,'FluentGridMotionHookExecuted':False,'actualNodeMotionOrVelocityVerified':False,'volumeMeshAvailable':False,'CFDFlowIterations':0,'physicalAccuracyOrTwoWayFSIEstablished':False}
dump(OUT/'offline_replay_verification.json',r)
# Exact-compatible input for the preserved registration algorithm; independently verified first-surface series.
dump(OUT/'transfer_manifest.json',{'schema':'current-elastic12-registration-input-compatibility-v1','sourceExportManifestSha256':sha(OUT/'export_manifest.json'),'offlineVerificationSha256':sha(OUT/'offline_replay_verification.json'),'maximum_full_replay_error_m':max(max_vertex_error,max_probe_error),'replay_absolute_tolerance_m':1e-12,'sourceRecord':manifest['sourceRun'],'fullRecordedFrames':7681,'actualFluentNodesCaptured':False})
print(json.dumps({'phase':'offline_verification_complete','checksPassed':sum(checks.values()),'checksFailed':sum(not x for x in checks.values()),'vertices':vertices,'interpolationQueries':queries,'maximumPositionErrorM':max(max_vertex_error,max_probe_error),'output':str(OUT)}),flush=True)
