"""Fresh serial complete-boundary registration for the NEW refined material nodes.

No old serial capture/bindings or inferred global Fluent IDs are used. Every wall
and shadow must cover the complete new triangulation with opposite winding.
"""
from pathlib import Path
from collections import Counter
import argparse,csv,itertools,json,math
from refined_geometry import reference,binding,require,cycle,COORD_TOL,WINGS

def rows(path):
    with Path(path).open(encoding='utf8-sig',newline='') as f:return list(csv.DictReader(f))

def integer(value):
    s=str(value);require(s==str(int(s)),'Noncanonical captured integer');return int(s)

def point(row):
    p=tuple(float(row[k]) for k in ('x_m','y_m','z_m'))
    require(all(math.isfinite(v) for v in p),'Nonfinite capture');return p

def make_locator(src):
    bins={}
    for tag,m in src['material'].items():
        p=src['nodes'][tag];key=(m['side'],tuple(math.floor(v/COORD_TOL) for v in p))
        bins.setdefault(key,[]).append(tag)
    def locate(side,p):
        key=tuple(math.floor(v/COORD_TOL) for v in p);matches=[]
        for d in itertools.product((-1,0,1),repeat=3):
            for tag in bins.get((side,tuple(a+b for a,b in zip(key,d))),[]):
                if max(abs(a-b) for a,b in zip(src['nodes'][tag],p))<=COORD_TOL:matches.append(tag)
        require(len(matches)==1,'Captured node is absent/ambiguous on NEW material carrier')
        return matches[0]
    return locate

def validate_serial(assignments,capture,complete,*,source=None):
    if source is None:_,source=reference()
    locate=make_locator(source);zones={}
    for r in assignments:
        side,zone=integer(r['side']),integer(r['thread_id'])
        require(side in (0,1) and zone>0 and zone not in zones,'Invalid/duplicate actual wing assignment');zones[zone]=side
    require(len(zones)==4 and all(list(zones.values()).count(s)==2 for s in (0,1)),'All four actual walls/shadows required')
    done={}
    for r in complete:
        side,zone,shadow=(integer(r[k]) for k in ('side','thread_id','shadow_thread_id'))
        nf,no=integer(r['face_count']),integer(r['node_occurrences'])
        require(zone in zones and zones[zone]==side and zone not in done and integer(r['complete'])==1,'Wrong/incomplete actual serial capture')
        require(nf==len(source['groups'][WINGS[side]]) and no==3*nf,'Incomplete refined wing face count')
        done[zone]=(shadow,nf,no)
    require(set(done)==set(zones),'Missing serial complete zone')
    for zone,(shadow,_,_) in done.items():
        require(shadow in zones and shadow!=zone and zones[shadow]==zones[zone] and done[shadow][0]==zone,'Nonreciprocal/cross-wing shadow')
    faces={z:{} for z in zones};coords={};node_tags={};node_sides={};occ=Counter();maximum=0.
    for r in capture:
        s,z,node,face=(integer(r[k]) for k in ('side','thread_id','node_id','face_id'))
        require(z in zones and zones[z]==s and integer(r['shadow_thread_id'])==done[z][0] and min(node,face)>=0,'Wrong actual node/thread identity')
        require(node not in node_sides or node_sides[node]==s,'Serial NODE_ID aliases left/right');node_sides[node]=s
        p=point(r);tag=locate(s,p);key=(s,node)
        require(key not in node_tags or node_tags[key]==tag,'One actual ID maps to different material nodes')
        require(key not in coords or max(abs(a-b) for a,b in zip(coords[key],p))<=COORD_TOL,'Inconsistent actual coordinate')
        node_tags[key]=tag;coords[key]=p;occ[z]+=1
        seq=faces[z].setdefault(face,[])
        if 'node_ordinal' in r:require(integer(r['node_ordinal'])==len(seq),'Out-of-order/duplicate actual node ordinal')
        seq.append(tag);maximum=max(maximum,max(abs(a-b) for a,b in zip(source['nodes'][tag],p)))
    parity={};used={}
    for z,s in zones.items():
        require((len(faces[z]),occ[z])==done[z][1:],'Truncated actual face capture')
        actual=Counter(cycle(seq) for seq in faces[z].values())
        positive=Counter(cycle(f) for _,f in source['groups'][WINGS[s]])
        negative=Counter(cycle(tuple(reversed(f))) for _,f in source['groups'][WINGS[s]])
        require(actual in (positive,negative),'Actual full NEW surface topology/winding differs')
        parity[z]=1 if actual==positive else -1
        used[z]=set(v for f in faces[z].values() for v in f)
        require(used[z]=={t for t,m in source['material'].items() if m['side']==s},'Missing refined material nodes')
    require(all(parity[z]==-parity[done[z][0]] for z in zones),'Wall and shadow do not have opposite full winding')
    out=[]
    for (s,node),tag in sorted(node_tags.items()):
        m=source['material'][tag];out.append((s,node,m['spanCell'],m['chordCell'],m['u'],m['v'],0.0))
    proof=dict(schema='complete-refined-serial-boundary-v1',passed=True,classification='pure_geometry_check_no_execution_claim',
        physicalWingTriangles=sum(len(source['groups'][k]) for k in WINGS),
        expectedUniqueMaterialVertices=len(source['material']),actualUniqueFluentSideNodeKeys=len(out),
        actualUniqueMaterialVertices=len(set(node_tags.values())),maximumActualCoordinateErrorM=maximum,
        coordinateToleranceM=COORD_TOL,wallShadowOppositeWinding=True,completeNewMaterialCoverage=True,
        perZone=[dict(threadId=z,side=zones[z],shadowThreadId=done[z][0],physicalTriangles=done[z][1],
                      geometricMaterialVertices=len(used[z]),orientationParity=parity[z]) for z in sorted(zones)],
        FluentNodeMotionValidated=False,CFDAllowed=False)
    return out,proof

