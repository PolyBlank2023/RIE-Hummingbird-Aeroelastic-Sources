"""Explicit ROOT-owned16-rank boundary preparation/capture; no launch or flow.
Only call at the final T0 partition in ROOT's fresh owned CWD. This corrects the
sole cell type if solid, splits disconnected wing wall/shadow routes, freezes
repartitioning, loads the actual C16 capture DLL, captures all16 ranks and saves a
fresh pristine T0 case. Separate strict registration/route mapper remains required.
"""
import csv,hashlib,json,math,shutil,uuid
from pathlib import Path

CAPTURE_LIBRARY='D:/RIEudf/p16_499dbd57/capture16'
CAPTURE_SYMBOL='hb_capture_baffle_membership_parallel16_v1::capture16'
CAPTURE_SOURCE=Path('D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020/fluent_parallel16_source_20261020T014336Z/capture_parallel16.c')
PROVEN_SERIAL_ASSIGNMENT={2:0,5:0,7:1,8:1}
NODE_HEADER=['rank','compute_nodes','side','thread_id','shadow_thread_id','face_id','node_ordinal','node_id','x_m','y_m','z_m']
COMPLETE_HEADER=['rank','compute_nodes','side','thread_id','shadow_thread_id','face_count','node_occurrences','complete']

def require(value,message):
    if not value:raise ValueError(message)

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for b in iter(lambda:stream.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def binding(path):
    p=Path(path).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))

def read_rows(path,header):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream);require(reader.fieldnames==header,'Unexpected actual capture header: '+str(path))
        return list(reader)

def validate_rank_rows(rank,complete,nodes,assigned):
    """Validate real local captures;0-face local routes are explicitly valid."""
    require(len(complete)==4,'Actual rank must report all four local wall/shadow threads')
    lookup={int(r['thread_id']):r for r in complete}
    require(set(lookup)==set(assigned),'Actual rank completion lacks distinct assigned routes')
    for tid,row in lookup.items():
        shadow=int(row['shadow_thread_id']);faces=int(row['face_count']);occ=int(row['node_occurrences'])
        require(int(row['rank'])==rank and int(row['compute_nodes'])==16 and int(row['side'])==assigned[tid]
            and int(row['complete'])==1 and faces>=0 and occ==3*faces and shadow in assigned
            and assigned[shadow]==assigned[tid] and shadow!=tid
            and int(lookup[shadow]['shadow_thread_id'])==tid,'Actual local wall/shadow completion invalid')
    actual={tid:[] for tid in assigned};faces={}
    for row in nodes:
        tid=int(row['thread_id']);ordinal=int(row['node_ordinal']);face=int(row['face_id'])
        require(tid in assigned and int(row['rank'])==rank and int(row['compute_nodes'])==16
            and int(row['side'])==assigned[tid] and int(row['shadow_thread_id'])==int(lookup[tid]['shadow_thread_id'])
            and ordinal in (0,1,2) and face>=0 and int(row['node_id'])>=0
            and all(math.isfinite(float(row[k])) for k in ('x_m','y_m','z_m')),'Actual rank node row invalid')
        actual[tid].append(row);faces.setdefault((tid,face),[]).append(ordinal)
    for tid,row in lookup.items():
        require(len(actual[tid])==int(row['node_occurrences'])
            and sum(key[0]==tid for key in faces)==int(row['face_count']),'Actual local face/node counts disagree')
    require(all(sorted(v)==[0,1,2] for v in faces.values()),'Actual local capture is not unique T3 face occurrences')
    return dict(rank=rank,compute_nodes=16,localFaceOccurrences=sum(int(r['face_count']) for r in complete),
        localNodeOccurrences=len(nodes),explicitEmptyLocalRoutes=sum(int(r['face_count'])==0 for r in complete))

