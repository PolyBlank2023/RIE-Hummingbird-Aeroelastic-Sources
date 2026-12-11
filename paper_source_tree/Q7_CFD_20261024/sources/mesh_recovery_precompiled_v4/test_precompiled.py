"""Small CPU-only provenance/closure/recipe fixtures; no engine or DLL loading."""
import ast,copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
PREEXISTING_ANSYS_MODULES={x for x in sys.modules if x.startswith('ansys.')}
import precompiled_capture as p
import register_precompiled_capture as registration
import precompiled_fluid_runner as fluid

class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof=p.read(p.CANDIDATE);cls.build=p.verified(cls.proof['buildReceipt']);cls.terminal=p.verified(cls.proof['retainedCompilerTerminal'])
        cls.leaves={x['variant']:p.verified(x['compilerReceipt']) for x in cls.proof['binaries']}
        cls.metadata={x['variant']:Path(x['metadata']['path']).read_text() for x in cls.proof['binaries']}
        cls.settings={x['variant']:Path(x['userSettings']['path']).read_text() for x in cls.proof['binaries']}
    def validate(self,proof=None,leaves=None,metadata=None,settings=None,terminal=None):
        return p.validate_candidate_documents(proof or self.proof,self.build,terminal or self.terminal,leaves or self.leaves,metadata or self.metadata,settings or self.settings)
    def test_actual_candidate_static_only(self):self.assertIsNone(self.validate())
    def test_wrong_original_source(self):
        v=copy.deepcopy(self.proof);v['originalSource']['sha256']='wrong'
        with self.assertRaises(ValueError):self.validate(proof=v)
    def test_wrong_binary(self):
        v=copy.deepcopy(self.proof);v['binaries'][0]['dll']['sha256']='wrong'
        with self.assertRaises(ValueError):self.validate(proof=v)
    def test_nonzero_compiler(self):
        v=copy.deepcopy(self.leaves);v['3ddp_node']['actualExitCode']=1
        with self.assertRaises(ValueError):self.validate(leaves=v)
    def test_compiler_not_waited(self):
        v=copy.deepcopy(self.leaves);v['3ddp_node']['ownedBuildProcessExited']=False
        with self.assertRaises(ValueError):self.validate(leaves=v)
    def test_outer_compiler_failure(self):
        v=copy.deepcopy(self.terminal);v['actualFinalExitCode']=1
        with self.assertRaises(ValueError):self.validate(terminal=v)
    def test_historical_normal_zero_fabrication_rejected(self):
        v=copy.deepcopy(self.proof);v['historicalRuntime']['historicalNormalFluentExitZeroEstablished']=True
        with self.assertRaises(ValueError):self.validate(proof=v)
    def test_wrong_version(self):
        v=copy.deepcopy(self.settings);v['3ddp_node']=v['3ddp_node'].replace('26.1.0','25.2.0')
        with self.assertRaises(ValueError):self.validate(settings=v)
    def test_motion_callback_not_reusable(self):
        v=copy.deepcopy(self.metadata);v['3ddp_node']+=' UDF_TYPE_GRID_MOTION'
        with self.assertRaises(ValueError):self.validate(metadata=v)
    def test_second_callback_not_reusable(self):
        v=copy.deepcopy(self.metadata);v['3ddp_node']+=' UDF_TYPE_ON_DEMAND'
        with self.assertRaises(ValueError):self.validate(metadata=v)
    def test_wrong_node_abi(self):
        v=copy.deepcopy(self.proof);v['binaries'][1]['staticPE']['imports']=[]
        with self.assertRaises(ValueError):self.validate(proof=v)

