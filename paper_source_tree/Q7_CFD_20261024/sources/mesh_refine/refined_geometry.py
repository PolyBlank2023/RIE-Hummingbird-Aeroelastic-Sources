"""Offline 2x2 material subdivision of the unchanged recorded bilinear wings.

This creates boundary geometry, not a volume mesh or CFD result. No SDK imports.
The finer triangular surface approximates the SAME bilinear motion more closely;
it is not identical to the earlier 640-triangle polygonal surface.
"""
from pathlib import Path
from collections import Counter
import hashlib, json, math
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=Path('D:/A_paper_revision_RIE')
PACKET=BASE/'ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d'
COARSE=BASE/'CFD_UVLM_Discrepancy_20261020/fluent_forensics/volume_refine_2mm_v1_20261020T012848Z'
WINGS=('LEFT_RECORDED_T0','RIGHT_RECORDED_T0')
OUTER='OUTER_FARFIELD_GEOMETRY'
COORD_TOL=1e-12
SOURCE_HASHES={
    PACKET/'reference_bilinear_patches_t0.json':'9c2f36b64c87613d95f988bea7bb5d5fe33b0ec9106336225ce950e372a62de7',
    COARSE/'current_boundaries_GEOMETRY_ONLY.inp':'e165d63983953a8b59ca342fab0212358da138974d604a5b53e332f20769415f',
    PACKET/'recorded/positions_world_m.npy':'4dc5e7a6ecba892e1bdf13d5f4f56bd4892af3b044e8bd70c029ba98049162ca',
    PACKET/'recorded/times_s.npy':'49a114ff0d0881566ba838ffa675e256b920d8368830cc033dd8f3af93d8bf54'}

def require(ok,message):
    if not ok:raise ValueError(message)

def binding(path):
    path=Path(path).resolve();h=hashlib.sha256()
    with path.open('rb') as stream:
        for b in iter(lambda:stream.read(1048576),b''):h.update(b)
    return dict(path=str(path),bytes=path.stat().st_size,sha256=h.hexdigest())

def verify_sources():
    out=[]
    for p,h in SOURCE_HASHES.items():
        b=binding(p);require(b['sha256']==h,'Recorded source changed: '+str(p));out.append(b)
    return out

def read_inp(path):
    nodes={};groups={};mode=label=None
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if line.startswith('*'):
            mode='node' if line.lower()=='*node' else None
            if line.lower().startswith('*element,'):
                mode='element';label=line.split('elset=',1)[1];groups[label]=[]
            continue
        if not line.strip():continue
        parts=line.split(',')
        if mode=='node':
            tag=int(parts[0]);require(tag not in nodes,'Duplicate node tag')
            nodes[tag]=tuple(float(v) for v in parts[1:]);require(len(nodes[tag])==3,'Node dimension')
        elif mode=='element':
            element,*face=map(int,parts);groups[label].append((element,tuple(face)))
    require(all(math.isfinite(v) for p in nodes.values() for v in p),'Nonfinite source input')
    return dict(nodes=nodes,groups=groups)

def cycle(seq):
    seq=tuple(map(int,seq));require(len(seq)==3 and len(set(seq))==3,'Non-T3 or degenerate face')
    return min(seq[k:]+seq[:k] for k in range(3))

