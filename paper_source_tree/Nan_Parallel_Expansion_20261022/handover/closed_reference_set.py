"""Offline reference qualification after an actually completed operational drain.

No process/solver/control API is called. Old aggregate exit 1 and stale grants
are preserved; only independently witnessed full child recordings can qualify.
"""
from pathlib import Path
from datetime import datetime, timezone
import importlib.util
import json

ROOT = Path(__file__).resolve().parents[1]
POST = Path('D:/A_paper_revision_RIE/Nan_Postprocess_20261022')
OLD_CAMPAIGN = Path('D:/A_paper_revision_RIE/Nan_Five_Families_20261021T144241Z_1ec5d5/runs/p_9ed53f2dff174297')
BASE = POST/'validator/validate_nan.py'
BASE_SHA = 'a9f8cbea303fe67f434c97cbb07f0382abc07767232a7cf00e967c403e653ec7'
OLD_COORDINATOR = Path('D:/A_paper_revision_RIE/Nan_Parallel_Recovery_20261022/coordinator/parallel_study.py')
OLD_COORDINATOR_SHA = 'f9ed0448de9dacdc5d8501bca647a8c8989a57fad2f435dc331a3142f11a9dff'
EXPECTED = frozenset(('nan_w46_beta18_f20','nan_w63_beta18_f20','nan_w46_beta5_f20',
                      'nan_w46_beta22_f20','nan_w52_beta18_f20','nan_w62_beta18_f20'))
DRAINED = frozenset(('nan_w52_beta18_f20','nan_w62_beta18_f20'))


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def load_module(name, path, expected_sha):
    import hashlib
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected_sha:
        raise ValueError('Pinned offline qualifier source changed: '+str(path))
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def base_validator():
    return load_module('handover_private_original_validator',BASE,BASE_SHA)


def checked_binding(item, hashes):
    path=Path(item['path']).resolve()
    if hashes.binding(path) != item: raise ValueError('Bound handover/reference file changed: '+str(path))
    return path


