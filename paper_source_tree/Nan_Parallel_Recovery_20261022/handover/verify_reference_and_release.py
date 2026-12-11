"""Verify genuinely closed gates and quarantine only an interrupted owner's leases."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,importlib.util,json,subprocess,sys

ROOT=Path(__file__).resolve().parent.parent
PAPER=Path('D:/A_paper_revision_RIE').resolve()
OLD=PAPER/'Nan_Parallel_20261022'
CAMPAIGN=PAPER/'Nan_Five_Families_20261021T144241Z_1ec5d5/runs/p_adc80022de8b4da7'
CONTROL=CAMPAIGN/'c_7c2deda1a1cd4afb'
NAN=CAMPAIGN.parents[1]

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def utc():return datetime.now(timezone.utc).isoformat()
def bind(p):
    p=Path(p).resolve();h=hashlib.sha256()
    with p.open('rb')as f:
        for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
    return dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest())
def verify(b):assert bind(b['path'])==b,b['path']
def verify_map(m):
    for p,b in m.items():
        actual=bind(p);assert actual['sha256']==b['sha256'] and actual['bytes']==b['bytes'],p
def write_new(p,value):
    with Path(p).open('x',encoding='utf-8')as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
def command(args):
    r=subprocess.run(args,capture_output=True,text=True,encoding='utf-8',timeout=30,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    assert r.returncode==0,r.stderr
    return dict(command=args,exitCode=r.returncode,stdout=r.stdout,stderr=r.stderr,observedUtc=utc())

def main():
    assert not(ROOT/'evidence/interruption_resource_release.json').exists()
    spec=importlib.util.spec_from_file_location('prior_coordinator_read_only',OLD/'coordinator/parallel_study.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    old=read(CAMPAIGN/'campaign_owner.json');token=old['campaignToken']
    result=read(CONTROL/'worker_result.json');assessment=read(CONTROL/'sensitivity_assessment.json')
    parent=read(CONTROL/'actual_retained_child_exit.json');own=read(CONTROL/'worker_ownership.json')
    assert result['status']=='completed' and result['control'] is True and result['nativeLaunched'] is True
    assert result['actualDriverExitCode']==0 and result['ownershipReleased'] is True
    assert m.validate_control(assessment)
    assert parent['actualRetainedPopenWaitReturned'] and parent['actualExitCode']==0
    assert parent['campaignToken']==token==result['campaignToken'] and parent['workerToken']==result['workerToken']
    assert own['nativeClosed'] and own['actualDockerClientExitCode']==0
    assert own['ownedContainerFinalCheck']['confirmedAbsent']
    assert read(CONTROL/'metrics.json')['acceptedPhysicalIntervals']==1920
    verify_map(result['adapterSourceBindings']);verify_map(result['outputBindings'])
    isolation_path=CAMPAIGN/'parallel_isolation_assessment.json';isolation=read(isolation_path)
    assert isolation['nativeParallelIsolationPassed'] and isolation['bothActualRetainedChildExitCodesZero']
    assert isolation['bothPrefixSourceEquivalent'] and isolation['notStudyCases']
    nested=[isolation['actualConcurrentNativeContainersProven'],*isolation['probeResults']]
    for b in nested:verify(b)
    barrier=read(isolation['actualConcurrentNativeContainersProven']['path'])
    assert barrier['actualConcurrentDockerPresenceConfirmed']
    for b in barrier['probeReadyBindings']:verify(b);nested.append(b)
    for b in isolation['probeResults']:
        r=read(b['path']);assert r['status']=='completed_probe' and r['actualDriverExitCode']==0 and r['ownershipReleased']
        assert r['assessmentPassed'] and r['nativeLaunched'];verify_map(r['outputBindings'])
        p=Path(b['path']).parent/'actual_retained_child_exit.json';e=read(p)
        assert e['actualRetainedPopenWaitReturned'] and e['actualExitCode']==0
        assert e['workerToken']==r['workerToken'] and e['campaignToken']==token
        nested.append(bind(p))
    ref=dict(schema='verified-closed-nan-control-reference-v1',verifiedAtUtc=utc(),
        controlOutput=str(CONTROL),sourceCampaignToken=token,
        workerResultBinding=bind(CONTROL/'worker_result.json'),
        actualParentExitBinding=bind(CONTROL/'actual_retained_child_exit.json'),
        assessmentBinding=bind(CONTROL/'sensitivity_assessment.json'),
        manifestBinding=bind(CONTROL/'run_manifest.json'),
        outputBindings=result['outputBindings'],sourceBindings=result['adapterSourceBindings'],
        nativeIsolationAssessmentBinding=bind(isolation_path),nativeIsolationEvidenceBindings=nested,
        controlFullFieldEquivalencePassed=True,allActualSourceAndOutputBindingsVerified=True,
        originalSourcesUnchanged=True,referencedOnly=True,notNewRecording=True,
        priorCampaignInterruptedAfterClosedGates=True,freshNativeIsolationRequired=True)
    ref_path=ROOT/'evidence/verified_closed_control_reference.json';write_new(ref_path,ref)
    identities=[old['coordinatorIdentity'],read(OLD/'evidence/retained_launch_owner.json')['launcherIdentity']]
    for grant in old['grants'].values():
        if grant.get('status')=='running':
            if grant.get('childIdentity'):identities.append(grant['childIdentity'])
            claim=CAMPAIGN/'worker_claims'/(grant['workerToken']+'.json')
            if claim.exists():identities.append(read(claim)['processIdentity'])
    observed=[];processes=m.WinProcesses()
    for expected in identities:
        actual=processes.identity(expected['pid'])
        assert not(actual and actual['live'] and actual['rawCreationFILETIME']==expected['rawCreationFILETIME'])
        observed.append(dict(expected=expected,currentObservation=actual,priorIdentityAbsent=True))
    containers=command(['docker','ps','--format','{{.Names}}\t{{.Image}}'])
    assert not containers['stdout'].strip(),'Preserve all current native containers'
    m.fluent_absent()
    sys.path.insert(0,str(NAN/'sources/native'));import family_support as support
    assert not [p for p in support.FOREIGN_LOCKS if p.exists()]
    paths=[p for p in support.LOCKS if p.exists()]+[OLD/'.coordinator.lock']
    entries=[]
    for path in paths:
        path=path.resolve();assert path.is_relative_to(PAPER) and path.is_file()
        d=read(path);assert d['identity']==token and d['pid']==old['coordinatorIdentity']['pid']
        assert path.stat().st_size<4096
        entries.append(dict(source=path,before=bind(path)))
    # All evidence and ownership checks precede moving any lease. Each move is
    # one checked file on D:, with original bytes retained under quarantine.
    quarantine=ROOT/'evidence/quarantined_stale_leases';quarantine.mkdir(exist_ok=False)
    inventory=[]
    for i,entry in enumerate(entries):
        path=entry['source'];verify(entry['before'])
        dest=(quarantine/(str(i).zfill(2)+'_'+path.name+'.json')).resolve()
        assert dest.is_relative_to(quarantine.resolve()) and not dest.exists()
        path.rename(dest)
        after=bind(dest);assert after['sha256']==entry['before']['sha256'] and after['bytes']==entry['before']['bytes']
        inventory.append(dict(originalBinding=entry['before'],quarantinedBinding=after))
    inventory_path=ROOT/'evidence/stale_lease_quarantine_inventory.json'
    write_new(inventory_path,dict(schema='verified-dead-owner-operational-lease-quarantine-v1',
        completedUtc=utc(),priorCampaignToken=token,files=inventory,noScientificResultsMovedOrEdited=True))
    proof=dict(schema='interrupted-nan-resource-release-v1',completedUtc=utc(),
        oldCampaign=str(CAMPAIGN),priorCampaignToken=token,
        allPriorNativeProcessesAbsent=True,allPriorNativeContainersAbsent=True,
        noScientificCompletionInferred=True,reasonUnknown=True,staleLeasesQuarantined=True,
        staleLeaseQuarantine=bind(inventory_path),quarantineInventory=bind(inventory_path),
        priorProcessObservations=observed,actualDockerInventory=containers,
        priorClosedControlReference=bind(ref_path),protectedOriginalOutputsUnmodified=True,
        interruptedDesignCases=[dict(case=x['case'],output=x['output'],recordingQualified=False,
            actualFinalExitCodeKnown=False)for x in old['grants'].values()if x.get('status')=='running'],
        source=bind(__file__))
    target=ROOT/'evidence/interruption_resource_release.json';write_new(target,proof)
    print(json.dumps(dict(closedControlReverified=True,priorIsolationReverified=True,
        interruptedCasesPreserved=True,operationalLeasesQuarantined=len(inventory),
        reference=bind(ref_path),resourceProof=bind(target))),flush=True)

if __name__=='__main__':main()
