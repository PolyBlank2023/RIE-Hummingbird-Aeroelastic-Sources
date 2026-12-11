"""Blocked-API CPU/file-only regressions; all session/owner data are fixtures."""
from pathlib import Path
from types import SimpleNamespace as NS
import copy, io, json, tempfile, unittest
from contextlib import redirect_stdout
from unittest.mock import patch
import baseline_settings_diagnostic as d


def fixture_before(expected):
    value=copy.deepcopy(expected)
    for row in d.read(d.ALLOWLIST)['entries']:
        node=value
        for key in row['path'][:-1]: node=node.setdefault(key,{})
        if row['beforePresent']: node[row['path'][-1]]=copy.deepcopy(row['beforeValue'])
        else: node.pop(row['path'][-1],None)
    return value


class PureChecks(unittest.TestCase):
    def setUp(self):
        self.expected=d.read(d.r.PROFILE)['referenceSettings'];self.before=fixture_before(self.expected)
        self.names={self.expected['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']}

    def test_exact13_historical_typed_differences_accepted(self):
        rows=d.leaf_differences(d.normalized(self.before,self.names),d.normalized(self.expected,self.names))
        self.assertEqual(len(rows),13);self.assertEqual(d.check_recorded_differences(rows,d.read(d.ALLOWLIST)),rows)

    def test_no_difference_is_allowed_without_invented_writes(self):
        self.assertEqual(d.check_recorded_differences([],d.read(d.ALLOWLIST)),[])

    def test_extra_physics_or_unrecorded_numeric_difference_rejected(self):
        for path,val in ((['air','density','value'],2.),(['methods','p_v_coupling','flow_scheme'],'SIMPLEC')):
            with self.subTest(path=path):
                value=copy.deepcopy(self.before);node=value
                for key in path[:-1]:node=node[key]
                node[path[-1]]=val
                rows=d.leaf_differences(d.normalized(value,self.names),d.normalized(self.expected,self.names))
                with self.assertRaises(ValueError):d.check_recorded_differences(rows,d.read(d.ALLOWLIST))

    def test_serialized_numeric_types_are_not_silently_normalized(self):
        self.assertTrue(d.leaf_differences({'v':1},{'v':1.0}))

    def test_normalization_never_mutates_raw_tree(self):
        before=copy.deepcopy(self.before);d.normalized(self.before,self.names);self.assertEqual(self.before,before)

    def test_active_or_unknown_save_metadata_rejected(self):
        for key,val in (('enabled',True),('file_name','TEST_UNDECLARED_SAVE')):
            value=copy.deepcopy(self.before);value['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput'][key]=val
            with self.assertRaises(ValueError):d.normalized(value,self.names)


class FixtureSession:
    """Only fixture state and explicit setter traces; no Fluent/OS connection."""
    def __init__(self, expected, fault=None, clock=0.):
        self.value=fixture_before(expected);self.trace=[];self.flags=dict(zip(d.r.FLAGS,(True,True)));self.clock=clock;self.fault=fault
        def get(value):return NS(get_state=lambda:copy.deepcopy(value))
        def scheme(value):
            self.trace.append(('flow_scheme',value));self.value['methods']['p_v_coupling']['flow_scheme']=value
            for key in ('neighbor_correction_itr_count','skewness_correction_itr_count','skewness_neighbor_coupling'):
                self.value['methods']['p_v_coupling'].pop(key,None)
            self.value['controls'].pop('p_v_controls',None)
        def methods(value):self.trace.append(('methods',copy.deepcopy(value)));self.value['methods']=copy.deepcopy(value)
        def controls(value):
            self.trace.append(('controls',copy.deepcopy(value)));self.value['controls']=copy.deepcopy(value)
            if self.fault=='after':self.value['methods']['nita']=True
        def flags(value):self.trace.append(('pressure_reconstruction_type',value));self.flags=dict(zip(d.r.FLAGS,(False,True)))
        self.file_calls=[]
        def read(**kwargs):self.file_calls.append(kwargs);return None
        self.settings=NS(file=NS(read=read),setup=NS(cell_zone_conditions=NS(fluid=get({'TEST_FLUID':{}}),solid=get({})),
            general=NS(operating_conditions=get({'TEST_GAUGE':0})),reference_values=get({'TEST_REFERENCE':0})),
            solution=NS(methods=NS(p_v_coupling=NS(flow_scheme=NS(allowed_values=lambda:['PISO','SIMPLE'],set_state=scheme)),set_state=methods),
                controls=NS(set_state=controls),run_calculation=NS(iterating=lambda:False),
                initialization=NS(defaults=get(dict(pressure=0.,**{'x-velocity':0.,'y-velocity':0.,'z-velocity':0.})),reference_frame=get('absolute'))))
        self.tui=NS(solve=NS(set=NS(gradient_options=NS(pressure_reconstruction_type=flags))))
        self.scheme=NS(eval=self.eval)
        if self.fault=='before':self.value['air']['density']['value']=2.
        if self.fault=='hidden':self.flags=dict(zip(d.r.FLAGS,(False,False)))

    def eval(self,code):
        if 'flow-time' in code:return self.clock
        for name in d.r.FLAGS:
            if name in code:return self.flags[name]
        raise AssertionError('Unexpected fixture query: '+code)


