"""Register NEW Fluent serial wall nodes to a fresh recorded first surface.
No mesh movement or Fluent invocation. Tangential mismatch is a failed mapping,
never silently accepted as original geometry. Signed normal offsets are explicit
numerical wall geometry and are not membrane material thickness qualification.
"""
import argparse,csv,gzip,hashlib,json
from pathlib import Path
import numpy as np

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def patch(c,u,v):
    x=(1-u)*(1-v)*c[0]+u*(1-v)*c[1]+(1-u)*v*c[2]+u*v*c[3]
    du=(1-v)*(c[1]-c[0])+v*(c[3]-c[2]);dv=(1-u)*(c[2]-c[0])+u*(c[3]-c[1])
    n=np.cross(du,dv);m=np.linalg.norm(n)
    if m<=1e-16:raise ValueError('Degenerate surface patch')
    return x,du,dv,n/m
def closest(grid,point):
    cells=[(i,j,np.array((grid[i,j],grid[i+1,j],grid[i,j+1],grid[i+1,j+1]))) for i in range(grid.shape[0]-1) for j in range(grid.shape[1]-1)]
    order=np.argsort([np.linalg.norm(c.mean(axis=0)-point) for _,_,c in cells])[:min(12,len(cells))]
    candidates=[]
    for index in order:
        i,j,c=cells[index];u=v=.5
        for _ in range(30):
            x,du,dv,n=patch(c,u,v);step=np.linalg.lstsq(np.array((du,dv)).T,point-x,rcond=None)[0]
            new=np.clip([u+step[0],v+step[1]],0.,1.)
            if np.linalg.norm(new-[u,v])<1e-13:u,v=new;break
            u,v=new
        x,du,dv,n=patch(c,u,v);offset=float(np.dot(point-x,n));reconstructed=x+offset*n
        error=float(np.linalg.norm(reconstructed-point));candidates.append((error,float(np.linalg.norm(point-x)),i,j,float(u),float(v),offset))
    return min(candidates)
def register(transfer_dir,node_csv,output,tolerance_m=1e-5,max_normal_offset_m=.001):
    transfer_dir=Path(transfer_dir).resolve();node_csv=Path(node_csv).resolve();output=Path(output).resolve()
    if output.exists():raise FileExistsError('Preserve existing registration; choose a new output directory')
    manifest=json.loads((transfer_dir/'transfer_manifest.json').read_text(encoding='utf-8'))
    if manifest['maximum_full_replay_error_m']>manifest['replay_absolute_tolerance_m']:raise ValueError('Unverified transfer source')
    with gzip.open(transfer_dir/'derived_reference.jsonl.gz','rt',encoding='utf-8') as f:first=json.loads(next(f))
    grids=[np.array(first['meshesWorldM'][s],float) for s in ('left','right')]
    unique={}
    with node_csv.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            side=int(row['side']);key=(side,int(row['node_id']));xyz=np.array([float(row[k]) for k in ('x_m','y_m','z_m')])
            if side not in (0,1) or not np.isfinite(xyz).all():raise ValueError('Invalid captured node')
            if key in unique and not np.allclose(unique[key],xyz,rtol=0,atol=1e-12):raise ValueError('Duplicate node ID has inconsistent coordinates')
            unique[key]=xyz
    if not unique or {k[0] for k in unique}!={0,1}:raise ValueError('Both independently captured wing walls required')
    bindings=[];max_error=0.;max_offset=0.
    for (side,node),xyz in sorted(unique.items()):
        error,distance,i,j,u,v,offset=closest(grids[side],xyz)
        if error>tolerance_m or abs(offset)>max_normal_offset_m:raise ValueError(f'Node{node} side{side} registration failed: tangential error {error}m offset {offset}m')
        max_error=max(max_error,error);max_offset=max(max_offset,abs(offset));bindings.append((side,node,i,j,u,v,offset))
    output.mkdir(parents=True)
    with (output/'node_bindings.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['side','node_id','span_cell','chord_cell','span_weight','chord_weight','normal_offset_m']);w.writerows(bindings)
    evidence={'schema':'serial-recorded-wall-registration-1','source_transfer_manifest_sha256':sha(transfer_dir/'transfer_manifest.json'),'captured_nodes_sha256':sha(node_csv),'bindings_sha256':sha(output/'node_bindings.csv'),'registration_source_sha256':sha(__file__),'unique_nodes':len(bindings),'maximum_tangential_error_m':max_error,'tangential_tolerance_m':tolerance_m,'maximum_normal_offset_m':max_offset,'maximum_allowed_normal_offset_m':max_normal_offset_m,'normal_offset_definition':'Signed distance from registered numerical CFD wall to fresh recorded mid-surface; not physical material thickness','Fluent_node_motion_verified':False,'parallel_global_ID_mapping_verified':False,'CFD_results_created':0}
    (output/'registration_manifest.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8');return evidence
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--transfer-dir',type=Path,required=True);p.add_argument('--node-csv',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--tolerance-m',type=float,default=1e-5);p.add_argument('--max-normal-offset-m',type=float,default=.001);a=p.parse_args();print(json.dumps(register(a.transfer_dir,a.node_csv,a.output,a.tolerance_m,a.max_normal_offset_m),indent=2))
