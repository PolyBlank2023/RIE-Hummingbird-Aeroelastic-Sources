"""Pending exact-child cancellation fallback: dry by default, no current authority."""
from pathlib import Path
import argparse,ctypes,datetime,hashlib,json,os,subprocess,sys
from ctypes import wintypes
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PROTOCOL=HERE/'protocol.json';READY=HERE/'SOURCE_READY.json'
FUTURE_AUTHORIZATION=HERE/'FUTURE_ROOT_CANCELLATION_AUTHORIZATION.json'
FUTURE_HUMAN_EVIDENCE=HERE/'FUTURE_DIRECT_HUMAN_APPROVAL_EVIDENCE.json'
TARGET_PID=25864;TARGET_BIRTH=134373280729149319
PARENT_PID=37568;PARENT_BIRTH=134373280728515874
LAUNCHER_PID=45680;LAUNCHER_BIRTH=134373280472941265
TARGET_IMAGE_SHA='d2c3d6c6e5fefc86a1db5af95b01fbdf3793c5e44f8813d176e344fe9158d298'
ACTION='cancel_only_exact_stalled_compiler_python_child'
def require(ok,message):
 if not ok:raise ValueError(message)
def bind(p):
 p=Path(p).resolve();b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def verify(b):require(bind(b['path'])==b,'Changed bound bytes: '+b['path'])
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def instant(s):
 x=datetime.datetime.fromisoformat(s.replace('Z','+00:00'));require(x.tzinfo is not None,'Explicit timezone required');return x
def sealed_protocol():
 ready=read(READY)
 require(ready['schema']=='pending-exact-compiler-child-cancellation-source-readiness-v1' and ready['sourceOnly'] is True and ready['humanApprovalCreated'] is False and ready['sourceChecksPassed'] is True,'Not the pending source-only seal')
 expected={str(x.resolve()) for x in [Path(__file__),HERE/'test_protocol.py',PROTOCOL,HERE/'README.txt']}
 require({str(Path(x['path']).resolve()) for x in ready['sourceBindings']}==expected,'Exact source seal required')
 for b in ready['sourceBindings']:verify(b)
 p=read(PROTOCOL)
 require(p['schema']=='pending-exact-owned-compiler-child-cancellation-protocol-v1' and p['action']==ACTION and p['interruptionExitCode']==1,'Exact protocol/action required')
 for role,pid,birth in [('compilerChild',TARGET_PID,TARGET_BIRTH),('directSConsParent',PARENT_PID,PARENT_BIRTH),('serialOwnerLauncher',LAUNCHER_PID,LAUNCHER_BIRTH)]:
  require(p['targets'][role]['pid']==pid and p['targets'][role]['rawCreationFILETIME']==birth,'Pinned identity changed')
 require(set(p['targets'])=={'compilerChild','directSConsParent','serialOwnerLauncher'},'Only three exact identities allowed')
 require(p['targets']['compilerChild']['image']['sha256']==TARGET_IMAGE_SHA,'Compiler Python image changed')
 require(p['actualRetainedRootToolSession']==92903 and p['ownerToken']=='b47b999d05134917a897b0766cba51df','Exact owner operation required')
 return p
def phase_check(p):
 for b in p['protectedBindings'].values():verify(b)
 owner=read(p['ownerDirectory']+'/console_stage.json')
 require(owner['schema']=='actual-q7-refined-mesh-registration-owner-v1' and owner['token']==p['ownerToken'],'Owner changed')
 require(owner['sessionReady'] is True and owner['ownershipReleased'] is False and owner['processorCount']==1,'Not unclosed serial owner')
 require(owner['output']==p['ownerDirectory'] and owner['runtime']==p['runtimeDirectory'] and owner['freshLauncherPid']==LAUNCHER_PID,'Owner namespace changed')
 require([x['name'] for x in owner['observations']]==['actual_V3_completed_export_recovery_admission','actual_read_new_refined_mesh'],'Compile phase advanced/changed')
 for name in p['mustNotExistInOwner']:require(not (Path(p['ownerDirectory'])/name).exists(),'Actual exit/result exists: '+name)
 artifacts=[str(x) for x in Path(p['captureLibraryDirectory']).rglob('*') if x.is_file() and x.suffix.lower() in {'.obj','.dll'}]
 require(not artifacts,'Compiler object/DLL already exists')
 return dict(exactProtectedPhaseVerified=True,actualOwnerExitAbsent=True,objectAndDllArtifactsAbsent=True)