class DriverDispatch(unittest.TestCase):
    def exercise(self, folder, fault=None, clock=0.):
        profile=d.read(d.r.PROFILE);session=FixtureSession(profile['referenceSettings'],fault,clock)
        pair=[]
        for name in ('TEST_ONLY_T0.cas.h5','TEST_ONLY_T0.dat.h5'):
            path=folder/name;path.write_text('TEST_ONLY_NOT_FLUENT_FIELDS',encoding='utf8');pair.append(d.binding(path))
        profile['referenceInitialCaseData']=pair;output=folder/'TEST_ONLY_OUTPUT';output.mkdir()
        reader=NS(actual_settings=lambda s:copy.deepcopy(s.value),completed_time_steps=lambda s:0)
        guard=NS(closed_guard=lambda:NS(compiler16_closed=lambda *args:{'TEST_ONLY':True}))
        class FixtureOwner:
            def __init__(self,p,compiler):
                self.p=p;self.session=session;self.out=output;self.allowedSaveNames={p['referenceSettings']['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']}
            def __enter__(self):return self
            def record(self,name,value):d.r.save(self.out/(name+'.json'),dict(TEST_ONLY=True,value=value))
            def __exit__(self,typ,error,tb):
                d.r.save(self.out/'actual_owner_exit.json',dict(TEST_ONLY=True,success=typ is None,normalNativeClosurePassed=True,actualLauncherExitCode=0,
                    actualRetainedPopenWaitReturned=True,ownershipReleased=True,allFreshHostSolversConfirmedAbsent=True,
                    actualOtherHostSolversAfterClosure=[],processorCount=16))
                return False
        original=d.r.settings_match
        def strict(o, observed, dt):
            self.assertTrue((output/'actual_before_and_expected_settings.json').exists())
            self.assertTrue((output/'actual_after_and_expected_settings.json').exists())
            return original(o,observed,dt)
        a=dict(priorV6SettingsFailure={'TEST_ONLY':True},retainedSuccessfulSerialOwner={'TEST_ONLY':True})
        auth=folder/'TEST_ONLY_AUTH.json';auth.write_text('{}')
        actual_binding=d.binding
        patches=[patch.object(d,'admission'),patch.object(d.r,'planned_profile',return_value=profile),
            patch.object(d.r,'load',side_effect=lambda name,b:reader if 'settings_reader' in name else guard),
            patch.object(d,'DiagnosticOwner',FixtureOwner),patch.object(d.r,'settings_match',side_effect=strict),
            patch.object(d,'binding',side_effect=lambda path:{'TEST_ONLY':True,'path':str(path)} if Path(path)==d.READY else actual_binding(path))]
        for item in patches:item.start()
        error=None
        try:
            with redirect_stdout(io.StringIO()):d.run(a,auth)
        except Exception as caught:error=caught
        finally:
            for item in reversed(patches):item.stop()
        return session,output,error

    def test_actual_driver_reaches_readback_replay_original_gate_and_mocked_normal_closure(self):
        with tempfile.TemporaryDirectory() as tmp:
            session,out,error=self.exercise(Path(tmp));self.assertIsNone(error)
            self.assertEqual([x[0] for x in session.trace],['flow_scheme','methods','controls','pressure_reconstruction_type'])
            self.assertEqual(len(session.file_calls),1)
            result=d.read(out/'actual_baseline_settings_diagnostic_receipt.json');self.assertTrue(result['diagnosticPassed'])
            body=d.read(out/'actual_zero_step_settings_replay_body.json');self.assertEqual(body['fluidStepsExecuted'],0)
            self.assertTrue(body['rawAfterExactlyEqualsProfileReference']);self.assertFalse(body['allCellFieldUniformityClaimed'])

    def test_unexpected_before_difference_is_saved_and_refused_before_any_numeric_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            session,out,error=self.exercise(Path(tmp),fault='before');self.assertIsInstance(error,ValueError);self.assertEqual(session.trace,[])
            self.assertTrue((out/'actual_before_and_expected_settings.json').exists());self.assertTrue((out/'actual_before_raw_leaf_differences.json').exists())
            self.assertFalse((out/'actual_baseline_settings_diagnostic_receipt.json').exists())

    def test_wrong_clock_is_saved_before_rejection_and_no_numeric_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            session,out,error=self.exercise(Path(tmp),clock=.001);self.assertIsInstance(error,ValueError);self.assertEqual(session.trace,[])
            self.assertTrue((out/'actual_before_and_expected_settings.json').exists());self.assertTrue((out/'actual_before_raw_leaf_differences.json').exists())

    def test_unrecorded_hidden_pressure_mode_rejected_before_any_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            session,out,error=self.exercise(Path(tmp),fault='hidden');self.assertIsInstance(error,ValueError);self.assertEqual(session.trace,[])
            self.assertTrue((out/'actual_before_and_expected_settings.json').exists())

    def test_unexpected_after_difference_is_saved_before_original_strict_gate_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            session,out,error=self.exercise(Path(tmp),fault='after');self.assertIsInstance(error,AssertionError)
            self.assertTrue((out/'actual_after_and_expected_settings.json').exists())
            self.assertTrue((out/'actual_settings_used_by_original_strict_gate.json').exists())
            self.assertFalse((out/'actual_baseline_settings_diagnostic_receipt.json').exists())