class PriorClosure(unittest.TestCase):
    def fixture(self):
        closure=dict(schema='root-observed-blocked-q7-command-closure-v4',retainedSessionId=92903,
            actualToolResult=dict(exit_code=1,session_id=None,chunk_id='actual-chunk'),actualOuterExitCode=1,
            actualOwnerExit={'path':str(p.BLOCKED_OUTPUT/'actual_owner_exit.json')},actualPriorLauncherExitCode=0,actualPriorSuccess=False,priorOutcomeRelabelled=False,
            priorPortConfirmedAbsent=True,priorSharedLockConfirmedAbsent=True,actualAbsenceEvidence={'path':'absence'},
            closureMethod='author-approved-compiler-interruption',explicitUserApproval={'path':'approval'},actualInterruption={'path':'stop'},
            cancellationAuthorization={'path':'authorization'},explicitUserMessageSource={'path':'message'})
        owner=dict(ownershipReleased=True,actualRetainedPopenWaitReturned=True,allFreshHostSolversConfirmedAbsent=True,
            actualOtherHostSolversAfterClosure=[],actualLauncherExitCode=0,success=False,token=p.BLOCKED_TOKEN,output=str(p.BLOCKED_OUTPUT),runtime=str(p.BLOCKED_RUNTIME),
            processorCount=1,freshLauncherPid=45680,actualPort=54449,actualCortexPid=41136,
            retainedLaunchIdentity=dict(**copy.deepcopy(p.EXACT_IDENTITIES['serialOwnerLauncher']),identityFromActualRetainedKernelHandle=True))
        implementation={key:p.binding(path) for key,(path,_) in p.CANCEL_FILES.items()}
        approval=dict(schema='future-direct-human-exact-compiler-child-approval-evidence-v1',origin='direct_human_user_message',authorRole='human',
            explicitHumanApproval=True,humanMessageText='Explicit author approval fixture.',humanMessageSource={'path':'message'},
            explicitlySupersedesPriorNoKillInstruction=True,target=copy.deepcopy(p.EXACT_IDENTITIES['compilerChild']),action='cancel_only_exact_stalled_compiler_python_child')
        authorization=dict(schema='future-root-authorized-exact-compiler-child-interruption-v1',rootToolSession=92903,rootAuthorizedCancellation=True,
            rootConfirmsDirectHumanApproval=True,newHumanInstructionOverridesHeartbeatNoKill=True,approvalNotInferredFromPerformanceRequest=True,
            humanApprovalEvidence={'path':'approval'},onlyCompilerChildMayBeTerminated=True,solverParentWrapperOrToolTerminationAuthorized=False,
            target=copy.deepcopy(p.EXACT_IDENTITIES['compilerChild']),directSConsParent=copy.deepcopy(p.EXACT_IDENTITIES['directSConsParent']),
            serialOwnerLauncher=copy.deepcopy(p.EXACT_IDENTITIES['serialOwnerLauncher']),action='cancel_only_exact_stalled_compiler_python_child',**implementation)
        stop=dict(schema='actual-exact-child-compiler-interruption-observation-v1',actualRetainedRootToolSession=92903,
            ownerDirectory=str(p.BLOCKED_OUTPUT),ownerToken=p.BLOCKED_TOKEN,terminateProcessApiAccepted=True,targetActuallyExited=True,actualTargetExitCode=1,
            userAuthorizedInterruptionActuallyObserved=True,classification='user_authorized_compiler_child_interruption',parentSolverOrWrapperTerminated=False,
            normalCompileExitZeroClaimed=False,verifiedActualIdentities=copy.deepcopy(p.EXACT_IDENTITIES),
            futureAuthorization=dict(authorization={'path':'authorization'},humanApproval={'path':'approval'},humanMessageSource={'path':'message'}),**implementation)
        documents={'closure':closure,'owner':owner,str(p.BLOCKED_OUTPUT/'actual_owner_exit.json'):owner,'absence':{'actualAbsence':True},
            'approval':approval,'authorization':authorization,'stop':stop}
        return documents
    def check(self,documents):
        original=p.binding;implementation_paths={str(path) for path,_ in p.CANCEL_FILES.values()}
        with patch.object(p,'verified',side_effect=lambda b:documents[b['path']]),patch.object(p,'binding',side_effect=lambda path:original(path) if str(path) in implementation_paths else {'path':str(path)}):
            return p.blocked_closure(dict(priorBlockedCommandClosure={'path':'closure'}))
    def test_prior_failure_preserved_allowed_after_real_closure(self):
        v=self.fixture();self.assertEqual(self.check(v)['actualOuterExitCode'],1);self.assertFalse(v['owner']['success'])
    def test_current_live_tool_rejected(self):
        v=self.fixture();v['closure']['actualToolResult']['session_id']=92903
        with self.assertRaises(ValueError):self.check(v)
    def test_prior_owner_not_waited_rejected(self):
        v=self.fixture();v['owner']['actualRetainedPopenWaitReturned']=False
        with self.assertRaises(ValueError):self.check(v)
    def test_prior_lock_not_released_rejected(self):
        v=self.fixture();v['closure']['priorSharedLockConfirmedAbsent']=False
        with self.assertRaises(ValueError):self.check(v)
    def test_prior_nonzero_launcher_preserved_too(self):
        v=self.fixture();v['owner']['actualLauncherExitCode']=1;v['closure']['actualPriorLauncherExitCode']=1
        self.assertEqual(self.check(v)['actualPriorLauncherExitCode'],1)
    def test_missing_explicit_user_approval_rejected(self):
        v=self.fixture();v['approval']['explicitHumanApproval']=False
        with self.assertRaises(ValueError):self.check(v)
    def test_wrong_interrupted_process_rejected(self):
        v=self.fixture();v['stop']['verifiedActualIdentities']['compilerChild']['pid']=1
        with self.assertRaises(ValueError):self.check(v)
    def test_pid_only_identity_rejected(self):
        v=self.fixture();del v['stop']['verifiedActualIdentities']['compilerChild']['rawCreationFILETIME']
        with self.assertRaises(ValueError):self.check(v)
    def test_outer_exit_disagreement_rejected(self):
        v=self.fixture();v['closure']['actualToolResult']['exit_code']=0
        with self.assertRaises(ValueError):self.check(v)
    def test_natural_nonzero_terminal_not_relabelled(self):
        v=self.fixture();v['closure']['closureMethod']='natural-terminal'
        self.assertEqual(self.check(v)['actualOuterExitCode'],1)
    def test_other_blocked_owner_rejected(self):
        v=self.fixture();v['owner']['token']='different'
        with self.assertRaises(ValueError):self.check(v)
    def test_recycled_compiler_pid_rejected(self):
        v=self.fixture();v['stop']['verifiedActualIdentities']['compilerChild']['rawCreationFILETIME']+=1
        with self.assertRaises(ValueError):self.check(v)
    def test_same_pid_birth_wrong_image_rejected(self):
        v=self.fixture();v['stop']['verifiedActualIdentities']['compilerChild']['image']['sha256']='different'
        with self.assertRaises(ValueError):self.check(v)
    def test_other_human_approval_cannot_authorize_actual_stop(self):
        v=self.fixture();v['stop']['futureAuthorization']['humanApproval']={'path':'other'}
        with self.assertRaises(ValueError):self.check(v)
    def test_unrelated_launcher_rejected(self):
        v=self.fixture();v['owner']['retainedLaunchIdentity']['rawCreationFILETIME']+=1
        with self.assertRaises(ValueError):self.check(v)