def snapshot_events(path):
    raw=Path(path).read_bytes()
    text=raw.decode('utf-16') if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else raw.decode('utf-8-sig')
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def verify_retained_lineage(bound,identity,campaign,coordinator_source,expected_exit,hashes):
    """Bind the retained venv wrapper and real coordinator without conflating PIDs.

    A creation-bound live parent edge is historical evidence. Actual later waits
    establish each exit separately; current process absence is never substituted.
    """
    for key in ('actualSupervisorExit','coordinatorLineage','ownerKernelExit'):
        checked_binding(bound[key],hashes)
    witness=read(bound['actualSupervisorExit']['path'])
    lineage=read(bound['coordinatorLineage']['path']);kernel=read(bound['ownerKernelExit']['path'])
    if any(value.get(k) for value in (witness,lineage,kernel) for k in
           ('mockEvidenceOnly','_sourceMockOnly','syntheticInMemoryOnly','_syntheticInMemoryOnly')):
        raise ValueError('Synthetic wrapper/kernel evidence cannot establish actual closure')
    if (lineage.get('schema')!='actual-retained-wrapper-coordinator-lineage-v1'
            or Path(lineage['priorCampaignRoot']).resolve()!=Path(campaign).resolve()
            or lineage.get('queryHandleAccessOnly') is not True
            or lineage.get('anyNativeProcessLaunchedStoppedAttachedOrSourcesModified') is not False
            or lineage.get('coordinatorOrWrapperFinalExitClaimed') is not False):
        raise ValueError('Exact historical creation-bound wrapper/coordinator lineage is missing')
    wrapper,coordinator=lineage['retainedWrapper'],lineage['coordinator']
    for role in (wrapper,coordinator):
        checked_binding(role['imageBinding'],hashes)
        if (role.get('actuallyLiveAtCapture') is not True
                or not isinstance(role.get('rawCreationFILETIME'),int) or role['rawCreationFILETIME']<=0
                or Path(role['imageBinding']['path']).resolve()!=Path(role['image']).resolve()
                or role['imageBinding']['sha256']!=role['imageSha256']):
            raise ValueError('Historical runtime creation/image binding is incomplete')
    if (wrapper['pid']==coordinator['pid'] or coordinator['parentPid']!=wrapper['pid']
            or coordinator['rawCreationFILETIME']<wrapper['rawCreationFILETIME']
            or any(identity.get(k)!=coordinator[k] for k in ('pid','rawCreationFILETIME'))
            or Path(identity['image']).resolve()!=Path(coordinator['image']).resolve()):
        raise ValueError('Historical wrapper-to-owner parent/creation/image identity differs')
    for key in ('originalLineageEvidence','retainedLaunchOwner','supervisorStdout','coordinatorSource','sourceReadiness'):
        checked_binding(lineage['bindings'][key],hashes)
    if Path(lineage['bindings']['coordinatorSource']['path']).resolve()!=Path(coordinator_source).resolve():
        raise ValueError('Historical lineage binds a different coordinator source')
    launch=read(lineage['bindings']['retainedLaunchOwner']['path'])
    if (launch.get('schema')!='one-retained-parallel-nan-launch-v1'
            or wrapper['parentPid']!=launch['launcherIdentity']['pid']
            or launch.get('readiness')!=lineage['bindings']['sourceReadiness']
            or witness.get('command')!=launch.get('command')
            or Path(witness['command'][0]).resolve()!=Path(wrapper['image']).resolve()
            or str(coordinator_source) not in witness['command'] or '--launch' not in witness['command']):
        raise ValueError('Actual retained supervisor command/parent differs from the bound wrapper launch')
    observation=lineage['actualCimParentObservation']
    rows={x['ProcessId']:x for x in observation['rows']}
    if (observation.get('actualExitCode')!=0
            or rows.get(coordinator['pid'],{}).get('ParentProcessId')!=wrapper['pid']
            or rows.get(wrapper['pid'],{}).get('ParentProcessId')!=wrapper['parentPid']):
        raise ValueError('Actual captured parent observations do not establish the wrapper edge')
    events=snapshot_events(lineage['bindings']['supervisorStdout']['path'])
    started=[x for x in events if x.get('event')=='actual_parallel_coordinator_started']
    if (len(started)!=1 or started[0].get('retainedChildPid')!=wrapper['pid']
            or started[0].get('command')!=witness['command']):
        raise ValueError('Immutable retained supervisor start snapshot names a different child')
    if (witness.get('schema')!='actual-retained-parallel-nan-coordinator-exit-v1'
            or witness.get('actualChildPid')!=wrapper['pid'] or witness.get('actualExitCode')!=expected_exit
            or witness.get('actualRetainedPopenWaitReturned') is not True):
        raise ValueError('Actual retained wrapper exit'+str(expected_exit)+' is not established')
    for key in ('source','stdout','stderr'):checked_binding(witness[key],hashes)
    checked_binding(launch['source'],hashes)
    if witness['source']!=launch['source']:
        raise ValueError('Actual retained supervisor source differs from the captured launch')
    if (kernel.get('schema')!='verified-native-owner-event-observation-v1'
            or kernel.get('nativeOwnerActuallyExited') is not True or kernel.get('nativeExitCode')!=expected_exit
            or kernel.get('reason')!='actual_coordinator_handle_terminal'
            or kernel.get('noNativeRestartOrMutation') is not True
            or Path(kernel['campaign']).resolve()!=Path(campaign).resolve()
            or any(kernel['identity'].get(k)!=coordinator[k] for k in ('pid','rawCreationFILETIME'))
            or Path(kernel['identity']['image']).resolve()!=Path(coordinator['image']).resolve()):
        raise ValueError('Actual creation-bound coordinator kernel exit'+str(expected_exit)+' is not established')
    return {'actualWrapperExitCode':witness['actualExitCode'],'actualCoordinatorKernelExitCode':kernel['nativeExitCode'],
            'wrapperPid':wrapper['pid'],'coordinatorPid':coordinator['pid'],
            'campaignToken':lineage['priorCampaignToken'],
            'lineage':bound['coordinatorLineage'],'actualSupervisorExit':bound['actualSupervisorExit'],
            'ownerKernelExit':bound['ownerKernelExit'],'sourceReadiness':lineage['bindings']['sourceReadiness']}


