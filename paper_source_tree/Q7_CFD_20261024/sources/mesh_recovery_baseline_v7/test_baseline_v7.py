"""Blocked-API CPU/file-only private recipe, actual adapter and admission tests."""
from pathlib import Path
from types import SimpleNamespace as NS
from contextlib import redirect_stdout
from unittest.mock import patch
import ast,copy,io,sys,tempfile,types,unittest
import baseline_recovery as p
import register_baseline_recovery as registration
import baseline_fluid_runner as fluid
import test_diag_v2 as fixtures


class StopDispatch(Exception):pass


class PrivateWholeRecipe(unittest.TestCase):
    def tearDown(self):sys.modules.pop(p.PRIVATE_MODULE_NAME,None)
    def test_exact_whole_v2_code_defaults_closure_and_stable_v7_registry(self):
        fn=p.build_recipe(object(),object())
        self.assertIs(fn.__code__,p.legacy.run.__code__);self.assertIs(fn.__defaults__,p.legacy.run.__defaults__);self.assertIs(fn.__closure__,p.legacy.run.__closure__)
        self.assertEqual(fn.__globals__['__name__'],p.PRIVATE_MODULE_NAME);self.assertEqual(fn.__module__,p.PRIVATE_MODULE_NAME)
        self.assertIs(sys.modules[p.PRIVATE_MODULE_NAME].__dict__,fn.__globals__)
        self.assertIs(eval('sys.modules[__name__]',fn.__globals__),sys.modules[p.PRIVATE_MODULE_NAME])
        self.assertIs(fn.__globals__['compile_serial_capture'],p.v4.copy_serial_capture)
        self.assertIs(fn.__globals__['run_cli'],p.encoding_compat.run_cli)
    def test_only_private_physical_capture_changes_and_original_module_is_untouched(self):
        original=p.legacy.physical;before=dict(vars(original));fn=p.build_recipe(object(),object());private=fn.__globals__['physical']
        self.assertIsNot(private,original);self.assertIs(sys.modules['refined_physical'],original)
        for name,value in before.items():
            if name=='capture_baseline':self.assertIs(private.capture_baseline,p.capture_baseline)
            elif name!='__name__':self.assertIs(vars(private)[name],value)
        self.assertEqual(vars(original),before)
        runtime=__import__('refined_runtime');self.assertIs(runtime.physical,original)
    def test_only_intended_recipe_global_substitutions(self):
        admit=object();owners=object();fn=p.build_recipe(admit,owners)
        changed={key for key,value in p.legacy.run.__globals__.items() if fn.__globals__.get(key) is not value}
        self.assertEqual(changed,{'__name__','admission','owner_class','run_cli','compile_serial_capture','physical'})
    def test_actual_constructed_v2_function_dispatches_before_owner_operations(self):
        def admit(a):raise StopDispatch('Exact whole recipe admission reached')
        with patch.dict(p.legacy.run.__globals__,{'verify_ready':lambda:None}):fn=p.build_recipe(admit,object())
        with self.assertRaisesRegex(StopDispatch,'Exact whole recipe'):fn({'TEST_ONLY':True})
    def test_production_registration_constructs_and_dispatches_same_exact_recipe(self):
        with patch.object(p,'pre_admission',return_value=({},{})),patch.dict(p.legacy.run.__globals__,{'verify_ready':lambda:None}), \
                patch.object(registration,'admission',side_effect=StopDispatch('Actual register.run dispatched')) as admitted:
            with self.assertRaisesRegex(StopDispatch,'Actual register.run'):registration.run({'TEST_ONLY':True},Path('TEST_ONLY_AUTH'))
        admitted.assert_called_once_with({'TEST_ONLY':True})
    def test_preexisting_private_name_is_never_replaced(self):
        existing=types.ModuleType(p.PRIVATE_MODULE_NAME);sys.modules[p.PRIVATE_MODULE_NAME]=existing
        with self.assertRaises(ValueError):p.build_recipe(object(),object())
        self.assertIs(sys.modules[p.PRIVATE_MODULE_NAME],existing)


