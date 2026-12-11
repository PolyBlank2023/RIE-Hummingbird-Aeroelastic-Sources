"""CPU/file-only raw metadata proof and production mocked diagnostic regression."""
from pathlib import Path
from types import SimpleNamespace as NS
from contextlib import redirect_stdout
from unittest.mock import patch
import copy, io, tempfile, unittest
import baseline_settings_diagnostic_v2 as d
import test_diagnostic as old_tests

ENUMS = dict(CELL_THREAD=701,FACE_THREAD=709) # Deliberately arbitrary fixture enum values.


def raw_observation():
    rows=[]
    for name,zone_id,zone_type,thread,count in ((d.compat.EXPECTED_FLUID_NAME,1,'fluid',701,276583),
            ('wall.outer_farfield_geometry',2,'pressure-outlet',709,42),('TEST_WALL',3,'wall',709,100),('TEST_INTERIOR',4,'interior',709,1000)):
        rows.append(dict(lookupName=name,name=name,zone_id=zone_id,zone_type=zone_type,thread_type=thread,count=count,
            partitions_info=[dict(count=count,start_index=0,end_index=count)]))
    return dict(schema='actual-public-cell-zone-readback-v1',queryErrors={},inventoryFilter=None,unfilteredAllZonesCallReturned=True,
        solidRawActivityAttributes={'attrs':{'active?':False}},solidIsActive=False,threadEnums=copy.deepcopy(ENUMS),
        zoneNames=[r['name'] for r in rows],rows=rows)


class AbsenceProof(unittest.TestCase):
    def prove(self,value):return d.compat.prove_absence(value,{d.compat.EXPECTED_FLUID_NAME:{}},d.compat.INACTIVE_ERROR)
    def test_complete_public_inventory_explicit_activity_proves_semantic_absence(self):
        raw=raw_observation();saved=copy.deepcopy(raw);proof=self.prove(raw)
        self.assertTrue(proof['solidAbsent']);self.assertFalse(proof['rawSolidStateInvented']);self.assertEqual(raw,saved)
    def test_flat_activity_metadata_is_supported_without_coercion(self):
        value=raw_observation();value['solidRawActivityAttributes']={'active?':False};self.prove(value)
    def test_missing_active_flag_or_non_boolean_false_rejected(self):
        for attrs in ({},{'attrs':{}},{'active?':None},{'active?':0},{'active?':'false'},{'active?':True}):
            with self.subTest(attrs=attrs):
                value=raw_observation();value['solidRawActivityAttributes']=attrs
                with self.assertRaises(ValueError):self.prove(value)
    def test_is_active_must_be_explicit_boolean_false(self):
        for active in (True,None,0,'false'):
            value=raw_observation();value['solidIsActive']=active
            with self.assertRaises(ValueError):self.prove(value)
    def test_active_false_without_complete_inventory_rejected(self):
        for key in ('rows','zoneNames','unfilteredAllZonesCallReturned','threadEnums'):
            value=raw_observation();value.pop(key)
            with self.subTest(key=key),self.assertRaises(ValueError):self.prove(value)
    def test_solid_nonfluid_dead_or_unknown_cell_type_rejected(self):
        for kind in ('solid','dead','mixture','FLUID'):
            value=raw_observation();value['rows'][0]['zone_type']=kind
            with self.subTest(kind=kind),self.assertRaises(ValueError):self.prove(value)
    def test_wrong_count_and_partition_sum_rejected(self):
        for count,partcount in ((276582,276582),(276583,276582),(0,0),(True,True)):
            value=raw_observation();value['rows'][0]['count']=count;value['rows'][0]['partitions_info'][0]['count']=partcount
            with self.subTest(count=count,partcount=partcount),self.assertRaises(ValueError):self.prove(value)
    def test_unknown_thread_and_zone_types_rejected(self):
        for thread,zone_type in ((999,'wall'),(True,'wall'),(709,'unknown'),(709,'solid')):
            value=raw_observation();value['rows'][1].update(thread_type=thread,zone_type=zone_type)
            with self.subTest(thread=thread,kind=zone_type),self.assertRaises(ValueError):self.prove(value)
    def test_bool_id_enum_and_duplicate_ids_names_rejected(self):
        for mode in ('bool_id','duplicate_id','duplicate_name','enum_bool','lookup_mismatch'):
            value=raw_observation()
            if mode=='bool_id':value['rows'][1]['zone_id']=True
            if mode=='duplicate_id':value['rows'][1]['zone_id']=1
            if mode=='duplicate_name':value['zoneNames'][1]=value['zoneNames'][0]
            if mode=='enum_bool':value['threadEnums']['CELL_THREAD']=True
            if mode=='lookup_mismatch':value['rows'][1]['lookupName']='WRONG'
            with self.subTest(mode=mode),self.assertRaises(ValueError):self.prove(value)
    def test_extra_fluid_cell_row_rejected(self):
        value=raw_observation();value['rows'][1].update(zone_type='fluid',thread_type=701)
        with self.assertRaises(ValueError):self.prove(value)
    def test_any_inventory_query_error_rejected(self):
        value=raw_observation();value['queryErrors']['TEST']={'type':'RuntimeError','message':'TEST_ONLY'}
        with self.assertRaises(ValueError):self.prove(value)
    def test_partition_metadata_types_and_missing_values_rejected(self):
        for key,val in (('start_index',True),('end_index',None),('count',-1)):
            value=raw_observation();value['rows'][0]['partitions_info'][0][key]=val
            with self.subTest(key=key),self.assertRaises(ValueError):self.prove(value)
    def test_unrelated_solid_getter_error_never_means_absent(self):
        with self.assertRaises(ValueError):d.compat.prove_absence(raw_observation(),{d.compat.EXPECTED_FLUID_NAME:{}},{'type':'RuntimeError','message':'network failed'})