def checked_handover(path, hashes, base):
    path=Path(path).resolve();proof=read(path)
    required={'schema':'parallel-nan-operational-drain-handover-v1',
        'actualOldCoordinatorExitCode':1,'actualRetainedSupervisorWaitReturned':True,
        'oldCoordinatorOwnershipReleased':True,'allGrantedNativeWorkersActuallyExited':True,
        'allGrantedContainersConfirmedAbsent':True,'oldGlobalLeasesReleased':True,
        'operationalDrainOnly':True,'noScientificOutcomeInferred':True}
    if any(proof.get(k)!=v for k,v in required.items()):
        raise ValueError('Actual operational drain/exit1/release evidence is incomplete')
    if any(proof.get(k) for k in ('mockEvidenceOnly','_sourceMockOnly','syntheticInMemoryOnly','_syntheticInMemoryOnly')):
        raise ValueError('Synthetic handover is not actual closed-reference evidence')
    if (Path(proof['priorCampaignRoot']).resolve()!=OLD_CAMPAIGN.resolve()
            or set(proof['expectedReferencedCaseNames'])!=EXPECTED
            or len(proof['expectedReferencedCaseNames'])!=6
            or set(proof['drainedCaseNames'])!=DRAINED or len(proof['drainedCaseNames'])!=2):
        raise ValueError('Handover does not name the exact six prior/two drained designs')
    bound=proof['bindings']
    for key in ('owner','executionReceipt','actualSupervisorExit','operatorFence','sourceReadiness','coordinatorLineage','ownerKernelExit'):
        checked_binding(bound[key],hashes)
    if (Path(bound['owner']['path']).resolve()!=OLD_CAMPAIGN/'campaign_owner.json'
            or Path(bound['executionReceipt']['path']).resolve()!=OLD_CAMPAIGN/'execution_receipt.json'
            or bound['sourceReadiness']!=base.PARALLEL_READINESS):
        raise ValueError('Handover escaped the exact old campaign/source envelope')
    owner,receipt=read(bound['owner']['path']),read(bound['executionReceipt']['path'])
    token=proof['priorCampaignToken']
    if (owner.get('campaignToken')!=token or receipt.get('campaignToken')!=token
            or Path(receipt['output']).resolve()!=OLD_CAMPAIGN
            or receipt.get('actualDriverExitCode')!=1
            or receipt.get('ownershipReleased') is not True
            or owner.get('ownershipReleased') is not True
            or owner.get('status')!='failed' or receipt.get('status')!='failed'):
        raise ValueError('Old actual aggregate exit1/failed/released state must remain intact')
    failure=receipt.get('failure',{})
    if (failure.get('type')!='PermissionError' or 'progress.json' not in failure.get('message','')
            or 'progress.json.pending' not in failure.get('message','')):
        raise ValueError('Old exit1 must remain the actual recorded operational progress-replacement failure')
    if Path(bound['actualSupervisorExit']['path']).resolve()!=OLD_COORDINATOR.parents[1]/'evidence/actual_retained_coordinator_exit.json':
        raise ValueError('Actual old retained witness belongs to another launch packet')
    lineage=verify_retained_lineage(bound,owner['coordinatorIdentity'],OLD_CAMPAIGN,OLD_COORDINATOR,1,hashes)
    if lineage['sourceReadiness']!=base.PARALLEL_READINESS or lineage['campaignToken']!=token:
        raise ValueError('Historical lineage source readiness differs from the old source seal')
    captured=read(bound['coordinatorLineage']['path'])
    for key in ('coordinatorSource',):
        item=captured['bindings'][key]
        if owner['sourceBindings'].get(item['path'])!={k:item[k] for k in ('bytes','sha256')}:
            raise ValueError('Historical coordinator source differs from the actual sealed packet')
    witness=read(bound['actualSupervisorExit']['path'])
    if (owner['sourceBindings'].get(witness['source']['path'])
            != {k:witness['source'][k] for k in ('bytes','sha256')}):
        raise ValueError('Actual retained supervisor source differs from the old sealed launch packet')
    fence=read(bound['operatorFence']['path'])
    flags={'schema':'bounded-live-progress-operational-drain-fence-v1',
        'targetBytesWrittenByHelper':False,'nativeLaunchedKilledAttachedOrSourcesChanged':False,
        'actualCoordinatorFailureOrFinalClosureClaimed':False,'fenceReleased':True,'actualHelperExitCode':0,
        'pendingStillPresentBeforeRelease':True,'ownerAndGrantsUnchangedBeforeEarlyRelease':True}
    if any(fence.get(k)!=v for k,v in flags.items()):
        raise ValueError('The bound transient fence is not a successful bounded operational event')
    preparation=read(checked_binding(fence['binding'],hashes))
    if (preparation.get('schema')!='exact-live-progress-operational-drain-binding-v1'
            or Path(preparation['campaign']).resolve()!=OLD_CAMPAIGN
            or preparation['campaignToken']!=token
            or Path(preparation['coordinatorSource']['path']).resolve()!=OLD_COORDINATOR
            or preparation['coordinatorSource']['sha256']!=OLD_COORDINATOR_SHA
            or preparation['sourceReadiness']!=base.PARALLEL_READINESS
            or preparation.get('operationalTargetAbsentFromSealedSourceBindings') is not True):
        raise ValueError('Fence preparation does not bind the exact old coordinator/campaign')
    for name in ('helper','coordinatorSource'):checked_binding(preparation[name],hashes)
    if any(preparation['identity'].get(k)!=owner['coordinatorIdentity'].get(k)
           for k in ('pid','rawCreationFILETIME')):
        raise ValueError('Fence preparation belongs to a different old coordinator identity')
    # Closure is established by the final handover and retained waits, never by
    # the transient fence, current PID absence or a new container inventory.
    if not fence.get('postAcquisitionPendingObservedUtc') or not fence.get('releasedUtc'):
        raise ValueError('Actual fence acquisition/release clocks are absent')
    for name,recorded in (('initialProgress',preparation['initialProgress']),
                          ('campaignOwnerAndGrants',preparation['campaignOwnerAndGrants']),
                          ('pending',fence['pending'])):
        snapshot=proof['historicalSnapshots'][name]
        if not Path(snapshot['path']).resolve().is_relative_to(ROOT/'evidence'):
            raise ValueError('Historical operational snapshot is not preserved in the new evidence directory')
        checked_binding(snapshot,hashes)
        if any(snapshot[k]!=recorded[k] for k in ('bytes','sha256')):
            raise ValueError('Preserved historical operational bytes differ: '+name)
    historical_owner=read(proof['historicalSnapshots']['campaignOwnerAndGrants']['path'])
    if historical_owner.get('grants')!=owner['grants']:
        raise ValueError('Actual old grants changed between the bounded fence and final drain')
    designs={g['case']:g for g in owner['grants'].values()
             if g.get('case')!=base.CONTROL and not g.get('isolationProbe')}
    probes=[g for g in owner['grants'].values() if g.get('isolationProbe') and g.get('role')=='isolation_probe']
    if len(designs)!=6 or set(designs)!=EXPECTED:
        raise ValueError('The old campaign design grant set differs from the predeclared six')
    if (len(owner['grants'])!=8 or len(probes)!=2
            or receipt.get('controlPassed') is not True or receipt.get('nativeParallelIsolationPassed') is not True):
        raise ValueError('The original full control and two-probe qualification must remain explicit')
    for key in ('trustedControlReference','closedControlExecution','nativeParallelIsolationAssessment'):
        checked_binding(owner[key],hashes)
    isolation=read(owner['nativeParallelIsolationAssessment']['path'])
    if (isolation.get('nativeParallelIsolationPassed') is not True
            or isolation.get('bothActualRetainedChildExitCodesZero') is not True
            or isolation.get('bothPrefixSourceEquivalent') is not True or len(isolation.get('probeResults',[]))!=2):
        raise ValueError('Old historical native isolation evidence is incomplete')
    reference=read(owner['trustedControlReference']['path'])
    control_exit=read(owner['closedControlExecution']['path'])
    if (reference.get('schema')!='verified-closed-nan-control-reference-v1'
            or not reference.get('sourceBindings') or not reference.get('outputBindings')
            or control_exit.get('actualRetainedPopenWaitReturned') is not True
            or control_exit.get('actualExitCode')!=0
            or control_exit.get('campaignToken')!=reference.get('sourceCampaignToken')):
        raise ValueError('The actual retained original full control exit0 is missing')
    if len({g['output'] for g in designs.values()})!=6:
        raise ValueError('Prior designs share an output or repeat a recording')
    # Before any raw hash, establish actual retained exits and owned closure for
    # every old grant, including its historical diagnostic probes.
    for grant in owner['grants'].values():
        output=Path(grant['output']).resolve()
        if output.parent!=OLD_CAMPAIGN:raise ValueError('Old grant escaped its campaign')
        actual=read(output/'actual_retained_child_exit.json')
        result=read(output/'worker_result.json');ownership=read(output/'worker_ownership.json')
        if (actual.get('schema')!='actual-retained-isolated-nan-child-exit-v1'
                or actual.get('actualRetainedPopenWaitReturned') is not True or actual.get('actualExitCode')!=0
                or actual.get('actualChildPid')!=grant['actualChildPid']
                or actual.get('workerToken')!=grant['workerToken'] or actual.get('campaignToken')!=token
                or Path(actual['output']).resolve()!=output
                or result.get('actualDriverExitCode')!=0 or result.get('ownershipReleased') is not True
                or ownership.get('nativeClosed') is not True or ownership.get('actualDockerClientExitCode')!=0
                or ownership.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is not True):
            raise ValueError('An old granted worker lacks its actual retained exit0/owned closure')
    hashes.verify_map(reference['sourceBindings']);hashes.verify_map(reference['outputBindings'])
    checked_binding(isolation['actualConcurrentNativeContainersProven'],hashes)
    for item in isolation['probeResults']:checked_binding(item,hashes)
    return proof,owner,receipt,designs