def prepare16physical_boundary(session,record,runtime,output):
    # Import only on the explicit call in the already owned engine.
    from ansys.fluent.core.services.field_data import SurfaceDataType
    runtime,output=Path(runtime).resolve(),Path(output).resolve()
    require(Path.cwd().resolve()==runtime,'Actual ROOT-owned Fluent CWD must equal explicit runtime')
    require(runtime.is_dir() and output.is_dir(),'Actual fresh runtime/output directories required')
    state=json.loads((output/'console_stage.json').read_text(encoding='utf-8-sig'))
    require(state.get('sessionReady') is True and state.get('processorCount')==16 and state.get('ownershipReleased') is False
        and Path(state.get('runtime','')).resolve()==runtime,'Require ROOT actual retained fresh sixteen-rank owner')
    require(abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Actual untouched T0 required for physical-boundary capture')
    capture_names=[stem+'_rank_'+str(rank)+'.csv' for rank in range(16) for stem in ('baffle_capture_nodes','baffle_capture_complete')]
    other_names=['wing_zone_membership.csv','capture_context_parallel16.json','pristine_t0_parallel16.cas.h5']
    snapshot=output/'capture_t0_parallel16'
    require(not snapshot.exists() and not any((runtime/n).exists() for n in capture_names+other_names),
        'Preserve existing capture/case; use a fresh owned capture CWD')
    par=session.settings.parallel
    if par.load_balance.dynamic_mesh.auto.is_active():par.load_balance.dynamic_mesh.auto=False
    par.load_balance.dynamic_mesh.use=False;par.load_balance.mesh_adaption.use=False;par.partition.auto.case_file=False
    require(par.load_balance.dynamic_mesh.use.get_state() is False and par.load_balance.mesh_adaption.use.get_state() is False
        and par.partition.auto.case_file.get_state() is False,'Actual repartition/load-balance disable readback failed')
    record('actual16_fixed_final_partition_controls',dict(partition=par.partition.get_state(),loadBalance=par.load_balance.get_state()))
    cz=session.settings.setup.cell_zone_conditions
    solid=list(cz.solid.get_object_names());fluid=list(cz.fluid.get_object_names())
    record('actual16_cell_zone_types_before',dict(solid=solid,fluid=fluid))
    require((len(solid)==1 and not fluid) or (len(fluid)==1 and not solid),'Exactly one sole volume cell zone required')
    if solid:record('actual16_correct_sole_cell_zone_to_fluid',cz.set_zone_type(zone_list=solid,new_type='fluid'))
    actual_fluid=list(cz.fluid.get_object_names())
    require(len(actual_fluid)==1 and not list(cz.solid.get_object_names()),'Actual sole cell type did not read back as fluid')
    def classify():
        info=session.fields.field_info.get_surfaces_info()
        names=[n for n,r in info.items() if r.get('zone_type')=='wall' and r.get('type')=='zone-surf']
        data=session.fields.field_data.get_surface_data(data_types=[SurfaceDataType.Vertices],surfaces=names)
        rows=[];pad=1e-5 # Float32 classification only; never registration tolerance.
        for name in names:
            a=data[name][SurfaceDataType.Vertices]
            require(len(a.shape)==2 and a.shape[1]==3 and len(a)>0,'Actual wall vertex array malformed: '+name)
            lo,hi=a.min(axis=0),a.max(axis=0);side=None
            wing=(lo[0]>=-.0001-pad and hi[0]<=.0044+pad and lo[2]>=.2056-pad and hi[2]<=.225+pad
                and lo[1]>=-.085-pad and hi[1]<=.085+pad)
            if wing:
                if hi[1]<=-.015+pad:side=0
                elif lo[1]>=.015-pad:side=1
                elif lo[1]<-.015 and hi[1]>.015:side='merged'
                else:raise ValueError('Ambiguous actual wing bounds: '+name)
            rows.append(dict(name=name,zoneId=int(info[name]['zone_id']),side=side,bboxLowM=lo.tolist(),bboxHighM=hi.tolist(),classificationDtype=str(a.dtype)))
        return info,rows
    info,before=classify();record('actual16_wall_classification_before',dict(surfaces=info,classification=before))
    merged=[r for r in before if r['side']=='merged' and not r['name'].endswith('-shadow')]
    require(len(merged) in (0,1),'Unexpected merged wing boundary; inspect actual zones')
    if merged:
        record('actual16_separate_disconnected_wing_regions',session.settings.mesh.modify_zones.sep_face_zone_region(face_zone_name=merged[0]['name'],move_faces=True))
        info,after=classify()
    else:
        after=before # Improved T0 mesh-only export already has four physical walls.
    record('actual16_wall_classification_after',dict(surfaces=info,classification=after))
    require(not any(r['side']=='merged' for r in after),'Merged wing wall remains after actual separation')
    wings=[r for r in after if r['side'] in (0,1)]
    require(len(wings)==4 and all(sum(r['side']==s for r in wings)==2 for s in (0,1)),'Expected actual two-sided wall/shadow pair for each wing')
    assigned={r['zoneId']:r['side'] for r in wings}
    require(assigned==PROVEN_SERIAL_ASSIGNMENT,
        'Actual wing IDs/side mapping differs from original serial2/5/7/8: preserve capture and obtain fresh strict serial registration; never reuse old route IDs')
    assignment=runtime/'wing_zone_membership.csv'
    with assignment.open('x',newline='',encoding='ascii') as stream:
        w=csv.writer(stream);w.writerow(['side','thread_id']);w.writerows(sorted((s,t) for t,s in assigned.items()))
    record('actual16_capture_library_load',session.execute_tui('/define/user-defined/compiled-functions load "'+CAPTURE_LIBRARY+'"'))
    record('actual16_capture_exact_on_demand_symbol',session.execute_tui('/define/user-defined/execute-on-demand "'+CAPTURE_SYMBOL+'"'))
    ranks=[]
    for rank in range(16):
        nodes=read_rows(runtime/('baffle_capture_nodes_rank_'+str(rank)+'.csv'),NODE_HEADER)
        complete=read_rows(runtime/('baffle_capture_complete_rank_'+str(rank)+'.csv'),COMPLETE_HEADER)
        ranks.append(validate_rank_rows(rank,complete,nodes,assigned))
    record('actual16_capture_local_completion_validation',ranks)
    case=runtime/'pristine_t0_parallel16.cas.h5'
    record('actual16_save_pristine_partitioned_t0',session.settings.file.write_case(file_name=str(case)))
    context=dict(compute_nodes=16,dimension=3,synthetic=False,node_id_scope='rank_local_capture_no_global_assumption',
        capturedRanks=list(range(16)),captureRunId=uuid.uuid4().hex,captureOrigin='actual_fluent_final_partition_sixteen_rank_capture',
        capturedAfterFinalPartitioning=True,captureSourceSha256=sha(CAPTURE_SOURCE),repartitioning_disabled=True,
        dynamic_load_balancing_disabled=True,actualWingAssignment=assigned,rankCompletion=ranks,
        partitionedCase=binding(case),captureInputBindings=[binding(runtime/n) for n in ['wing_zone_membership.csv']+capture_names],
        productionRouteContextComplete=False,strictSerialBoundaryUnionAnd39InputBindingsStillRequired=True,
        nodeGlobalIdentityAssumed=False,registrationRun=False,motionHooked=False,flowCalculated=False,volumeOrQualityQualified=False)
    (runtime/'capture_context_parallel16.json').write_text(json.dumps(context,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    snapshot.mkdir()
    for name in ['wing_zone_membership.csv','capture_context_parallel16.json']+capture_names:shutil.copy2(runtime/name,snapshot/name)
    result=dict(case=str(case),captureDirectory=str(snapshot),runtime=str(runtime),fluidCellZone=actual_fluid[0],actualWingZones=wings,
        captureLibrary=CAPTURE_LIBRARY,captureSymbol=CAPTURE_SYMBOL,allSixteenLocalCompletionsValidated=True,
        registrationRun=False,motionHooked=False,flowCalculated=False,volumeOrQualityQualified=False,
        strictOriginalSerialBoundaryUnionStillRequired=True,source=binding(__file__))
    record('actual16_physical_boundary_capture_complete',result)
    return result

prepare=prepare16physical_boundary
