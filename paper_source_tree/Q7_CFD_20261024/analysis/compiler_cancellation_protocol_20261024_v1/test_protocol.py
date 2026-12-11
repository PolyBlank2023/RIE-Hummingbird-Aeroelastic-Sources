"""CPU-only fail-closed checks. No real authorization, processes or DLLs."""
from pathlib import Path
import copy,datetime,unittest,tempfile,json
from unittest.mock import patch
import compiler_child_fallback as h
class FakeWindows:
 def __init__(self,p):self.p=copy.deepcopy(p);self.opens=[];self.closes=[];self.calls=[];self.terminal=set();self.code=1;self.timeout=False;self.command_override=None;self.identity_override=None;self.waits=[]
 def open(self,pid,terminate=False):self.opens.append((pid,terminate));return pid
 def close(self,handle):self.closes.append(handle)
 def identity(self,handle,pid):
  x=next(copy.deepcopy(v) for v in self.p['targets'].values() if v['pid']==pid)
  if self.identity_override:self.identity_override(x)
  return x
 def commands(self):
  x={v['pid']:dict(ProcessId=v['pid'],ParentProcessId=h.PARENT_PID if k=='compilerChild' else 123,CommandLine=self.p['exactCommands'][k]) for k,v in self.p['targets'].items()}
  if self.command_override:self.command_override(x)
  return x
 def wait(self,handle,ms):
  self.waits.append((handle,ms))
  assert ms<=55000
  if ms and self.timeout:return 258
  return 0 if handle in self.terminal else 258
 def terminate(self,handle,code):self.calls.append((handle,code));self.terminal.add(handle);return True
 def exit_code(self,handle):return self.code
