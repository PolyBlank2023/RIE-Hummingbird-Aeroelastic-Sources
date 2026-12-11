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
    def complete_control_fixture(self,folder):
        """Complete SYNTHETIC metadata fixture, never a claimed run or real terminal."""
        root=Path(folder);ar=root/'SYNTHETIC_AR';matrix=s.rows();s.write(ar/'study.json',{}) if ar.exists() else ar.mkdir()
        s.write(ar/'study.json',{'caseMatrix':matrix});source=root/'SYNTHETIC_source.py';source.write_text('# SYNTHETIC, no engine\n');sources={str(source.resolve()):s.binding(source)}
        batch=root/'runs/batch_SYNTHETIC';batch.mkdir(parents=True);campaign=ar/'runs/ap12_SYNTHETIC';case=campaign/'c_SYNTHETIC';case.mkdir(parents=True)
        row=matrix[0];identity='SYNTHETIC_PARENT';env={k:'D:/SYNTHETIC/'+k for k in ('TEMP','TMP','NUMBA_CACHE_DIR','MPLCONFIGDIR')};env.update(NUMBA_NUM_THREADS='12',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
        ticket={'schema':s.SCHEMA,'stage':'control','identity':identity,'parentPid':100,'output':str(batch),'sourceBindings':sources,'allowlist':{'0':{'token':'SYNTHETIC_TOKEN','campaign':str(campaign),'case':str(case),'studyCase':row,'environment':env}},'controlCase':None};s.write(batch/'parent_ticket.json',ticket)
        reg={'0':{'retainedPopenPid':101,'command':[str(s.pair.PYTHON),'-B',str(root/'run_batch.py'),'--child-ticket',str(batch/'parent_ticket.json'),'--slot','0'],'startedUtc':'2026-10-18T00:00:00Z'}};s.write(batch/'child_registration.json',reg)
        s.write(batch/'release_start.json',{'identity':identity,'ticketSha256':s.sha(batch/'parent_ticket.json'),'allReady':True})
        own={'containerName':'v5-coupling-guard-SYNTHETIC','createdByThisFreshBackend':True,'nativeClosed':True,'actualDockerClientExitCode':0,'ownedContainerFinalCheck':{'confirmedAbsent':True}}
        closure={'proven':True,'ownership':own,'freshContainerAbsence':{'confirmedAbsent':True}};pool={'actualNumbaPoolBeforeAeroKernelImport':12,'aeroKernelImportedAtObservation':False}
        child={'schema':s.CHILD_SCHEMA,'identity':identity+':0','driverPid':101,'case':str(case),'studyCase':row,'sourceBindings':sources,'actualPreAeroPool':pool,'status':'completed','actualDriverExitCode':0,'ownershipReleased':True,'endedUtc':'2026-10-18T00:01:00Z','parentTicketSha256':s.sha(batch/'parent_ticket.json'),'nativeClosure':closure};s.write(campaign/'execution_receipt.json',child)
        s.write(campaign/'child_ready.json',{'slot':'0','actualChildPid':101,'actualParentPid':100,'ticketSha256':s.sha(batch/'parent_ticket.json'),'engineLaunched':False})
        s.write(campaign/'actual_subprocess_exit.json',{'schema':'actual-retained-ar-subprocess-observation-v1','slot':'0','retainedPid':101,'parentIdentity':identity,'case':str(case),'exit_code':0,'nativeClosure':closure,'SYNTHETIC':True})
        metrics={'acceptedPhysicalIntervals':1920,'acceptedRecordedFrames':1921,'acceptedRecordedNativeQuarterRows':7681,'completeRequestedExecutedHorizon':True,'completeFullResearchHorizon':True}
        m={'schema':'native-fixed-area-ar-frequency-coupled-v1','status':'completed','studyCase':row,'sourceBindings':sources,'metrics':metrics,'explicitLimitedPrefix':False,'requestedFullResearchIntervals':1920,'requestedExecutedIntervals':1920,'resolvedConfig':{'SYNTHETIC':True}}
        a={'schema':'closed-ar-frequency-startup-analysis-v1','case':str(case),'studyCase':row,'control':True,'admitNextCase':True,'reference':str(s.ar.BASELINE),'summary':{'finiteRecordingPassed':True},'comparison':{'comparedAcceptedFrames':1921,'allFieldsWithinFrozenSourceEquivalence':True,'sourceEquivalenceRequired':True,'absoluteTolerance':1e-12,'relativeTolerance':1e-10,'criteriaSha256':s.sha(s.ar.CRITERIA)},'telemetryComparison':{'allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence':True},'interfaceStoppingCriteriaUnchanged':True}
        a['comparison']['allPhysicalNumericFields']={k:{'scalarComparisons':1,'maximumAbsDifference':0.,'rmsDifference':0.,'withinFrozenSourceEquivalence':True} for k in s.PHYSICAL_GROUPS};a['telemetryComparison']['fields']={}
        for name in ('history.csv','accepted_quarters.csv'):
            with (s.ar.BASELINE/name).open(encoding='utf-8-sig') as f:columns=f.readline().strip().split(',')
            a['telemetryComparison']['fields'][name]={k:{'maxAbsDifference':0.,'withinFrozenSourceEquivalence':True} for k in columns}
        for name in s.OUTPUT_FILES:
            path=case/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('SYNTHETIC structural fixture, not physics\n')
        for name,obj in [('run_manifest.json',m),('metrics.json',metrics),('worker_ownership.json',own),('sensitivity_assessment.json',a),('case.json',s.expected_case(row)),('resolved_config.json',m['resolvedConfig'])]:s.write(case/name,obj)
        item={'studyCase':row,'status':'completed','actualPopenExitCode':0,'nativeClosure':closure,'case':str(case),'campaign':str(campaign),'outputBindings':{str(case/n):s.binding(case/n) for n in s.OUTPUT_FILES},'childExecutionReceiptBinding':s.binding(campaign/'execution_receipt.json'),'actualSubprocessExitBinding':s.binding(campaign/'actual_subprocess_exit.json')}
        r={'schema':s.SCHEMA,'stage':'control','identity':identity,'parentPid':100,'output':str(batch),'status':'completed','actualDriverExitCode':0,'ownershipReleased':True,'endedUtc':'2026-10-18T00:01:01Z','sourceBindings':sources,'retainedChildren':reg,'cases':[item]};s.write(batch/'execution_receipt.json',r)
        s.write(batch/'actual_retained_tool_terminal.json',{'schema':'actual-retained-command-terminal-v1','exit_code':0,'session_id':None,'originalRetainedSession':999999999,'chunk_id':'SYNTHETIC_ONLY_NOT_A_TOOL_RESULT','observedUtc':'2026-10-18T00:01:02Z','SYNTHETIC':True})
        return root,ar,batch,case,sources
    def test_completed_control_registry_positive_and_negative(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_COMPLETE_',dir=s.ROOT) as folder:
            root,ar,batch,case,sources=self.complete_control_fixture(folder)
            with patch.object(s,'ROOT',root),patch.object(s,'AR',ar),patch.object(s,'source_bindings',return_value=sources),patch.object(s.ar,'source_bindings',return_value=sources):
                accepted=s.control_registry(batch);self.assertTrue(accepted['freshFullThreeCycleControlPassed']);self.assertIn(str(case/'raw_outputs/accepted_frames.jsonl.gz'),accepted['evidenceBindings'])
    def test_incomplete_control_admission_rejected(self):
        for bad in ('empty_outputs','truncated_outputs','outside_case','empty_sources','missing_registration','wrong_retained_pid','wrong_child_schema','unproven_absence','wrong_assessment_reference','empty_comparison_groups','truncated_telemetry'):
            with self.subTest(bad=bad),tempfile.TemporaryDirectory(prefix='SYNTHETIC_NEGATIVE_',dir=s.ROOT) as folder:
                root,ar,batch,case,sources=self.complete_control_fixture(folder);r=s.load(batch/'execution_receipt.json')
                if bad=='empty_outputs':r['cases'][0]['outputBindings']={}
                elif bad=='truncated_outputs':r['cases'][0]['outputBindings'].pop(str(case/'history.csv'))
                elif bad=='outside_case':r['cases'][0]['case']=str(root/'OUTSIDE')
                elif bad=='empty_sources':r['sourceBindings']={}
                elif bad=='missing_registration':(batch/'child_registration.json').unlink()
                elif bad=='wrong_retained_pid':r['retainedChildren']['0']['retainedPopenPid']=999
                elif bad=='wrong_child_schema':
                    path=Path(r['cases'][0]['campaign'])/'execution_receipt.json';x=s.load(path);x['schema']='WRONG';s.write(path,x);r['cases'][0]['childExecutionReceiptBinding']=s.binding(path)
                elif bad=='unproven_absence':
                    x=s.load(case/'worker_ownership.json');x['ownedContainerFinalCheck']['confirmedAbsent']=False;s.write(case/'worker_ownership.json',x);r['cases'][0]['outputBindings'][str(case/'worker_ownership.json')]=s.binding(case/'worker_ownership.json')
                else:
                    x=s.load(case/'sensitivity_assessment.json')
                    if bad=='empty_comparison_groups':x['comparison']['allPhysicalNumericFields']={}
                    elif bad=='truncated_telemetry':x['telemetryComparison']['fields']['history.csv'].pop('Fz_N')
                    else:x['reference']=str(root/'WRONG_REFERENCE')
                    s.write(case/'sensitivity_assessment.json',x);r['cases'][0]['outputBindings'][str(case/'sensitivity_assessment.json')]=s.binding(case/'sensitivity_assessment.json')
                s.write(batch/'execution_receipt.json',r)
                with patch.object(s,'ROOT',root),patch.object(s,'AR',ar),patch.object(s,'source_bindings',return_value=sources),patch.object(s.ar,'source_bindings',return_value=sources):
                    with self.assertRaises((ValueError,KeyError,FileNotFoundError)):s.control_registry(batch)
    def test_prefix_duplicate_campaign_rejected(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_PREFIX_',dir=s.ROOT) as folder:
            pairroot=Path(folder);p=pairroot/'runs/pair_SYNTHETIC';p.mkdir(parents=True);source=pairroot/'SYNTHETIC_source';source.write_text('SYNTHETIC');sources={str(source):s.binding(source)}
            allowed={}
            for slot in ('a','b'):
                campaign=s.pair.baseline.EV/'runs'/('p12_SYNTHETIC_'+slot);env={k:'D:/SYNTHETIC_'+slot+'/'+k for k in ('TEMP','TMP','NUMBA_CACHE_DIR','MPLCONFIGDIR')};env.update(NUMBA_NUM_THREADS='12',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1');allowed[slot]={'token':'SYNTHETIC_'+slot,'campaign':str(campaign),'case':str(campaign/'c_SYNTHETIC'),'environment':env}
            ticket={'schema':s.pair.SCHEMA,'identity':'SYNTHETIC','parentPid':100,'output':str(p),'sourceBindings':sources,'allowlist':allowed};s.write(p/'parent_ticket.json',ticket);s.write(p/'child_registration.json',{'a':{'retainedPopenPid':101},'b':{'retainedPopenPid':102}})
            parent={'schema':s.pair.SCHEMA,'identity':'SYNTHETIC','parentPid':100,'status':'completed','actualDriverExitCode':0,'ownershipReleased':True,'endedUtc':'SYNTHETIC','sourceBindings':sources,'children':[{'slot':'a'},{'slot':'b'}]};s.write(p/'execution_receipt.json',parent)
            s.write(p/'actual_retained_tool_terminal.json',{'schema':'actual-retained-command-terminal-v1','exit_code':0,'session_id':None,'originalRetainedSession':999999999,'chunk_id':'SYNTHETIC_ONLY','observedUtc':'SYNTHETIC'})
            s.write(p/'pair_assessment.json',{'bothPassed':True,'bothNumericComparisonsPassed':True,'backendCallOverlapObserved':True,'backendCallWindowOverlapS':1.,'parentReceiptSha256':s.sha(p/'execution_receipt.json'),'actualParentTerminalSha256':s.sha(p/'actual_retained_tool_terminal.json'),'children':[{'campaign':allowed['a']['campaign']},{'campaign':allowed['a']['campaign']}]})
            with patch.object(s,'PAIR',pairroot),patch.object(s.pair,'bindings',return_value=sources):
                with self.assertRaisesRegex(ValueError,'distinct exact ticket campaigns'):s.prefix_proof(p)
    def test_launch_missing_actual_proof_stops_before_acquisition(self):
        import run_batch
        with patch.object(s,'source_bindings',return_value={}),patch.object(s.ar,'baseline_closed',return_value={}),patch.object(s.ar,'resources',return_value={'DfreeGiB':100}),patch.object(s,'acquire',side_effect=AssertionError('No global acquisition allowed')) as acquire:
            with self.assertRaisesRegex(ValueError,'Missing actual evidence'):run_batch.main(['--stage','control','--launch'])
        acquire.assert_not_called()

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Contracts))
    s.write(s.ROOT/'source_checks.json',{'schema':'ar-fullbatch-source-mock-checks-v1','run':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'sourceMockChecksPassed':result.wasSuccessful(),'nativeLaunched':False,'numbaImported':'numba' in sys.modules,'actualGlobalLocksAcquired':False,'fixtures':'Explicitly SYNTHETIC only','failures':[str(x) for x in result.failures+result.errors]})
    raise SystemExit(0 if result.wasSuccessful() else 1)