def verify_context(c,paths):
    require(c.get('synthetic') is False and c.get('compute_nodes')==1 and c.get('dimension')==3,'Fresh actual serial3D context required')
    require(c.get('node_id_scope')=='one_compute_node_only' and c.get('captureOrigin')=='actual_refined_material_serial_T0','Wrong new serial capture origin')
    require(c.get('flowTimeS')==0 and c.get('capturedAfterFinalPartitioning') is True,'Untouched final serial T0 required')
    require(c.get('allWingWallShadowZonesIncluded') is True,'Actual wall/shadow assignment completeness required')
    require(c.get('repartitioning_disabled') is True and c.get('dynamic_load_balancing_disabled') is True and
            c.get('remeshing_disabled') is True and c.get('layering_disabled') is True,'Fixed captured mesh required')
    require(len(paths)==len({str(Path(p).resolve()) for p in paths}),'Repeated actual input path')
    require(c.get('inputBindings')==[binding(p) for p in paths],'Exact actual capture/case input bindings required')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('assignment','capture','complete','case','context','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();require(not a.output.exists(),'Preserve prior actual registration')
    spec,src=reference();paths=[a.assignment,a.capture,a.complete,a.case]
    context=json.loads(a.context.read_text(encoding='utf8-sig'));verify_context(context,paths)
    require(context.get('geometryInput')==binding(spec['input']),'Serial context belongs to different material geometry')
    actualrows,proof=validate_serial(rows(a.assignment),rows(a.capture),rows(a.complete),source=src)
    require(set(context['actualWingWallZoneIds'])=={r['threadId'] for r in proof['perZone']},'Actual zone inventory differs')
    a.output.mkdir(parents=True)
    route=a.output/'node_bindings.csv'
    with route.open('x',encoding='ascii',newline='') as f:
        w=csv.writer(f);w.writerow(['side','node_id','span_cell','chord_cell','span_weight','chord_weight','normal_offset_m']);w.writerows(actualrows)
    report=dict(schema='refined-material-serial-registration-v1',captureClassification='actual_source_bound_serial_T0',
        inputBindings=[binding(p) for p in paths+[a.context]],geometryInput=binding(spec['input']),materialReference=spec['materialReference'],
        captured_nodes_sha256=binding(a.capture)['sha256'],bindings_sha256=binding(route)['sha256'],
        registration_source_sha256=binding(__file__)['sha256'],maximum_tangential_error_m=proof['maximumActualCoordinateErrorM'],
        tangential_tolerance_m=COORD_TOL,maximum_normal_offset_m=0.0,maximum_allowed_normal_offset_m=1e-10,
        unique_nodes=len(actualrows),completeNewMaterialBoundaryProof=proof,Fluent_node_motion_verified=False,
        runtimeAdmissionGranted=False,flowIterations=0)
    with (a.output/'registration_manifest.json').open('x',encoding='utf8') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(dict(actualRegistrationPrepared=True,uniqueCapturedFluentNodes=len(actualrows),CFDAllowed=False)))

if __name__=='__main__':main()
