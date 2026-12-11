"""Compile-qualified generic serial capture reuse; no launch or repair on import.

No historical normal Fluent0 is claimed. Only two already compiled capture
DLLs are copied later into a fresh owned runtime. No geometry/map/motion data.
"""
from pathlib import Path
from datetime import datetime,timezone
import json,shutil,socket,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
Q=HERE.parents[1]
V3=HERE.parent/'mesh_recovery_v3'
sys.path.insert(0,str(V3))
import mesh_export_recovery as recovery
import encoding_compat
from mesh_export_recovery import binding,require,legacy
READY=HERE/'SOURCE_READY.json'
CANDIDATE=Q/'analysis/precompiled_serial_candidate_20261024T153602Z_dbb048/candidate.json'
CANDIDATE_SHA='c8a5a3b1635f4bf69ef522a927fd4a4c63f197d9771a3cc89253ba652ad7522e'
SOURCE_SHA='b67434daf8115c41092ef128e446506dcd10d2febdc2f7534517bfea5fd4e36a'
DLL_SHA={'3ddp_host':'ac0288d1771fc1dc26ad043c8b499131827b0e9432cb16cf52a7db86c0cac062',
         '3ddp_node':'5e343bb72468893400c89626bee1a5926aebd0d949126d3980f9aa0196a66e0d'}
BLOCKED_OUTPUT=Q/'runs/p_b47b999d0513'
BLOCKED_RUNTIME=Q/'runtime/e_b47b999d'
BLOCKED_TOKEN='b47b999d05134917a897b0766cba51df'
CANCEL_FOLDER=Q/'analysis/compiler_cancellation_protocol_20261024_v1'
CANCEL_FILES={'helperSource':(CANCEL_FOLDER/'compiler_child_fallback.py','02c03bd6df0fee248204e6af55bb9b50567775ab7034a6cd90dfbcdb79558eda'),
    'sourceReadiness':(CANCEL_FOLDER/'SOURCE_READY.json','a70c499fb7a84d9ca85101b649d5b1f89311060f94ff014901cca2c4b5f73424'),
    'protocol':(CANCEL_FOLDER/'protocol.json','d4f87e4b38f923c0e29cc146643dfe630f4e83b42b0224fc4adf105209c1c86f')}
EXACT_IDENTITIES={
    'compilerChild':dict(pid=25864,rawCreationFILETIME=134373280729149319,image=dict(path='C:\\Program Files\\ANSYS Inc\\v261\\commonfiles\\CPython\\3_10\\winx64\\Release\\python\\python.exe',bytes=91648,sha256='d2c3d6c6e5fefc86a1db5af95b01fbdf3793c5e44f8813d176e344fe9158d298')),
    'directSConsParent':dict(pid=37568,rawCreationFILETIME=134373280728515874,image=dict(path='C:\\Program Files\\ANSYS Inc\\v261\\commonfiles\\CPython\\3_10\\winx64\\Release\\python\\Scripts\\scons.exe',bytes=14336,sha256='bbb3de5707629e6a60a0c238cd477b28f07f0066982fda953fa6fcec39073a4a')),
    'serialOwnerLauncher':dict(pid=45680,rawCreationFILETIME=134373280472941265,image=dict(path='C:\\Windows\\System32\\cmd.exe',bytes=344064,sha256='65ec268add3973b6dca64222985da47caeaee44a340b0ec1466782914fd743d9'))}

def exact_identity(actual,expected):
    require(actual.get('pid')==expected['pid'] and actual.get('rawCreationFILETIME')==expected['rawCreationFILETIME'],'Exact original process identity/birth differs')
    image=actual.get('image',{});wanted=expected['image']
    require(str(Path(image.get('path','')).resolve()).casefold()==str(Path(wanted['path']).resolve()).casefold() and
            image.get('bytes')==wanted['bytes'] and image.get('sha256')==wanted['sha256'],'Original process executable path/bytes/hash differs')

def actual_version_matches(value):return value in ('Ansys Fluent 2026 R1','26.1.0')

def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def verified(b):
    require(binding(b['path'])==b,'Bound V4 source/evidence changed: '+b['path']);return read(b['path'])

