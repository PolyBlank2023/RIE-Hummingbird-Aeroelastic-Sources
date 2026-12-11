"""Fresh root admission for a zero-step settings diagnostic; dry by default.

Reuses unchanged reviewed audit functions. No lock movement, solver launch,
geometry manipulation, flow/motion step or initialization exists here.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,importlib.util,json,os,socket,subprocess,sys
sys.dont_write_bytecode=True
Q=Path(__file__).resolve().parents[1]
D=Q/'sources/baseline_settings_replay_diag_v2'
NS=Q/'sources/mesh_recovery_namespace_v6'
OLD=Q/'analysis/prepare_owner_loss_root_20261025.py'
OLD_SHA='95ba61a84c43c79d7a894de2e434add6449e0fcb664bb35b0a76143a2a4c236c'
BASE=Q/'analysis/actual_zero_step_settings_root_preparation_20261025_01/fresh_zero_step_settings_diagnostic_admission.json'
BASE_SHA='b914c0be22705fb69b80b6b1ef619f9126fd450a21dcb0f875c7095a35b91abe'
def need(ok,s):
 if not ok:raise ValueError(s)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def bind(p):
 p=Path(p).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def save(p,d):
 with p.open('x',encoding='utf-8') as f:json.dump(d,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
def utc():return datetime.now(timezone.utc).isoformat()

def extra_controllers(out):
 command=['powershell.exe','-NoProfile','-NonInteractive','-Command',
  '@(Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object ProcessId,Name,CommandLine) | ConvertTo-Json -Compress']
 p=subprocess.run(command,capture_output=True,text=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
 need(p.returncode==0,'Additional controller query failed')
 rows=json.loads(p.stdout);need(isinstance(rows,list),'Malformed controller inventory')
 names=['register_owner_loss.py','owner_loss_fluid_runner.py','register_namespace_recovery.py',
        'namespace_fluid_runner.py','baseline_settings_diagnostic.py','baseline_settings_diagnostic_v2.py']
 matches=[];unknown=[]
 for r in rows:
  if r['ProcessId']==os.getpid():continue
  n=(r.get('Name') or '').lower();c=r.get('CommandLine')
  if n in ['python.exe','pythonw.exe','powershell.exe','pwsh.exe','cmd.exe'] and c is None:unknown.append(dict(pid=r['ProcessId'],name=n))
  t=(c or '').replace('/','\\').casefold()
  if '\\q7_cfd_20261024\\sources\\' in t and any(x in t for x in names):matches.append(r)
 path=out/'actual_all_recovery_and_diagnostic_controllers.json'
 save(path,dict(schema='actual-readonly-V5-V6-settings-diagnostic-controller-coverage-v1',checkedUtc=utc(),
  querySucceeded=True,actualQueryExitCode=0,processCount=len(rows),sourceBasenames=names,matches=matches,
  unknownControllerCommandLines=unknown,noPendingLaunchCapableController=not matches and not unknown,
  processMutationPerformed=False,engineLaunched=False,source=bind(__file__)))
 need(not matches and not unknown,'Pending controller or unknown command line; do not launch')
 return bind(path)

def prepare(out,diagnostic_review,writer_review):
 need(bind(OLD)['sha256']==OLD_SHA and bind(BASE)['sha256']==BASE_SHA,'Reviewed predecessor changed')
 wr=read(writer_review)
 need(wr.get('passed') is True and wr.get('writerSource')==bind(__file__)
      and wr.get('operationalExecutionPerformed') is False,'Independent frozen writer review required')
 need(not out.exists() and out.resolve().is_relative_to((Q/'analysis').resolve()),'New analysis output required')
 sys.path.insert(0,str(NS));sys.path.insert(0,str(D))
 import baseline_settings_diagnostic_v2 as diagnostic
 import namespace_recovery as ns
 diagnostic.verify_ready()
 dr=read(diagnostic_review)
 need(dr.get('schema')=='q7-baseline-settings-replay-diagnostic-source-review-v2' and dr.get('passed') is True
      and dr.get('sourceReadiness')==bind(D/'SOURCE_READY.json') and dr.get('engineLaunched') is False,'Frozen diagnostic independent review required')
 prior=read(BASE);loss=ns.v5.loss_proof(prior)
 need(loss['sharedLock']['handling']=='root-verified-orphan-preserved','Retain actual previous orphan provenance')
 need(loss['sharedLock']['preservedOriginal']==bind(loss['sharedLock']['preservedOriginal']['path']),'Preserved original lock changed')
 need(not (Q/'.fresh_fluent16.lock').exists(),'Shared lock present; no automatic move')
 out.mkdir()
 spec=importlib.util.spec_from_file_location('root_original_guard_helpers_for_diagnostic',OLD)
 old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
 audit,ab=old.audit(out,'actual_current_original_ownership_audit')
 need(audit['sharedLock']['exists'] is False and audit['windowsBootUtc']==loss['windowsBootUtc'],'Lock appeared or boot changed')
 xb=extra_controllers(out)
 combined=out/'actual_current_diagnostic_clearance_evidence.json'
 save(combined,dict(schema='actual-settings-diagnostic-current-clearance-evidence-v1',checkedUtc=utc(),
  originalAudit=ab,additionalControllerAudit=xb,source=bind(__file__),noLockMove=True,noEngineLaunch=True,noProcessMutation=True))
 clearance=out/'fresh_zero_step_settings_clearance.json'
 save(clearance,dict(schema='root-current-q7-engine-free-clearance-v5',checkedUtc=audit['checkedUtc'],computerName=audit['computerName'],
  windowsBootUtc=audit['windowsBootUtc'],oldExecutionLossProof=prior['oldExecutionLossProof'],sharedOwnerLockAbsent=True,
  hostEngines=[],nativeOverlapAbsent=True,dockerOverlapAbsent=True,oldPort54449Absent=True,primePort63415Absent=True,
  noPriorLaunchCapableController=True,unexpectedRecoveryControllers=[],processMutationPerformed=False,
  resources=audit['resources'],actualEvidence=bind(combined)))
 a=dict(prior)
 a.update(schema='authorized-q7-baseline-settings-replay-diagnostic-v2',driverSource=bind(D/'baseline_settings_diagnostic_v2.py'),
  checkedUtc=utc(),computerName=socket.gethostname(),rootCurrentOwnershipClearance=bind(clearance),
  settingsDiagnosticV2SourceReadiness=bind(D/'SOURCE_READY.json'),settingsDiagnosticV2IndependentReview=bind(diagnostic_review),
  priorV1InactiveSolidFailure=bind(Q/'analysis/actual_zero_step_settings_inactive_solid_failure_20261025.json'),
  readbackCompatibilityContract=bind(D/'SDK_SOURCE_CONTRACT.json'),rootAuthorizedProvenInactiveSolidReadback=True,
  priorV6SettingsFailure=bind(Q/'analysis/actual_V6_settings_gate_failure_20261025.json'),
  retainedSuccessfulSerialOwner=bind(Q/'runs/p_207be9b13d2e/actual_owner_exit.json'),
  rootAuthorizedZeroStepSettingsDiagnostic=True,processorCount=16,steps=0,fluidSteps=0,meshMotionSteps=0,
  initializationCalls=0,dtS=.00025,applyOnlyRecordedReferenceNumerics=True,rejectUnrecordedDifferences=True,
  doNotRepeatSerialCapture=True,rootAuthorizedMeshOnly=False,rootAuthorizedFluidPilot=False,
  rootAdmissionWriter=bind(__file__),rootAdmissionWriterIndependentReview=bind(writer_review),
  priorActualDiagnosticV1AdmissionProvenanceOnly=bind(BASE),currentOriginalOwnershipAudit=ab,currentExtraControllerAudit=xb,
  currentLockMoved=False,diagnosticIsNotQualifiedMeshOrFluidResult=True)
 # A diagnostic must not inherit a fluid iteration budget as authorization.
 a.pop('maxInnerIterations',None)
 target=out/'fresh_zero_step_settings_diagnostic_v2_admission.json';save(target,a)
 diagnostic.admission(a)
 result=out/'actual_zero_step_settings_v2_root_preflight.json'
 save(result,dict(schema='actual-root-zero-step-settings-diagnostic-v2-preflight-v1',checkedUtc=utc(),passed=True,
  source=bind(__file__),writerReview=bind(writer_review),diagnosticReview=bind(diagnostic_review),
  diagnosticReadiness=bind(D/'SOURCE_READY.json'),admission=bind(target),clearance=bind(clearance),
  actualOriginalAudit=ab,actualExtraControllerAudit=xb,oldExecutionLossProof=prior['oldExecutionLossProof'],
  priorV6Failure=a['priorV6SettingsFailure'],retainedSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],
  engineLaunched=False,lockMoved=False,processMutationPerformed=False,flowOrMeshQualificationClaimed=False))
 print(json.dumps(dict(preflight=bind(result),admission=bind(target),readyForSeparateImmediateZeroStepDiagnostic=True)))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--output',type=Path)
 p.add_argument('--diagnostic-review',type=Path);p.add_argument('--writer-review',type=Path);a=p.parse_args()
 if not a.prepare:print(json.dumps(dict(dry=True,writerSource=bind(__file__),engineLaunched=False,lockMoved=False)))
 else:
  need(all([a.output,a.diagnostic_review,a.writer_review]),'Actual fresh output and both independent reviews required')
  prepare(a.output,a.diagnostic_review,a.writer_review)
