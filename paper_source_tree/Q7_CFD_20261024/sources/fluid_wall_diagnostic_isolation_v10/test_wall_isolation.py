"""TEST_ONLY CPU/file fixtures: no native field, process, RPC, engine or actual run."""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import copy,json,re,shutil,tempfile,types,unittest
import numpy as np
import wall_diagnostic_isolation as f

EVIDENCE=f.HERE/'evidence'
class Get:
    def __init__(self,value):self.value=value;self.calls=0;self.responses=[]
    def get_state(self):
        self.calls+=1
        value=self.responses.pop(0) if self.responses else self.value
        if isinstance(value,BaseException):raise value
        return copy.deepcopy(value)
    def set_state(self,*a,**kw):raise AssertionError('No setter permitted by diagnostic adapter')

class Fixture:
    def __init__(self,root):
        self.out=root;self.step=0;self.clock=0.;self.fields_calls=0;self.reference=Get(dict(area=.01,velocity=2.,density=1.225,pressure=0.))
        profile=f.read(f.producer8.r.PROFILE);self.actual=copy.deepcopy(profile['referenceSettings'])
        disabled=self.actual['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']
        self.operating=Get(dict(operating_pressure=101325.));self.cell=Get(dict(TEST_ONLY_FLUID=dict(material='air')))
        params=NS(max_iter_per_time_step=Get(600))
        def iterate(**kwargs):
            assert kwargs==dict(time_step_count=1,max_iter_per_step=600)
            self.step+=1;self.clock=self.step*.0001
            with (root/'actual_fluent_transcript.log').open('a',encoding='utf8')as stream:stream.write('TEST_ONLY_RETURNED_STEP\n')
        def write_case_data(**kwargs):Path(kwargs['file_name']).write_text('TEST_ONLY_NONEXECUTABLE_CASE',encoding='utf8')
        settings=NS(setup=NS(reference_values=self.reference,general=NS(operating_conditions=self.operating),cell_zone_conditions=NS(fluid=self.cell)),
                    solution=NS(run_calculation=NS(parameters=params,dual_time_iterate=iterate)),file=NS(write_case_data=write_case_data))
        fixture=self
        class Session:
            def __init__(self):self.settings=settings;self.scheme=NS(eval=lambda expression:fixture.clock)
            @property
            def fields(self):fixture.fields_calls+=1;raise AssertionError('Optional scalar/metadata APIs must never be accessed')
        self.session=Session();self.settings_reads=0
        def actual_settings(s):self.settings_reads+=1;return copy.deepcopy(self.actual)
        self.reader=NS(actual_settings=actual_settings,completed_time_steps=lambda s:self.step)
        flags=profile['referenceHiddenFlags']
        self.runner=NS(hidden=lambda s:copy.deepcopy(flags))
        self.owner=NS(session=self.session,out=root,p=dict(referenceHiddenFlags=flags),refinedPhysicalTemplate=dict(referenceValues=copy.deepcopy(self.reference.value),
            operating=copy.deepcopy(self.operating.value),cellFluid=copy.deepcopy(self.cell.value)),refinedExpected=copy.deepcopy(self.actual),
            allowedSaveNames={disabled},refinedNameMap={})
        self.profile=profile
    def context(self):return f.ReferenceEvidence(self.owner,self.runner,self.reader,self.profile)
    def at(self,step):self.step=step;self.clock=step*.0001

