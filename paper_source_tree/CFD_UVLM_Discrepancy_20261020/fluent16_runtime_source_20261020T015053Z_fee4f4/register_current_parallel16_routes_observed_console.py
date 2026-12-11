"""Explicit current-owner sixteen-rank registration. No engine launch or flow.

The original serial surface is reusable only if the unchanged production mapper
proves the entire current oriented physical boundary union. No NODE_ID reuse.
"""
from pathlib import Path
import datetime as dt
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import uuid

NEW=Path('D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020')
PACKET=NEW/'fluent_parallel16_source_20261020T014336Z'
WORK=Path('D:/RIEudf/p16_499dbd57')
ORIGINAL=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/parallel4_actual_mapping_balanced_20261019T175856Z_7c03c858/actual15input_context.json')

def bind(path):
    p=Path(path).resolve();h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest())

def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def register(session,record,runtime,owner_output,destination,*,compiler_run,compiler_session,capture_already_exists=False):
    runtime,owner_output,destination=map(lambda p:Path(p).resolve(),(runtime,owner_output,destination))
    if Path.cwd().resolve()!=runtime or destination.exists():raise ValueError('Require fresh destination in the actual retained runtime')
    state=load(owner_output/'console_stage.json')
    if not (state['sessionReady'] and state['processorCount']==16 and not state['ownershipReleased']
        and Path(state['runtime']).resolve()==runtime):raise ValueError('Actual current sixteen-rank owner required')
    if abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))>1e-14:raise ValueError('Only actual T0 routes may be installed')
    par=session.settings.parallel
    if par.partition.auto.case_file.get_state() is not False or par.load_balance.dynamic_mesh.use.get_state() is not False or par.load_balance.mesh_adaption.use.get_state() is not False:
        raise ValueError('Actual repartition/load-balancing must be disabled first')
    dm=session.settings.setup.dynamic_mesh
    if dm.methods.remeshing.enabled.get_state() is not False or dm.methods.layering.enabled.get_state() is not False:
        raise ValueError('Actual remeshing/layering must be disabled first')
    COMPILE=Path(compiler_run).resolve()
    owner_compiler=state['requiredClosedPredecessors']['actual16Compiler']
    if COMPILE!=Path(owner_compiler['campaign']).resolve() or compiler_session!=owner_compiler['retainedSession']:
        raise ValueError('Explicit actual compile_run/session differs from this16 owner admission')
    spec=importlib.util.spec_from_file_location('actual16_registration_compiler_guard',Path(__file__).resolve().parent/'closed_predecessors.py')
    compiler_guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(compiler_guard)
    read_layer_path=NEW/'fluent16_console_read_layer_20261020/observed_compiler_console.py'
    if bind(read_layer_path)['sha256']!='91bb062527979242ea0cd488795e925b975b7e312130d5dccc4d6a3965befdc6':raise ValueError('Bound observed compiler console read layer changed')
    read_spec=importlib.util.spec_from_file_location('actual16_registration_observed_console',read_layer_path)
    read_layer=importlib.util.module_from_spec(read_spec);read_spec.loader.exec_module(read_layer)
    read_layer.decorate_guard(compiler_guard)
    proof=compiler_guard.compiler16_closed(COMPILE,compiler_session)
    record('current16_registration_actual_compile_binding',proof)
    destination.mkdir()
    captures=[runtime/(stem+'_rank_'+str(rank)+'.csv') for rank in range(16) for stem in ('baffle_capture_nodes','baffle_capture_complete')]
    if not capture_already_exists:
        if any(p.exists() for p in captures):
            previous=destination/'previous_capture';previous.mkdir()
            for p in captures:
                if p.exists():shutil.move(str(p),str(previous/p.name))
        record('current16_post_read_or_partition_capture',session.execute_tui('/define/user-defined/execute-on-demand "hb_capture_baffle_membership_parallel16_v1::capture16"'))
    if not all(p.is_file() for p in captures):raise ValueError('All sixteen actual capture/completion pairs required')
    snapshot=destination/'actual_capture';snapshot.mkdir()
    snapshot_captures=[]
    for p in captures:
        target=snapshot/p.name;shutil.copy2(p,target);snapshot_captures.append(target)
    case=destination/'actual_partitioned_T0.cas.h5'
    record('current16_save_partition_binding_without_readback',session.settings.file.write_case(file_name=str(case)))
    old=[Path(r['path']) for r in load(ORIGINAL)['inputBindings']]
    if len(old)!=15:raise ValueError('Protected original serial source context differs')
    paths=[runtime/'wing_zone_membership.csv',*old[1:6],case,*snapshot_captures]
    context=dict(compute_nodes=16,dimension=3,synthetic=False,
        node_id_scope='rank_local_capture_no_global_assumption',capturedRanks=list(range(16)),
        captureOrigin='actual_fluent_final_partition_sixteen_rank_capture',capturedAfterFinalPartitioning=True,
        captureRunId=uuid.uuid4().hex,captureSourceSha256=bind(PACKET/'capture_parallel16.c')['sha256'],
        repartitioning_disabled=True,dynamic_load_balancing_disabled=True,remeshing_disabled=True,layering_disabled=True,
        inputBindings=list(map(bind,paths)),createdUtc=dt.datetime.now(dt.timezone.utc).isoformat(),actualOwner=str(owner_output))
    cp=destination/'actual39input_context.json';cp.write_text(json.dumps(context,indent=2)+'\n',encoding='utf-8')
    route=destination/'routes'
    command=[sys.executable,'-B',str(PACKET/'prepare_parallel16_routes.py')]
    for name,path in zip(('assignment','serial-capture','serial-complete','serial-bindings','serial-registration','serial-case','partitioned-case'),paths[:7]):
        command.extend(['--'+name,str(path)])
    command.extend(['--capture-directory',str(snapshot),'--context',str(cp),'--output',str(route)])
    actual=subprocess.run(command,text=True,capture_output=True,timeout=180)
    (destination/'actual_mapper_stdout.txt').write_text(actual.stdout,encoding='utf-8')
    (destination/'actual_mapper_stderr.txt').write_text(actual.stderr,encoding='utf-8')
    (destination/'actual_mapper_terminal.json').write_text(json.dumps(dict(command=command,actualExitCode=actual.returncode),indent=2)+'\n')
    if actual.returncode:raise RuntimeError('Actual current16 strict route mapping failed; preserve this attempt')
    manifest=load(route/'parallel16_route_manifest.json')
    if not manifest['coverage']['completeSerialBoundaryUnionVerified']:raise ValueError('Actual oriented boundary union incomplete')
    # Reset static route caches after any case reconstruction, while preserving
    # old route CSVs. Capture16 remains loaded and uses current, actual node IDs.
    libraries=session.settings.setup.user_defined.unload.udf_library_name.allowed_values()
    if 'motion16' in libraries:record('current16_reset_motion_static_cache',session.settings.setup.user_defined.unload(udf_library_name=['motion16']))
    previous_routes=destination/'previous_routes';previous_routes.mkdir()
    for row in manifest['outputs']:
        source=Path(row['path']);target=runtime/source.name
        if bind(source)['sha256']!=row['sha256']:raise ValueError('Fresh route bytes changed')
        if target.exists():shutil.move(str(target),str(previous_routes/target.name))
        shutil.copy2(source,target)
        if bind(target)['sha256']!=row['sha256']:raise ValueError('Installed route bytes differ')
    record('current16_load_motion_library',session.settings.setup.user_defined.load(udf_library_name=str(WORK/'motion16').replace('\\','/')))
    result=dict(actualOwner=str(owner_output),actualCurrentCapture=str(snapshot),manifest=str(route/'parallel16_route_manifest.json'),
        actualPartitionedT0=bind(case),context=bind(cp),coverage=manifest['coverage'],
        flowTimeS=float(session.scheme.eval("(rpgetvar 'flow-time)")),fluidStepsExecuted=0,motionPreviewExecuted=False,
        hookInstallationPending=True,CFDAdmissionGranted=False)
    record('current16_actual_routes_ready',result)
    return result
