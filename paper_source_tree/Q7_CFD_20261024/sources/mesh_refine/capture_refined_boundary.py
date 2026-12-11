"""Explicit call in a fresh root-owned Fluent session; never launches a solver.

Classifies every actual wall using observed bounds, splits a merged wing if
necessary, writes fresh assignments and captures. This is preparation only;
new serial registration, complete parallel union and mesh-motion gates follow.
"""
from pathlib import Path
import csv,json,uuid
import numpy as np
from refined_geometry import require,reference,binding,WINGS,OUTER,HERE

SERIAL_SOURCE=Path('D:/A_paper_revision_RIE/Reviewer_Remaining_Evidence_20261018/baffle_registration_candidate_20261018T003000Z/capture_baffle_membership_candidate.c')
PARALLEL_SOURCE=Path('D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020/fluent_parallel16_source_20261020T014336Z/capture_parallel16.c')

def prepare(session,record,runtime,output,*,compute_nodes,capture_library,capture_symbol,compiled_source_binding):
    from ansys.fluent.core.services.field_data import SurfaceDataType
    require(compute_nodes in (1,16),'Only serial or fixed16 capture is prepared')
    runtime,output=Path(runtime).resolve(),Path(output).resolve()
    require(Path.cwd().resolve()==runtime and runtime.is_dir() and output.is_dir(),'Actual owner CWD must match runtime')
    state=json.loads((output/'console_stage.json').read_text(encoding='utf8-sig'))
    require(state.get('sessionReady') is True and state.get('processorCount')==compute_nodes and
            state.get('ownershipReleased') is False and Path(state.get('runtime','')).resolve()==runtime,'Fresh retained actual owner required')
    require(abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Only actual untouched T0')
    source=SERIAL_SOURCE if compute_nodes==1 else PARALLEL_SOURCE
    require(compiled_source_binding==binding(source),'Capture compile must bind exact unchanged source')
    require(str(capture_library) and str(capture_symbol),'Actual independently admitted compiled capture library/symbol required')
    names=(['baffle_capture_nodes.csv','baffle_capture_complete.csv'] if compute_nodes==1 else
           [f'baffle_capture_{kind}_rank_{r}.csv' for r in range(16) for kind in ('nodes','complete')])
    require(not any((runtime/n).exists() for n in names+['wing_zone_membership.csv']),'Use fresh capture files; preserve previous evidence')
    spec,src=reference();par=session.settings.parallel
    if par.load_balance.dynamic_mesh.auto.is_active():par.load_balance.dynamic_mesh.auto=False
    par.load_balance.dynamic_mesh.use=False;par.load_balance.mesh_adaption.use=False;par.partition.auto.case_file=False
    require(par.load_balance.dynamic_mesh.use.get_state() is False and par.load_balance.mesh_adaption.use.get_state() is False and
            par.partition.auto.case_file.get_state() is False,'Fixed partition controls did not read back')
    dm=session.settings.setup.dynamic_mesh;dm.enabled=True
    require(dm.enabled.get_state() is True,'Actual dynamic-mesh preparation enable failed')
    dm.methods.remeshing.enabled=False;dm.methods.layering.enabled=False
    require(dm.methods.remeshing.enabled.get_state() is False and dm.methods.layering.enabled.get_state() is False,'Mesh identity controls failed')
    record('refined_fixed_partition_readback',dict(parallel=par.get_state(),dynamicMesh=dm.get_state()))
    cz=session.settings.setup.cell_zone_conditions;solid=list(cz.solid.get_object_names());fluid=list(cz.fluid.get_object_names())
    require((len(solid)==1 and not fluid) or (len(fluid)==1 and not solid),'Exactly one actual volume required')
    if solid:record('refined_sole_volume_to_fluid',cz.set_zone_type(zone_list=solid,new_type='fluid'))
    require(len(cz.fluid.get_object_names())==1 and not cz.solid.get_object_names(),'Actual fluid volume type failed')
    wing_bounds=[]
    for label in WINGS:
        p=np.array([src['nodes'][v] for v in sorted({v for _,f in src['groups'][label] for v in f})]);wing_bounds.append((p.min(axis=0),p.max(axis=0)))
    outer=np.array([src['nodes'][v] for v in sorted({v for _,f in src['groups'][OUTER] for v in f})]);outerbounds=(outer.min(axis=0),outer.max(axis=0))
    def classify():
        info=session.fields.field_info.get_surfaces_info()
        names=[n for n,r in info.items() if r.get('zone_type') in ('wall','pressure-outlet') and r.get('type')=='zone-surf']
        observed=session.fields.field_data.get_surface_data(data_types=[SurfaceDataType.Vertices],surfaces=names)
        records=[];pad=1e-5 # Float32 classification only; strict registration still1e-12.
        for name in names:
            p=np.asarray(observed[name][SurfaceDataType.Vertices]);require(p.ndim==2 and p.shape[1]==3 and len(p)>0 and np.isfinite(p).all(),'Actual wall vertex readback invalid')
            lo,hi=p.min(axis=0),p.max(axis=0)
            match=[side for side,(a,b) in enumerate(wing_bounds) if np.all(np.abs(lo-a)<=pad) and np.all(np.abs(hi-b)<=pad)]
            union=(np.minimum(wing_bounds[0][0],wing_bounds[1][0]),np.maximum(wing_bounds[0][1],wing_bounds[1][1]))
            if len(match)==1:kind=match[0]
            elif np.all(np.abs(lo-union[0])<=pad) and np.all(np.abs(hi-union[1])<=pad):kind='merged'
            elif np.all(np.abs(lo-outerbounds[0])<=pad) and np.all(np.abs(hi-outerbounds[1])<=pad):kind='outer'
            else:raise ValueError('Unexpected wall geometry; cannot silently omit: '+name)
            require(kind=='outer' or info[name]['zone_type']=='wall','Wing boundary must remain a wall')
            records.append(dict(name=name,zoneId=int(info[name]['zone_id']),side=kind,actualZoneType=info[name]['zone_type'],bboxLowM=lo.tolist(),bboxHighM=hi.tolist(),classificationToleranceM=pad))
        return records
    before=classify();record('refined_all_actual_wall_classification_before',before)
    merged=[r for r in before if r['side']=='merged' and not r['name'].endswith('-shadow')]
    require(len(merged) in (0,1),'Unexpected merged wing topology')
    if merged:record('refined_split_disconnected_wing_regions',session.settings.mesh.modify_zones.sep_face_zone_region(face_zone_name=merged[0]['name'],move_faces=True))
    after=classify();record('refined_all_actual_wall_classification_after',after)
    require(not any(r['side']=='merged' for r in after),'Actual wing split incomplete')
    wings=[r for r in after if r['side'] in (0,1)]
    require(len(wings)==4 and all(sum(r['side']==s for r in wings)==2 for s in (0,1)),'All four actual refined wall/shadow zones required')
    assigned={r['zoneId']:r['side'] for r in wings};require(len(assigned)==4,'Duplicate actual wall identity')
    assignment=runtime/'wing_zone_membership.csv'
    with assignment.open('x',encoding='ascii',newline='') as f:
        w=csv.writer(f);w.writerow(['side','thread_id']);w.writerows(sorted((s,z) for z,s in assigned.items()))
    record('refined_capture_load',session.execute_tui('/define/user-defined/compiled-functions load "'+str(capture_library).replace('\\','/')+'"'))
    record('refined_capture_execute',session.execute_tui('/define/user-defined/execute-on-demand "'+capture_symbol+'"'))
    require(all((runtime/n).is_file() for n in names),'Actual new capture/completion files missing')
    case=runtime/('refined_partition_'+str(compute_nodes)+'_T0_'+uuid.uuid4().hex[:8]+'.cas.h5')
    record('refined_save_actual_capture_case',session.settings.file.write_case(file_name=str(case)))
    context=dict(compute_nodes=compute_nodes,dimension=3,synthetic=False,flowTimeS=0,
        node_id_scope='one_compute_node_only' if compute_nodes==1 else 'rank_local_capture_no_global_assumption',
        captureOrigin='actual_refined_material_serial_T0' if compute_nodes==1 else 'actual_refined_material_final_partition_sixteen_rank_T0',
        capturedAfterFinalPartitioning=True,captureRunId=uuid.uuid4().hex,capturedRanks=list(range(compute_nodes)),
        allWingWallShadowZonesIncluded=True,actualWingWallZoneIds=sorted(assigned),actualAllWallClassification=after,
        repartitioning_disabled=True,dynamic_load_balancing_disabled=True,remeshing_disabled=True,layering_disabled=True,
        geometryInput=binding(spec['input']),captureSource=binding(source),partitionedCase=binding(case),
        noOldSerialIdentityReused=True,actualOwner=str(output),runtimeAdmissionGranted=False)
    if compute_nodes==1:context['inputBindings']=[binding(x) for x in [assignment,runtime/names[0],runtime/names[1],case]]
    else:
        context['actualCaptureBindings']=[binding(runtime/n) for n in ['wing_zone_membership.csv']+names]
        context['inputBindingsPendingNewSerialEvidence']=True
    path=runtime/(f'refined_capture_context_1.json' if compute_nodes==1 else f'refined_capture_context_16_{uuid.uuid4().hex[:8]}.json')
    with path.open('x',encoding='utf8') as f:json.dump(context,f,indent=2);f.write('\n')
    record('refined_capture_only_complete',dict(context=binding(path),actualCase=binding(case),CFDAllowed=False))
    context['actualContextFile']=str(path)
    return context
