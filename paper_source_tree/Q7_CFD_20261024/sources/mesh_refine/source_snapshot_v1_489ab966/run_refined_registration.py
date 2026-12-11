"""Dry by default: fresh serial capture then16-rank mapping/injection/mesh preview.

No fluid iterations. Actual mesh, source-bound root admission and normal Prime
closure are required. Every new material vertex is registered independently.
"""
from pathlib import Path
import argparse,ast,copy,csv,importlib.util,json,math,os,re,shutil,subprocess,sys,time,types
from datetime import datetime,timezone
import socket
import numpy as np
sys.dont_write_bytecode=True
from refined_geometry import HERE,binding,require,reference
import register_refined_serial as sr
import prepare_refined16_routes as routes
import capture_refined_boundary as capture
from run_prime_refined import ROOT,RUNNER,verify_ready,load_runner,host_inventory,save,check_independent_review

def owner_class(r):
    """Reuse exact retained lifecycle; sole launch delta is requested1/16 ranks."""
    tree=ast.parse(RUNNER.read_text());node=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='Owner')
    node=copy.deepcopy(node);node.name='MeshRankOwnerBase';changed=0
    for x in ast.walk(node):
        if isinstance(x,ast.keyword) and x.arg=='processor_count':
            require(isinstance(x.value,ast.Constant) and x.value.value==16,'Original owner launch changed')
            x.value=ast.Attribute(value=ast.Name(id='self',ctx=ast.Load()),attr='rank',ctx=ast.Load());changed+=1
    require(changed==1,'Exactly one processor-count launch field expected')
    namespace=dict(vars(r));exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(__file__),'exec'),namespace)
    Base=namespace['MeshRankOwnerBase']
    class MeshRankOwner(Base):
        def __init__(self,p,compiler,rank):
            require(rank in (1,16),'Only explicit1/16 ranks')
            Base.__init__(self,p,compiler);self.rank=rank
            self.state.update(schema='actual-q7-refined-mesh-registration-owner-v1',processorCount=rank,fluidAdmission=False)
    return MeshRankOwner

def admission(a):
    require(a.get('schema')=='authorized-q7-refined-registration-preview-v1' and a.get('rootAuthorizedMeshOnly') is True,'Root registration/preview-only admission required')
    require(a.get('driverSource')==binding(__file__) and a.get('sourceReadiness')==binding(HERE/'SOURCE_READY.json'),'Registration source readiness changed')
    stamp=datetime.fromisoformat(a['checkedUtc'].replace('Z','+00:00'));require(stamp.tzinfo is not None and 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=300,'Fresh registration admission within300seconds required')
    require(a.get('computerName','').casefold()==socket.gethostname().casefold(),'Registration admission belongs to another host')
    check_independent_review(a)
    for k in ('primeReceipt','closedBaselineOwner','closedBaselineEnd'):require(binding(a[k]['path'])==a[k],'Closed predecessor binding changed')
    m=json.loads(Path(a['primeReceipt']['path']).read_text());o=json.loads(Path(a['closedBaselineOwner']['path']).read_text());b=json.loads(Path(a['closedBaselineEnd']['path']).read_text())
    require(m.get('schema')=='actual-q7-refined-prime-owner-v1' and m.get('success') is True and m.get('normalEngineClosure') is True and
            m.get('actualLauncherExitCode')==0 and m.get('actualRetainedWaitReturned') is True and m.get('ownershipReleased') is True,'Actual new Prime normal closure0 required')
    require(m.get('sourceReadiness')==binding(HERE/'SOURCE_READY.json'),'Prime used a different refined geometry/source')
    require(binding(m['unqualifiedMesh']['path'])==m['unqualifiedMesh'],'Actual exported refined mesh changed')
    require(o.get('normalNativeClosurePassed') is True and o.get('actualLauncherExitCode')==0 and o.get('actualRetainedPopenWaitReturned') is True,'Actual laminar baseline closure0 required')
    require(b.get('requestedSteps')==100 and b.get('completedSteps')==100 and b.get('strictPassedSteps')==100,'Short numerical control must pass')
    require(Path(a['closedBaselineEnd']['path']).parent==Path(o['output']).resolve(),'Baseline end/owner mismatch')
    require(a.get('steps')==100 and a.get('dtS')==.0001,'Only100-step0-10ms mesh preview is prepared')
    return m