def validate_candidate_documents(p,build,terminal,leaf_builds,metadata_text,settings_text):
    require(p.get('schema')=='source-only-precompiled-serial-capture-candidate-v1' and p.get('compilerQualifiedBytesOnly') is True,'Only the exact compile-qualified candidate is allowed')
    require(p['originalSource']['sha256']==SOURCE_SHA and p.get('computeNodesAllowed')==1 and p.get('libraryNamespaceObserved')=='capture','Different source or compute-node scope')
    require(terminal.get('actualFinalExitCode')==0 and terminal.get('sessionClosed') is True and terminal.get('actualBuildsCompleted')==3,'Actual retained compiler command0 required')
    require(build.get('success') is True and build.get('FluentLoaded') is False,'Do not invent a historical Fluent qualification')
    require(p['historicalRuntime'].get('historicalNormalFluentExitZeroEstablished') is False and
            p['historicalRuntime']['cleanup']['ownedTreeStop']['processExitCode']==1,'Historical intentional engine1 must remain explicit')
    require(set(leaf_builds)==set(DLL_SHA) and len(p['binaries'])==2,'Both exact serial double-precision host/node binaries required')
    for item in p['binaries']:
        variant=item['variant'];leaf=leaf_builds[variant];pe=item['staticPE']
        require(item['dll']['sha256']==DLL_SHA[variant] and leaf.get('dll')==item['dll'] and leaf.get('actualExitCode')==0 and leaf.get('ownedBuildProcessExited') is True,'Actual original closed compiler0/dll binding differs')
        require(item['source']['sha256']==SOURCE_SHA and pe.get('isAMD64PE32Plus') is True and pe.get('callbackNameEmbedded') is True and
                set(pe['exports'])=={'UDF_Inquire_Release','n_udf_data','udf_data'},'Exact source/PE/Fluent UDF exports required')
        require(('fl_mpi2610.exe' in pe['imports'])==(variant=='3ddp_node'),'Wrong installed26.1 node/host ABI')
        text=metadata_text[variant]
        require(text.count('UDF_TYPE_ON_DEMAND')==1 and 'hb_capture_baffle_membership_candidate_v1' in text and
                all(x not in text for x in ('UDF_TYPE_GRID_MOTION','UDF_TYPE_PROFILE','UDF_TYPE_ADJUST')),'Only the generic capture callback may be reused')
        settings=settings_text[variant]
        require("VERSION = '"+variant+"'" in settings and "FLUENT_ARCH = 'win64'" in settings and "FLUENT_RELEASE = 'fluent26.1.0'" in settings,'Different installed version/dimension/precision')

def check_candidate():
    require(binding(CANDIDATE)['sha256']==CANDIDATE_SHA,'The proposed old-byte candidate changed')
    p=read(CANDIDATE);build=verified(p['buildReceipt']);terminal=verified(p['retainedCompilerTerminal'])
    leaves={};metadata={};settings={}
    for item in p['binaries']:
        for key in ('dll','compilerReceipt','source','metadata','userSettings'):require(binding(item[key]['path'])==item[key],'Historical capture source/product changed')
        leaves[item['variant']]=verified(item['compilerReceipt'])
        metadata[item['variant']]=Path(item['metadata']['path']).read_text()
        settings[item['variant']]=Path(item['userSettings']['path']).read_text()
    validate_candidate_documents(p,build,terminal,leaves,metadata,settings)
    require(binding(legacy.capture.SERIAL_SOURCE)['sha256']==SOURCE_SHA,'Current original serial recipe expects a different C source')
    for b in p['captureManifestBindingsReverified']:require(binding(b['path'])==b,'Historical capture build envelope changed')
    for key in ('installedHeaderClosure','installedLinkLibraryBindings'):
        for b in verified(p[key])['files']:require(binding(b['path'])==b,'Installed26.1 headers/link ABI changed')
    old=verified(p['historicalRuntime']['executionReceipt']);verified(p['historicalRuntime']['actualTerminal'])
    require(old['cleanup']==p['historicalRuntime']['cleanup'],'Do not conceal historical forced closure')
    return p

def verify_ready():
    recovery.verify_ready();ready=read(READY)
    require(ready.get('schema')=='q7-precompiled-serial-capture-source-readiness-v4' and ready.get('sourceFixtureChecksPassed') is True and ready.get('engineLaunched') is False,'Frozen V4 preparation source required')
    for b in ready['sourceBindings']+ready['immutableDependencies']:require(binding(b['path'])==b,'V4 source/dependency changed')
    check_candidate();return ready