class AdmissionGates(unittest.TestCase):
    def fixture(self):
        bound=lambda path:{'path':str(path)}
        a=dict(settingsDiagnosticSourceReadiness=bound(d.READY),priorV6SettingsFailure=bound(d.V6_FAILURE),retainedSuccessfulSerialOwner=bound(d.SERIAL_OWNER),
            settingsDiagnosticIndependentReview={'path':'TEST_REVIEW'},rootAuthorizedZeroStepSettingsDiagnostic=True,processorCount=16,steps=0,dtS=.00025,
            fluidSteps=0,meshMotionSteps=0,initializationCalls=0,applyOnlyRecordedReferenceNumerics=True,rejectUnrecordedDifferences=True,doNotRepeatSerialCapture=True)
        review=dict(schema='q7-baseline-settings-replay-diagnostic-source-review-v1',passed=True,sourceReadiness=bound(d.READY),engineLaunched=False)
        failed=dict(actualTerminalToolResult=dict(exit_code=1),actualSerialOwnerSuccess=True,actualParallelOwnerSuccess=False,actualSerialLauncherExitCode=0,
            actualParallelLauncherExitCode=0,refinedQualificationComplete=False,fluidExecuted=False)
        serial=dict(success=True,normalNativeClosurePassed=True,actualLauncherExitCode=0,actualRetainedPopenWaitReturned=True,ownershipReleased=True,processorCount=1,
            allFreshHostSolversConfirmedAbsent=True,actualOtherHostSolversAfterClosure=[])
        docs={'TEST_REVIEW':review,str(d.V6_FAILURE):failed,str(d.SERIAL_OWNER):serial}
        return a,bound,docs

    def check(self,a,bound,docs):
        with patch.object(d,'verify_ready'),patch.object(d,'binding',side_effect=bound),patch.object(d,'verified',side_effect=lambda b:docs[b['path']]), \
                patch.object(d.v6,'pre_admission',return_value=('TEST_ONLY','UNCHANGED_V6')) as inherited:
            result=d.admission(a)
        return result,inherited

    def test_all_original_v6_gates_are_called_unchanged(self):
        a,bound,docs=self.fixture();result,gate=self.check(a,bound,docs);self.assertEqual(result,('TEST_ONLY','UNCHANGED_V6'))
        gate.assert_called_once_with(a,d.__file__,d.SCHEMA)

    def test_nonzero_steps_initialization_mesh_or_fluid_authorization_rejected(self):
        for key,val in (('steps',1),('steps',False),('fluidSteps',1),('meshMotionSteps',1),('initializationCalls',1),('processorCount',1),('dtS',.0001),
                ('rootAuthorizedMeshOnly',True),('rootAuthorizedFluidPilot',True),('rejectUnrecordedDifferences',False)):
            with self.subTest(key=key):
                a,bound,docs=self.fixture();a[key]=val
                with self.assertRaises(ValueError):self.check(a,bound,docs)

    def test_failed_v6_is_never_relabelled_success(self):
        a,bound,docs=self.fixture();docs[str(d.V6_FAILURE)]['actualParallelOwnerSuccess']=True
        with self.assertRaises(ValueError):self.check(a,bound,docs)


if __name__=='__main__':unittest.main(verbosity=2)