def run_cli(script,args,out):
    result=subprocess.run([sys.executable,'-B',str(HERE/script),*map(str,args)],capture_output=True,text=True)
    save(out,dict(command=[script,*map(str,args)],actualExitCode=result.returncode,stdout=result.stdout,stderr=result.stderr))
    require(result.returncode==0,'New actual registration command failed; evidence preserved')

def mesh_quality(o,label):
    start=(o.out/'actual_fluent_transcript.log').stat().st_size
    o.session.settings.mesh.check();o.session.settings.mesh.quality()
    text=''
    for _ in range(25):
        with (o.out/'actual_fluent_transcript.log').open('rb') as f:f.seek(start);text=f.read().decode('utf8',errors='replace')
        vol=[float(x) for x in re.findall(r'(?:Minimum Volume\s*=|minimum volume \(m3\):)\s*([\d.eE+-]+)',text)]
        quality=[float(x) for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',text)]
        if vol and quality:break
        time.sleep(.1)
    save(o.out/(label+'.json'),dict(actualText=text,minimumVolumeM3=min(vol) if vol else None,minimumQuality=min(quality) if quality else None))
    require(vol and quality and all(math.isfinite(v) and v>0 for v in vol) and all(math.isfinite(q) and q>=.01 for q in quality),'Actual refined mesh quality/positive volume gate failed')
    require(not re.search(r'negative cell volume|fatal|\bError:',text,re.I),'Actual mesh diagnostic error')

def compile_serial_capture(o):
    source=o.runtime/capture.SERIAL_SOURCE.name;shutil.copy2(capture.SERIAL_SOURCE,source)
    require(binding(source)['sha256']==binding(capture.SERIAL_SOURCE)['sha256'],'Capture source copy changed')
    o.record('actual_compile_serial_capture',o.session.settings.setup.user_defined.compiled_udf(
        library_name='q7capture1',source_files=[str(source)],header_files=[],use_built_in_compiler=True))
    dlls=[]
    for variant in ('3ddp_host','3ddp_node'):
        leaf=o.runtime/'q7capture1/win64'/variant;dll=leaf/'libudf.dll';exports=leaf/'udf_names.c'
        require(dll.is_file() and dll.stat().st_size>1024 and dll.open('rb').read(2)==b'MZ','Actual new serial capture DLL missing')
        require('hb_capture_baffle_membership_candidate_v1' in exports.read_text(),'Actual serial capture export missing')
        dlls.append(binding(dll))
    o.record('actual_serial_capture_compile_products',dict(source=binding(source),dlls=dlls,compilerCommandReturned=True))
    return str(o.runtime/'q7capture1'),'hb_capture_baffle_membership_candidate_v1::q7capture1'

def route_model(folder):
    manifest=json.loads((folder/'parallel16_route_manifest.json').read_text());require(manifest['schema']=='refined-material-sixteen-rank-routes-v1','Wrong refined manifest')
    require(manifest['coverage']['completeSerialBoundaryUnionVerified'] is True and manifest['coverage']['completeNewMaterialBoundaryProof']['completeNewMaterialCoverage'] is True,'New surface coverage incomplete')
    outputs=manifest['outputs'];require(len(outputs)==64,'Exactly64 new rank route files required')
    for b in outputs:require(binding(b['path'])==b,'New route output changed')
    bindings={};members={};route={}
    for rank in range(16):
        for x in sr.rows(folder/f'node_bindings_parallel16_rank_{rank}.csv'):bindings[rank,int(x['side']),int(x['node_id'])]=x
        for x in sr.rows(folder/f'node_thread_membership_parallel16_rank_{rank}.csv'):members.setdefault((rank,int(x['side']),int(x['thread_id'])),set()).add(int(x['node_id']))
        for x in sr.rows(folder/f'wing_threads_parallel16_rank_{rank}.csv'):route[rank,int(x['side']),int(x['thread_id'])]=(int(x['shadow_thread_id']),int(x['local_face_count']),int(x['local_node_occurrences']))
    require(len(route)==64 and len(bindings)==sum(x['bindingCount'] for x in manifest['perRank']),'New route parser count mismatch')
    return manifest,bindings,members,route

def run(a):
    verify_ready();meshed=admission(a);r=load_runner();r.assert_no_native_overlap();require(not host_inventory(),'Actual live engine prevents serial→16 preparation')
    p=r.planned_profile(100);mods={k:r.load('q7refined_'+k,b) for k,b in p['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(p['compilerRun'],p['compilerSession'])
    Owner=owner_class(r);spec,_=reference()
    with Owner(p,compiler,1) as o:
        o.record('actual_read_new_refined_mesh',o.session.settings.file.read_mesh(file_name=meshed['unqualifiedMesh']['path']))
        library,symbol=compile_serial_capture(o)
        sc=capture.prepare(o.session,o.record,o.runtime,o.out,compute_nodes=1,capture_library=library,capture_symbol=symbol,compiled_source_binding=binding(capture.SERIAL_SOURCE))
        mesh_quality(o,'actual_serial_initial_mesh_quality')
        serial=dict(assignment=o.runtime/'wing_zone_membership.csv',capture=o.runtime/'baffle_capture_nodes.csv',complete=o.runtime/'baffle_capture_complete.csv',
                    case=Path(sc['partitionedCase']['path']),context=o.runtime/'refined_capture_context_1.json',output=o.out/'new_serial_registration')
        args=[]
        for k,v in serial.items():args+=['--'+k,v]
        run_cli('register_refined_serial.py',args,o.out/'actual_serial_registration_exit.json')
        serial_owner=o.out/'actual_owner_exit.json'
    require(json.loads(serial_owner.read_text())['normalNativeClosurePassed'] is True,'Serial actual closure required before16')
    with Owner(p,compiler,16) as o:
        s=o.session;o.record('actual_read_new_serial_T0_case',s.settings.file.read(file_type='case',file_name=str(serial['case'])))
        loaded=s.settings.setup.user_defined.unload.udf_library_name.allowed_values()
        if 'q7capture1' in loaded:s.settings.setup.user_defined.unload(udf_library_name=['q7capture1'])
        pc=capture.prepare(s,o.record,o.runtime,o.out,compute_nodes=16,capture_library='D:/RIEudf/p16_499dbd57/capture16',
            capture_symbol='hb_capture_baffle_membership_parallel16_v1::capture16',compiled_source_binding=binding(capture.PARALLEL_SOURCE))
        require(binding(o.runtime/'wing_zone_membership.csv')['sha256']==binding(serial['assignment'])['sha256'],'Actual zone IDs changed across partition; preserve and diagnose')
        mesh_quality(o,'actual_parallel_initial_mesh_quality')
        snap=o.out/'immutable_initial_capture';snap.mkdir()
        names=[f'baffle_capture_{kind}_rank_{rank}.csv' for rank in range(16) for kind in ('nodes','complete')]
        for name in names:shutil.copy2(o.runtime/name,snap/name)
        serial_paths=[serial[k] for k in ('assignment','capture','complete','case')]
        allpaths=[*serial_paths,serial['output']/'node_bindings.csv',serial['output']/'registration_manifest.json',serial['context'],Path(pc['partitionedCase']['path'])]
        for rank in range(16):allpaths += [snap/f'baffle_capture_nodes_rank_{rank}.csv',snap/f'baffle_capture_complete_rank_{rank}.csv']
        pc['inputBindings']=[binding(x) for x in allpaths];context=o.out/'complete_refined16_context.json';save(context,pc)
        folder=o.out/'new_refined16_routes'
        args=['--assignment',serial['assignment'],'--serial-capture',serial['capture'],'--serial-complete',serial['complete'],
            '--serial-bindings',serial['output']/'node_bindings.csv','--serial-registration',serial['output']/'registration_manifest.json',
            '--serial-context',serial['context'],'--serial-case',serial['case'],'--partitioned-case',pc['partitionedCase']['path'],
            '--capture-directory',snap,'--context',context,'--output',folder]
        run_cli('prepare_refined16_routes.py',args,o.out/'actual_refined16_registration_exit.json')
        manifest,bindings,members,route=route_model(folder)
        for b in manifest['outputs']:
            target=o.runtime/Path(b['path']).name;require(not target.exists(),'Fresh new16 route target required');shutil.copy2(b['path'],target)
            require(binding(target)['sha256']==b['sha256'],'Actual installed route differs')
        o.record('actual_load_unchanged16_motion',s.settings.setup.user_defined.load(udf_library_name='D:/RIEudf/p16_499dbd57/motion16'))
        zones=[x for x in pc['actualAllWallClassification'] if x['side'] in (0,1)]
        mods['configure'].configure(s,o.record,o.runtime,zones,case_name='new_refined_motion_T0.cas.h5')
        s.settings.solution.run_calculation.parameters.time_step_size=.0001
        s.settings.solution.run_calculation.parameters.max_iter_per_time_step=600
        positions=np.load(p['recordedPositions']['path'],mmap_mode='r');times=np.load(p['recordedTimes']['path'],mmap_mode='r')
        smoke=mods['smoke'];geometry=[];checks=[]
        geometry.append(r.capture_geometry(o,smoke,np,positions,times,0,bindings,members,route,'actual_T0_new_node_geometry'))
        for step in range(1,101):
            resources=r.resources();require(resources['availableCommitGiB']>=12 and resources['DfreeGiB']>=50,'Actual preview resources below unchanged floors')
            start=(o.out/'actual_fluent_transcript.log').stat().st_size
            s.settings.setup.dynamic_mesh.mesh_motion(dt=.0001,steps=1,display_grid=False,display_frequency=1,save_picture=False,enable_autosave=False,update_mesh_interfaces=False,update_overset_interfaces=False,update_monitors=False)
            text=''
            for _ in range(25):
                with (o.out/'actual_fluent_transcript.log').open('rb') as f:f.seek(start);text=f.read().decode('utf8',errors='replace')
                clocks=[float(x) for x in re.findall(r'Updating mesh to time\s*([\d.eE+-]+)',text)]
                vol=[float(x) for x in re.findall(r'Minimum Volume\s*=\s*([\d.eE+-]+)',text)]
                quality=[float(x) for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',text)]
                try:callback=smoke.callback_receipt(text,step*.0001,route,members)
                except ValueError:callback=None
                if clocks and vol and quality and callback:break
                time.sleep(.1)
            require(len(clocks)==len(vol)==len(quality)==1 and abs(clocks[0]-step*.0001)<1e-12 and
                    vol[0]>0 and quality[0]>=.01 and not r.FATAL.search(text) and callback is not None,'Actual refined preview motion/mesh gate failed')
            checks.append(dict(step=step,timeS=clocks[0],minimumVolumeM3=vol[0],minimumQuality=quality[0],callback=callback))
            if step in p['offKnotCaptureSteps']:geometry.append(r.capture_geometry(o,smoke,np,positions,times,step*.0001,bindings,members,route,f'actual_new_node_geometry_{step:04d}'))
        save(o.out/'actual_refined_preview_receipt.json',dict(schema='actual-refined-material16-mesh-preview-v1',passed=True,steps=100,dtS=.0001,endS=.01,
            meshOnly=True,fluidStepsExecuted=0,oldSerialIdentityReused=False,sourceReadiness=binding(HERE/'SOURCE_READY.json'),
            actualSourceMesh=meshed['unqualifiedMesh'],actualPrimeReceipt=a['primeReceipt'],actualSerialOwner=binding(serial_owner),
            actualRegistration=binding(folder/'parallel16_route_manifest.json'),stepReports=checks,geometryChecks=geometry,
            CFDAllowed=False,physicalValidationEstablished=False,notFull12CyclePreview=True,
            note='Motion-only PISO configuration is not a SIMPLE physical-case admission. FreshT0 restoration, registration, matched air/boundary/settings/initialization and independent fluid authorization remain required.'))
    require(json.loads((o.out/'actual_owner_exit.json').read_text())['normalNativeClosurePassed'] is True,'Actual16 closure required')
    print(json.dumps(dict(actualMeshPreview=str(o.out/'actual_refined_preview_receipt.json'),actualOwnerExit=str(o.out/'actual_owner_exit.json'),CFDAllowed=False)))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--admission',type=Path);a=p.parse_args()
    verify_ready()
    if not a.prepare:print(json.dumps(dict(sourcePreflightPassed=True,solverLaunched=False,source=binding(__file__),fluidIterationsPlanned=0)));return
    require(a.admission is not None,'Explicit reviewed source-bound root admission required');run(json.loads(a.admission.read_text()))

if __name__=='__main__':main()