def material_binding(si,cj):
    require(type(si) is int and type(cj) is int and 0<=si<=40 and 0<=cj<=16,'Refined index')
    i,j=min(si//2,19),min(cj//2,7)
    return i,j,si/2-i,cj/2-j,0.0

def eval_binding(grid,b):
    i,j,u,v,offset=b;require(offset==0,'Only zero-offset mid-surface')
    return ((1-u)*(1-v)*grid[i,j]+u*(1-v)*grid[i+1,j]+
            (1-u)*v*grid[i,j+1]+u*v*grid[i+1,j+1])

def grid_from_patches(patches):
    p=np.asarray(patches,dtype=float);require(p.shape==(2,20,8,4,3) and np.isfinite(p).all(),'Patch source shape/finite')
    g=np.empty((2,21,9,3));g[:,:-1,:-1]=p[:,:,:,0];g[:,-1,:-1]=p[:,-1,:,1]
    g[:,:-1,-1]=p[:,:,-1,2];g[:,-1,-1]=p[:,-1,-1,3]
    require(np.array_equal(g[:,1:,:-1],p[:,:,:,1]) and np.array_equal(g[:,:-1,1:],p[:,:,:,2]) and
            np.array_equal(g[:,1:,1:],p[:,:,:,3]),'Disconnected bilinear source')
    return g

def make_reference(patches,coarse):
    g=grid_from_patches(patches);nodes={};material={};groups={label:[] for label in (*WINGS,OUTER)}
    def tag(s,i,j):return 1+s*41*17+i*17+j
    for side in (0,1):
        for i in range(41):
            for j in range(17):
                t=tag(side,i,j);b=material_binding(i,j);nodes[t]=tuple(eval_binding(g[side],b))
                material[t]=dict(side=side,refinedSpanIndex=i,refinedChordIndex=j,
                                 spanCell=b[0],chordCell=b[1],u=b[2],v=b[3],normalOffsetM=0.0)
    eid=0
    for side,label in enumerate(WINGS):
        for i in range(40):
            for j in range(16):
                a,b,c,d=tag(side,i,j),tag(side,i+1,j),tag(side,i+1,j+1),tag(side,i,j+1)
                for tri in ((a,b,c),(a,c,d)):
                    eid+=1;groups[label].append((eid,tri))
    oldtags=sorted({n for _,f in coarse['groups'][OUTER] for n in f})
    renumber={old:1395+k for k,old in enumerate(oldtags)}
    for old,new in renumber.items():nodes[new]=coarse['nodes'][old]
    for _,face in coarse['groups'][OUTER]:
        eid+=1;groups[OUTER].append((eid,tuple(renumber[v] for v in face)))
    require(len(nodes)==3474 and len(material)==1394 and len(oldtags)==2080,'Refined node/outer count')
    require([len(groups[k]) for k in (*WINGS,OUTER)]==[1280,1280,4156],'Refined face count')
    # Exact physical outer faces including orientation, independent of tag renumbering.
    old_outer=[tuple(coarse['nodes'][n] for n in f) for _,f in coarse['groups'][OUTER]]
    new_outer=[tuple(nodes[n] for n in f) for _,f in groups[OUTER]]
    require(old_outer==new_outer,'Outer boundary geometry/topology changed')
    for label in WINGS:
        edge=Counter()
        for _,face in groups[label]:
            p=np.array([nodes[v] for v in face]);require(np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))>1e-16,'Collapsed wing T3')
            for a,b in zip(face,face[1:]+face[:1]):edge[tuple(sorted((a,b)))]+=1
        require(set(edge.values())=={1,2} and sum(v==1 for v in edge.values())==112,'Open wing topology')
    return dict(nodes=nodes,groups=groups,material=material)

def validate_full_motion_bound(positions,times):
    require(positions.shape==(7681,2,21,9,3) and times.shape==(7681,),'Actual recorded array shapes')
    require(np.isfinite(times).all() and np.all(np.diff(times)>0) and abs(times[0])<1e-14 and abs(times[-1]-.48)<1e-12,'Actual clock/horizon')
    maximum=0.0
    for start in range(0,len(times),256):
        g=np.asarray(positions[start:start+256]);require(np.isfinite(g).all(),'Nonfinite actual motion')
        cross=g[:,:,:-1,:-1]-g[:,:,1:,:-1]-g[:,:,:-1,1:]+g[:,:,1:,1:]
        maximum=max(maximum,float(np.linalg.norm(cross,axis=-1).max()/4))
    return dict(sourceKnotCount=len(times),horizonS=float(times[-1]),
        coarseTriangleMaximumSameParameterEuclideanBoundM=maximum,
        refinedTriangleMaximumSameParameterEuclideanBoundM=maximum/4,
        proof='Bilinear cross term scales by 1/4 in each 2x2 subpanel; diagonal T3 error bound is ||cross||/4. Piecewise-linear time interpolation cannot exceed endpoint convex-norm bounds.',
        actualRecordedMotionChanged=False,normalOrForceEquivalenceClaimed=False)

