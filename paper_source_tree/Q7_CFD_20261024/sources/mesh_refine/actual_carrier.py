"""Fail-closed complete new material-carrier validation of actual Prime arrays."""
from collections import Counter
import numpy as np
from refined_geometry import reference,require,cycle,WINGS,OUTER,COORD_TOL

def integers(value,name):
    a=np.asarray(value)
    require(a.ndim==1 and a.dtype.kind in 'iu' and a.dtype.kind!='b',name+' must be actual integer vector')
    require(np.all(a>=0),name+' negative identity/count')
    return a.astype(np.int64,copy=False)

def validate(actual,groups,*,post_volume=False,source=None):
    """No mutation/projection. Post-volume permits ONLY declared outer reversal."""
    if source is None:_,source=reference()
    expected=source['groups'];require(set(groups)==set(expected),'Complete three physical labels required')
    groups={k:integers(v,k).tolist() for k,v in groups.items()}
    assigned=[v for z in groups.values() for v in z]
    require(all(groups.values()) and len(set(assigned))==len(assigned),'Missing/overlapping actual label zones')
    ids=integers(actual['face_zonelet_ids'],'face_zonelet_ids').tolist()
    counts=integers(actual['num_nodes_per_face_zonelet'],'node counts').tolist()
    lengths=integers(actual['num_face_list_per_face_zonelet'],'face lengths').tolist()
    require(len(set(ids))==len(ids) and set(ids)==set(assigned),'Actual boundary label coverage')
    require(len(ids)==len(counts)==len(lengths),'Actual array count mismatch')
    xyz=np.asarray(actual['node_coords'],dtype=float);require(xyz.ndim==1 and len(xyz)%3==0,'Actual flat xyz vector required')
    xyz=xyz.reshape(-1,3);flat=integers(actual['face_list'],'face connectivity')
    require(np.isfinite(xyz).all() and sum(counts)==len(xyz) and sum(lengths)==len(flat),'Actual array finite/length mismatch')
    observed={k:[] for k in expected};used={k:set() for k in expected};maximum=0.;ns=fs=0
    for zone,n,f in zip(ids,counts,lengths):
        label=next(k for k,zs in groups.items() if zone in zs)
        allowed=sorted({v for _,face in expected[label] for v in face})
        points=np.array([source['nodes'][v] for v in allowed]);vertices=xyz[ns:ns+n]
        require(n>0,'Empty actual labelled carrier')
        # Bounded blocks avoid the full 2080x2080x3 temporary.
        nearest=[]
        for start in range(0,n,128):
            d=np.linalg.norm(vertices[start:start+128,None,:]-points[None,:,:],axis=-1)
            require(np.all((d<=COORD_TOL).sum(axis=1)==1),'Changed/ambiguous actual coordinate')
            nearest.extend(d.argmin(axis=1).tolist());maximum=max(maximum,float(d.min(axis=1).max()))
        require(len(set(nearest))==n,'Duplicated coordinate within actual zonelet')
        tags=np.array(allowed)[nearest];used[label].update(tags.tolist());faces=flat[fs:fs+f]
        require(f%4==0,'Truncated T3 connectivity')
        for row in faces.reshape(-1,4):
            require(row[0]==3 and len(set(row[1:].tolist()))==3 and np.all(row[1:]<n),'Actual non-T3/collapsed connectivity')
            observed[label].append(cycle(tags[row[1:]]))
        ns+=n;fs+=f
    for label,faces in expected.items():
        wanted=[tuple(reversed(f)) if post_volume and label==OUTER else f for _,f in faces]
        require(Counter(observed[label])==Counter(cycle(f) for f in wanted),'Changed or missing exact oriented faces: '+label)
        require(used[label]=={v for _,f in faces for v in f},'Incomplete material vertex coverage')
    return dict(schema='actual-refined-material-carrier-check-v1',passed=True,postVolume=post_volume,
        actualArraysChanged=False,maximumActualVertexErrorM=maximum,coordinateToleranceM=COORD_TOL,
        physicalWingTriangles=sum(len(expected[k]) for k in WINGS),outerTriangles=len(expected[OUTER]),
        outerOrientationParity=-1 if post_volume else 1,wingOrientationParity=1,
        surfaceComparedTo='new2x2 material carrier; not old640tri surface',CFDAllowed=False)