def blocked_closure(a):
    """Require actual prior terminal closure, never prior success or exit0.

    Root supplies an actual retained-tool/owner witness after92903 terminates.
    Any deliberate compiler interruption also needs direct author approval and
    the actual scoped interruption receipt. This module cannot perform it.
    """
    p=verified(a['priorBlockedCommandClosure'])
    require(p.get('schema')=='root-observed-blocked-q7-command-closure-v4' and p.get('retainedSessionId')==92903,'Exact blocked prior command must actually close')
    actual=p['actualToolResult'];code=p['actualOuterExitCode']
    require(type(code) is int and actual.get('exit_code')==code and actual.get('session_id') is None and bool(actual.get('chunk_id')),'Actual returned retained-tool terminal result required')
    owner=verified(p['actualOwnerExit'])
    require(Path(p['actualOwnerExit']['path']).resolve()==BLOCKED_OUTPUT/'actual_owner_exit.json' and owner.get('token')==BLOCKED_TOKEN and
            Path(owner.get('output','')).resolve()==BLOCKED_OUTPUT and Path(owner.get('runtime','')).resolve()==BLOCKED_RUNTIME and
            owner.get('processorCount')==1 and owner.get('freshLauncherPid')==45680 and owner.get('actualPort')==54449 and owner.get('actualCortexPid')==41136,
            'The actual original blocked serial owner must close, not an unrelated owner')
    exact_identity(owner.get('retainedLaunchIdentity',{}),EXACT_IDENTITIES['serialOwnerLauncher'])
    require(owner['retainedLaunchIdentity'].get('identityFromActualRetainedKernelHandle') is True,'Original retained launcher identity required')
    require(owner.get('ownershipReleased') is True and owner.get('actualRetainedPopenWaitReturned') is True and
            owner.get('allFreshHostSolversConfirmedAbsent') is True and owner.get('actualOtherHostSolversAfterClosure')==[], 'Prior owner wait/release/solver absence is incomplete')
    require(type(owner.get('actualLauncherExitCode')) is int and p['actualPriorLauncherExitCode']==owner['actualLauncherExitCode'],'Preserve actual previous launcher exit, including a possible0 with successfalse')
    require(p.get('actualPriorSuccess')==owner.get('success') and p.get('priorOutcomeRelabelled') is False,'Prior success/failure must not be relabelled')
    require(p.get('priorPortConfirmedAbsent') is True and p.get('priorSharedLockConfirmedAbsent') is True and p.get('actualAbsenceEvidence'),'Prior port/lock/identity closure evidence required')
    verified(p['actualAbsenceEvidence'])
    if p.get('closureMethod')=='author-approved-compiler-interruption':
        approval=verified(p['explicitUserApproval']);stop=verified(p['actualInterruption']);authorization=verified(p['cancellationAuthorization'])
        require(binding(p['explicitUserMessageSource']['path'])==p['explicitUserMessageSource'],'Actual human message bytes changed')
        require(approval.get('schema')=='future-direct-human-exact-compiler-child-approval-evidence-v1' and approval.get('origin')=='direct_human_user_message' and
                approval.get('authorRole')=='human' and approval.get('explicitHumanApproval') is True and bool(approval.get('humanMessageText')) and
                approval.get('humanMessageSource')==p['explicitUserMessageSource'] and approval.get('explicitlySupersedesPriorNoKillInstruction') is True,'No interruption without direct bound author approval')
        require(stop.get('schema')=='actual-exact-child-compiler-interruption-observation-v1' and stop.get('actualRetainedRootToolSession')==92903 and
                stop.get('ownerDirectory')==str(BLOCKED_OUTPUT) and stop.get('ownerToken')==BLOCKED_TOKEN and
                stop.get('terminateProcessApiAccepted') is True and stop.get('targetActuallyExited') is True and stop.get('actualTargetExitCode')==1 and
                stop.get('userAuthorizedInterruptionActuallyObserved') is True and stop.get('classification')=='user_authorized_compiler_child_interruption' and
                stop.get('parentSolverOrWrapperTerminated') is False and stop.get('normalCompileExitZeroClaimed') is False,'Actual exact compiler-only interruption, not inferred cancellation, required')
        require(set(stop.get('verifiedActualIdentities',{}))==set(EXACT_IDENTITIES),'Actual three-process identity observations required')
        for key,wanted in EXACT_IDENTITIES.items():exact_identity(stop['verifiedActualIdentities'][key],wanted)
        future=stop.get('futureAuthorization',{})
        require(future.get('authorization')==p['cancellationAuthorization'] and future.get('humanApproval')==p['explicitUserApproval'] and
                future.get('humanMessageSource')==p['explicitUserMessageSource'],'The actual interruption must bind this exact author approval/message/authorization')
        require(authorization.get('schema')=='future-root-authorized-exact-compiler-child-interruption-v1' and authorization.get('rootToolSession')==92903 and
                authorization.get('rootAuthorizedCancellation') is True and authorization.get('rootConfirmsDirectHumanApproval') is True and
                authorization.get('newHumanInstructionOverridesHeartbeatNoKill') is True and authorization.get('approvalNotInferredFromPerformanceRequest') is True and
                authorization.get('humanApprovalEvidence')==p['explicitUserApproval'] and authorization.get('onlyCompilerChildMayBeTerminated') is True and
                authorization.get('solverParentWrapperOrToolTerminationAuthorized') is False,'Exact source-bound root cancellation authorization required')
        require(approval.get('action')==authorization.get('action')=='cancel_only_exact_stalled_compiler_python_child','Approval must authorize this exact scoped action')
        exact_identity(approval.get('target',{}),EXACT_IDENTITIES['compilerChild'])
        for key,label in (('target','compilerChild'),('directSConsParent','directSConsParent'),('serialOwnerLauncher','serialOwnerLauncher')):
            exact_identity(authorization.get(key,{}),EXACT_IDENTITIES[label])
        for key,(path,sha) in CANCEL_FILES.items():
            actual=binding(path)
            require(actual['sha256']==sha and stop.get(key)==authorization.get(key)==actual,'Actual interruption used a different bound cancellation implementation')
    else:require(p.get('closureMethod')=='natural-terminal','Unknown prior closure method')
    return p

