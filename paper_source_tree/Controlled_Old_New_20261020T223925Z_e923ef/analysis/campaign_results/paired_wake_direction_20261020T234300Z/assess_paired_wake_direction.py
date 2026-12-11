"""Offline paired prescribed-marker-direction diagnosis from two CLOSED actual runs."""
from pathlib import Path
import os,sys,json,csv,hashlib,math,importlib.util
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1';os.environ['MKL_NUM_THREADS']='1';sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
CAMP=HERE.parents[2]
sys.path.insert(0,str(CAMP/'new_engine'));import aerodynamic_replay as core;import factor_providers_v3 as p3
import numpy as np
spec=importlib.util.spec_from_file_location('closed_aggregate_v4',HERE.parent/'analyze_closed_batches_v4.py');ag=importlib.util.module_from_spec(spec);spec.loader.exec_module(ag)
def b(p):return core.bind(p)
def load(p):return json.loads(Path(p).read_text())
a_path=HERE.parent/'FINAL14_v4_20261020T233700Z/analysis.json';a=load(a_path)
assert a['schema']=='independent-closed-controlled-factor-analysis-v4'
provenance={x['caseId']:x for x in a['caseProvenance']};names=('fixture_ry90','fixture_covariant80');cases=[];inputs=[b(a_path),b(__file__)]
for name in names:
 raw=provenance[name];core.verify_bindings([raw['manifest'],raw['history'],raw['metrics']]);m=load(raw['manifest']['path']);protocol=load(m['protocol']['path']);core.verify_bindings([m['protocol']]+m['sourceBindings']+protocol['sourceBindings']);inputs.extend([raw['manifest'],raw['history'],raw['metrics'],m['protocol']]+protocol['sourceBindings']);cases.append(m)
f,c=cases
for k in('stepsPerCycle','requestedCycles','requestedIntervals','sourceStride','preservedNumerics','ambientWorldMps','wakePeriods'):
 assert f[k]==c[k],k
assert f['stepsPerCycle']==80 and f['requestedCycles']==4
cf,cc=f['resolvedGeometryConfiguration'],c['resolvedGeometryConfiguration'];diff={k:{'fixedWorldWakeCase':cf.get(k),'rotatedWakeCase':cc.get(k)}for k in set(cf)|set(cc)if cf.get(k)!=cc.get(k)}
assert set(diff)=={'wake_marker_velocity_world_mps'}
assert f['wakeMarkerWorldMps']==[0.,0.,-2.]and c['wakeMarkerWorldMps']==[-2.,0.,0.]and f['ambientWorldMps']==c['ambientWorldMps']==[0.,0.,0.]
prefix=Path(next(x['path']for x in f['sourceBindings']if Path(x['path']).name=='prefix_manifest.json'))
left=core.make_provider(prefix,'fixture_quaternion',[math.sqrt(.5),0.,math.sqrt(.5),0.]);right=p3.make_provider(prefix,'fixture_covariant_ry90',True)
maxima={k:0. for k in('left_world_m','right_world_m','cg_world_m','elastic_mesh_left_m','elastic_mesh_right_m','elastic_rate_left_mps','elastic_rate_right_mps')};all_equal=True;frame_count=0
for source_step in range(0,2561,8):
 x=left['frame'](source_step);y=right['frame'](source_step);assert x.timestamp_s==y.timestamp_s and x.phase_rad==y.phase_rad
 for name in('left_world_m','right_world_m','cg_world_m'):
  u=np.asarray(getattr(x,name));v=np.asarray(getattr(y,name));assert np.isfinite(u).all()and np.isfinite(v).all();all_equal=all_equal and np.array_equal(u,v);maxima[name]=max(maxima[name],float(np.max(np.abs(u-v))))
 for name,prefix_name,suffix in(('elastic_mesh_world_m','elastic_mesh','_m'),('elastic_rate_world_mps','elastic_rate','_mps')):
  for side in('left','right'):
   u=np.asarray(getattr(x,name)[side]);v=np.asarray(getattr(y,name)[side]);assert np.isfinite(u).all()and np.isfinite(v).all();all_equal=all_equal and np.array_equal(u,v);key=prefix_name+'_'+side+suffix;maxima[key]=max(maxima[key],float(np.max(np.abs(u-v))))
 frame_count+=1
assert frame_count==321 and all_equal and max(maxima.values())==0.
force=[];table=[];all_times=[]
for name in names:
 with Path(provenance[name]['history']['path']).open(newline='')as h:rows=list(csv.DictReader(h))
 t=[float(r['time_s'])for r in rows];values={k:[float(r[k])for r in rows]for k in ag.CHANNELS};force.append(values);all_times.append(t)
assert all_times[0]==all_times[1]
t=all_times[0]
for k in ag.CHANNELS:
 m0=ag.integrate(t,force[0][k]);m1=ag.integrate(t,force[1][k]);rr,den,n=ag.rms_difference(t,force[1][k],t,force[0][k]);table.append(dict(channel=k,unit='N'if'_F'in k else'N_m',start_s=.12,end_s=.16,fixed_WORLD_minusZ_marker_mean=m0,rotated_minusX_marker_mean=m1,rotated_minus_fixed_mean=m1-m0,waveform_RMS_difference=rr))
q=HERE/'paired_signed18.csv'
with q.open('w',newline='')as fcsv:w=csv.DictWriter(fcsv,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
core.verify_bindings(inputs)
z=next(x for x in table if x['channel']=='total_Fz_N')
out=dict(schema='actual-closed-identical-fixture-geometry-paired-marker-direction-v1',analysis=b(a_path),source=b(__file__),inputBindings=inputs,caseNames=list(names),actualCaseStatuses=[m['status']for m in cases],actualConfigDifferences=diff,identicalClockNumericalKernelAndCG=True,geometryProof='Regenerated every actually consumed source-step input using each exact source-bound provider, without invoking aero/SHARPy. These are geometry-input checks, not additional CFD results.',all321InputFramesCompared=True,sourceStepStride=8,actualInputFrameCount=frame_count,allGeometryAndElasticFieldsBitwiseEqual=all_equal,maximumDifferencesByField=maxima,ambientWorldMps=[0.,0.,0.],fixedCaseWakeMarkerWorldMps=[0.,0.,-2.],rotatedCaseWakeMarkerWorldMps=[-2.,0.,0.],fixedMarkerCycle4WORLDZMean_mN=1000*z['fixed_WORLD_minusZ_marker_mean'],rotatedMarkerCycle4WORLDZMean_mN=1000*z['rotated_minusX_marker_mean'],rotatedMinusFixedCycle4WORLDZMean_mN=1000*z['rotated_minus_fixed_mean'],WORLDZDifferenceWaveformRMS_mN=1000*z['waveform_RMS_difference'],components=b(q),nativeAerodynamicOrSHARPyInvoked=False,activeCoupledOutputRead=False,physicalValidationEstablished=False,causalScope='Within this matched fixed-response80-interval experiment, the prescribed marker direction is the sole physical/numerical configuration difference at identical rotated geometry. This identifies sensitivity to an imposed-wake orientation assumption, not physical accuracy, a general historical-gap allocation or proof that either marker rule is correct.')
(HERE/'paired_assessment.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'output':b(HERE/'paired_assessment.json'),'321geometryFramesBitwiseEqual':all_equal,'WORLDZdelta_mN':out['rotatedMinusFixedCycle4WORLDZMean_mN']}))
