"""Compact future C16 admission proofs. Terminal-first; no live queries/imports.
Reuse pinned proven C8 terminal/native/mesher logic. Nothing reads active40840 at
module import. Successful full8 mesh preview is not fluid/physical validation.
"""
from pathlib import Path
import hashlib,importlib.util,json,math,re
NEW=Path('D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020')
BASE_GUARD=NEW/'fluent8_latest_owner_source_20261020T011709Z_7f2175/closed_predecessors.py'
BASE_GUARD_SHA='5c8adc2a2c86533e1d68c304c93f17be3860b32e3db59ac06f399a3b0a06191f'
NATIVE=NEW/'native_forensics/recorded_aero_replay160_v4_20261020T010904Z_0f62a8/runs/s_dac4874f1288481a'
WORK16=Path('D:/RIEudf/p16_499dbd57')
PREVIEW_SOURCE=NEW/'run_actual_parallel8_full_preview.py'

def require(v,message):
    if not v:raise ValueError(message)

def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def bind(p):
    p=Path(p).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))

def common():
    require(sha(BASE_GUARD)==BASE_GUARD_SHA,'Pinned C8 proven closure helper changed')
    spec=importlib.util.spec_from_file_location('pinned_runtime16_closed_guard',BASE_GUARD)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def closed8_preview(owner_output,preview_gate,*,session=40840):
    owner=Path(owner_output).resolve();gate_path=Path(preview_gate).resolve()
    require(owner.parent==NEW and re.fullmatch(r'console_\d{8}T\d{6}Z_[0-9a-f]{8}',owner.name)
        and type(session) is int and session==40840 and gate_path.is_relative_to(owner),'Exact actual40840 owner/full8 gate required')
    g=common()
    # The genuine terminal MUST pass before reading changing receipt/gate/raw.
    terminal,final,tb=g.terminal_first(owner/'actual_retained_tool_terminal.json',session,owner)
    require(final.get('success') is True and final.get('closureProven') is True,'Actual40840 terminal not successful/closed')
    receipt=load(owner/'execution_receipt.json');c=receipt.get('cleanup',{});i=c.get('postClosureInventory',{})
    require(receipt.get('schema')=='one-owned-interactive-fluent-console-v1' and receipt.get('processorCount')==8
        and receipt.get('sessionReady') is True and receipt.get('initialMeshReadReturned') is True
        and receipt.get('success') is True and receipt.get('ownershipReleased') is True and receipt.get('finishedUtc')
        and c.get('ownedLauncherExited') is True and c.get('closureProven') is True
        and c.get('portObservation',{}).get('absent') is True
        and i.get('activeDockerNativeOwners')==[] and i.get('activeHostSolverProcesses')==[],
        'Actual40840 retained process/port/inventory closure not proven')
    gate=load(gate_path)
    require(gate.get('schema')=='actual-full-parallel8-mesh-only-gate-v1'
        and gate.get('passed') is True and gate.get('actualNativeCommandReturned') is True
        and gate.get('actualClockSequencePassed') is True and gate.get('requiredSteps')==1920
        and gate.get('actualPreviewStepReports')==1920 and gate.get('actualVolumeBlocks')==1920
        and gate.get('requiredDtS')==.00025 and abs(float(gate.get('actualLastTimeS',-1))-.48)<1e-12
        and gate.get('requiredMinimumOrthogonalQuality')==.01
        and math.isfinite(float(gate.get('actualMinimumCellVolumeM3',float('nan')))) and gate['actualMinimumCellVolumeM3']>0
        and math.isfinite(float(gate.get('actualMinimumOrthogonalQuality',float('nan')))) and gate['actualMinimumOrthogonalQuality']>=.01
        and gate.get('CFDResultProduced') is False and gate.get('fluidStepsExecutedByHelper')==0
        and gate.get('sourceSha256')==sha(PREVIEW_SOURCE),'Actual unchanged full8 mesh-only gate is incomplete/failed')
    transcript=Path(gate.get('transcript',{}).get('path','')).resolve()
    require(transcript.parent==gate_path.parent and sha(transcript)==gate['transcript'].get('sha256'),'Actual full8 transcript binding changed')
    # Match the gate to the closed owner's actual record, not an unrelated JSON.
    observations=[r for r in receipt.get('observations',[]) if r.get('name')=='actual8_full_preview_gate_receipt']
    matching=[]
    for r in observations:
        p=Path(r['path']).resolve()
        if p.parent==owner and p.is_file() and sha(p)==r['sha256'] and load(p).get('value')==gate:matching.append(p)
    require(len(matching)==1,'Full8 gate is not bound by the genuine closed40840 owner')
    return dict(owner=str(owner),retainedSession=session,actualExitCode=terminal['exit_code'],gate=gate,
        bindings=[tb['rawTerminal'],bind(owner/'execution_receipt.json'),bind(gate_path),bind(transcript),bind(matching[0])],
        terminalInterpretation=tb,meshPreviewOnly=True,CFDAdmissionGranted=False)