def approval_objects(a,h,p,ready_binding,helper_binding,protocol_binding,human_binding):
 require(a.get('schema')=='future-root-authorized-exact-compiler-child-interruption-v1','Explicit future root authorization required')
 require(a.get('rootAuthorizedCancellation') is True and a.get('rootConfirmsDirectHumanApproval') is True and a.get('newHumanInstructionOverridesHeartbeatNoKill') is True,'Current instruction forbids cancellation; new explicit human approval required')
 require(a.get('approvalNotInferredFromPerformanceRequest') is True,'CPU/RAM request is not cancellation approval')
 require(a.get('action')==ACTION and a.get('target')==p['targets']['compilerChild'] and a.get('directSConsParent')==p['targets']['directSConsParent'] and a.get('serialOwnerLauncher')==p['targets']['serialOwnerLauncher'],'Action/target differs')
 require(a.get('rootToolSession')==92903 and a.get('sourceReadiness')==ready_binding and a.get('helperSource')==helper_binding and a.get('protocol')==protocol_binding and a.get('humanApprovalEvidence')==human_binding,'Exact reviewed source/human bindings required')
 require(a.get('onlyCompilerChildMayBeTerminated') is True and a.get('solverParentWrapperOrToolTerminationAuthorized') is False,'Only compiler child permitted')
 require(h.get('schema')=='future-direct-human-exact-compiler-child-approval-evidence-v1' and h.get('origin')=='direct_human_user_message' and h.get('authorRole')=='human' and h.get('explicitHumanApproval') is True,'Direct HUMAN evidence required')
 require(h.get('action')==ACTION and h.get('target')==p['targets']['compilerChild'] and h.get('explicitlySupersedesPriorNoKillInstruction') is True,'Human approval must cover exact action/identity')
 require(isinstance(h.get('humanMessageText'),str) and len(h['humanMessageText'].strip())>=3 and h.get('humanMessageSource') is not None,'Actual bound human message missing')
 created=instant(h['approvalUtc']);require(created>instant(p['sourcePreparationUtc']) and instant(a['authorizedUtc'])>=created,'Approval must follow pending protocol')
 require(a.get('expiresUtc') is not None and instant(a['expiresUtc'])>instant(a['authorizedUtc']),'Authorization expiry required')
 require((instant(a['expiresUtc'])-instant(a['authorizedUtc'])).total_seconds()<=900,'Authorization max15minutes')
 require(instant(a['authorizedUtc'])<=instant(utc())<=instant(a['expiresUtc']),'Authorization expired/not current')
 return True
def authorize(p,path):
 require(Path(path).resolve()==FUTURE_AUTHORIZATION.resolve(),'Only explicit future authorization path accepted')
 require(FUTURE_AUTHORIZATION.is_file() and FUTURE_HUMAN_EVIDENCE.is_file(),'No new human/root approval exists')
 a=read(path);h=read(FUTURE_HUMAN_EVIDENCE);hb=bind(FUTURE_HUMAN_EVIDENCE)
 approval_objects(a,h,p,bind(READY),bind(__file__),bind(PROTOCOL),hb);verify(h['humanMessageSource'])
 require(a['humanApprovalEvidence']==hb,'Human evidence changed')
 return dict(authorization=bind(path),humanApproval=hb,humanMessageSource=h['humanMessageSource'])