class Tests(unittest.TestCase):
 def setUp(self):self.p=h.read(h.PROTOCOL)
 def perform(self,api,cancel=True,phase=lambda p:{'mockOnly':True},authorized=True):
  with patch.object(h,'authorize',return_value={'fixtureOnly':True}) if authorized else patch.object(h,'authorize',side_effect=ValueError('missing HUMAN')):
   return h.action(api,self.p,cancel,phase=phase,authorization_path=h.FUTURE_AUTHORIZATION if authorized else None)
 def approvals(self):
  t={'path':'MEMORY_ONLY','bytes':1,'sha256':'mock'};a=dict(schema='future-root-authorized-exact-compiler-child-interruption-v1',rootAuthorizedCancellation=True,rootConfirmsDirectHumanApproval=True,newHumanInstructionOverridesHeartbeatNoKill=True,approvalNotInferredFromPerformanceRequest=True,action=h.ACTION,target=self.p['targets']['compilerChild'],directSConsParent=self.p['targets']['directSConsParent'],serialOwnerLauncher=self.p['targets']['serialOwnerLauncher'],rootToolSession=92903,sourceReadiness=t,helperSource=t,protocol=t,humanApprovalEvidence=t,onlyCompilerChildMayBeTerminated=True,solverParentWrapperOrToolTerminationAuthorized=False,authorizedUtc='2100-01-01T00:01:00+00:00',expiresUtc='2100-01-01T00:10:00+00:00')
  human=dict(schema='future-direct-human-exact-compiler-child-approval-evidence-v1',origin='direct_human_user_message',authorRole='human',explicitHumanApproval=True,action=h.ACTION,target=self.p['targets']['compilerChild'],explicitlySupersedesPriorNoKillInstruction=True,humanMessageText='MOCK ONLY: explicitly cancel exact child; this fixture creates NO approval file.',humanMessageSource=t,approvalUtc='2100-01-01T00:00:00+00:00')
  return a,human,t
 def validate(self,a,human,t):
  with patch.object(h,'utc',return_value='2100-01-01T00:02:00+00:00'):return h.approval_objects(a,human,self.p,t,t,t,t)
 def test_default_future_authorization_absent(self):
  self.assertFalse(h.FUTURE_AUTHORIZATION.exists());self.assertFalse(h.FUTURE_HUMAN_EVIDENCE.exists())
 def test_missing_auth_refuses_before_any_open(self):
  api=FakeWindows(self.p);r=self.perform(api,authorized=False);self.assertIn('error',r);self.assertEqual(api.opens,[]);self.assertEqual(api.calls,[])
 def test_mock_exact_child_only_once_code1_same_handle(self):
  api=FakeWindows(self.p);r=self.perform(api);self.assertEqual(api.calls,[(25864,1)]);self.assertEqual(api.opens,[(25864,True),(37568,False),(45680,False)]);self.assertTrue(r['targetActuallyExited']);self.assertEqual(r['actualTargetExitCode'],1);self.assertFalse(r['ownerClosureInferred']);self.assertEqual(set(api.closes),{25864,37568,45680})
 def test_readonly_never_asks_terminate_right(self):
  api=FakeWindows(self.p);r=self.perform(api,cancel=False);self.assertFalse(r['terminateProcessApiCalled']);self.assertEqual(api.calls,[]);self.assertTrue(all(not rights for _,rights in api.opens))
 def test_wrong_target_pid_refused(self):
  self.p['targets']['compilerChild']['pid']=37568;api=FakeWindows(self.p);r=self.perform(api);self.assertIn('error',r);self.assertEqual(api.calls,[]);self.assertEqual(api.opens,[])
 def test_pid_reuse_or_image_mutation_refused(self):
  for field in ['birth','image']:
   api=FakeWindows(self.p)
   def mutate(x):
    if x['pid']==25864:
     if field=='birth':x['rawCreationFILETIME']+=1
     else:x['image']['sha256']='changed'
   api.identity_override=mutate;r=self.perform(api);self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_direct_parent_change_refused(self):
  api=FakeWindows(self.p);api.command_override=lambda x:x[25864].update(ParentProcessId=999);r=self.perform(api);self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_command_change_refused(self):
  api=FakeWindows(self.p);api.command_override=lambda x:x[25864].update(CommandLine='unrelated');r=self.perform(api);self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_parent_owner_or_child_already_terminal_refused(self):
  for pid in [25864,37568,45680]:
   api=FakeWindows(self.p);api.terminal.add(pid);r=self.perform(api);self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_changed_phase_source_or_actual_exit_refused(self):
  for reason in ['phase changed','source changed','actual owner exit exists','object/DLL exists']:
   api=FakeWindows(self.p)
   def phase(p):raise ValueError(reason)
   r=self.perform(api,phase=phase);self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_phase_rechecked_before_cancel(self):
  api=FakeWindows(self.p);calls=[]
  def phase(p):
   calls.append(1)
   if len(calls)>1:raise ValueError('advanced phase')
  r=self.perform(api,phase=phase);self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_approval_rechecked_immediately_before_cancel(self):
  api=FakeWindows(self.p)
  with patch.object(h,'authorize',side_effect=[{},ValueError('authorization changed')]):
   r=h.action(api,self.p,True,phase=lambda p:{},authorization_path=h.FUTURE_AUTHORIZATION)
  self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_wait_timeout_is_not_exit(self):
  api=FakeWindows(self.p);api.timeout=True;r=self.perform(api);self.assertFalse(r['targetActuallyExited']);self.assertIsNone(r['actualTargetExitCode']);self.assertFalse(r['userAuthorizedInterruptionActuallyObserved'])
 def test_unexpected_terminal_is_not_normal_compile_or_scientific_pass(self):
  api=FakeWindows(self.p);api.code=0;r=self.perform(api);self.assertFalse(r['userAuthorizedInterruptionActuallyObserved']);self.assertFalse(r['normalCompileExitZeroClaimed']);self.assertFalse(r['scientificFailureOrCompletionInferred'])
 def test_valid_future_approval_objects_only_in_memory(self):
  a,human,t=self.approvals();self.assertTrue(self.validate(a,human,t))
 def test_each_missing_root_assurance_refused(self):
  for k in ['rootAuthorizedCancellation','rootConfirmsDirectHumanApproval','newHumanInstructionOverridesHeartbeatNoKill','approvalNotInferredFromPerformanceRequest','onlyCompilerChildMayBeTerminated']:
   a,human,t=self.approvals();a[k]=False
   with self.assertRaises(ValueError):self.validate(a,human,t)
 def test_nonhuman_stale_or_unbound_approval_refused(self):
  for k,v in [('authorRole','assistant'),('origin','automation'),('explicitHumanApproval',False),('explicitlySupersedesPriorNoKillInstruction',False),('humanMessageText',''),('humanMessageSource',None),('approvalUtc','2020-01-01T00:00:00+00:00')]:
   a,human,t=self.approvals();human[k]=v
   with self.assertRaises(ValueError):self.validate(a,human,t)
 def test_changed_action_target_source_or_expired_auth_refused(self):
  for k,v in [('action','stop Fluent'),('target',{}),('helperSource',{}),('rootToolSession',1),('solverParentWrapperOrToolTerminationAuthorized',True),('expiresUtc','2100-01-01T00:01:10+00:00')]:
   a,human,t=self.approvals();a[k]=v
   with self.assertRaises(ValueError):self.validate(a,human,t)

 def phase_fixture(self,folder):
  p=copy.deepcopy(self.p);root=Path(folder);owner=root/'MOCK_ONLY_owner';lib=root/'MOCK_ONLY_lib';owner.mkdir();lib.mkdir();p['ownerDirectory']=str(owner);p['runtimeDirectory']=str(root/'MOCK_ONLY_runtime');p['captureLibraryDirectory']=str(lib)
  data=dict(schema='actual-q7-refined-mesh-registration-owner-v1',token=p['ownerToken'],sessionReady=True,ownershipReleased=False,processorCount=1,output=str(owner),runtime=p['runtimeDirectory'],freshLauncherPid=45680,observations=[{'name':'actual_V3_completed_export_recovery_admission'},{'name':'actual_read_new_refined_mesh'}])
  path=owner/'console_stage.json';path.write_text(json.dumps(data));source=root/'MOCK_ONLY_source.txt';source.write_text('mocksource');p['protectedBindings']={'owner':h.bind(path),'source':h.bind(source)};return p,data,path,source,lib
 def test_real_phase_validator_rejects_mock_object_and_exit(self):
  for kind in ['object','exit']:
   with tempfile.TemporaryDirectory(prefix='MOCK_ONLY_phase_',dir=h.HERE/'evidence') as temp:
    p,owner,path,source,lib=self.phase_fixture(temp);self.assertTrue(h.phase_check(p)['objectAndDllArtifactsAbsent'])
    (lib/'MOCK_ONLY.obj' if kind=='object' else Path(p['ownerDirectory'])/'actual_owner_exit.json').write_text('MOCK ONLY')
    with self.assertRaises(ValueError):h.phase_check(p)
 def test_real_phase_validator_rejects_mock_source_mutation(self):
  with tempfile.TemporaryDirectory(prefix='MOCK_ONLY_phase_',dir=h.HERE/'evidence') as temp:
   p,owner,path,source,lib=self.phase_fixture(temp);source.write_text('changed')
   with self.assertRaises(ValueError):h.phase_check(p)
 def test_real_phase_validator_rejects_rebound_but_advanced_phase(self):
  with tempfile.TemporaryDirectory(prefix='MOCK_ONLY_phase_',dir=h.HERE/'evidence') as temp:
   p,owner,path,source,lib=self.phase_fixture(temp);owner['observations'].append({'name':'compile_completed'});path.write_text(json.dumps(owner));p['protectedBindings']['owner']=h.bind(path)
   with self.assertRaises(ValueError):h.phase_check(p)


 def test_actual_wait_is_ten_seconds_in_mock(self):
  api=FakeWindows(self.p);self.perform(api);self.assertIn((25864,10000),api.waits);self.assertFalse(any(ms>10000 for _,ms in api.waits))
 def test_changed_final_authorization_binding_refused(self):
  api=FakeWindows(self.p)
  with patch.object(h,'authorize',side_effect=[{'authorization':'first'},{'authorization':'changed'}]):
   r=h.action(api,self.p,True,phase=lambda p:{},authorization_path=h.FUTURE_AUTHORIZATION)
  self.assertIn('error',r);self.assertEqual(api.calls,[])
 def test_changed_entry_authorization_refused_before_open(self):
  api=FakeWindows(self.p)
  with patch.object(h,'authorize',return_value={'authorization':'new'}):
   r=h.action(api,self.p,True,phase=lambda p:{},authorization_path=h.FUTURE_AUTHORIZATION,entry_authorization={'authorization':'old'})
  self.assertIn('error',r);self.assertEqual(api.opens,[]);self.assertEqual(api.calls,[])
 def test_phase_and_handles_are_rechecked_after_final_authorization(self):
  for kind in ['phase','identity']:
   api=FakeWindows(self.p);authorized=[]
   def auth(p,path):
    authorized.append(1)
    if len(authorized)==2 and kind=='identity':api.identity_override=lambda x:x.update(rawCreationFILETIME=1) if x['pid']==25864 else None
    return {'same':'binding'}
   def phase(p):
    if len(authorized)==2 and kind=='phase':raise ValueError('phase advanced after final approval')
    return {}
   with patch.object(h,'authorize',side_effect=auth):r=h.action(api,self.p,True,phase=phase,authorization_path=h.FUTURE_AUTHORIZATION)
   self.assertIn('error',r);self.assertEqual(api.calls,[])

if __name__=='__main__':unittest.main(verbosity=2)