def pre_admission(a,driver,schema):
    verify_ready();require(a.get('schema')==schema and a.get('driverSource')==binding(driver),'Wrong V4 driver/schema')
    require(a.get('sourceReadiness')==binding(recovery.V2/'SOURCE_READY.json') and a.get('recoverySourceReadiness')==binding(recovery.READY) and a.get('precompiledSourceReadiness')==binding(READY),'All actual V2/V3/V4 source envelopes required')
    stamp=datetime.fromisoformat(a['checkedUtc'].replace('Z','+00:00'))
    require(stamp.tzinfo is not None and 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=300 and a.get('computerName','').casefold()==socket.gethostname().casefold(),'Fresh same-host V4 admission within300seconds required')
    for key,schema0,ready in (('recoveryIndependentReview','q7-mesh-export-recovery-source-review-v3',recovery.READY),('precompiledIndependentReview','q7-precompiled-serial-capture-source-review-v4',READY)):
        review=verified(a[key]);require(review.get('schema')==schema0 and review.get('passed') is True and review.get('sourceReadiness')==binding(ready) and review.get('engineLaunched') is False,'Actual independently reviewed source required')
    legacy.check_independent_review(a);recovery.refined_physical.closed_baseline(a);blocked_closure(a)
    require(a.get('originalPrimeNonzeroExitAcknowledged') is True and a.get('recoveryForIndependentFluentQualificationOnly') is True and
            a.get('precompiledCaptureReuseAcknowledged') is True and a.get('historicalNormalCaptureRuntimeZeroClaimed') is False,'Explicit procedural capture/Prime recovery scope required')
    return recovery.check_recovery(a['meshExportRecoveryAudit'],a['primeReceipt'],live=True)

def copy_serial_capture(o):
    require(o.rank==1,'This generic serial capture must never be used with16 compute nodes')
    require(actual_version_matches(o.state.get('actualVersion')),'Actual new owner must read back the exact installed Fluent2026R1 version representation')
    p=check_candidate();library=o.runtime/'capture';require(not library.exists(),'Fresh exact-runtime capture library path required')
    paths=[]
    for item in p['binaries']:
        folder=library/'win64'/item['variant'];folder.mkdir(parents=True)
        for key,name in (('dll','libudf.dll'),('metadata','udf_names.c'),('source','capture_baffle_membership_candidate.c'),('userSettings','user.txt')):
            source=Path(item[key]['path']);target=folder/name;shutil.copy2(source,target)
            require(binding(target)['sha256']==item[key]['sha256'],'Fresh capture library copy differs')
            paths.append(dict(original=item[key],actualCopy=binding(target)))
    proof=dict(schema='actual-precompiled-generic-serial-capture-copy-v4',candidate=binding(CANDIDATE),sourceReadiness=binding(READY),
        library=str(library),computeNodes=1,sourceSHA256=SOURCE_SHA,copies=paths,actualCompilerExecutedNow=False,
        historicalCompilerExits=[0,0],historicalNormalFluentExitZeroClaimed=False,historicalIntentionalEngineExitCode=1,
        oldGeometryOrMappingCopied=False,gridMotionOrLoadLibrariesCopied=False,newActualLoadAndCaptureStillRequired=True)
    path=o.out/'actual_precompiled_capture_copy.json';recovery.save(path,proof)
    o.record('actual_precompiled_generic_serial_capture_reuse',dict(copyProof=binding(path),freshCompileClaimed=False))
    return str(library),'hb_capture_baffle_membership_candidate_v1::capture'
