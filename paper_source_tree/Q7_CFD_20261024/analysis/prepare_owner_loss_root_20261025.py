"""Root-only operational proof writer. Dry by default; never launches an engine.

Actual mode performs fresh original read-only audits, preserves an exact verified
orphan lock, and writes distinct V5 operational proof/clearance/admission. Unknown
historical outcomes remain unknown. No solver/controller/container is stopped.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse, hashlib, importlib.util, json, math, os, shutil, socket, subprocess, sys
sys.dont_write_bytecode=True
Q=Path(__file__).resolve().parents[1]
V5=Q/'sources/mesh_recovery_owner_loss_v5'
APY=Path(r'C:\Program Files\ANSYS Inc\v261\commonfiles\CPython\3_10\winx64\Release\python\python.exe')
OBSERVER=Q/'analysis/observe_owner_loss_20261025.py'
OBSERVER_SHA='25a3d69d34c1fb554dbdd22c1a4b744ea34f8f28fe7ca2ed8ce1aac98efe045a'
TOKEN='b47b999d05134917a897b0766cba51df'
LOCK=Q/'.fresh_fluent16.lock'
PREDECESSOR=Q/'admissions/recovered_registration_root_01.json'
OLD=Q/'runs/p_b47b999d0513'

def need(ok, message):
    if not ok: raise ValueError(message)
def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def bind(p):
    p=Path(p).resolve();data=p.read_bytes()
    return dict(path=str(p),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def verify(b): need(bind(b['path'])==b,'Bound file changed: '+b['path']);return b
def save(p,d):
    with p.open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
def utc():return datetime.now(timezone.utc).isoformat()
def fresh(d):
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(d['checkedUtc'].replace('Z','+00:00'))).total_seconds()
    need(0<=age<=300 and d['computerName'].casefold()==socket.gethostname().casefold(),'Fresh same-host audit required')
def validate_audit(a):
    fresh(a);need(a['schema']=='actual-q7-current-ownership-observation-v5','Wrong audit schema')
    need(a['observerSource']['sha256']==OBSERVER_SHA,'Wrong original observer')
    verify(a['observerSource']);verify(a['originalSnapshot'])
    for k in ('allOriginalIdentitiesAbsent','noPriorLaunchCapableController','noFluentOrPrimeProcesses',
              'oldPort54449Absent','primePort63415Absent','oldMPIPort62665Absent','noNativeOverlap','dockerOverlapAbsent'):
        need(a.get(k) is True,'Current ownership gate failed: '+k)
    need(a['hostEngines']==[] and a['unexpectedRecoveryControllers']==[],'Active engine/controller')
    need(a['portObservation']['querySucceeded'] and not a['portObservation']['listeners'],'Ports not clear')
    need(a['controllerCoverage']['unknownCommandLineProcesses']==[],'Unreadable controllers')
    need(a['originalNativeGuard']['solverOrContainerStopped'] is False,'Unexpected process mutation')
    need(a['actualOwnerExitReceiptPresent'] is False and a['actualPreparationReceiptPresent'] is False,'New historical evidence needs review')
    for k,v in [('availablePhysicalGiB',20),('availableCommitGiB',18),('DfreeGiB',50)]:
        x=a['resources'].get(k);need(type(x) in (int,float) and math.isfinite(x) and x>=v,'Original resource floor failed: '+k)
    need(a['historicalToolExitCode'] is None and a['historicalOwnerExitCode'] is None,'Historical exits must remain unknown')
    need(a['historicalOwnerClosureClaimed'] is False and a['historicalScientificCompletionClaimed'] is False,'Historical scope changed')
    need(a['processMutationPerformed'] is False and a['engineLaunched'] is False,'Audit must be read-only')

def audit(out,name):
    target=out/(name+'.json');command=[str(APY),'-X','utf8','-B',str(OBSERVER),'--output',str(target)]
    p=subprocess.run(command,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    stdout=out/(name+'.stdout.log');stderr=out/(name+'.stderr.log');stdout.write_bytes(p.stdout);stderr.write_bytes(p.stderr)
    receipt=out/(name+'.command.json')
    save(receipt,dict(command=command,actualExitCode=p.returncode,stdout=bind(stdout),stderr=bind(stderr),observer=bind(OBSERVER)))
    need(p.returncode==0,'Original actual audit failed; output preserved')
    a=read(target);validate_audit(a);return a,bind(target)

def relocate(a,audit_binding,out):
    original=LOCK.resolve();need(original.parent==Q.resolve() and original.name=='.fresh_fluent16.lock','Unsafe lock source')
    fresh(a);l=a['sharedLock'];need(Path(l['path']).resolve()==original,'Wrong audited lock path')
    if not l['exists']:
        need(not original.exists(),'Lock appeared after audit')
        return dict(path=str(original),token=TOKEN,currentAbsent=True,handling='originally-absent')
    expected=l['binding'];verify(expected)
    need(l['token']==TOKEN and original.read_text(encoding='utf-8-sig')==TOKEN,'Different lock owner')
    need(expected['path']==str(original),'Original lock binding path differs')
    for n in ['actual_owner_exit.json','actual_refined_preparation_receipt.json','actual_recovered_mesh_preparation_receipt.json']:
        need(not (OLD/n).exists(),'Historical outcome evidence appeared')
    folder=out/'preserved_orphan_lock';folder.mkdir()
    target=(folder/'.fresh_fluent16.lock').resolve()
    need(target.is_relative_to((Q/'analysis').resolve()) and target!=original and not target.exists(),'Unsafe lock preservation target')
    st=original.stat();meta=dict(size=st.st_size,creationNs=st.st_ctime_ns,modificationNs=st.st_mtime_ns,accessNs=st.st_atime_ns)
    save(out/'orphan_lock_before.json',dict(originalBinding=expected,metadata=meta,audit=audit_binding,token=TOKEN))
    need(bind(original)==expected,'Lock changed immediately before preservation')
    original.rename(target)
    preserved=bind(target);need(not original.exists() and all(preserved[k]==expected[k] for k in ('bytes','sha256')),'Preservation verification failed')
    need(target.read_text(encoding='utf-8-sig')==TOKEN,'Preserved token differs')
    receipt=out/'actual_exact_orphan_lock_relocation.json'
    save(receipt,dict(schema='actual-root-verified-exact-orphan-lock-preservation-v5',checkedUtc=utc(),
        originalBinding=expected,originalPath=str(original),token=TOKEN,preservedOriginal=preserved,
        originalMetadata=meta,orphanAudit=audit_binding,rootVerifiedExactOrphanProof=True,
        currentOriginalPathAbsent=True,processMutationPerformed=False,historicalOwnerClosureClaimed=False,
        historicalToolExitCode=None,historicalOwnerExitCode=None,scientificCompletionClaimed=False))
    return dict(path=str(original),token=TOKEN,currentAbsent=True,handling='root-verified-orphan-preserved',
        orphanAudit=audit_binding,originalBinding=expected,preservedOriginal=preserved,relocationReceipt=bind(receipt))

def prepare(out,review_path,user_path):
    need(bind(OBSERVER)['sha256']==OBSERVER_SHA,'Original observer changed')
    review=read(review_path);need(review.get('passed') is True and review.get('writerSource')==bind(__file__)
        and review.get('operationalExecutionPerformed') is False,'Fresh independent writer review required')
    user=read(user_path);need(user.get('humanRequestToRecheck') is True and user.get('verbatimRequest')=='just open docker desktop right? Can you check again?', 'Actual direct request required')
    need(not out.exists() and out.resolve().is_relative_to((Q/'analysis').resolve()),'Fresh analysis output required')
    out.mkdir()
    sys.path.insert(0,str(V5));import owner_loss_capture as pc;import register_owner_loss as reg
    pc.verify_ready()
    before,before_b=audit(out,'actual_before_orphan_audit')
    lock=relocate(before,before_b,out)
    after,after_b=audit(out,'actual_after_orphan_audit')
    need(after['sharedLock']['exists'] is False and not LOCK.exists(),'Shared lock is present')
    need(before['windowsBootUtc']==after['windowsBootUtc'],'Boot identity changed during audit')
    loss=dict(schema='root-observed-q7-execution-loss-current-ownership-clear-v5',retainedSessionId=92903,
        priorOwnerToken=TOKEN,priorOutput=str(OLD),priorRuntime=str(Q/'runtime/e_b47b999d'),
        originalReadiness=bind(pc.OLD_READINESS),actualFirstCompilerInterruption=bind(pc.FIRST_STOP),
        retainedToolObservation=bind(Q/'analysis/actual_retained_executor_unavailable_20261025.json'),
        checkedUtc=after['checkedUtc'],computerName=after['computerName'],windowsBootUtc=after['windowsBootUtc'],
        currentOwnershipAudit=after_b,sharedLock=lock,
        historicalOutcome=dict(actualToolExitCode=None,actualOwnerExitCode=None,actualOwnerExitReceiptPresent=False,
            actualPreparationReceiptPresent=False,normalClosureEstablished=False,scientificCompletionEstablished=False,
            attemptIncomplete=True,secondCompilerActionApproved=False,secondCompilerActionPerformed=False),
        currentOwnership={k:after[k] for k in ['allOriginalIdentitiesAbsent','noFluentOrPrimeProcesses','oldPort54449Absent',
            'primePort63415Absent','noNativeOverlap','noPriorLaunchCapableController','unexpectedRecoveryControllers','processMutationPerformed']})
    lp=out/'old_execution_loss_operational_proof.json';save(lp,loss)
    clearance=dict(schema='root-current-q7-engine-free-clearance-v5',checkedUtc=after['checkedUtc'],
        computerName=after['computerName'],windowsBootUtc=after['windowsBootUtc'],oldExecutionLossProof=bind(lp),
        sharedOwnerLockAbsent=True,hostEngines=[],nativeOverlapAbsent=True,dockerOverlapAbsent=True,
        oldPort54449Absent=True,primePort63415Absent=True,noPriorLaunchCapableController=True,
        unexpectedRecoveryControllers=[],processMutationPerformed=False,resources=after['resources'],actualEvidence=after_b)
    cp=out/'fresh_current_ownership_clearance.json';save(cp,clearance)
    prior=read(PREDECESSOR)
    keys=['sourceReadiness','independentSourceReview','recoverySourceReadiness','recoveryIndependentReview',
        'meshExportRecoveryAudit','primeReceipt','closedBaselineOwner','closedBaselineEnd','operationalClosedOwners']
    a={k:prior[k] for k in keys}
    for k in keys:
        if isinstance(a[k],list):
            for b in a[k]:verify(b)
        else:verify(a[k])
    v4review=Q/'analysis/independent_precompiled_capture_v4_review_20261024_v1/independent_review_receipt.json'
    need(v4review.exists(),'Exact V4 independent review path required')
    a.update(schema='authorized-q7-owner-loss-capture-registration-v5',driverSource=bind(V5/'register_owner_loss.py'),
        precompiledSourceReadiness=bind(pc.v4.READY),precompiledIndependentReview=bind(v4review),
        ownerLossSourceReadiness=bind(pc.READY),ownerLossIndependentReview=bind(Q/'analysis/independent_owner_loss_v5_review_20261025T063809Z_b4ebd4/SOURCE_REVIEW.json'),
        oldExecutionLossProof=bind(lp),rootCurrentOwnershipClearance=bind(cp),checkedUtc=utc(),computerName=socket.gethostname(),
        rootAuthorizedMeshOnly=True,steps=100,dtS=.0001,boundedDiagnosticDespiteResidualMisses=True,
        oldExecutionLossIsOperationalOnly=True,oldAttemptScientificCompletionClaimed=False,
        precompiledCaptureReuseAcknowledged=True,historicalNormalCaptureRuntimeZeroClaimed=False,
        originalPrimeNonzeroExitAcknowledged=True,recoveryForIndependentFluentQualificationOnly=True,
        originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,scientificPassClaimed=False,
        fullCycleAdmitted=False,physicalValidationEstablished=False,rootAdmissionWriter=bind(__file__),
        rootAdmissionWriterIndependentReview=bind(review_path),actualHumanRecheckRequest=bind(user_path),
        predecessorAdmissionProvenanceOnly=bind(PREDECESSOR))
    ap=out/'fresh_V5_registration_admission.json';save(ap,a)
    reg.admission(a)
    receipt=out/'actual_root_preflight.json'
    save(receipt,dict(schema='actual-root-v5-operational-preflight-v1',checkedUtc=utc(),passed=True,
        source=bind(__file__),independentWriterReview=bind(review_path),actualHumanRecheckRequest=bind(user_path),
        beforeAudit=before_b,afterAudit=after_b,oldExecutionLossProof=bind(lp),currentClearance=bind(cp),admission=bind(ap),
        frozenV5AdmissionValidated=True,engineLaunched=False,processMutationPerformed=False,
        historicalOwnerClosureClaimed=False,scientificCompletionClaimed=False))
    print(json.dumps(dict(receipt=bind(receipt),admission=bind(ap),readyForSeparateImmediateBoundedMeshQualification=True)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--output',type=Path)
    p.add_argument('--independent-review',type=Path);p.add_argument('--actual-user-request',type=Path);a=p.parse_args()
    if not a.prepare:print(json.dumps(dict(dry=True,writerSource=bind(__file__),engineLaunched=False,filesMoved=False)))
    else:
        need(all([a.output,a.independent_review,a.actual_user_request]),'Actual output/review/user request required')
        prepare(a.output,a.independent_review,a.actual_user_request)