def fixture_owner(folder,fault=None):
    profile=p.read(p.diag.r.PROFILE);session=fixtures.old_tests.FixtureSession(profile['referenceSettings'],fault if fault in ('before','after') else None)
    fixtures.fixture_public_session(session,fault if fault in ('solid','count','unknown','missing_active','no_inventory','duplicate','extra_error') else None)
    pair=[]
    for name in ('TEST_ONLY_T0.cas.h5','TEST_ONLY_T0.dat.h5'):
        file=folder/name;file.write_text('TEST_ONLY_NOT_A_FLUENT_CASE',encoding='utf8');pair.append(p.binding(file))
    profile['referenceInitialCaseData']=pair
    out=folder/'TEST_ONLY_OUTPUT';out.mkdir()
    allowed={profile['referenceSettings']['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']}
    if fault=='raw_only':
        old=session.settings.solution.controls.set_state
        def control(value):
            old(value);session.value['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']='TEST_ALLOWED_DISABLED_METADATA'
        session.settings.solution.controls.set_state=control;allowed.add('TEST_ALLOWED_DISABLED_METADATA')
    o=NS(p=profile,session=session,out=out,allowedSaveNames=allowed)
    o.record=lambda name,value:p.diag.r.save(out/(name+'.json'),dict(TEST_ONLY=True,value=value))
    reader=NS(actual_settings=lambda s:copy.deepcopy(s.value),completed_time_steps=lambda s:0)
    return o,reader,session