def qualify_prior(row,grant,owner,receipt,handover_binding,base,hashes):
    output=Path(grant['output']).resolve();actual=read(output/'actual_retained_child_exit.json')
    result=read(output/'worker_result.json')
    if result['adapterSourceBindings']!=owner['sourceBindings'] or result['adapterSourceBindings']!=receipt['sourceBindings']:
        raise ValueError('Prior worker source packet differs from the actual old campaign')
    base.verify_original_envelope(result['originalSources'],result['adapterSourceBindings'],owner,
                                  read(base.ORIGINAL_READINESS['path']),hashes)
    verifier=load_module('handover_private_original_coordinator',OLD_COORDINATOR,OLD_COORDINATOR_SHA)
    # The original verifier uses the same SHA256 bindings; memoize actual closed
    # reads with the already tested Hashes implementation, never a live prefix.
    verifier.binding=hashes.binding
    verification=verifier.verify_worker(output,grant,owner['campaignToken'],actual['actualExitCode'])
    if row['name'] not in DRAINED:
        if grant.get('status')!='completed':raise ValueError('An ordinary prior case lost its original completed parent grant')
        qualified=base.qualify(output,grant,row,owner,receipt,read(base.ORIGINAL_READINESS['path']),hashes)
        route='existing_parent_case'
    else:
        if grant.get('status')!='running' or any(x.get('workerToken')==grant['workerToken'] for x in receipt.get('cases',[])):
            raise ValueError('Drained route requires the exact stale running grant and absent old case record')
        # A fresh independent case-local assessment, NOT a copied/edited old
        # aggregate receipt or grant. Its only zero exit is the actual child.
        context={'schema':'independent-drained-child-scientific-assessment-context-v1',
            'qualificationAuthority':'offline original verify_worker + retained child wait + operator handover',
            'priorCoordinatorActualExitCode':1,'operatorHandover':handover_binding,
            'output':str(OLD_CAMPAIGN),'campaignToken':owner['campaignToken'],
            'sourceBindings':owner['sourceBindings'],'cases':[{
                'studyCase':row,'output':str(output),'workerToken':grant['workerToken'],
                'actualDriverExitCode':actual['actualExitCode'],'verification':verification}]}
        original_screen=base.closed_screen
        def independent_screen(path,actual_grant,case_context):
            if (Path(path).resolve()!=output or actual_grant!=grant or case_context is not context
                    or case_context['priorCoordinatorActualExitCode']!=1
                    or actual_grant.get('status')!='running'):
                raise ValueError('Independent drained-child context escaped its exact closure facts')
            return 'closed_candidate','Explicit independent child closure; old parent/grant state unchanged'
        base.closed_screen=independent_screen
        try:qualified=base.qualify(output,grant,row,owner,context,read(base.ORIGINAL_READINESS['path']),hashes)
        finally:base.closed_screen=original_screen
        route='offline_drained_child'
    return {'studyCase':row,'output':str(output),'workerToken':grant['workerToken'],
        'status':'completed','actualDriverExitCode':actual['actualExitCode'],'verification':verification,
        'actualParentExit':hashes.binding(output/'actual_retained_child_exit.json'),
        'workerResultBinding':hashes.binding(output/'worker_result.json'),
        'actualParentExitBinding':hashes.binding(output/'actual_retained_child_exit.json'),
        'assessmentBinding':hashes.binding(output/'sensitivity_assessment.json'),
        'manifestBinding':hashes.binding(output/'run_manifest.json'),
        'outputBindings':qualified['output_bindings'],'sourceBindings':owner['sourceBindings'],
        'originalSourceBindings':read(output/'worker_result.json')['originalSources'],
        'originalGrantStatus':grant['status'],'qualificationRoute':route,
        'oldCoordinatorActualExitCode':1,'newRecordingClaimed':False,'qualifiedNative':qualified}