class Isolation(unittest.TestCase):
    def setUp(self):
        EVIDENCE.mkdir(exist_ok=True)
        self.root=Path(tempfile.mkdtemp(prefix='TEST_ONLY_CPU_',dir=EVIDENCE)).resolve()
        self.assertEqual(self.root.parent,EVIDENCE.resolve());self.x=Fixture(self.root)
    def tearDown(self):
        self.assertEqual(self.root.parent,EVIDENCE.resolve());self.assertTrue(self.root.name.startswith('TEST_ONLY_CPU_'))
        shutil.rmtree(self.root)
    def test_factory_exact_code_defaults_closure_three_globals_and_shared_modules_untouched(self):
        original=f.original.execute_fluid;guard=f.ORIGINAL_PHYSICAL.settings_match;wall=f.ORIGINAL_WALL.capture
        fn=f.execute_fluid_function(self.x.runner,self.x.owner,self.x.reader,self.x.profile)
        self.assertIs(fn.__code__,original.__code__);self.assertIs(fn.__defaults__,original.__defaults__);self.assertIs(fn.__closure__,original.__closure__)
        changed={k for k in original.__globals__ if fn.__globals__[k]is not original.__globals__[k]}
        self.assertEqual(changed,{'r','wall_fields','physical'});self.assertIs(f.private_runner,f.capture9.private_runner)
        self.assertIs(f.ORIGINAL_PHYSICAL.settings_match,guard);self.assertIs(f.ORIGINAL_WALL.capture,wall)
        self.assertIs(fn.__globals__['physical'].configure,f.ORIGINAL_PHYSICAL.configure)
    def test_real_original_guard_executes_after_saved_independent_snapshot(self):
        ctx=self.x.context();old=self.x.reader.actual_settings
        def observed(s):
            p=self.root/'reference_guard_observations/guard_0000/before_original_guard.json'
            data=f.read(p);self.assertEqual(data['actualReferenceValues'],data['expectedReferenceValues'])
            self.assertIn('actualClockS',data);self.assertIn('actualHiddenFlags',data);return old(s)
        self.x.reader.actual_settings=observed
        ctx.settings_match(self.x.owner,self.x.runner,self.x.reader,.0001)
        self.assertEqual(self.x.settings_reads,1);self.assertEqual(len(ctx.guards),1);self.assertIn('afterOriginalGuard',ctx.guards[0])
    def test_changed_reference_before_guard_rejects_and_preserves_exact_original_exception(self):
        self.x.reference.value['velocity']=9.
        with self.assertRaisesRegex(ValueError,'Reference values changed'):self.x.context().settings_match(self.x.owner,self.x.runner,self.x.reader,.0001)
        folder=self.root/'reference_guard_observations/guard_0000'
        before=f.read(folder/'before_original_guard.json');failure=f.read(folder/'original_guard_failure.json')
        self.assertEqual(before['actualReferenceValues']['velocity'],9.);self.assertTrue(failure['originalGuardExceptionRethrown'])
        self.assertEqual(self.x.reference.value['velocity'],9.);self.assertEqual(self.x.settings_reads,1)
    def test_changed_reference_at_original_getter_is_not_hidden_by_pre_snapshot(self):
        good=self.x.reference.value;bad=dict(good,velocity=8.)
        self.x.reference.responses=[good,bad,bad]
        with self.assertRaisesRegex(ValueError,'Reference values changed'):self.x.context().settings_match(self.x.owner,self.x.runner,self.x.reader,.0001)
        p=self.root/'reference_guard_observations/guard_0000'
        self.assertEqual(f.read(p/'before_original_guard.json')['actualReferenceValues'],good)
        self.assertEqual(f.read(p/'after_original_guard_failure.json')['actualReferenceValues'],bad)
    def test_other_original_physics_guard_not_reduced_to_reference_only(self):
        self.x.actual['timeStepS']=.0002
        with self.assertRaisesRegex(ValueError,'physics/numerics'):self.x.context().settings_match(self.x.owner,self.x.runner,self.x.reader,.0001)
        self.assertTrue((self.root/'reference_guard_observations/guard_0000/original_guard_failure.json').exists())
    def test_evidence_error_cannot_replace_original_reference_guard_exception(self):
        self.x.reference.value['velocity']=7.;ctx=self.x.context();snapshot=ctx.snapshot;calls=[0]
        def failed_after(*args,**kwargs):
            calls[0]+=1
            if calls[0]>1:raise OSError('TEST_ONLY_EVIDENCE_WRITE_FAILURE')
            return snapshot(*args,**kwargs)
        ctx.snapshot=failed_after
        with self.assertRaisesRegex(ValueError,'Reference values changed'):ctx.settings_match(self.x.owner,self.x.runner,self.x.reader,.0001)
        record=f.read(self.root/'reference_guard_observations/guard_0000/original_guard_evidence_error.json')
        self.assertEqual(record['evidenceCollectionError']['message'],'TEST_ONLY_EVIDENCE_WRITE_FAILURE')
    def test_snapshot_read_error_does_not_bypass_original_guard(self):
        self.x.reference.responses=[RuntimeError('TEST_ONLY_READ_FAILURE'),self.x.reference.value,self.x.reference.value]
        with self.assertRaisesRegex(ValueError,'snapshot read failed'):self.x.context().settings_match(self.x.owner,self.x.runner,self.x.reader,.0001)
        self.assertEqual(self.x.settings_reads,1)
        self.assertEqual(f.read(self.root/'reference_guard_observations/guard_0000/before_original_guard.json')['errors'][0]['message'],'TEST_ONLY_READ_FAILURE')
    def test_omitted_adapter_zero_optional_api_and_exact_checkpoint_scope(self):
        ctx=self.x.context()
        for step in f.CHECKPOINTS:
            self.x.at(step);receipt=ctx.omitted_capture(self.x.session,self.root,['TEST_ONLY_L','TEST_ONLY_R'],step)
            self.assertTrue(receipt['passed']);self.assertFalse(receipt['nativeWallOrYplusResultsProduced'])
            self.assertEqual([receipt[k]for k in ['fieldInfoCalls','fieldDataCalls','nativeScalarComputeCalls','setterCalls']],[0]*4)
        self.assertEqual(self.x.fields_calls,0)
        with self.assertRaises(ValueError):ctx.omitted_capture(self.x.session,self.root,[],20)
        with self.assertRaises(ValueError):ctx.omitted_capture(self.x.session,self.root,[],21)
    def test_drift_during_omission_rejected_and_both_trees_saved_no_reset(self):
        self.x.at(20);before=self.x.reference.value;after=dict(before,area=.02);self.x.reference.responses=[before,after]
        with self.assertRaisesRegex(ValueError,'Reference values changed'):self.x.context().omitted_capture(self.x.session,self.root,[],20)
        p=self.root/'wall_diagnostics_omitted/step_0020';self.assertEqual(f.read(p/'post_reference_snapshot.json')['actualReferenceValues'],after)
        self.assertFalse(f.read(p/'omission_receipt.json')['passed']);self.assertEqual(self.x.fields_calls,0)
    def test_bad_reference_before_omission_still_rejected(self):
        self.x.at(20);self.x.reference.value['pressure']=1.
        with self.assertRaisesRegex(ValueError,'Reference values changed'):self.x.context().omitted_capture(self.x.session,self.root,[],20)
        self.assertEqual(self.x.reference.value['pressure'],1.)
    def test_omission_hidden_and_clock_drift_are_rejected(self):
        self.x.at(20);ctx=self.x.context();old=self.x.runner.hidden;count=[0]
        def drift(s):
            count[0]+=1;value=old(s)
            if count[0]>1:value['recon/pressure-generic-gradient-t?']=True
            return value
        self.x.runner.hidden=drift
        with self.assertRaisesRegex(ValueError,'Hidden reconstruction'):ctx.omitted_capture(self.x.session,self.root,[],20)
    def test_original_full100_step_code_invokes_exact_five_omissions_and105_real_guards(self):
        x=self.x;(self.root/'actual_fluent_transcript.log').write_text('',encoding='utf8')
        positions=self.root/'TEST_ONLY_positions.npy';times=self.root/'TEST_ONLY_times.npy';np.save(positions,np.zeros(2));np.save(times,np.array([0.,.01]))
        profile=copy.deepcopy(x.profile);profile['recordedPositions']=f.binding(positions);profile['recordedTimes']=f.binding(times)
        def capture_reports(session,walls,folder,label):
            dest=Path(folder)/label;dest.mkdir();f.save(dest/'actual_report_receipt.json',dict(synthetic=True));return dest
        loadvalue={k:[[0.,0.,0.],[0.,0.,0.],[0.,0.,0.]]for k in ['left','right','pair']}
        def gate(parser,text,step,planned,clock,count):
            return dict(exactStepAndClockPassed=True,fatalDiagnosticAbsent=True,strictGatePassed=True,
                actualResidualAnalysis=dict(completedSteps=[dict(timeStep=step,flowTimeS=clock,lastResidualsFinite=True,
                    lastResidualRow=dict(globalIteration=step,residuals={k:1e-6 for k in ['continuity','x-velocity','y-velocity','z-velocity']}),
                    actualConvergedMarkers=[dict(globalIteration=step)],strictResidualAndExplicitMarkerPassed=True)]))
        x.reader.segment_gate=gate
        runner=x.runner;runner.assert_no_native_overlap=lambda:None;runner.resources=lambda:dict(availableCommitGiB=18,DfreeGiB=50)
        runner.FATAL=re.compile('TEST_ONLY_NEVER_MATCH');runner.canon=lambda value:json.dumps(value,sort_keys=True)
        runner.save=f.save;runner.read=f.read;runner.capture_mass_report=lambda *a:None
        geometries=[];runner.capture_geometry=lambda *a:geometries.append(a[-1])
        runner.disabled_save_metadata=lambda p:str(p);runner.PROFILE=f.producer8.r.PROFILE;runner.__file__=f.producer8.r.__file__
        mods=dict(settingsReader=x.reader,residualParser=NS(analyze_text=lambda *a,**kw:dict(completedSteps=[{}])),
            reports=NS(capture_six_decomposed_reports=capture_reports),loadParser=NS(parse=lambda *a:[dict(vectorSection=True),dict(vectorSection=False)],
            arithmetic=lambda *a:(copy.deepcopy(loadvalue),[dict(passed=True)])),smoke=NS(callback_receipt=lambda *a:dict(synthetic=True)))
        registration=dict(context=dict(actualAllWallClassification=[dict(side=0,name='TEST_ONLY_L'),dict(side=1,name='TEST_ONLY_R')]),routes={},members={},bindings={},manifest=dict(synthetic=True))
        def quality(o,label):f.save(o.out/(label+'.json'),dict(minimumVolumeM3=1e-10,minimumQuality=.1,synthetic=True))
        production_clone=f.execute_fluid_function(runner,x.owner,x.reader,profile)
        # TEST_ONLY dependencies are private globals/imports, never changes to
        # the original/shared prep or NumPy modules. Avoid fixture memmaps.
        namespace=dict(production_clone.__globals__,prep=NS(mesh_quality=quality,HERE=f.original.prep.HERE))
        values=namespace['__builtins__'];values=dict(values if isinstance(values,dict)else vars(values));old_import=values['__import__'];native_load=np.load
        values['__import__']=lambda name,*a,**kw:NS(load=lambda path,**unused:native_load(path))if name=='numpy'else old_import(name,*a,**kw)
        namespace['__builtins__']=values
        function=types.FunctionType(production_clone.__code__,namespace,production_clone.__name__,production_clone.__defaults__,production_clone.__closure__)
        function._v10_evidence=production_clone._v10_evidence
        function(x.owner,profile,mods,registration)
        summary=f.read(function._v10_evidence.finish()['path'])
        self.assertEqual(x.step,100);self.assertEqual(summary['originalGuardInvocationCount'],105)
        self.assertEqual([r['step']for r in summary['actualOmissions']],f.CHECKPOINTS);self.assertEqual(len(geometries),10)
        self.assertEqual(x.fields_calls,0);self.assertEqual(x.settings_reads,105)

if __name__=='__main__':unittest.main(verbosity=2)