def compiler16_closed(campaign,session):
    campaign=Path(campaign).resolve()
    require(campaign.is_relative_to(NEW) and re.fullmatch(r'p16build_[0-9a-f]{32}',campaign.name)
        and type(session) is int and session>0,'Explicit actual C16 compiler run/session required')
    g=common();terminal,final,tb=g.terminal_first(campaign/'actual_retained_tool_terminal.json',session,campaign)
    require(final.get('allBuildsPassed') is True and final.get('ownedTreeClosureProven') is True
        and final.get('computedPipelineExitCode')==0 and final.get('engineLaunched') is False,'Actual C16 compiler terminal failed')
    r=load(campaign/'actual_pipeline_receipt.json')
    require(r.get('schema')=='owned-parallel16-four-leaf-compiler-only-v1' and r.get('allBuildsPassed') is True
        and r.get('ownedTreeClosureProven') is True and r.get('ownershipReleased') is True
        and r.get('computedPipelineExitCode')==0 and r.get('engineLaunched') is False
        and Path(r.get('output','')).resolve()==campaign and Path(r.get('work','')).resolve()==WORK16,
        'Actual C16 four-leaf compiler receipt incomplete')
    builds=r.get('builds',[]);expected={WORK16/l/'win64'/v for l in ('capture16','motion16') for v in ('3ddp_host','3ddp_node')}
    require(len(builds)==4 and {Path(b['cwd']).resolve() for b in builds}==expected
        and all(b.get('buildExecuted') is True and b.get('actualExitCode')==0 and b.get('ownedTreeClosureProven') is True
            and not b.get('error') for b in builds),'All4 actual C16 HOST/NODE leaf closures required')
    post=r.get('freshPostBuildInventory',{});inv=post.get('provenGlobalInventory',{})
    require(post.get('latestNativeTicketPythonProcesses')==[],'C16 compiler native ticket inventory not empty')
    for name in ('docker','host'):
        q=inv.get(name,{});require(q.get('exitCode')==0 and q.get('stdout','').strip() in ('','[]'),'C16 compiler actual final global inventory not clear')
    return dict(campaign=str(campaign),retainedSession=session,actualExitCode=terminal['exit_code'],work=str(WORK16),
        bindings=[tb['rawTerminal'],bind(campaign/'actual_pipeline_receipt.json')],runtimeMotionQualificationClaimed=False)

def improved_mesh_binding(owner_proof,record_path,mesh,mesh_sha):
    record_path,mesh=Path(record_path).resolve(),Path(mesh).resolve();owner=Path(owner_proof['owner'])
    require(record_path.parent==owner,'Actual improved T0 mesh binding must be a closed40840 owner observation')
    receipt=load(owner/'execution_receipt.json');entry=[r for r in receipt.get('observations',[]) if Path(r['path']).resolve()==record_path]
    require(len(entry)==1 and sha(record_path)==entry[0]['sha256'],'Improved mesh observation not in actual closed owner')
    value=load(record_path).get('value',{})
    require(Path(value.get('path','')).resolve()==mesh and value.get('sha256')==mesh_sha.lower()
        and type(value.get('bytes')) is int and value['bytes']>0,'Root exact improved T0 mesh path/bytes/SHA not bound')
    # Mesh-only export avoids automatically restoring stored C8 libraries/hooks.
    require(mesh.name.lower().endswith(('.msh','.msh.h5')),'Use an actual mesh-only export of improved T0; configured case UDF hooks must not autoload under16 ranks')
    actual=bind(mesh);require(actual['bytes']==value['bytes'] and actual['sha256']==mesh_sha.lower(),'Actual improved T0 mesh export changed')
    return actual,[bind(record_path)]

def check(*,closed8_owner_output,full8_preview_gate,mesher_attempt,mesher_session,compiler_run,compiler_session,
        input_binding_json,selected_mesh,selected_mesh_sha):
    previous=closed8_preview(closed8_owner_output,full8_preview_gate)
    g=common();native=g.native_closed(campaign=NATIVE,session=90037)
    require(mesher_session==22263,'Actual M4Prime22263 required')
    mesher=g.selected_mesher_closed(mesher_attempt,mesher_session)
    compiler=compiler16_closed(compiler_run,compiler_session)
    mesh,extra=improved_mesh_binding(previous,input_binding_json,selected_mesh,selected_mesh_sha)
    return dict(actualClosed8MeshPreview=previous,latestRequiredNative=native,selectedClosedMesher=mesher,
        actual16Compiler=compiler,actualMesh=mesh,bindings=previous['bindings']+native['bindings']+mesher['bindings']+compiler['bindings']+extra,
        automaticQualityOnly=True,automaticMotionUDFOrFlow=False,CFDAdmissionGranted=False,performanceSpeedupAssumed=False)
