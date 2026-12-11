"""Only source/mock checks in this new branch. No global acquisition/engine imports."""
from pathlib import Path
import ast,copy,json,sys,tempfile,unittest
from unittest.mock import patch
import study_support as s

class Contracts(unittest.TestCase):
    def ticket(self,stage='control'):
        selected=s.selected_rows(stage,[] if stage=='control' else ['r060_f20','r080_f30'])
        allowed={}
        for i,row in enumerate(selected):
            slot=str(i);campaign=s.AR/'runs'/('ap12_SYNTHETIC'+slot)
            env={k:'D:/SYNTHETIC_'+slot+'/'+k for k in ('TEMP','TMP','NUMBA_CACHE_DIR','MPLCONFIGDIR')};env.update(NUMBA_NUM_THREADS='12',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
            allowed[slot]={'token':'SYNTHETIC_'+slot,'campaign':str(campaign),'case':str(campaign/'c_SYNTHETIC'),'studyCase':row,'environment':env}
        return {'schema':s.SCHEMA,'stage':stage,'identity':'SYNTHETIC_PARENT','parentPid':100,'allowlist':allowed,'controlCase':'D:/SYNTHETIC_completed_control' if stage=='cases' else None}
    def test_immutable_backend_and_pair_readiness(self):
        self.assertEqual(s.sha(s.AR/'coupled_backend_ar.py'),'905226888f9b69766c72f15cb4d1ae14d411a76ac537d6ffdc2629edcfbbdf91')
        self.assertEqual(s.sha(s.PAIR/'source_readiness.json'),'519a71e9e43f5a315a1cb77668a9ce5d3f6b10c9f2cbea68ec6add0e141ca3f2')
    def test_exact_full_backend_invocation(self):
        tree=ast.parse((s.ROOT/'run_batch.py').read_text());calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='backend' and n.func.attr=='run']
        self.assertEqual(len(calls),1);kw={k.arg:ast.literal_eval(k.value) for k in calls[0].keywords if k.arg not in ('policy_path','study_case')};self.assertEqual(kw,{'steps_per_cycle':640,'cycles':3,'interval_limit':None,'wall_budget_s':21600.})
    def test_fixed_matrix_control_first(self):
        self.assertEqual([r['name'] for r in s.selected_rows('control',[])],['r070_f25']);self.assertEqual(len(s.rows()),9)
        with self.assertRaises(ValueError):s.selected_rows('control',['r060_f20'])
    def test_explicit_up_to_two_only(self):
        self.assertEqual(len(s.selected_rows('cases',['r060_f20','r080_f30'])),2)
        for names in [[],['r060_f20']*2,['r070_f25'],['r060_f20','r060_f25','r080_f30'],['missing']]:
            with self.assertRaises(ValueError):s.selected_rows('cases',names)
    def test_completed_case_not_repeated(self):
        done={'cases':[{'studyCase':s.selected_rows('cases',['r060_f20'])[0]}]}
        with patch.object(s,'closed_batch',return_value=done):
            with self.assertRaises(ValueError):s.selected_rows('cases',['r060_f20'],['SYNTHETIC_completed'])
    def test_single_and_pair_resources_preserved(self):
        for count,physical,commit in [(1,20.,18.),(2,24.,20.)]:
            r={'availablePhysicalGiB':physical,'commitHeadroomGiB':commit,'DfreeGiB':50.};a=s.resource_admission(count,r);self.assertEqual(a['minimum'],r)
            self.assertFalse(a['allNineCasesFitClaimed']);self.assertGreater(a['worstIterationSelectedCostPlusReserveGiB'],50.)
            for k in r:
                bad=dict(r);bad[k]-=.001
                with self.assertRaises(RuntimeError):s.resource_admission(count,bad)
    def test_control_and_pair_tickets(self):self.assertTrue(s.ticket_validate(self.ticket()));self.assertTrue(s.ticket_validate(self.ticket('cases')))
    def test_changed_ticket_requires_control(self):
        t=self.ticket('cases');t['controlCase']=None
        with self.assertRaises(ValueError):s.ticket_validate(t)
    def test_control_cannot_share_batch(self):
        t=self.ticket('cases');t['allowlist']['0']['studyCase']=s.rows()[0]
        with self.assertRaises(ValueError):s.ticket_validate(t)
    def test_token_pid_and_venv_stub(self):
        t=self.ticket();self.assertIsInstance(s.ticket_validate(t,'0','SYNTHETIC_0',101,pid=101,ppid=100),dict);self.assertIsInstance(s.ticket_validate(t,'0','SYNTHETIC_0',101,pid=102,ppid=101),dict)
        for token,pid,ppid in [('bad',101,100),('SYNTHETIC_0',999,998)]:
            with self.assertRaises(ValueError):s.ticket_validate(t,'0',token,101,pid=pid,ppid=ppid)
    def test_aliases_and_escape_fail(self):
        for field in ['token','campaign','case']:
            t=self.ticket('cases');t['allowlist']['1'][field]=t['allowlist']['0'][field]
            with self.assertRaises(ValueError):s.ticket_validate(t)
        t=self.ticket('cases');t['allowlist']['1']['environment']['NUMBA_CACHE_DIR']=t['allowlist']['0']['environment']['NUMBA_CACHE_DIR']
        with self.assertRaises(ValueError):s.ticket_validate(t)
        t=self.ticket();t['allowlist']['0']['case']='D:/SYNTHETIC_elsewhere'
        with self.assertRaises(ValueError):s.ticket_validate(t)
    def test_case_inputs_cannot_change(self):
        t=self.ticket();t['allowlist']['0']['studyCase']=copy.deepcopy(t['allowlist']['0']['studyCase']);t['allowlist']['0']['studyCase']['frequencyHz']=26.
        with self.assertRaises(ValueError):s.ticket_validate(t)
    def test_no_engine_barrier_and_global_owner(self):
        text=(s.ROOT/'run_batch.py').read_text();self.assertLess(text.index('while not gate.exists()'),text.index('result=backend.run'));self.assertIn('attempts!=len(workers)',text);self.assertIn('s.pair.cleanup_child',text);self.assertIn('s.pair.live_d_guard()',text)
        self.assertNotIn('docker","rm',text);self.assertNotIn('actual_retained_tool_terminal.json',text.split('def main')[0])
    def test_missing_proof_never_fabricated(self):
        with self.assertRaises((ValueError,FileNotFoundError)):s.prefix_proof(s.PAIR/'runs/pair_SYNTHETIC_absent')
        with self.assertRaises((ValueError,FileNotFoundError)):s.control_registry(s.ROOT/'runs/batch_SYNTHETIC_absent')
    def test_foreign_lock_not_adopted(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_LOCK_',dir=s.ROOT) as folder:
            p1,p2=Path(folder)/'first.lock',Path(folder)/'foreign.lock';p2.write_text('{"identity":"SYNTHETIC_FOREIGN"}')
            with patch.object(s,'LOCKS',(p1,p2)),patch.object(s.pair.baseline,'FOREIGN_LOCKS',()):
                with self.assertRaises(FileExistsError):s.acquire('SYNTHETIC_NEW')
            self.assertFalse(p1.exists());self.assertEqual(s.load(p2)['identity'],'SYNTHETIC_FOREIGN')
    def test_no_kernel_or_engine_imported(self):
        self.assertNotIn('numba',sys.modules);self.assertNotIn('pterasoftware._aerodynamics_functions',sys.modules)
        source=(s.ROOT/'run_batch.py').read_text();self.assertNotIn('import ansys',source);self.assertTrue(s.pair.baseline.environment_ast_proof()['astMatchExcludingOneConstant'])
    def test_binding_has_exact_path_for_retained_evidence(self):
        b=s.binding(s.ROOT/'policy.json');self.assertEqual(b['path'],str((s.ROOT/'policy.json').resolve()));s.verify({b['path']:b})
    def test_completed_control_registry_positive_and_negative(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_REGISTRY_',dir=s.ROOT) as folder:
            root=Path(folder);batch=root/'runs/batch_SYNTHETIC';batch.mkdir(parents=True);campaign=root/'SYNTHETIC_child';case=campaign/'case';case.mkdir(parents=True)
            row=s.rows()[0];identity='SYNTHETIC_PARENT'
            s.write(batch/'parent_ticket.json',{'SYNTHETIC':True})
            child={'status':'completed','actualDriverExitCode':0,'ownershipReleased':True,'parentTicketSha256':s.sha(batch/'parent_ticket.json')};s.write(campaign/'execution_receipt.json',child)
            s.write(campaign/'actual_subprocess_exit.json',{'parentIdentity':identity,'case':str(case),'exit_code':0,'nativeClosure':{'proven':True}})
            m={'status':'completed','studyCase':row,'metrics':{'acceptedPhysicalIntervals':1920,'acceptedRecordedFrames':1921,'acceptedRecordedNativeQuarterRows':7681}}
            s.write(case/'run_manifest.json',m);s.write(case/'worker_ownership.json',{'nativeClosed':True,'actualDockerClientExitCode':0})
            a={'control':True,'admitNextCase':True,'reference':str(s.ar.BASELINE),'comparison':{'comparedAcceptedFrames':1921,'allFieldsWithinFrozenSourceEquivalence':True,'sourceEquivalenceRequired':True,'absoluteTolerance':1e-12,'relativeTolerance':1e-10},'telemetryComparison':{'allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence':True},'interfaceStoppingCriteriaUnchanged':True};s.write(case/'sensitivity_assessment.json',a)
            item={'studyCase':row,'status':'completed','actualPopenExitCode':0,'case':str(case),'campaign':str(campaign),'outputBindings':{},'childExecutionReceiptBinding':s.binding(campaign/'execution_receipt.json'),'actualSubprocessExitBinding':s.binding(campaign/'actual_subprocess_exit.json')}
            r={'schema':s.SCHEMA,'stage':'control','identity':identity,'status':'completed','actualDriverExitCode':0,'ownershipReleased':True,'endedUtc':'SYNTHETIC','sourceBindings':{},'cases':[item]};s.write(batch/'execution_receipt.json',r);s.write(batch/'actual_retained_tool_terminal.json',{'exit_code':0,'session_id':None,'SYNTHETIC':True})
            with patch.object(s,'ROOT',root):
                self.assertTrue(s.control_registry(batch)['freshFullThreeCycleControlPassed'])
                a['comparison']['allFieldsWithinFrozenSourceEquivalence']=False;s.write(case/'sensitivity_assessment.json',a)
                with self.assertRaises(ValueError):s.control_registry(batch)
    def test_launch_missing_actual_proof_stops_before_acquisition(self):
        import run_batch
        with patch.object(s,'source_bindings',return_value={}),patch.object(s.ar,'baseline_closed',return_value={}),patch.object(s.ar,'resources',return_value={'DfreeGiB':100}),patch.object(s,'acquire',side_effect=AssertionError('No global acquisition allowed')) as acquire:
            with self.assertRaisesRegex(ValueError,'Missing actual evidence'):run_batch.main(['--stage','control','--launch'])
        acquire.assert_not_called()

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Contracts))
    s.write(s.ROOT/'source_checks.json',{'schema':'ar-fullbatch-source-mock-checks-v1','run':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'sourceMockChecksPassed':result.wasSuccessful(),'nativeLaunched':False,'numbaImported':'numba' in sys.modules,'actualGlobalLocksAcquired':False,'fixtures':'Explicitly SYNTHETIC only','failures':[str(x) for x in result.failures+result.errors]})
    raise SystemExit(0 if result.wasSuccessful() else 1)