def fixture_public_session(session, fault=None):
    raw=raw_observation()
    if fault=='solid':raw['rows'][1].update(zone_type='solid',thread_type=701)
    if fault=='count':raw['rows'][0]['count']=276582;raw['rows'][0]['partitions_info'][0]['count']=276582
    if fault=='unknown':raw['rows'][1]['thread_type']=999
    if fault=='missing_active':raw['solidRawActivityAttributes']={}
    if fault=='no_inventory':raw['queryErrors']['get_zones_info']={'type':'RuntimeError','message':'TEST_ONLY missing inventory'}
    if fault=='duplicate':raw['rows'][1]['zone_id']=1
    class PublicZones:
        zone_names=raw['zoneNames']
        def __getitem__(self,key):
            row=next(row for row in raw['rows'] if row['name']==key)
            value={k:copy.deepcopy(v) for k,v in row.items() if k not in ('lookupName','partitions_info')}
            value['partitions_info']=[NS(**part) for part in row['partitions_info']]
            return NS(**value)
    def zones():
        if fault=='no_inventory':raise RuntimeError('TEST_ONLY missing inventory')
        return PublicZones()
    def unavailable():raise RuntimeError(d.compat.INACTIVE_ERROR['message'])
    session.settings.setup.cell_zone_conditions.fluid=NS(get_state=lambda:{d.compat.EXPECTED_FLUID_NAME:{}})
    session.settings.setup.cell_zone_conditions.solid=NS(get_state=unavailable,
        get_attrs=lambda args:copy.deepcopy(raw['solidRawActivityAttributes']),is_active=lambda:False)
    session.fields=NS(solution_variable_info=NS(get_zones_info=zones))
    if fault=='extra_error':session.settings.setup.reference_values=NS(get_state=lambda:(_ for _ in ()).throw(RuntimeError('TEST_ONLY extra query error')))
    return raw


