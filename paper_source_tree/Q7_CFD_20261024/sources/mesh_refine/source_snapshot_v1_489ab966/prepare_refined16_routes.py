"""New refined serial boundary -> actual 16-rank local routes. No solver launch.

Reuses only the old general pure partition union algorithm, NEVER its old
serial files or original 378-vertex source context. Actual fresh geometry and
serial capture must pass this new full 2560-triangle carrier check first.
"""
from pathlib import Path
import argparse,csv,importlib.util,json
from refined_geometry import HERE,binding,reference,require
from register_refined_serial import rows,validate_serial,verify_context

ORIGINAL=Path('D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020/fluent_parallel16_source_20261020T014336Z/prepare_parallel16_routes.py')
sp=importlib.util.spec_from_file_location('q7_unchanged_pure_parallel_mapper',ORIGINAL)
old=importlib.util.module_from_spec(sp);sp.loader.exec_module(old)

def validate_and_build(assignments,capture,complete,bindings,registration,captures,completes,*,source=None):
    expected,proof=validate_serial(assignments,capture,complete,source=source)
    actual=[(old.integer(r['side']),old.integer(r['node_id']),old.integer(r['span_cell']),old.integer(r['chord_cell']),
             float(r['span_weight']),float(r['chord_weight']),float(r['normal_offset_m'])) for r in bindings]
    require(sorted(actual)==expected,'Serial bindings are not exact canonical NEW material bindings')
    prepared,coverage=old.validate_and_build(assignments,capture,complete,bindings,registration,captures,completes)
    coverage.update(completeNewMaterialBoundaryProof=proof,oldSerialSourceReused=False)
    return prepared,coverage

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('assignment','serial-capture','serial-complete','serial-bindings','serial-registration','serial-context',
                'serial-case','partitioned-case','capture-directory','context','output'):
        p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();require(not a.output.exists(),'Use fresh refined16 output')
    spec,src=reference();reg=json.loads(a.serial_registration.read_text(encoding='utf8-sig'))
    require(reg.get('schema')=='refined-material-serial-registration-v1','Old serial registration rejected')
    require(reg.get('registration_source_sha256')==binding(HERE/'register_refined_serial.py')['sha256'],'New registrar source changed')
    require(reg.get('geometryInput')==binding(spec['input']) and reg.get('materialReference')==spec['materialReference'],'Serial geometry mismatch')
    serial_paths=[a.assignment,a.serial_capture,a.serial_complete,a.serial_case]
    serial_context=json.loads(a.serial_context.read_text(encoding='utf8-sig'));verify_context(serial_context,serial_paths)
    require(serial_context.get('geometryInput')==binding(spec['input']),'Serial context material geometry mismatch')
    require(reg['inputBindings']==[binding(x) for x in serial_paths+[a.serial_context]],'Serial proof/capture/case binding mismatch')
    require(reg['captured_nodes_sha256']==binding(a.serial_capture)['sha256'] and reg['bindings_sha256']==binding(a.serial_bindings)['sha256'],'Serial binding payload changed')
    paths=[*serial_paths,a.serial_bindings,a.serial_registration,a.serial_context,a.partitioned_case]
    captures={};completes={}
    for rank in range(16):
        cp=a.capture_directory/f'baffle_capture_nodes_rank_{rank}.csv';ep=a.capture_directory/f'baffle_capture_complete_rank_{rank}.csv'
        paths.extend((cp,ep));captures[rank]=rows(cp);completes[rank]=rows(ep)
    c=json.loads(a.context.read_text(encoding='utf8-sig'))
    require(c.get('synthetic') is False and c.get('compute_nodes')==16 and c.get('dimension')==3,'Actual sixteen-rank3D required')
    require(c.get('captureOrigin')=='actual_refined_material_final_partition_sixteen_rank_T0' and c.get('flowTimeS')==0,'Actual NEW material final-partition T0 required')
    require(c.get('capturedRanks')==list(range(16)) and c.get('capturedAfterFinalPartitioning') is True,'Complete final rank capture required')
    require(c.get('node_id_scope')=='rank_local_capture_no_global_assumption','Rank-local IDs only')
    require(c.get('captureSource')==binding(ORIGINAL.parent/'capture_parallel16.c'),'Known unmodified sixteen-rank capture source required')
    for key in ('repartitioning_disabled','dynamic_load_balancing_disabled','remeshing_disabled','layering_disabled'):
        require(c.get(key) is True,'Actual fixed partition/mesh setting missing: '+key)
    require(len(paths)==len({str(x.resolve()) for x in paths}),'Duplicate actual context path')
    require(c.get('inputBindings')==[binding(x) for x in paths],'Exact all40 actual refined input bindings required')
    require(c.get('geometryInput')==binding(spec['input']),'Parallel geometry differs')
    prepared,coverage=validate_and_build(rows(a.assignment),rows(a.serial_capture),rows(a.serial_complete),rows(a.serial_bindings),reg,captures,completes,source=src)
    require(set(serial_context['actualWingWallZoneIds'])=={r['threadId'] for r in coverage['completeNewMaterialBoundaryProof']['perZone']},'Serial wall inventory mismatch')
    a.output.mkdir(parents=True)
    for rank,v in prepared.items():
        for name,header,records in (
            ('wing_threads_parallel16',['side','thread_id','shadow_thread_id','local_face_count','local_node_occurrences'],v['routes']),
            ('node_bindings_parallel16',['side','node_id','span_cell','chord_cell','span_weight','chord_weight','normal_offset_m','x0_m','y0_m','z0_m'],v['bindings']),
            ('node_thread_membership_parallel16',['side','thread_id','node_id'],v['members']),
            ('parallel16_ready',['rank','compute_nodes','source_ready'],[(rank,16,1)])):
            with (a.output/f'{name}_rank_{rank}.csv').open('x',encoding='ascii',newline='') as f:
                w=csv.writer(f);w.writerow(header);w.writerows(records)
    report=dict(schema='refined-material-sixteen-rank-routes-v1',captureClassification='actual_source_bound_refined_T0',
        inputBindings=[binding(x) for x in paths+[a.context]],coverage=coverage,
        sourceBindings=[binding(__file__),binding(HERE/'register_refined_serial.py'),binding(ORIGINAL),binding(old.SERIAL_CHECKER)],
        outputs=[binding(x) for x in sorted(a.output.glob('*.csv'))],perRank=[prepared[r]['summary'] for r in range(16)],
        oldSerialSourceReused=False,runtimeAdmissionGranted=False,FluentSixteenRankMotionValidated=False,flowIterations=0)
    with (a.output/'parallel16_route_manifest.json').open('x',encoding='utf8') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(dict(actualRoutesPrepared=True,completeNewMaterialBoundaryUnionVerified=True,CFDAllowed=False)))

if __name__=='__main__':main()