class Windows:
 def __init__(self):
  require(os.name=='nt','Windows only')
  self.k=ctypes.WinDLL('kernel32',use_last_error=True)
  self.k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];self.k.OpenProcess.restype=wintypes.HANDLE
  self.k.CloseHandle.argtypes=[wintypes.HANDLE];self.k.CloseHandle.restype=wintypes.BOOL
  self.k.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4;self.k.GetProcessTimes.restype=wintypes.BOOL
  self.k.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)];self.k.QueryFullProcessImageNameW.restype=wintypes.BOOL
  self.k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];self.k.WaitForSingleObject.restype=wintypes.DWORD
  self.k.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)];self.k.GetExitCodeProcess.restype=wintypes.BOOL
  self.k.TerminateProcess.argtypes=[wintypes.HANDLE,wintypes.UINT];self.k.TerminateProcess.restype=wintypes.BOOL
 def open(self,pid,terminate=False):
  h=self.k.OpenProcess(0x1000|0x100000|(1 if terminate else 0),False,pid)
  if not h:raise ctypes.WinError(ctypes.get_last_error())
  return h
 def close(self,h):self.k.CloseHandle(h)
 def wait(self,h,ms):
  require(0<=ms<=55000,'Wait exceeds55seconds');v=int(self.k.WaitForSingleObject(h,ms));require(v in (0,258),'Kernel wait failed');return v
 def identity(self,h,pid):
  t=[wintypes.FILETIME() for _ in range(4)]
  if not self.k.GetProcessTimes(h,*[ctypes.byref(x) for x in t]):raise ctypes.WinError(ctypes.get_last_error())
  size=wintypes.DWORD(32768);buf=ctypes.create_unicode_buffer(size.value)
  if not self.k.QueryFullProcessImageNameW(h,0,buf,ctypes.byref(size)):raise ctypes.WinError(ctypes.get_last_error())
  return dict(pid=pid,rawCreationFILETIME=(int(t[0].dwHighDateTime)<<32)|int(t[0].dwLowDateTime),image=bind(buf.value))
 def commands(self):
  cmd='Get-CimInstance Win32_Process -Filter "ProcessId=25864 OR ProcessId=37568 OR ProcessId=45680" | Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress'
  v=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],capture_output=True,text=True,check=True,timeout=30);data=json.loads(v.stdout);return {x['ProcessId']:x for x in data}
 def terminate(self,h,code):
  require(code==1,'Only interruption code1 permitted')
  if not self.k.TerminateProcess(h,code):raise ctypes.WinError(ctypes.get_last_error())
  return True
 def exit_code(self,h):
  v=wintypes.DWORD()
  if not self.k.GetExitCodeProcess(h,ctypes.byref(v)):raise ctypes.WinError(ctypes.get_last_error())
  return int(v.value)
def match_identity(actual,expected):
 require(actual['pid']==expected['pid'] and actual['rawCreationFILETIME']==expected['rawCreationFILETIME'],'PID reuse/birth mismatch')
 require(actual['image']==expected['image'],'Executable path/bytes/hash changed')
def inspect_handles(api,p,handles):
 states={}
 for key,expected in p['targets'].items():
  h=handles[key];require(api.wait(h,0)==258,'Target/parent/owner already terminal');actual=api.identity(h,expected['pid']);match_identity(actual,expected);states[key]=actual
 commands=api.commands();require(set(commands)=={TARGET_PID,PARENT_PID,LAUNCHER_PID},'Exact three live command records required')
 require(commands[TARGET_PID]['ParentProcessId']==PARENT_PID,'Direct compiler parent changed')
 for key,expected in p['targets'].items():
  require(commands[expected['pid']]['CommandLine']==p['exactCommands'][key],'Exact command changed');match_identity(api.identity(handles[key],expected['pid']),expected);require(api.wait(handles[key],0)==258,'Exited during verification')
 return states
