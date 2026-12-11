"""Fresh rank-local mesh capture to preserved material-coordinate bindings."""
from pathlib import Path
import csv,itertools,json,math
from owned_fluent import save,bind
OLD=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/console_20261019T175321Z_fb4f5b46/capture_t0_balanced')
BINDINGS=Path('D:/RIEfc/ffb4f5b46')
CAPTURE=Path('D:/RIEudf/p4_28e2f9ac/capture4')
def rows(p):
 with Path(p).open(newline='',encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def write(p,header,data):
 with Path(p).open('x',newline='',encoding='ascii')as f:
  w=csv.writer(f);w.writerow(header);w.writerows(data)
def canonical(a):return min(tuple(a[i:]+a[:i])for i in range(len(a)))
def capture(o,label):
 s=o.session;dest=o.out/label;dest.mkdir()
 if not hasattr(o,'classified'):
  from ansys.fluent.core.services.field_data import SurfaceDataType
  meta=s.fields.field_info.get_surfaces_info();names=[n for n,v in meta.items()if v['zone_type']=='wall']
  geom=s.fields.field_data.get_surface_data(data_types=[SurfaceDataType.Vertices],surfaces=names)
  c=[]
  for name in names:
   a=geom[name][SurfaceDataType.Vertices];low=a.min(axis=0);high=a.max(axis=0)
   if high[1]<-.0149:side=0
   elif low[1]>.0149:side=1
   else:raise ValueError('Unexpected wall/wing region: '+name)
   c.append(dict(name=name,side=side,zoneId=int(meta[name]['zone_id']),low=low.tolist(),high=high.tolist()))
  assert len(c)==4 and all(sum(x['side']==z for x in c)==2 for z in (0,1))
  o.classified=c;write(o.runtime/'wing_zone_membership.csv',['side','thread_id'],sorted((x['side'],x['zoneId'])for x in c))
  s.execute_tui('/define/user-defined/compiled-functions load "'+str(CAPTURE).replace('\\','/')+'"')
  save(o.out/'actual_wing_classification.json',dict(value=c))
 s.execute_tui('/define/user-defined/execute-on-demand "hb_capture_baffle_membership_parallel4_v1::capture4"')
 for rank in range(4):
  for stem in ('baffle_capture_nodes','baffle_capture_complete'):
   p=o.runtime/(stem+'_rank_'+str(rank)+'.csv');assert p.is_file();p.rename(dest/p.name)
 return dest
def prepare(o,folder,motion0):
 # Initial source binding uses geometric coincidence, never a cross-rank NODE_ID.
 refs=[];bins={};base_keys={};zones={x['zoneId']:x['side']for x in o.classified}
 for rank in range(4):
  for b in rows(BINDINGS/f'node_bindings_parallel4_rank_{rank}.csv'):
   side=int(b['side']);i=int(b['span_cell']);j=int(b['chord_cell']);u=float(b['span_weight']);v=float(b['chord_weight'])
   corners=[motion0[side][i][j],motion0[side][i+1][j],motion0[side][i][j+1],motion0[side][i+1][j+1]]
   weights=[(1-u)*(1-v),u*(1-v),(1-u)*v,u*v]
   target=tuple(sum(w*c[k]for w,c in zip(weights,corners))for k in range(3))
   source=tuple(float(b[k])for k in ('x0_m','y0_m','z0_m'));key=(side,source)
   if key not in base_keys:
    index=len(refs);base_keys[key]=index;refs.append(dict(side=side,xyz=target,binding=(i,j,u,v,float(b['normal_offset_m']))))
    code=(side,*[math.floor(x/1e-12)for x in target]);bins.setdefault(code,[]).append(index)
 def locate(side,xyz):
  code=[math.floor(x/1e-12)for x in xyz];found=set()
  for delta in itertools.product((-1,0,1),repeat=3):
   for idx in bins.get((side,*[x+y for x,y in zip(code,delta)]),[]):
    if max(abs(x-y)for x,y in zip(refs[idx]['xyz'],xyz))<=1e-12:found.add(idx)
  assert found,'Captured node not on actual recorded T0 surface'
  candidates=list(found);b=refs[candidates[0]]['binding'];assert all(refs[k]['binding']==b for k in candidates),'Ambiguous material coordinate at coincident nodes'
  return min(candidates)
 expected={z:set()for z in zones}
 for rank in range(4):
  faces={}
  for r in rows(OLD/f'baffle_capture_nodes_rank_{rank}.csv'):
   side=int(r['side']);source=tuple(float(r[k])for k in ('x_m','y_m','z_m'));idx=base_keys[side,source];key=int(r['thread_id']),int(r['face_id'])
   faces.setdefault(key,{})[int(r['node_ordinal'])]=idx
  for (zone,face),seq in faces.items():expected[zone].add(canonical([seq[k]for k in sorted(seq)]))
 union={z:set()for z in zones};receipts=[]
 for rank in range(4):
  data=rows(folder/f'baffle_capture_nodes_rank_{rank}.csv');done=rows(folder/f'baffle_capture_complete_rank_{rank}.csv')
  face_map={};bindings={};members={z:set()for z in zones};occ={z:0 for z in zones}
  for r in data:
   assert int(r['rank'])==rank and int(r['compute_nodes'])==4
   side,z,node,face,order=(int(r[k])for k in ('side','thread_id','node_id','face_id','node_ordinal'));assert zones[z]==side
   xyz=tuple(float(r[k])for k in ('x_m','y_m','z_m'));idx=locate(side,xyz);ref=refs[idx];value=(*ref['binding'],*xyz)
   if (side,node)in bindings:assert bindings[side,node]==value
   bindings[side,node]=value;members[z].add(node);occ[z]+=1
   sequence=face_map.setdefault((z,face),{});assert order not in sequence;sequence[order]=idx
  observed={z:set()for z in zones}
  for (z,face),seq in face_map.items():
   assert sorted(seq)==list(range(len(seq)));mark=canonical([seq[k]for k in range(len(seq))]);assert mark in expected[z];observed[z].add(mark);union[z].add(mark)
  routes=[]
  for r in done:
   z=int(r['thread_id']);assert int(r['rank'])==rank and int(r['compute_nodes'])==4 and int(r['complete'])==1 and zones[z]==int(r['side'])
   assert int(r['face_count'])==len(observed[z]) and int(r['node_occurrences'])==occ[z]
   routes.append((zones[z],z,int(r['shadow_thread_id']),int(r['face_count']),occ[z]))
  assert len(routes)==4
  write(o.runtime/f'wing_threads_parallel4_rank_{rank}.csv',['side','thread_id','shadow_thread_id','local_face_count','local_node_occurrences'],sorted(routes))
  write(o.runtime/f'node_bindings_parallel4_rank_{rank}.csv',['side','node_id','span_cell','chord_cell','span_weight','chord_weight','normal_offset_m','x0_m','y0_m','z0_m'],[(*key,*value)for key,value in sorted(bindings.items())])
  write(o.runtime/f'node_thread_membership_parallel4_rank_{rank}.csv',['side','thread_id','node_id'],[(zones[z],z,n)for z in sorted(zones)for n in sorted(members[z])])
  write(o.runtime/f'parallel4_ready_rank_{rank}.csv',['rank','compute_nodes','source_ready'],[(rank,4,1)])
  receipts.append(dict(rank=rank,bindings=len(bindings),members=sum(map(len,members.values())),faces=sum(len(a)for a in observed.values())))
 assert union==expected,'Actual fresh oriented-face union is incomplete'
 result=dict(passed=True,rankLocalIdentityOnly=True,completeOrientedBoundaryUnion=True,materialCoordinateToleranceM=1e-12,ranks=receipts,actualCapture=[bind(p)for p in sorted(folder.glob('*.csv'))])
 save(o.out/'actual_routes_verified.json',result);return result
def compare_capture(a,b):
 for rank in range(4):
  def values(folder):
   return {(int(x['side']),int(x['thread_id']),int(x['node_id'])):tuple(float(x[k])for k in ('x_m','y_m','z_m'))for x in rows(folder/f'baffle_capture_nodes_rank_{rank}.csv')}
  aa=values(a);bb=values(b);assert set(aa)==set(bb)
  assert max((abs(x-y)for key in aa for x,y in zip(aa[key],bb[key])),default=0)<=1e-12
 return True
