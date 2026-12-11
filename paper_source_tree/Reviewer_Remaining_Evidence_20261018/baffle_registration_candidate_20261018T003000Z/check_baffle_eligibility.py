"""Fail-closed source candidate: thread/face/node coverage and CURRENT UDF limits.

Uses future actual capture files + unchanged inverse-bilinear registrar outputs.
No solver/SDK import, table load, motion computation or real zone IDs supplied.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,itertools
from pathlib import Path

OFFSET_LIMIT_M=1e-10
TANGENTIAL_LIMIT_M=1e-8
COORDINATE_DUPLICATE_LIMIT_M=1e-12
SIDES={0:'left',1:'right'}
CALLBACK={0:'hb_elastic12_left_v1',1:'hb_elastic12_right_v1'}
CURRENT_PACKET=Path('D:/A_paper_revision_RIE/ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d')
class EligibilityError(ValueError):pass

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rows(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def require(ok,message):
    if not ok:raise EligibilityError(message)

def check_context(context):
    require(context.get('compute_nodes')==1,'Only one compute node is admitted; partition/MPI ID remapping is unqualified')
    require(context.get('node_id_scope')=='one_compute_node_only','Explicit single-compute-node ID scope required')
    require(context.get('dimension')==3,'Actual 3D capture required')
    require(context.get('partition_mapping_qualified') is False,'This candidate establishes no partition/global-ID mapping')
    require(isinstance(context.get('synthetic'),bool),'Explicit actual versus synthetic capture classification required')

def colocated_pairs(left,right,coordinates,side):
    """Bounded spatial bins; no quadratic scan of all wall/shadow nodes."""
    bins={};tol=COORDINATE_DUPLICATE_LIMIT_M
    for node in right:
        key=tuple(math.floor(v/tol) for v in coordinates[side,node])
        bins.setdefault(key,[]).append(node)
        require(len(bins[key])<=64,'Ambiguous dense duplicated-node bin; require actual topology diagnosis')
    count=0
    for node in left:
        xyz=coordinates[side,node];key=tuple(math.floor(v/tol) for v in xyz)
        for offset in itertools.product([-1,0,1],repeat=3):
            for other in bins.get(tuple(a+b for a,b in zip(key,offset)),[]):
                count+=max(abs(x-y) for x,y in zip(xyz,coordinates[side,other]))<=tol
    return count

def check(assignments,capture,complete,bindings,registration):
    zones={}
    for row in assignments:
        s,t=int(row['side']),int(row['thread_id'])
        require(s in SIDES and t>0,'Invalid wing/zone assignment')
        require(t not in zones,'Zone assigned more than once or across wings')
        zones[t]=s
    require(set(zones.values())=={0,1},'Both separate wing assignments required')
    require(len(zones)<=64,'Capture candidate capacity exceeded')
    completed={}
    for row in complete:
        t=int(row['thread_id']);s=int(row['side']);sh=int(row['shadow_thread_id'])
        require(t in zones and zones[t]==s and t not in completed,'Wrong/duplicate completion zone')
        require(int(row['complete'])==1 and int(row['face_count'])>0 and int(row['node_occurrences'])>0,'Incomplete/empty zone capture')
        completed[t]=(sh,int(row['face_count']),int(row['node_occurrences']))
    require(set(completed)==set(zones),'Missing or extra completed zones')
    for t,(shadow,_,_) in completed.items():
        if shadow!=-1:
            require(shadow in zones,'Wall shadow is absent from explicit assignment/capture')
            require(zones[shadow]==zones[t],'Wall/shadow assigned to different wings')
            require(completed[shadow][0]==t and shadow!=t,'Wall/shadow pairing is nonreciprocal')
    coordinates={};members={t:set() for t in zones};faces={t:set() for t in zones};occ={t:0 for t in zones}
    node_sides={}
    for row in capture:
        s,t,node,face=int(row['side']),int(row['thread_id']),int(row['node_id']),int(row['face_id'])
        require(t in zones and zones[t]==s,'Captured zone/wing routing mismatch')
        require(int(row['shadow_thread_id'])==completed[t][0],'Captured shadow relation changed')
        require(node>=0 and face>=0,'Negative node/face identity')
        xyz=tuple(float(row[k]) for k in ['x_m','y_m','z_m'])
        require(all(math.isfinite(v) for v in xyz),'Nonfinite actual node coordinate')
        require(node not in node_sides or node_sides[node]==s,'Ambiguous node ID shared across left/right; reject')
        node_sides[node]=s;key=(s,node)
        require(key not in coordinates or max(abs(a-b) for a,b in zip(coordinates[key],xyz))<=COORDINATE_DUPLICATE_LIMIT_M,'Same wing/node ID has inconsistent coordinates')
        coordinates[key]=xyz;members[t].add(node);faces[t].add(face);occ[t]+=1
    for t,(_,nf,no) in completed.items():
        require(len(faces[t])==nf and occ[t]==no,'Capture truncation or face/occurrence coverage mismatch')
    parsed={}
    for row in bindings:
        s,node,i,j=int(row['side']),int(row['node_id']),int(row['span_cell']),int(row['chord_cell'])
        u,v,o=float(row['span_weight']),float(row['chord_weight']),float(row['normal_offset_m'])
        require(s in SIDES and node>=0 and 0<=i<20 and 0<=j<8,'Invalid native binding topology')
        require(all(math.isfinite(x) for x in [u,v,o]) and 0<=u<=1 and 0<=v<=1,'Nonfinite/out-of-range registration weight')
        require(abs(o)<=OFFSET_LIMIT_M,'Zero-offset guard exceeded; no wall-thickness reinterpretation')
        require((s,node) not in parsed,'Duplicate binding key')
        parsed[s,node]=(i,j,u,v,o)
    require(set(parsed)==set(coordinates),'Node binding coverage differs from complete wall/shadow capture')
    allowed_offset=float(registration['maximum_allowed_normal_offset_m'])
    tangential_guard=float(registration['tangential_tolerance_m'])
    reported_tangential=float(registration['maximum_tangential_error_m'])
    reported_offset=float(registration['maximum_normal_offset_m'])
    require(all(math.isfinite(v) for v in [allowed_offset,tangential_guard,reported_tangential,reported_offset]),'Nonfinite registrar guard/maximum')
    require(0<=allowed_offset<=OFFSET_LIMIT_M and 0<=tangential_guard<=TANGENTIAL_LIMIT_M,'Registrar guards are weaker than current mid-surface policy')
    require(0<=reported_tangential<=tangential_guard,'Negative or inconsistent tangential maximum')
    require(0<=reported_offset<=allowed_offset,'Negative or inconsistent normal-offset maximum')
    require(max(abs(v[-1]) for v in parsed.values())==reported_offset,'Reported normal-offset maximum differs from actual bindings')
    coverage=[]
    for s,name in SIDES.items():
        tids=sorted(t for t,v in zones.items() if v==s);pairs=[]
        for t in tids:
            shadow=completed[t][0]
            if shadow!=-1 and t<shadow:
                shared=members[t]&members[shadow]
                duplicated=colocated_pairs(members[t]-shared,members[shadow]-shared,coordinates,s)
                pairs.append({'wallAndShadowThreadIds':[t,shadow],'sharedNodeIdCount':len(shared),'distinctIdColocatedNodePairCount':duplicated})
        coverage.append({'side':s,'wing':name,'threadIds':tids,'uniqueNodes':len({n for t in tids for n in members[t]}),
          'membersByThread':{str(t):sorted(members[t]) for t in tids},'bafflePairs':pairs,'requiredCurrentCallback':CALLBACK[s]})
    current=all(len(c['threadIds'])==1 for c in coverage) and all(v[0]==-1 for v in completed.values())
    return {'schema':'baffle-registration-source-eligibility-v1','declaredCaptureAndBindingCoverageConsistent':True,
      'perWingCoverage':coverage,'currentOneThreadUdfEligible':current,
      'currentUdfIneligibilityReasons':[] if current else ['Current hb_apply accepts exactly one thread ID per side; wall/shadow/multiple threads require a separately implemented, compiled and preview-verified routing extension. Shared node IDs alone do not prove dynamic-thread behavior; duplicated node IDs require both zone callbacks.'],
      'runtimeAdmissionGranted':False,'FluentHookOrNodeMotionValidated':False,'flowIterations':0,'parallelPartitionIdCoverageQualified':False,
      'scope':'Offline declared-zone coverage only. Actual geometric completeness of wing-zone assignment, serial node identity stability, callback scheduling, shared-node motion and volume quality require the actual case and mesh-only preview.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--assignment',type=Path,required=True);p.add_argument('--capture',type=Path,required=True);p.add_argument('--complete',type=Path,required=True);p.add_argument('--bindings',type=Path,required=True);p.add_argument('--registration-manifest',type=Path,required=True);p.add_argument('--capture-context',type=Path,required=True);p.add_argument('--case-file',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();require(not a.output.exists(),'Preserve existing eligibility output; choose a fresh path')
    context=json.loads(a.capture_context.read_text(encoding='utf-8-sig'));check_context(context)
    require(sha(a.case_file)==context['mesh_case_sha256'],'Capture case hash mismatch')
    require(sha(a.capture)==context['capture_csv_sha256'] and sha(a.complete)==context['complete_csv_sha256'] and sha(a.assignment)==context['assignment_csv_sha256'],'Capture-context hashes do not bind these actual inputs')
    registration=json.loads(a.registration_manifest.read_text(encoding='utf-8-sig'))
    require(sha(a.bindings)==registration['bindings_sha256'],'Registrar binding hash mismatch')
    require(sha(a.capture)==registration['captured_nodes_sha256'],'Registrar did not consume this exact thread-aware capture CSV')
    require(sha(CURRENT_PACKET/'register_surface_nodes_original.py')==registration['registration_source_sha256'],'Not the unchanged current registrar source')
    require(sha(CURRENT_PACKET/'transfer_manifest.json')==registration['source_transfer_manifest_sha256'],'Registration belongs to a different transfer source')
    report=check(rows(a.assignment),rows(a.capture),rows(a.complete),rows(a.bindings),registration)
    report['captureClassification']='synthetic_fixture_only' if context['synthetic'] else 'declared_actual_capture_not_hook_validated'
    report['inputBindings']=[{'path':str(f.resolve()),'sha256':sha(f)} for f in [a.assignment,a.capture,a.complete,a.bindings,a.registration_manifest,a.capture_context,a.case_file]]
    a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps({'currentOneThreadUdfEligible':report['currentOneThreadUdfEligible'],'runtimeAdmissionGranted':False}))
if __name__=='__main__':main()