def prepare():
    require(not (HERE/'candidate_input.json').exists(),'Preserve prior geometry preparation')
    sources=verify_sources();patches=json.loads((PACKET/'reference_bilinear_patches_t0.json').read_text())['controlPointsWorldM']
    coarse=read_inp(COARSE/'current_boundaries_GEOMETRY_ONLY.inp');ref=make_reference(patches,coarse)
    positions=np.load(PACKET/'recorded/positions_world_m.npy',mmap_mode='r');times=np.load(PACKET/'recorded/times_s.npy',mmap_mode='r')
    require(np.array_equal(positions[0],grid_from_patches(patches)),'T0 patch is not recorded T0')
    bound=validate_full_motion_bound(positions,times)
    material=HERE/'material_reference.json'
    material.write_text(json.dumps({'schema':'refined-bilinear-material-reference-v1','nodes':ref['material']},indent=2)+'\n')
    path=HERE/'current_boundaries_GEOMETRY_ONLY.inp'
    lines=['*Heading','** GEOMETRY ONLY, not CFD admitted. 2x2 material subpanels; same bilinear motion, finer T3 approximation.','*Part, name=CURRENT_FLUID_BOUNDARY_CANDIDATE','*Node']
    lines += [str(t)+', '+', '.join(format(float(v),'.17g') for v in p) for t,p in ref['nodes'].items()]
    for label,faces in ref['groups'].items():
        lines+=['*Element, type=S3, elset='+label]+[str(e)+', '+', '.join(map(str,f)) for e,f in faces]
    lines+=['*End Part','*Assembly, name=BOUNDARY_CANDIDATE','*Instance, name=BOUNDARY, part=CURRENT_FLUID_BOUNDARY_CANDIDATE','*End Instance','*End Assembly','']
    with path.open('x',encoding='utf8',newline='\n') as out:out.write('\n'.join(lines))
    parsed=read_inp(path);require(parsed['nodes']==ref['nodes'] and parsed['groups']==ref['groups'],'Exact written geometry readback')
    prior=json.loads((COARSE/'candidate_input.json').read_text())
    spec=dict(schema='refined-material-tet-candidate-v1',input=str(path),sha256=binding(path)['sha256'],
        inputNodes=len(ref['nodes']),inputWingTriangles=2560,inputOuterTriangles=4156,inputSurfaceTriangles=6716,
        domain=prior['domain'],physicalAmbientMps=[0,0,0],wingLabels=list(WINGS),
        sourcePatchPath=str(PACKET/'reference_bilinear_patches_t0.json'),sourcePatchSha256=SOURCE_HASHES[PACKET/'reference_bilinear_patches_t0.json'],
        materialReference=binding(material),sourceBindings=sources,fullRecordedGeometryBound=bound,
        sourcePanelResolution=[20,8],fluidSurfaceMaterialResolution=[40,16],subdivisionPerPanel=[2,2],
        originalTriangleSurfaceIdentical=False,recordedBilinearMotionUnchanged=True,outerGeometryTopologyUnchanged=True,
        wingSoftTargetM=.001,volumeGrowthRate=1.15,bulkMaximumM=.02,volumeFill='TET',prismLayers=0,
        normalFirstCellHeightSpecified=False,CFDAllowed=False,meshExecuted=False)
    with (HERE/'candidate_input.json').open('x',encoding='utf8') as out:json.dump(spec,out,indent=2);out.write('\n')
    print(json.dumps(dict(geometryPrepared=True,engineLaunched=False,inputNodes=3474,physicalWingTriangles=2560,approximation=bound)))

def reference():
    spec=json.loads((HERE/'candidate_input.json').read_text())
    require(binding(spec['input'])['sha256']==spec['sha256'],'Prepared geometry changed')
    require(binding(spec['materialReference']['path'])==spec['materialReference'],'Prepared material map changed')
    src=read_inp(spec['input']);src['material']={int(k):v for k,v in json.loads(Path(spec['materialReference']['path']).read_text())['nodes'].items()}
    return spec,src

if __name__=='__main__':prepare()