class Recipe(unittest.TestCase):
    def test_actual_installed_version_representation(self):
        self.assertTrue(p.actual_version_matches('Ansys Fluent 2026 R1'));self.assertTrue(p.actual_version_matches('26.1.0'))
        self.assertFalse(p.actual_version_matches('Ansys Fluent 2025 R2'));self.assertFalse(p.actual_version_matches('26.1-custom'))
    def test_fluid_scientific_body_is_original_function(self):
        self.assertEqual(fluid.original.execute_fluid.__code__.co_filename,str(p.recovery.V2.parent/'refined_fluid_runner.py'))
    def test_admission_only_two_declared_operational_deltas(self):
        _,changes=fluid.inherited_admission();self.assertEqual(changes,dict(schema=1,prime=1))
    def test_recipe_uses_exact_v2_code_object(self):
        source=Path(registration.__file__).read_text()
        self.assertIn('types.FunctionType(legacy.run.__code__,namespace',source)
        self.assertIn('compile_serial_capture=pc.copy_serial_capture',source)
        self.assertNotIn('compiled_udf(',source)
    def test_reuse_function_has_no_compile_rpc_or_old_geometry_copy(self):
        tree=ast.parse(Path(p.__file__).read_text());node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='copy_serial_capture');text=ast.unparse(node)
        self.assertNotIn('compiled_udf',text);self.assertNotIn('execute_tui',text)
        self.assertIn("'libudf.dll'",text);self.assertNotIn('node_bindings.csv',text)
    def test_no_engine_modules_loaded(self):self.assertEqual({x for x in sys.modules if x.startswith('ansys.')},PREEXISTING_ANSYS_MODULES)
if __name__=='__main__':unittest.main(verbosity=2)
