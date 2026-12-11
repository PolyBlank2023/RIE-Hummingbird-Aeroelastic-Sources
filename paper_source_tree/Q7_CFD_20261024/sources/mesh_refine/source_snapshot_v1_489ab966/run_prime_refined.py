"""Dry by default. One fresh retained Prime1 candidate build, no CFD admission.

Launch only after independent source review and fresh root admission. No timeout
terminates an owned engine. The exact retained process exit is always awaited.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,ctypes,importlib.util,json,math,os,shutil,socket,subprocess,sys,uuid
sys.dont_write_bytecode=True
from refined_geometry import HERE,binding,require,reference,verify_sources

ROOT=HERE.parents[1]
ANSYS=Path('C:/Program Files/ANSYS Inc/v261')
RUNNER=ROOT/'sources/runner.py'

def load_runner():
    sp=importlib.util.spec_from_file_location('q7_readonly_owner_helpers',RUNNER)
    m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m

def utc():return datetime.now(timezone.utc).isoformat()
def save(path,data):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.pending')
    tmp.write_text(json.dumps(data,indent=2,default=str,allow_nan=False)+'\n',encoding='utf8');os.replace(tmp,path)

def verify_ready():
    d=json.loads((HERE/'SOURCE_READY.json').read_text())
    require(d.get('sourceFixtureChecksPassed') is True and d.get('engineLaunched') is False,'Frozen source readiness required')
    for b in d['sourceBindings']+d['externalSourceBindings']+d['geometryBindings']:
        require(binding(b['path'])==b,'Frozen source/input changed: '+b['path'])
    verify_sources();return d

def host_inventory():
    script="@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(prime.*|fluent.*|fl2610|cx2610|fl_mpi2610|fluent_mpi2610|mapdl.*|ansys[0-9]*)\\.exe$' } | Select-Object ProcessId,ParentProcessId,Name,CreationDate,ExecutablePath) | ConvertTo-Json -Compress"
    p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,text=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    require(p.returncode==0,'Actual host solver inventory unavailable')
    value=json.loads(p.stdout) if p.stdout.strip() else []
    return [value] if isinstance(value,dict) else value

def check_admission(a,now=None,host=None):
    require(a.get('schema')=='authorized-q7-refined-material-mesh-only-v1' and a.get('rootAuthorizedMeshOnly') is True,'Explicit source-bound root mesh-only admission required')
    require(a.get('driverSource')==binding(__file__) and a.get('sourceReadiness')==binding(HERE/'SOURCE_READY.json'),'Mesh admission source mismatch')
    t=datetime.fromisoformat(a['checkedUtc'].replace('Z','+00:00'));require(t.tzinfo is not None,'Admission timezone required')
    require(0<=((now or datetime.now(timezone.utc))-t).total_seconds()<=300,'Fresh admission within300seconds required')
    require(a.get('computerName','').casefold()==(host or socket.gethostname()).casefold(),'Wrong host admission')
    for key in ('closedBaselineOwner','closedBaselineEnd'):require(binding(a[key]['path'])==a[key],'Baseline evidence changed')
    owner=json.loads(Path(a['closedBaselineOwner']['path']).read_text());end=json.loads(Path(a['closedBaselineEnd']['path']).read_text())
    require(owner.get('normalNativeClosurePassed') is True and owner.get('actualLauncherExitCode')==0 and owner.get('actualRetainedPopenWaitReturned') is True,'Actual baseline closure0 required')
    require(end.get('requestedSteps')==100 and end.get('completedSteps')==100 and end.get('strictPassedSteps')==100,'Passing short baseline required')
    require(Path(a['closedBaselineEnd']['path']).parent==Path(owner['output']).resolve(),'Baseline end/owner linkage differs')
    return dict(admission=a,baselineScope='0-10ms startup only; no settled-cycle inference')

def check_independent_review(a):
    b=a.get('independentSourceReview');require(isinstance(b,dict) and binding(b['path'])==b,'Bound independent source review required')
    review=json.loads(Path(b['path']).read_text())
    require(review.get('schema')=='q7-refined-mesh-independent-source-review-v1' and review.get('passed') is True and
            review.get('sourceReadiness')==binding(HERE/'SOURCE_READY.json') and review.get('engineLaunched') is False,
            'Independent source review did not accept these frozen bytes')
    return b

def plain(v):
    if hasattr(v,'_jsonify'):return plain(v._jsonify())
    if hasattr(v,'tolist'):return plain(v.tolist())
    if isinstance(v,dict):return {str(k):plain(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [plain(x) for x in v]
    return v

def launch(admission):
    verify_ready();checked=check_admission(admission);checked['independentSourceReview']=check_independent_review(admission);r=load_runner()
    r.assert_no_native_overlap();inventory=host_inventory();require(not inventory,'Another live mesher/solver exists')
    resources=r.resources();require(resources['availablePhysicalGiB']>=20 and resources['availableCommitGiB']>=18 and resources['DfreeGiB']>=50,'Original resource floors not met')
    token=uuid.uuid4().hex;out=ROOT/'runs'/('refined_prime_'+token[:12]);out.mkdir()
    runtime=Path('D:/RIEpm')/('q7_'+token[:8]);runtime.mkdir(parents=True,exist_ok=False)
    for n in ('tmp','cache','prime_user_data'):(runtime/n).mkdir()
    meshout=HERE/('current_volume_'+token[:8]);lock=ROOT/'.fresh_fluent16.lock'
    with lock.open('x',encoding='utf8') as f:f.write(token)
    state=dict(schema='actual-q7-refined-prime-owner-v1',token=token,output=str(out),runtime=str(runtime),builderOutput=str(meshout),
        startedUtc=utc(),admission=checked,sourceReadiness=binding(HERE/'SOURCE_READY.json'),preLaunchInventory=inventory,
        preLaunchResources=resources,engineLaunched=False,ownershipReleased=False,success=False,CFDAllowed=False)
    client=owned=None
    try:
        env=dict(TEMP=str(runtime/'tmp'),TMP=str(runtime/'tmp'),TMPDIR=str(runtime/'tmp'),XDG_CACHE_HOME=str(runtime/'cache'),
                 PYPRIMEMESH_USER_DATA=str(runtime/'prime_user_data'),PYPRIMEMESH_CLEAR_EXAMPLES='0',PYPRIMEMESH_LAUNCH_CONTAINER='0',AWP_ROOT261=str(ANSYS))
        os.environ.update(env);os.chdir(runtime);save(out/'owner.json',state)
        import triangle_api_adapter as adapter
        import current_baffle_builder as builder
        private=adapter.prepare_private_input(runtime);state['actualPrivateInput']=private
        sys.path.insert(0,str(ANSYS/'meshing/site'))
        import ansys.meshing.prime as prime
        from ansys.meshing.prime.internals import config,launcher,utils
        require(not config.has_pim(),'Remote/PIM meshing excluded')
        port=utils.get_available_local_port();state.update(requestedPort=port,engineLaunchAttempted=True);save(out/'owner.json',state)
        owned=launcher.launch_server_process(prime_root=str(ANSYS/'meshing/Prime'),ip='127.0.0.1',port=port,n_procs=1,connection_type=config.ConnectionType.GRPC_SECURE)
        state.update(engineLaunched=True,retainedIdentity=r.retained_identity(owned));save(out/'owner.json',state)
        client=prime.Client(server_process=owned,ip='127.0.0.1',port=port,timeout=600.,connection_type=config.ConnectionType.GRPC_SECURE)
        api=adapter.BinaryReadbackApi(prime,client.model,private['path'],out/'binary_adapter',meshout)
        result=builder.build_with_owned_empty_model(api,client.model,meshout,projection_quality_bridge=None,max_cell_size_m=.02)
        require(result.get('CFDAllowed') is False and result.get('projectionAndSignedVolumeQualityVerified') is False,'Unexpected CFD qualification')
        mesh=meshout/'UNQUALIFIED_current_volume.msh';state.update(builderState=plain(result),unqualifiedMesh=binding(mesh))
        state['actualPartSummaries']=[plain(p.get_summary(prime.PartSummaryParams(client.model,print_mesh=True))) for p in client.model.parts]
        measures=[prime.CellQualityMeasure.SKEWNESS,prime.CellQualityMeasure.INVERSEORTHOGONAL,prime.CellQualityMeasure.ELEMENTQUALITY]
        params=prime.VolumeQualitySummaryParams(client.model,cell_quality_measures=measures)
        q=prime.VolumeSearch(client.model).get_volume_quality_summary(params)
        state['actualQualityDiagnostics']=dict(request=plain(params),actual=plain(q),signedVolumeQualified=False,CFDAllowed=False)
        require(q.error_code==prime.ErrorCode.NOERROR,'Actual quality query failed')
        require(len(q.quality_results_part)==len(client.model.parts)*3,'Quality result coverage incomplete')
        for row in q.quality_results_part:require(all(math.isfinite(float(v)) for v in (row.min_quality,row.max_quality)),'Nonfinite quality')
        state['meshGenerationReturned']=True
    except BaseException as error:state['error']=dict(type=type(error).__name__,message=str(error))
    finally:
        if client is not None:
            try:client.exit();state['clientExitReturned']=True
            except BaseException as error:state['clientExitError']=str(error)
        if owned is not None:
            while True:
                try:state['actualLauncherExitCode']=owned.wait(timeout=50);state['actualRetainedWaitReturned']=True;break
                except subprocess.TimeoutExpired:
                    state['actualExitStillPendingUtc']=utc();save(out/'owner.json',state)
                    print(json.dumps(dict(event='owned_prime_exit_pending',output=str(out),automaticTermination=False)),flush=True)
        try:post=host_inventory();state['actualPostHostInventory']=post
        except BaseException as error:
            post=[{'observationUnavailable':True}];state['postInventoryObservationError']=str(error)
        state['ownershipReleased']=owned is None or (state.get('actualRetainedWaitReturned') is True and not post)
        state['normalEngineClosure']=bool(state.get('clientExitReturned') is True and state.get('actualRetainedWaitReturned') is True and state.get('actualLauncherExitCode')==0 and not post)
        state['success']=bool(state.get('meshGenerationReturned') is True and state['normalEngineClosure'] and 'error' not in state)
        state['endedUtc']=utc();save(out/'execution_receipt.json',state);save(out/'owner.json',state)
        if state['ownershipReleased'] and lock.exists() and lock.read_text()==token:lock.unlink()
    print(json.dumps(dict(output=str(out),success=state['success'],CFDAllowed=False,actualLauncherExitCode=state.get('actualLauncherExitCode'))),flush=True)
    return 0 if state['success'] else 1

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--launch',action='store_true');p.add_argument('--admission',type=Path);a=p.parse_args()
    ready=verify_ready()
    if not a.launch:print(json.dumps(dict(sourcePreflightPassed=True,engineLaunched=False,physicalWingTriangles=2560,source=binding(__file__))));return 0
    require(a.admission is not None,'Explicit root admission required');return launch(json.loads(a.admission.read_text()))

if __name__=='__main__':raise SystemExit(main())
