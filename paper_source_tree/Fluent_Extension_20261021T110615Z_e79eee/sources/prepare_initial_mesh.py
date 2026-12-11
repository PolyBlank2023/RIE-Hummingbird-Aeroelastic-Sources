"""Private initial-volume mesh morph to the exact recorded T0 wing planform.

Only copied mesh coordinates change. Every original setting and topology array
is retained. Farfield nodes stay fixed; actual Fluent quality/motion gates must
subsequently pass before any fluid solve. This is not a flow or force model.
"""
from pathlib import Path
import argparse,csv,json,shutil,sys,time
sys.path.insert(0,'D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020/analysis_deps')
import h5py,numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
from owned_fluent import ROOT,BASE_CASE,BASE_DATA,bind,save,utc
from fresh_routes import BINDINGS,rows
def dataset_bytes(x):
 value=x[()]
 if isinstance(value,bytes):return value
 if isinstance(value,np.ndarray)and value.dtype.kind=='O':
  return repr(value.tolist()).encode('utf-8')
 return np.asarray(value).tobytes()
def prepare_mesh(case):
 out=ROOT/'motion'/case;receipt=out/'initial_mesh.json';assert not receipt.exists()
 pos=np.load(out/'positions_world_m.npy',mmap_mode='r')[0]
 with h5py.File(BASE_CASE,'r')as h:
  node_path='meshes/1/nodes/coords/4';points=h[node_path][:]
  nn=h['meshes/1/faces/nodes/1/nnodes'][:];flat=h['meshes/1/faces/nodes/1/nodes'][:];starts=np.r_[0,np.cumsum(nn)]
  zones=h['meshes/1/faces/zoneTopology/id'][:];mins=h['meshes/1/faces/zoneTopology/minId'][:];maxs=h['meshes/1/faces/zoneTopology/maxId'][:]
  k=list(zones).index(3);outer=np.unique(flat[starts[int(mins[k])-1]:starts[int(maxs[k])]])-1
  assert len(points)==25867 and len(outer)>1000
  all_datasets={}
  import hashlib
  h.visititems(lambda n,x:all_datasets.update({n:hashlib.sha256(dataset_bytes(x)).hexdigest()})if isinstance(x,h5py.Dataset)else None)
 tree=cKDTree(points);targets={};param={}
 for rank in range(4):
  for row in rows(BINDINGS/f'node_bindings_parallel4_rank_{rank}.csv'):
   side=int(row['side']);i=int(row['span_cell']);j=int(row['chord_cell']);u=float(row['span_weight']);v=float(row['chord_weight']);source=np.array([float(row[k])for k in ('x0_m','y0_m','z0_m')])
   distance,index=tree.query(source);assert distance<1e-12
   goal=(1-u)*(1-v)*pos[side,i,j]+u*(1-v)*pos[side,i+1,j]+(1-u)*v*pos[side,i,j+1]+u*v*pos[side,i+1,j+1]
   if index in targets:assert np.max(np.abs(targets[index]-goal))<1e-12
   targets[int(index)]=goal;param[int(index)]=(side,i,j,u,v)
 wing=np.array(sorted(targets));goals=np.array([targets[int(i)]for i in wing]);delta=goals-points[wing]
 assert not set(wing)&set(outer)
 if np.max(np.abs(delta))<1e-15:
  result=dict(case=bind(BASE_CASE),data=bind(BASE_DATA),geometryIdenticalToBaseline=True,actualRecordedT0Used=True,volumeMeshGatePending=True)
  save(receipt,result);return result
 anchors=np.r_[wing,outer];values=np.vstack([delta,np.zeros((len(outer),3))])
 start=time.monotonic();rbf=RBFInterpolator(points[anchors],values,kernel='thin_plate_spline',degree=1,smoothing=0)
 moved=points.copy()
 for k in range(0,len(points),1024):moved[k:k+1024]+=rbf(points[k:k+1024])
 # Exact prescribed anchors avoid retaining floating point fit noise.
 moved[outer]=points[outer];moved[wing]=goals
 assert np.isfinite(moved).all() and np.array_equal(moved[outer],points[outer])
 target=out/'initial_case.cas.h5';data=out/'initial_case.dat.h5';shutil.copy2(BASE_CASE,target);shutil.copy2(BASE_DATA,data)
 with h5py.File(target,'r+')as h:h[node_path][...]=moved
 with h5py.File(target,'r')as h:
  checked={};h.visititems(lambda n,x:checked.update({n:hashlib.sha256(dataset_bytes(x)).hexdigest()})if isinstance(x,h5py.Dataset)else None)
 assert set(checked)==set(all_datasets)
 changed=[n for n in checked if checked[n]!=all_datasets[n]];assert changed==[node_path]
 save(out/'mesh_morph_node_targets.json',dict(wingNodes=[dict(sourceIndex=int(k),materialCoordinates=param[int(k)],sourceM=points[k].tolist(),actualTargetM=goals[n].tolist())for n,k in enumerate(wing)]))
 result=dict(schema='recorded-T0-private-mesh-coordinate-morph-v1',createdUtc=utc(),case=bind(target),data=bind(data),sourceCase=bind(BASE_CASE),sourceData=bind(BASE_DATA),recordedPositions=bind(out/'positions_world_m.npy'),source=bind(__file__),method='Thin-plate-spline volume-mesh displacement; exact recorded T0 wing anchors and fixed complete pressure-open farfield',allTopologyAndSettingsDatasetsUnchanged=True,onlyChangedDataset=node_path,meshNodes=len(points),wingAnchorNodes=len(wing),fixedOuterNodes=len(outer),maxNodeDisplacementM=float(np.linalg.norm(moved-points,axis=1).max()),recordedWingTargetMaxErrorM=float(np.max(np.abs(moved[wing]-goals))),farfieldCoordinatesBitwiseUnchanged=True,elapsedS=time.monotonic()-start,meshQualityAndFullMotionGatePending=True,fluidFlowExecuted=False,forceOrPhysicalAccuracyClaimed=False)
 save(receipt,result);print(json.dumps(dict(event='initial_volume_geometry_prepared',case=case,wingAnchorNodes=len(wing),fixedOuterNodes=len(outer),maxNodeDisplacementM=result['maxNodeDisplacementM'])),flush=True);return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('case');prepare_mesh(p.parse_args().case)
