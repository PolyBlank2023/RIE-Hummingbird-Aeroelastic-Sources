"""Fresh V6 admission only. Dry by default; no lock moves or engine launch."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,importlib.util,json,os,socket,subprocess,sys
sys.dont_write_bytecode=True
Q=Path(__file__).resolve().parents[1]
V6=Q/'sources/mesh_recovery_namespace_v6'
ORIGINAL_WRITER=Q/'analysis/prepare_owner_loss_root_20261025.py'
ORIGINAL_WRITER_SHA='95ba61a84c43c79d7a894de2e434add6449e0fcb664bb35b0a76143a2a4c236c'
PRIOR=Q/'analysis/actual_owner_loss_root_preparation_20261025_01'
PRIOR_ADMISSION=PRIOR/'fresh_V5_registration_admission.json'
PRIOR_ADMISSION_SHA='df9d4db29da4750d76a13d2adb84079e53ec10264dad51b581efe82c85cddca3'
def need(ok,s):
 if not ok:raise ValueError(s)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def bind(p):
 p=Path(p).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def save(p,d):
 with p.open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
def utc():return datetime.now(timezone.utc).isoformat()

def additional_controller_audit(out):
 command=['powershell.exe','-NoProfile','-NonInteractive','-Command',
  '@(Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object ProcessId,Name,CommandLine) | ConvertTo-Json -Compress']
 p=subprocess.run(command,capture_output=True,text=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
 need(p.returncode==0,'Additional controller inventory failed')
 rows=json.loads(p.stdout);need(isinstance(rows,list),'Additional process inventory malformed')
 names=['register_owner_loss.py','owner_loss_fluid_runner.py','register_namespace_recovery.py','namespace_fluid_runner.py']
 found=[];unknown=[]
 for r in rows:
  if r['ProcessId']==os.getpid():continue
  n=(r.get('Name') or '').lower();c=r.get('CommandLine')
  if n in ['python.exe','pythonw.exe','powershell.exe','pwsh.exe','cmd.exe'] and c is None:unknown.append(dict(pid=r['ProcessId'],name=n))
  t=(c or '').replace('/','\\').casefold()
  if '\\q7_cfd_20261024\\sources\\' in t and any(x in t for x in names):found.append(r)
 receipt=out/'actual_additional_V5_V6_controller_audit.json'
 data=dict(schema='actual-readonly-extra-V5-V6-controller-coverage-v1',checkedUtc=utc(),
  querySucceeded=True,actualQueryExitCode=p.returncode,processCount=len(rows),coveredSourceBasenames=names,
  currentMatches=found,unknownControllerCommandLines=unknown,noAdditionalLaunchCapableController=not found and not unknown,
  processMutationPerformed=False,engineLaunched=False,source=bind(__file__))
 save(receipt,data);need(not found and not unknown,'Additional pending controller or unknown process exists')
 return bind(receipt)

def prepare(out,namespace_review,writer_review):
 need(bind(ORIGINAL_WRITER)['sha256']==ORIGINAL_WRITER_SHA,'Original reviewed root writer changed')
 need(bind(PRIOR_ADMISSION)['sha256']==PRIOR_ADMISSION_SHA,'Actual V5 admission changed')
 review=read(writer_review)
 need(review.get('passed') is True and review.get('writerSource')==bind(__file__)
      and review.get('operationalExecutionPerformed') is False,'Actual independent writer review required')
 need(not out.exists() and out.resolve().is_relative_to((Q/'analysis').resolve()),'Fresh analysis output required')
 # Read/validate frozen namespaces before any operational audit. No dispatch.
 sys.path.insert(0,str(V6));import namespace_recovery as ns;import register_namespace_recovery as registration
 ns.verify_ready()
 nr=read(namespace_review)
 need(nr.get('schema')=='q7-private-namespace-recovery-source-review-v6' and nr.get('passed') is True
      and nr.get('sourceReadiness')==bind(ns.READY) and nr.get('engineLaunched') is False,'Independent frozen V6 review required')
 prior=read(PRIOR_ADMISSION)
 loss=ns.v5.loss_proof(prior)
 need(loss['sharedLock']['handling']=='root-verified-orphan-preserved','Keep real already-preserved orphan provenance')
 need(loss['sharedLock']['preservedOriginal']==bind(loss['sharedLock']['preservedOriginal']['path']), 'Original orphan bytes changed')
 need(not (Q/'.fresh_fluent16.lock').exists(),'Shared owner lock present: no automatic move allowed')
 out.mkdir()
 spec=importlib.util.spec_from_file_location('root_exact_reviewed_V5_audit_helpers',ORIGINAL_WRITER)
 old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
 audit,audit_binding=old.audit(out,'actual_current_original_ownership_audit')
 need(audit['sharedLock']['exists'] is False,'Shared lock appeared; no move permitted')
 extra=additional_controller_audit(out)
 need(audit['windowsBootUtc']==loss['windowsBootUtc'],'Original proof and fresh audit boot differ')
 combined=out/'actual_full_current_clearance_evidence.json'
 save(combined,dict(schema='actual-V6-current-clearance-composite-evidence-v1',checkedUtc=utc(),
  originalAudit=audit_binding,additionalControllerCoverage=extra,source=bind(__file__),
  noEngineLaunched=True,noProcessMutation=True,noLockMove=True))
 clearance=out/'fresh_V6_current_clearance.json'
 save(clearance,dict(schema='root-current-q7-engine-free-clearance-v5',checkedUtc=audit['checkedUtc'],
  computerName=audit['computerName'],windowsBootUtc=audit['windowsBootUtc'],oldExecutionLossProof=prior['oldExecutionLossProof'],
  sharedOwnerLockAbsent=True,hostEngines=[],nativeOverlapAbsent=True,dockerOverlapAbsent=True,
  oldPort54449Absent=True,primePort63415Absent=True,noPriorLaunchCapableController=True,unexpectedRecoveryControllers=[],
  processMutationPerformed=False,resources=audit['resources'],actualEvidence=bind(combined)))
 a=dict(prior)
 a.update(schema='authorized-q7-namespace-recovery-registration-v6',driverSource=bind(V6/'register_namespace_recovery.py'),
  checkedUtc=utc(),computerName=socket.gethostname(),rootCurrentOwnershipClearance=bind(clearance),
  namespaceSourceReadiness=bind(ns.READY),namespaceIndependentReview=bind(namespace_review),priorV5NamespaceFailure=bind(ns.FAILURE),
  namespaceRepairIsProceduralOnly=True,priorV5FailureIsNotNumerical=True,
  rootAdmissionWriter=bind(__file__),rootAdmissionWriterIndependentReview=bind(writer_review),
  priorActualV5AdmissionProvenanceOnly=bind(PRIOR_ADMISSION),priorActualV5RootPreflight=bind(PRIOR/'actual_root_preflight.json'),
  currentOriginalAudit=audit_binding,currentAdditionalControllerAudit=extra,lockMovedDuringThisAdmission=False)
 target=out/'fresh_V6_registration_admission.json';save(target,a)
 registration.admission(a)
 proof=out/'actual_V6_root_preflight.json'
 save(proof,dict(schema='actual-root-V6-fresh-namespace-admission-preflight-v1',checkedUtc=utc(),passed=True,
  source=bind(__file__),writerReview=bind(writer_review),namespaceReview=bind(namespace_review),namespaceReadiness=bind(ns.READY),
  actualOriginalAudit=audit_binding,actualExtraControllerAudit=extra,clearance=bind(clearance),admission=bind(target),
  preservedOriginalLossProof=prior['oldExecutionLossProof'],priorV5Failure=bind(ns.FAILURE),
  frozenV6AdmissionValidated=True,engineLaunched=False,processMutationPerformed=False,lockMoved=False,
  oldHistoricalClosureClaimed=False,scientificCompletionClaimed=False))
 print(json.dumps(dict(preflight=bind(proof),admission=bind(target),readyForSeparateImmediateBoundedMeshQualification=True)))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--output',type=Path)
 p.add_argument('--namespace-review',type=Path);p.add_argument('--writer-review',type=Path);a=p.parse_args()
 if not a.prepare:print(json.dumps(dict(dry=True,writerSource=bind(__file__),engineLaunched=False,lockMoved=False)))
 else:
  need(all([a.output,a.namespace_review,a.writer_review]),'Actual output and both independent reviews required')
  prepare(a.output,a.namespace_review,a.writer_review)