def assess(handover_path,expected_names,hashes):
    if len(expected_names)!=6 or set(expected_names)!=EXPECTED:
        raise ValueError('Exactly the predeclared six existing designs are required')
    base=base_validator();proof,owner,receipt,grants=checked_handover(handover_path,hashes,base)
    study=read(base.STUDY_ROOT/'study.json');rows={r['name']:r for r in study['caseMatrix'] if not r['control']}
    handover=hashes.binding(handover_path)
    cases=[qualify_prior(rows[name],grants[name],owner,receipt,handover,base,hashes) for name in sorted(EXPECTED)]
    return {'schema':'verified-closed-prior-nan-design-reference-set-v1',
        'createdUtc':datetime.now(timezone.utc).isoformat(),'priorCampaignRoot':str(OLD_CAMPAIGN),
        'priorCampaignToken':owner['campaignToken'],'expectedReferencedCaseNames':sorted(EXPECTED),
        'drainedCaseNames':sorted(DRAINED),'operatorHandover':handover,
        'priorCoordinatorActualExitCode':1,'priorCoordinatorOperationalFailureReclassified':False,
        'priorBindings':proof['bindings'],'cases':cases,
        'allReferencesActuallyClosedAndQualified':True,'newRecordingsClaimed':False,
        'qualifierSources':{'originalValidator':hashes.binding(BASE),'originalVerifyWorker':hashes.binding(OLD_COORDINATOR),
                           'handoverQualifier':hashes.binding(__file__)}}