class ActualBaselineAdapter(unittest.TestCase):
    def exercise(self,folder,fault=None):
        o,reader,session=fixture_owner(folder,fault);realbinding=p.binding
        result=None;error=None
        with patch.object(p.diag.compat,'thread_enums',return_value=fixtures.ENUMS), \
                patch.object(p,'binding',side_effect=lambda path:{'TEST_ONLY':True,'path':str(path)} if Path(path)==p.READY else realbinding(path)):
            try:result=p.capture_baseline(o,p.diag.r,reader)
            except Exception as caught:error=caught
        return o,session,result,error
    def test_production_adapter_executes_full_read_proof_exact_replay_strict_gate_and_template(self):
        with tempfile.TemporaryDirectory() as temp:
            o,session,result,error=self.exercise(Path(temp));self.assertIsNone(error)
            self.assertEqual([x[0] for x in session.trace],['flow_scheme','methods','controls','pressure_reconstruction_type'])
            self.assertEqual(result['schema'],'actual-original-T0-physical-template-v1');self.assertEqual(result['settings'],o.p['referenceSettings'])
            self.assertEqual((result['flowTimeS'],result['completedSteps']),(0.,0));self.assertEqual(len(session.file_calls),1)
            before=p.read(o.out/'actual_baseline_before_and_expected_settings.json')['rawBefore']
            self.assertNotIn('cellSolid',before);self.assertEqual(before['queryErrors'],{'cellSolid':p.diag.compat.INACTIVE_ERROR})
            evidence=p.read(o.out/'actual_baseline_reference_replay_receipt.json');self.assertTrue(evidence['rawAfterExactlyEqualsProfileReference'])
            self.assertFalse(evidence['rawSolidStateInvented']);self.assertEqual(evidence['initializationCallsExecutedHere'],0)
    def test_bad_inventory_or_extra_query_errors_are_saved_then_rejected_without_setters(self):
        for fault in ('solid','count','unknown','missing_active','no_inventory','duplicate','extra_error','before'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as temp:
                o,session,result,error=self.exercise(Path(temp),fault);self.assertIsInstance(error,ValueError);self.assertEqual(session.trace,[]);self.assertIsNone(result)
                self.assertTrue((o.out/'actual_baseline_before_and_expected_settings.json').exists())
                self.assertFalse((o.out/'actual_baseline_reference_replay_receipt.json').exists())
    def test_bad_after_is_saved_before_original_strict_gate_rejects(self):
        with tempfile.TemporaryDirectory() as temp:
            o,session,result,error=self.exercise(Path(temp),'after');self.assertIsInstance(error,AssertionError)
            self.assertTrue((o.out/'actual_baseline_after_and_expected_settings.json').exists())
            self.assertTrue((o.out/'actual_baseline_settings_used_by_original_strict_gate.json').exists())
            self.assertFalse((o.out/'actual_original_T0_physical_template.json').exists())
    def test_permitted_disabled_save_metadata_cannot_bypass_required_raw_template_equality(self):
        with tempfile.TemporaryDirectory() as temp:
            o,session,result,error=self.exercise(Path(temp),'raw_only');self.assertIsInstance(error,ValueError)
            self.assertIn('Raw actual baseline template',str(error));self.assertTrue((o.out/'actual_baseline_settings_used_by_original_strict_gate.json').exists())
            self.assertFalse((o.out/'actual_original_T0_physical_template.json').exists())
    def test_replay_is_exact_reviewed_diag_v2_six_statement_function(self):
        self.assertIs(p.diag.recorded_replay_function,p.diag.v1.recorded_replay_function)
        self.assertEqual(p.diag.recorded_replay_function().__code__.co_code,p.diag.v1.recorded_replay_function().__code__.co_code)


class WholeRecipeIntegration(unittest.TestCase):
    def tearDown(self):sys.modules.pop(p.PRIVATE_MODULE_NAME,None)
    def test_actual_whole_v2_code_reaches_real_private_capture_and_rank16_helper_then_closes_both_fixtures(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);baseline,reader,session=fixture_owner(folder);profile=baseline.p;trace=[];owners=[]
            guard=NS(closed_guard=lambda:NS(compiler16_closed=lambda *args:{'TEST_ONLY':True}))
            runner=NS(**dict(vars(p.diag.r)))
            runner.assert_no_native_overlap=lambda:None;runner.planned_profile=lambda steps:profile
            runner.load=lambda name,b:reader if name.endswith('_settingsReader') else guard if name.endswith('_compilerGuard') else NS(TEST_ONLY=True)
            class Owner:
                def __init__(self,pr,compiler,rank):
                    self.p=pr;self.rank=rank;self.token='TEST_ONLY_TOKEN_'+str(rank);self.out=baseline.out if rank==16 else folder/'TEST_ONLY_SERIAL'
                    self.out.mkdir(exist_ok=True);self.runtime=folder/('TEST_ONLY_RUNTIME_'+str(rank));self.runtime.mkdir()
                    self.allowedSaveNames=baseline.allowedSaveNames
                    self.session=session if rank==16 else NS(settings=NS(file=NS(read_mesh=lambda **kw:None)))
                    owners.append(self)
                def __enter__(self):trace.append(('enter',self.rank));return self
                def record(self,name,value):runner.save(self.out/(name+'.json'),dict(TEST_ONLY=True,value=value))
                def __exit__(self,typ,error,tb):
                    trace.append(('close',self.rank));runner.save(self.out/'actual_owner_exit.json',dict(TEST_ONLY=True,normalNativeClosurePassed=typ is None,success=typ is None))
                    return False
            def compile_fixture(o):
                runner.save(o.out/'actual_precompiled_capture_copy.json',dict(TEST_ONLY=True,actualCompilerExecutedNow=False,oldGeometryOrMappingCopied=False))
                return 'TEST_ONLY_LIBRARY','TEST_ONLY_SYMBOL'
            def capture_fixture(s,record,runtime,out,**kw):
                for name in ('wing_zone_membership.csv','baffle_capture_nodes.csv','baffle_capture_complete.csv','TEST_ONLY_PARTITION.cas.h5','TEST_ONLY_CONTEXT.json'):
                    (runtime/name).write_text('TEST_ONLY_NOT_ENGINE_OUTPUT',encoding='utf8')
                return dict(partitionedCase=p.binding(runtime/'TEST_ONLY_PARTITION.cas.h5'),actualContextFile=str(runtime/'TEST_ONLY_CONTEXT.json'))
            def cli_fixture(script,args,out):
                target=Path(args[args.index('--output')+1]);target.mkdir();(target/'node_bindings.csv').write_text('TEST_ONLY',encoding='utf8')
                runner.save(target/'registration_manifest.json',dict(TEST_ONLY=True));runner.save(out,dict(TEST_ONLY=True,actualExitCode=0))
            runtime=types.ModuleType('refined_runtime')
            runtime.unload_runtime_libraries=lambda o:None
            def register(o,r,helper,serial,label):
                self.assertIs(helper,sys.modules[p.PRIVATE_MODULE_NAME]);self.assertIs(helper.__dict__,fn.__globals__)
                trace.append(('rank16_helper',label));path=o.out/(label+'_TEST_ONLY_manifest.json');runner.save(path,dict(TEST_ONLY=True))
                runner.save(o.out/(label+'_actual_registration_exit.json'),dict(TEST_ONLY=True,actualExitCode=0))
                return dict(context={'actualAllWallClassification':[]},manifest=p.binding(path))
            runtime.register16=register
            def save_T0(o,r,mods,name):
                pair=[]
                for extension in ('.cas.h5','.dat.h5'):
                    path=o.runtime/(name+extension);path.write_text('TEST_ONLY_NOT_FLUENT',encoding='utf8');pair.append(p.binding(path))
                return pair
            runtime.save_T0=save_T0
            def preview(o,r,mods,initial,label):
                trace.append(('fixture_preview',100));path=o.out/(label+'_TEST_ONLY.json');runner.save(path,dict(TEST_ONLY=True,steps=100));return p.binding(path)
            runtime.preview=preview
            runtime.restore_T0=lambda o,r,mods,pair,serial,template,helper,label:register(o,r,helper,serial,label)
            meshed=dict(unqualifiedMesh=profile['referenceInitialCaseData'][0]);a=dict(primeReceipt={'TEST_ONLY':True},closedBaselineOwner={'TEST_ONLY':True},closedBaselineEnd={'TEST_ONLY':True})
            fn=p.build_recipe(lambda a:meshed,lambda r:Owner)
            # Engine-facing calls alone are fixture substitutes. The exact whole
            # V2 code, private baseline override/readback/replay/strict gate and
            # actual rank16 sys.modules lookup execute in this test.
            fn.__globals__.update(verify_ready=lambda:None,host_inventory=lambda:[],load_runner=lambda:runner,
                compile_serial_capture=compile_fixture,capture=NS(SERIAL_SOURCE=p.legacy.capture.SERIAL_SOURCE,prepare=capture_fixture),
                run_cli=cli_fixture,mesh_quality=lambda *a:None)
            private=fn.__globals__['physical'];private.configure=lambda *a,**k:None
            private.settings_match=lambda o,r,reader,dt:copy.deepcopy(o.p['referenceSettings']);private.closed_baseline=lambda a:{'TEST_ONLY':True}
            actual_capture=private.capture_baseline
            def traced_capture(*args):trace.append(('actual_private_capture',16));return actual_capture(*args)
            private.capture_baseline=traced_capture;realbinding=p.binding
            with patch.dict(sys.modules,{'refined_runtime':runtime}),patch.object(p.diag.compat,'thread_enums',return_value=fixtures.ENUMS), \
                    patch.object(p,'binding',side_effect=lambda path:{'TEST_ONLY':True,'path':str(path)} if Path(path)==p.READY else realbinding(path)),redirect_stdout(io.StringIO()):
                fn(a)
            self.assertEqual([o.rank for o in owners],[1,16]);self.assertEqual(trace[0],('enter',1));self.assertIn(('close',1),trace)
            self.assertLess(trace.index(('close',1)),trace.index(('enter',16)));self.assertIn(('actual_private_capture',16),trace)
            self.assertIn(('rank16_helper','initial_new16'),trace);self.assertIn(('rank16_helper','post_preview_new16'),trace)
            self.assertIn(('fixture_preview',100),trace);self.assertEqual(trace[-1],('close',16))
            raw=p.read(baseline.out/'actual_refined_preparation_receipt.json');self.assertEqual(raw['schema'],'actual-q7-refined-SIMPLE100us600-preparation-v2')
            self.assertEqual(raw['actualOriginalPhysicalTemplate']['settings'],profile['referenceSettings']);self.assertTrue(raw['trueT0RestoredAfterPreview'])
            self.assertTrue((baseline.out/'actual_baseline_reference_replay_receipt.json').exists());self.assertEqual(raw['fluidStepsExecuted'],0)


class ProvenanceAndGates(unittest.TestCase):
    def test_actual_closed_diag2_evidence_validates_file_only(self):
        value=p.validate_diagnostic();self.assertTrue(value['diagnosticPassed']);self.assertFalse(value['meshQualificationEstablished'])
    def test_baseline_override_has_no_fluid_motion_init_or_geometry_calls(self):
        node=next(n for n in ast.parse(Path(p.__file__).read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='capture_baseline')
        calls={ast.unparse(n.func) for n in ast.walk(node) if isinstance(n,ast.Call)}
        self.assertFalse(any(any(x in name for x in ('standard_initialize','dual_time_iterate','mesh_motion','configure(')) for name in calls))
    def test_original_fluid_body_object_and_two_procedural_admission_deltas_retained(self):
        self.assertIs(fluid.original.execute_fluid,__import__('refined_fluid_runner').execute_fluid)
        self.assertEqual(fluid.inherited_admission()[1],{'schema':1,'prime':1})
    def test_old_v6_preparation_is_rejected_as_v7(self):
        wrong=dict(schema='actual-namespace-recovery-independent-Fluent-preparation-v6')
        with patch.object(p,'pre_admission'),patch.object(p,'verified',return_value=wrong):
            with self.assertRaises(ValueError):fluid.admission({'baselineReplayPreparationReceipt':{'TEST_ONLY':True}})
    def test_registration_is_only_whole_serial16_mesh_qualification(self):
        base=dict(rootAuthorizedMeshOnly=True,processorCounts=[1,16],steps=100,dtS=.0001,maxInnerIterations=600)
        with patch.object(p,'pre_admission',return_value=('TEST_MESH',{})):
            self.assertEqual(registration.admission(base),'TEST_MESH')
            for key,value in (('processorCounts',[16]),('processorCounts',[True,16]),('steps',101),('steps',True),('dtS',.00025),('maxInnerIterations',601),('rootAuthorizedFluidPilot',True)):
                a=copy.deepcopy(base);a[key]=value
                with self.subTest(key=key),self.assertRaises(ValueError):registration.admission(a)
    def test_common_delegates_all_original_v6_guards_with_new_source_identity(self):
        bound=lambda path:{'path':str(path)}
        a=dict(baselineReplaySourceReadiness=bound(p.READY),actualSettingsDiagnostic=bound(p.DIAGNOSTIC),actualSettingsDiagnosticCommandExit=bound(p.DIAGNOSTIC_EXIT),
            baselineReplayIndependentReview={'path':'TEST_REVIEW'},settingsDiagnosticV2SourceReadiness=bound(p.diag.READY),settingsDiagnosticV2IndependentReview=bound(p.DIAGNOSTIC_REVIEW),
            priorV6SettingsFailure=bound(p.diag.v1.V6_FAILURE),priorV1InactiveSolidFailure=bound(p.diag.PRIOR_FAILURE),retainedSuccessfulSerialOwner=bound(p.diag.v1.SERIAL_OWNER),
            readbackCompatibilityContract=bound(p.diag.CONTRACT),baselineReplayAndAbsenceCompatibilityOnly=True,freshWholeSerialAnd16Qualification=True)
        review=dict(schema='q7-baseline-replay-recovery-source-review-v7',passed=True,sourceReadiness=bound(p.READY),engineLaunched=False)
        with patch.object(p,'verify_ready'),patch.object(p,'binding',side_effect=bound),patch.object(p,'verified',return_value=review), \
                patch.object(p.v6,'pre_admission',return_value='UNCHANGED_ALL_GUARDS') as gate:
            self.assertEqual(p.pre_admission(a,'TEST_DRIVER','TEST_SCHEMA'),'UNCHANGED_ALL_GUARDS');gate.assert_called_once_with(a,'TEST_DRIVER','TEST_SCHEMA')
            for key in ('freshWholeSerialAnd16Qualification','baselineReplayAndAbsenceCompatibilityOnly'):
                bad=copy.deepcopy(a);bad[key]=False
                with self.assertRaises(ValueError):p.pre_admission(bad,'TEST_DRIVER','TEST_SCHEMA')


if __name__=='__main__':unittest.main(verbosity=2)
