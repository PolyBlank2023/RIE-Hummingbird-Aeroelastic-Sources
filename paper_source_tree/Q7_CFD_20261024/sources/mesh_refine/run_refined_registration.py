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
import refined_physical as physical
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
    require(a.get('schema')=='authorized-q7-refined-registration-preview-v2' and a.get('rootAuthorizedMeshOnly') is True,'Root registration/preview-only diagnostic admission required')
    require(a.get('driverSource')==binding(__file__) and a.get('sourceReadiness')==binding(HERE/'SOURCE_READY.json'),'Registration source readiness changed')
    stamp=datetime.fromisoformat(a['checkedUtc'].replace('Z','+00:00'));require(stamp.tzinfo is not None and 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=300,'Fresh registration admission within300seconds required')
    require(a.get('computerName','').casefold()==socket.gethostname().casefold(),'Registration admission belongs to another host')
    check_independent_review(a)
    for k in ('primeReceipt','closedBaselineOwner','closedBaselineEnd'):require(binding(a[k]['path'])==a[k],'Closed predecessor binding changed')
    m=json.loads(Path(a['primeReceipt']['path']).read_text());physical.closed_baseline(a)
    require(m.get('schema')=='actual-q7-refined-prime-owner-v1' and m.get('success') is True and m.get('normalEngineClosure') is True and
            m.get('actualLauncherExitCode')==0 and m.get('actualRetainedWaitReturned') is True and m.get('ownershipReleased') is True,'Actual new Prime normal closure0 required')
    require(m.get('sourceReadiness')==binding(HERE/'SOURCE_READY.json'),'Prime used a different refined geometry/source')
    require(binding(m['unqualifiedMesh']['path'])==m['unqualifiedMesh'],'Actual exported refined mesh changed')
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

def serial_bindings(serial):
    value={k:binding(serial[k]) for k in ('assignment','capture','complete','case','context')}
    value['nodeBindings']=binding(serial['output']/'node_bindings.csv')
    value['registration']=binding(serial['output']/'registration_manifest.json')
    value['registrationOutput']=str(serial['output'])
    return value

def run(a):
    import refined_runtime as runtime
    verify_ready();meshed=admission(a);r=load_runner();r.assert_no_native_overlap();require(not host_inventory(),'Actual live engine prevents serial/16 preparation')
    p=r.planned_profile(100);mods={k:r.load('q7refined_'+k,b) for k,b in p['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(p['compilerRun'],p['compilerSession'])
    Owner=owner_class(r)
    with Owner(p,compiler,1) as o:
        o.record('actual_read_new_refined_mesh',o.session.settings.file.read_mesh(file_name=meshed['unqualifiedMesh']['path']))
        library,symbol=compile_serial_capture(o)
        sc=capture.prepare(o.session,o.record,o.runtime,o.out,compute_nodes=1,capture_library=library,capture_symbol=symbol,compiled_source_binding=binding(capture.SERIAL_SOURCE))
        mesh_quality(o,'actual_serial_initial_mesh_quality')
        serial=dict(assignment=o.runtime/'wing_zone_membership.csv',capture=o.runtime/'baffle_capture_nodes.csv',complete=o.runtime/'baffle_capture_complete.csv',
                    case=Path(sc['partitionedCase']['path']),context=Path(sc['actualContextFile']),output=o.out/'new_serial_registration')
        args=[]
        for k,v in serial.items():args+=['--'+k,v]
        run_cli('register_refined_serial.py',args,o.out/'actual_serial_registration_exit.json')
        serial_owner=o.out/'actual_owner_exit.json'
    require(json.loads(serial_owner.read_text())['normalNativeClosurePassed'] is True,'Serial actual closure required before16')
    with Owner(p,compiler,16) as o:
        template=physical.capture_baseline(o,r,mods['settingsReader'])
        runtime.unload_runtime_libraries(o)
        o.session.settings.file.read(file_type='case',file_name=str(serial['case']))
        helper=sys.modules[__name__]
        initial=runtime.register16(o,r,helper,serial,'initial_new16')
        physical.configure(o,r,mods,initial['context']['actualAllWallClassification'],template,initialize=True,label='initial_matched')
        own=runtime.save_T0(o,r,mods,'own_quiescent_refined100us_T0')
        preview=runtime.preview(o,r,mods,initial,'actual_refined_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,helper,'post_preview_new16')
        prepared_pair=runtime.save_T0(o,r,mods,'prepared_refined100us_T0')
        result=dict(schema='actual-q7-refined-SIMPLE100us600-preparation-v2',prepared=True,
            sourceReadiness=binding(HERE/'SOURCE_READY.json'),source=binding(__file__),
            actualSourceMesh=meshed['unqualifiedMesh'],actualPrimeReceipt=a['primeReceipt'],
            actualSerialOwner=binding(serial_owner),serialEvidence=serial_bindings(serial),
            actualSerialRegistrationExit=binding(serial_owner.parent/'actual_serial_registration_exit.json'),
            actualInitialRegistration=initial['manifest'],actualPreview=preview,actualFinalRegistration=final['manifest'],
            actualFinalRegistrationExit=binding(o.out/'post_preview_new16_actual_registration_exit.json'),
            actualOriginalPhysicalTemplate=template,actualInitializedCaseData=prepared_pair,
            actualPrePreviewInitializedCaseData=own,actualSettings=physical.settings_match(o,r,mods['settingsReader'],.0001),
            closedBaselineOwner=a['closedBaselineOwner'],closedBaselineEnd=a['closedBaselineEnd'],
            baselineAssessment=physical.closed_baseline(a),ownerToken=o.token,output=str(o.out),
            requestedSteps=100,dtS=.0001,maxInnerIterations=600,fluidStepsExecuted=0,
            trueT0RestoredAfterPreview=True,fresh64RoutesAfterRestore=True,oldSerialMapperUsed=False,
            fluidAdmission=False,physicalValidationEstablished=False,fullCycleAdmitted=False)
        save(o.out/'actual_refined_preparation_receipt.json',result)
    require(json.loads((o.out/'actual_owner_exit.json').read_text())['normalNativeClosurePassed'] is True,'Actual16 closure required')
    print(json.dumps(dict(preparation=str(o.out/'actual_refined_preparation_receipt.json'),actualOwnerExit=str(o.out/'actual_owner_exit.json'),fluidAdmission=False)))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--admission',type=Path);a=p.parse_args()
    verify_ready()
    if not a.prepare:print(json.dumps(dict(sourcePreflightPassed=True,solverLaunched=False,source=binding(__file__),fluidIterationsPlanned=0)));return
    require(a.admission is not None,'Explicit reviewed source-bound root admission required');run(json.loads(a.admission.read_text()))

if __name__=='__main__':main()