def prepare_closed_references(handover_path,expected_names,output_path):
    target=Path(output_path).resolve()
    if target!=ROOT/'evidence/verified_prior_design_references.json' or target.exists():
        raise ValueError('Require a new, never-overwritten prior reference set in this continuation')
    base=base_validator();hashes=base.Hashes(ROOT/'derived_validation_cache/closed_reference_hashes.json',fresh=True)
    packet=assess(handover_path,expected_names,hashes)
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('x',encoding='utf-8') as stream:json.dump(packet,stream,indent=2,allow_nan=False)
    hashes.save();return packet


def verify_closed_reference_set(path,original_rows,*,fresh=False):
    path=Path(path).resolve()
    if path!=ROOT/'evidence/verified_prior_design_references.json':
        raise ValueError('Reference set belongs to another continuation')
    packet=read(path)
    if (packet.get('schema')!='verified-closed-prior-nan-design-reference-set-v1'
            or packet.get('allReferencesActuallyClosedAndQualified') is not True
            or packet.get('newRecordingsClaimed') is not False
            or packet.get('priorCoordinatorActualExitCode')!=1
            or packet.get('priorCoordinatorOperationalFailureReclassified') is not False):
        raise ValueError('Prior reference set lacks honest actual closure provenance')
    if any(packet.get(k) for k in ('mockEvidenceOnly','_sourceMockOnly','syntheticInMemoryOnly','_syntheticInMemoryOnly')):
        raise ValueError('Synthetic reference packets cannot supply actual recordings')
    rows={r['name']:r for r in original_rows if not r.get('control')}
    if not EXPECTED<=set(rows):raise ValueError('Original declared study does not contain the six reference cases')
    cases=packet['cases']
    if (len(cases)!=6 or {x['studyCase']['name'] for x in cases}!=EXPECTED
            or any(x['studyCase']!=rows[x['studyCase']['name']] for x in cases)):
        raise ValueError('Reference cases differ from the exact original declared rows')
    base=base_validator();hashes=base.Hashes(ROOT/'derived_validation_cache/closed_reference_hashes.json',fresh=fresh)
    checked_binding(packet['operatorHandover'],hashes)
    actual=assess(packet['operatorHandover']['path'],packet['expectedReferencedCaseNames'],hashes)
    comparable=lambda value:{k:v for k,v in value.items() if k!='createdUtc'}
    if comparable(actual)!=comparable(packet):raise ValueError('Prior reference set differs from independently verified actual closure facts')
    hashes.save();return packet