def action(api,p,cancel,phase=phase_check,authorization_path=None,entry_authorization=None):
 handles={};result=dict(schema='actual-exact-child-compiler-interruption-observation-v1',startedUtc=utc(),actualRetainedRootToolSession=92903,ownerDirectory=p['ownerDirectory'],ownerToken=p['ownerToken'],expectedCompilerChild=p['targets']['compilerChild'],expectedDirectSConsParent=p['targets']['directSConsParent'],expectedSerialOwnerLauncher=p['targets']['serialOwnerLauncher'],ownerMustCloseSeparately=True,cancellationRequested=bool(cancel),terminateProcessApiCalled=False,terminateProcessApiAccepted=False,targetActuallyExited=False,actualTargetExitCode=None,parentSolverOrWrapperTerminated=False,normalCompileExitZeroClaimed=False,scientificFailureOrCompletionInferred=False,ownerClosureInferred=False,newEngineAdmissionGranted=False)
 try:
  require(p['targets']['compilerChild']['pid']==TARGET_PID and p['targets']['compilerChild']['rawCreationFILETIME']==TARGET_BIRTH and p['targets']['compilerChild']['image']['sha256']==TARGET_IMAGE_SHA,'Only the exact pinned Python child can be targeted')
  if cancel:
   require(authorization_path is not None,'No future root/human authorization path')
   result['futureAuthorization']=authorize(p,authorization_path)
   if entry_authorization is not None:require(result['futureAuthorization']==entry_authorization,'Authorization changed since CLI entry')
  for key,expected in p['targets'].items():handles[key]=api.open(expected['pid'],terminate=bool(cancel and key=='compilerChild'))
  result['verifiedActualIdentities']=inspect_handles(api,p,handles);result['phase']=phase(p);inspect_handles(api,p,handles);phase(p)
  if cancel:
   final_authorization=authorize(p,authorization_path)
   require(final_authorization==result['futureAuthorization'],'Authorization/human evidence changed during verification')
   result['futureAuthorization']=final_authorization
   result['phase']=phase(p);result['verifiedActualIdentities']=inspect_handles(api,p,handles);phase(p)
   require(api.wait(handles['compilerChild'],0)==258,'Child terminal before cancellation')
   result['terminateProcessApiCalled']=True;result['terminateProcessApiAccepted']=api.terminate(handles['compilerChild'],1)
   require(result['terminateProcessApiAccepted'] is True,'Cancellation API did not accept request')
   observed=api.wait(handles['compilerChild'],10000);result['targetActuallyExited']=observed==0;result['targetExitWitnessPending']=observed==258;result['actualTargetExitCode']=api.exit_code(handles['compilerChild']) if observed==0 else None
   result['userAuthorizedInterruptionActuallyObserved']=observed==0 and result['actualTargetExitCode']==1
   result['classification']='user_authorized_compiler_child_interruption' if result['userAuthorizedInterruptionActuallyObserved'] else ('compiler_child_interruption_requested_exit_witness_pending' if result['targetExitWitnessPending'] else 'cancellation_request_without_expected_terminal_witness')
  else:result['classification']='read_only_target_and_phase_check_no_cancellation'
 except Exception as e:result['classification']='refused_or_unsuccessful_preserving_owner';result['error']=type(e).__name__+': '+str(e)
 finally:
  for h in handles.values():api.close(h)
  result['finishedUtc']=utc()
 return result
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--inspect-readonly',action='store_true');parser.add_argument('--cancel',action='store_true');parser.add_argument('--authorization',type=Path);parser.add_argument('--output',type=Path);a=parser.parse_args()
 require(not(a.cancel and a.inspect_readonly),'Choose read-only OR future approved cancellation');p=sealed_protocol()
 if not a.cancel and not a.inspect_readonly:
  require(a.authorization is None and a.output is None,'Dry default accepts no execution arguments')
  print(json.dumps(dict(dryOnly=True,processHandlesOpened=False,processMutationPerformed=False,authorizationExists=FUTURE_AUTHORIZATION.exists(),humanApprovalEvidenceExists=FUTURE_HUMAN_EVIDENCE.exists(),actionRequiresFutureExplicitHumanApproval=True,protocol=bind(PROTOCOL),source=bind(__file__),readiness=bind(READY),targets=p['targets'],actualCancellationAuthorized=False)));return
 auth=None
 if a.cancel:
  require(a.authorization is not None and a.output is not None,'Future human/root authorization and fresh receipt required');auth=authorize(p,a.authorization)
 else:require(a.authorization is None,'Read-only mode takes no cancellation authorization')
 if a.output:
  destination=a.output.resolve();require(destination.parent==HERE/'evidence' and not destination.exists(),'Fresh receipt in owned evidence directory required');destination.parent.mkdir(exist_ok=True)
 else:destination=None
 result=action(Windows(),p,a.cancel,authorization_path=a.authorization,entry_authorization=auth);result.update(protocol=bind(PROTOCOL),helperSource=bind(__file__),sourceReadiness=bind(READY))
 if not a.cancel:result['futureAuthorization']=None
 if destination:
  with destination.open('x',encoding='utf-8') as receipt:
   receipt.write(json.dumps(result,indent=2)+'\n');receipt.flush();os.fsync(receipt.fileno())
 print(json.dumps(result,indent=2))
 if 'error' in result or a.cancel and not result.get('userAuthorizedInterruptionActuallyObserved'):raise SystemExit(2)
if __name__=='__main__':main()