class ProductionDispatch(unittest.TestCase):
    def exercise(self,folder,fault=None,legacy_fault=None):
        profile=d.read(d.r.PROFILE);session=old_tests.FixtureSession(profile['referenceSettings'],legacy_fault)
        raw=fixture_public_session(session,fault);pair=[]
        for name in ('TEST_ONLY_T0.cas.h5','TEST_ONLY_T0.dat.h5'):
            path=folder/name;path.write_text('TEST_ONLY_NOT_FLUENT',encoding='utf8');pair.append(d.binding(path))
        profile['referenceInitialCaseData']=pair;out=folder/'TEST_ONLY_OUTPUT';out.mkdir()
        reader=NS(actual_settings=lambda s:copy.deepcopy(s.value),completed_time_steps=lambda s:0)
        guard=NS(closed_guard=lambda:NS(compiler16_closed=lambda *args:{'TEST_ONLY':True}))
        class Owner:
            def __init__(self,p,c):
                self.p=p;self.session=session;self.out=out;self.allowedSaveNames={p['referenceSettings']['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']}
            def __enter__(self):return self
            def record(self,name,value):d.r.save(out/(name+'.json'),dict(TEST_ONLY=True,value=value))
            def __exit__(self,typ,error,tb):
                d.r.save(out/'actual_owner_exit.json',dict(TEST_ONLY=True,success=typ is None,normalNativeClosurePassed=True,actualLauncherExitCode=0,
                    actualRetainedPopenWaitReturned=True,ownershipReleased=True,allFreshHostSolversConfirmedAbsent=True,actualOtherHostSolversAfterClosure=[],processorCount=16))
                return False
        original_gate=d.r.settings_match
        def strict(o,observed,dt):
            self.assertTrue((out/'actual_after_and_expected_settings.json').exists())
            self.assertTrue((out/'actual_after_cell_zone_absence_proof.json').exists())
            self.assertFalse('cellSolid' in d.read(out/'actual_after_and_expected_settings.json')['rawAfter'])
            return original_gate(o,observed,dt)
        a=dict(priorV6SettingsFailure={'TEST_ONLY':True},retainedSuccessfulSerialOwner={'TEST_ONLY':True},priorV1InactiveSolidFailure={'TEST_ONLY':True})
        auth=folder/'TEST_ONLY_AUTH.json';auth.write_text('{}');realbind=d.binding
        with patch.object(d,'admission'),patch.object(d,'DiagnosticOwner',Owner),patch.object(d.r,'planned_profile',return_value=profile), \
                patch.object(d.r,'load',side_effect=lambda name,b:reader if 'settings_reader' in name else guard), \
                patch.object(d.compat,'thread_enums',return_value=copy.deepcopy(ENUMS)),patch.object(d.r,'settings_match',side_effect=strict), \
                patch.object(d,'binding',side_effect=lambda path:{'TEST_ONLY':True,'path':str(path)} if Path(path) in (d.READY,d.CONTRACT) else realbind(path)):
            error=None
            try:
                with redirect_stdout(io.StringIO()):d.run(a,auth)
            except Exception as caught:error=caught
        return session,out,error
    def test_full_production_read_replay_original_strict_gate_and_normal_closure(self):
        with tempfile.TemporaryDirectory() as temp:
            session,out,error=self.exercise(Path(temp));self.assertIsNone(error)
            self.assertEqual([x[0] for x in session.trace],['flow_scheme','methods','controls','pressure_reconstruction_type'])
            before=d.read(out/'actual_before_and_expected_settings.json')['rawBefore'];self.assertNotIn('cellSolid',before)
            self.assertEqual(before['queryErrors'],{'cellSolid':d.compat.INACTIVE_ERROR});self.assertIn('cellZoneReadback',before)
            wrapper=d.read(out/'actual_baseline_settings_diagnostic_receipt.json');self.assertEqual(wrapper['schema'],'actual-baseline-settings-readback-replay-diagnostic-v2')
            body=d.read(out/'actual_zero_step_settings_replay_body.json');self.assertTrue(body['rawAfterExactlyEqualsProfileReference']);self.assertFalse(body['rawSolidStateInvented'])
            self.assertEqual((body['fluidStepsExecuted'],body['meshMotionStepsExecuted'],body['initializationCallsExecuted']),(0,0,0))
    def test_bad_inventory_or_extra_query_failure_saved_before_rejection_and_no_setters(self):
        for fault in ('solid','count','unknown','missing_active','no_inventory','duplicate','extra_error'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as temp:
                session,out,error=self.exercise(Path(temp),fault=fault);self.assertIsInstance(error,ValueError);self.assertEqual(session.trace,[])
                raw=d.read(out/'actual_before_and_expected_settings.json')['rawBefore'];self.assertIn('cellZoneReadback',raw)
                self.assertTrue((out/'actual_before_raw_leaf_differences.json').exists());self.assertFalse((out/'actual_after_and_expected_settings.json').exists())
                self.assertFalse((out/'actual_baseline_settings_diagnostic_receipt.json').exists())
    def test_unexpected_before_physics_rejected_after_inventory_before_setters(self):
        with tempfile.TemporaryDirectory() as temp:
            session,out,error=self.exercise(Path(temp),legacy_fault='before');self.assertIsInstance(error,ValueError);self.assertEqual(session.trace,[])
    def test_unexpected_after_saved_before_unchanged_strict_gate_rejects(self):
        with tempfile.TemporaryDirectory() as temp:
            session,out,error=self.exercise(Path(temp),legacy_fault='after');self.assertIsInstance(error,AssertionError)
            self.assertTrue((out/'actual_settings_used_by_original_strict_gate.json').exists());self.assertFalse((out/'actual_baseline_settings_diagnostic_receipt.json').exists())
    def test_collector_preserves_all_other_raw_queries_when_metadata_fails(self):
        session=old_tests.FixtureSession(d.read(d.r.PROFILE)['referenceSettings']);fixture_public_session(session,'no_inventory')
        with patch.object(d.compat,'thread_enums',return_value=ENUMS):raw=d.compat.collect(session)
        self.assertIn('get_zones_info',raw['queryErrors']);self.assertEqual(raw['solidRawActivityAttributes'],{'attrs':{'active?':False}})


class Admission(unittest.TestCase):
    def fixture(self):
        helper=old_tests.AdmissionGates();a,bound,docs=helper.fixture()
        a.update(settingsDiagnosticV2SourceReadiness=bound(d.READY),settingsDiagnosticV2IndependentReview={'path':'TEST_V2_REVIEW'},
            priorV1InactiveSolidFailure=bound(d.PRIOR_FAILURE),readbackCompatibilityContract=bound(d.CONTRACT),rootAuthorizedProvenInactiveSolidReadback=True)
        docs['TEST_V2_REVIEW']=dict(schema='q7-baseline-settings-replay-diagnostic-source-review-v2',passed=True,sourceReadiness=bound(d.READY),engineLaunched=False)
        docs[str(d.PRIOR_FAILURE)]=d.read(d.PRIOR_FAILURE)
        return a,bound,docs
    def check(self,a,bound,docs):
        with patch.object(d,'verify_ready'),patch.object(d,'binding',side_effect=bound),patch.object(d,'verified',side_effect=lambda b:docs[b['path']]), \
                patch.object(d.v1,'verify_ready'),patch.object(d.v1,'binding',side_effect=bound),patch.object(d.v1,'verified',side_effect=lambda b:docs[b['path']]), \
                patch.object(d.v1.v6,'pre_admission',return_value='UNCHANGED_V6_GUARDS') as gate:
            result=d.admission(a)
        return result,gate
    def test_exact_inherited_v1_admission_routes_all_v6_guards_to_new_driver_identity(self):
        a,bound,docs=self.fixture();result,gate=self.check(a,bound,docs);self.assertEqual(result,'UNCHANGED_V6_GUARDS');gate.assert_called_once_with(a,d.__file__,d.SCHEMA)
    def test_new_fields_prior_failed_outcome_and_every_old_zero_step_gate_are_required(self):
        for key,value in (('rootAuthorizedProvenInactiveSolidReadback',False),('steps',1),('fluidSteps',1),('meshMotionSteps',1),('initializationCalls',1),
                ('rootAuthorizedMeshOnly',True),('rootAuthorizedFluidPilot',True),('processorCount',1),('dtS',.0001),('settingsDiagnosticV2SourceReadiness',{}),('settingsDiagnosticSourceReadiness',{})):
            with self.subTest(key=key):
                a,bound,docs=self.fixture();a[key]=value
                with self.assertRaises(ValueError):self.check(a,bound,docs)
    def test_prior_diag_failure_cannot_be_relabelled_success_or_replay(self):
        for key in ('actualOwnerSuccess','recordedNumericsReplayExecuted','settingsGateBypassed','refinedQualificationClaimed'):
            a,bound,docs=self.fixture();docs[str(d.PRIOR_FAILURE)][key]=True
            with self.subTest(key=key),self.assertRaises(ValueError):self.check(a,bound,docs)


if __name__=='__main__':unittest.main(verbosity=2)
