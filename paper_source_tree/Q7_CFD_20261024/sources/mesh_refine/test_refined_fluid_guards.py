"""Pure source/fixture checks; never an engine, flow result or admission."""
from pathlib import Path
import ast,copy,json,math,sys,tempfile,unittest
from unittest.mock import patch
sys.dont_write_bytecode=True
from refined_geometry import HERE,binding
import refined_physical as physical
sys.path.insert(0,str(HERE.parent))
import runner
import refined_fluid_runner as fluid

class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference=json.loads(runner.PROFILE.read_text())['referenceSettings']
        cls.save={cls.reference['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']}
        cls.zones=[dict(name=n,side=s) for s,n in [(0,'left-new'),(0,'left-new-shadow'),(1,'right-new'),(1,'right-new-shadow'),('outer','new_outer')]]
    def test_actual_semantic_name_map(self):
        m=physical.name_map(self.reference,self.zones,'new_fluid')
        self.assertEqual(m['wall'],'left-new');self.assertEqual(m['wall.1'],'right-new')
        self.assertEqual(m['wall.outer_farfield_geometry'],'new_outer')
    def test_missing_side_reject(self):
        with self.assertRaises(ValueError):physical.name_map(self.reference,self.zones[:-1],'new_fluid')
    def test_alias_name_reject(self):
        zones=copy.deepcopy(self.zones);zones[-1]['name']='left-new'
        with self.assertRaises(ValueError):physical.name_map(self.reference,zones,'new_fluid')
    def test_missing_shadow_reject(self):
        zones=copy.deepcopy(self.zones);zones[1]['name']='left-new-two'
        with self.assertRaises(ValueError):physical.name_map(self.reference,zones,'new_fluid')
    def test_only_internal_dynamic_key_equivalence(self):
        x=copy.deepcopy(self.reference);z=x['dynamicMesh']['dynamic_zones'];row=z.pop('dynamic-zone-1');row['name']='dynamic-zone-91';z['dynamic-zone-91']=row
        self.assertEqual(physical.canonical_settings(x,self.save),physical.canonical_settings(self.reference,self.save))
    def test_wrong_physical_load_model_not_normalized(self):
        x=copy.deepcopy(self.reference);x['models']['viscous']['model']='inviscid'
        self.assertNotEqual(physical.canonical_settings(x,self.save),physical.canonical_settings(self.reference,self.save))
    def test_wrong_air_not_normalized(self):
        x=copy.deepcopy(self.reference);x['air']['viscosity']['value']*=2
        self.assertNotEqual(physical.canonical_settings(x,self.save),physical.canonical_settings(self.reference,self.save))
    def test_unknown_save_metadata_reject(self):
        x=copy.deepcopy(self.reference);x['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']='not-known.txt'
        with self.assertRaises(ValueError):physical.canonical_settings(x,self.save)
    def test_active_metadata_is_physics_reject(self):
        x=copy.deepcopy(self.reference);x['dynamicMesh']['options']['in_cylinder']['enabled']=True
        with self.assertRaises(ValueError):physical.canonical_settings(x,self.save)
    def test_dynamic_zone_alias_reject(self):
        x=copy.deepcopy(self.reference);x['dynamicMesh']['dynamic_zones']['dynamic-zone-2']['zone']='wall.1'
        with self.assertRaises(ValueError):physical.canonical_settings(x,self.save)

class BaselineFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.rows=[dict(step=i,timeS=i*.0001,signedLoads={k:{wing:[[0.,0.,0.]]*3 for wing in ('left','right','pair')} for k in ('forces','moments')}) for i in range(101)]
        for row in self.rows[1:]:row.update(actualResidual=dict(lastResidualsFinite=True),minimumVolumeM3=1e-12,minimumQuality=.02,strictResidualAndMarkerPassed=row['step']!=28)
        self.owner=dict(normalNativeClosurePassed=True,success=True,processorCount=16,actualLauncherExitCode=0,actualRetainedPopenWaitReturned=True,ownershipReleased=True,output=str(self.root))
        self.end=dict(schema='actual-q7-baseline100us600inner-result-v1',requestedSteps=100,completedSteps=100,maxInnerIterations=600,actualEndS=.01,source=binding(runner.__file__),strictPassedSteps=99,strictPassedStepIds=[i for i in range(1,101) if i!=28])
    def tearDown(self):self.temp.cleanup()
    def admission(self):
        history=self.root/'history.jsonl';history.write_text(''.join(json.dumps(row)+'\n' for row in self.rows))
        self.end['history']=binding(history)
        for name,value in [('owner.json',self.owner),('end.json',self.end)]: (self.root/name).write_text(json.dumps(value))
        return dict(closedBaselineOwner=binding(self.root/'owner.json'),closedBaselineEnd=binding(self.root/'end.json'),boundedDiagnosticDespiteResidualMisses=True)
    def test_finite99_is_diagnostic_not_pass(self):
        proof=physical.closed_baseline(self.admission());self.assertEqual(proof['residualMissSteps'],[28]);self.assertFalse(proof['baselineStrictPass']);self.assertFalse(proof['fullCycleAdmitted'])
    def test_missing_retained_wait_reject(self):
        self.owner['actualRetainedPopenWaitReturned']=False
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_nonzero_owner_exit_reject(self):
        self.owner['actualLauncherExitCode']=1
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_live_owner_reject(self):
        self.owner['ownershipReleased']=False
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_prefix_reject(self):
        self.rows.pop()
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_quality_reject(self):
        self.rows[28]['minimumQuality']=.009
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_nonfinite_residual_reject(self):
        self.rows[28]['actualResidual']['lastResidualsFinite']=False
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_nonfinite_signed_moment_reject(self):
        self.rows[7]['signedLoads']['moments']['left'][0][0]=float('inf')
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_wrong_clock_reject(self):
        self.rows[99]['timeS']=.1
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_misreported_strict_count_reject(self):
        self.end['strictPassedSteps']=100
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())
    def test_missing_diagnostic_authorization_reject(self):
        a=self.admission();a.pop('boundedDiagnosticDespiteResidualMisses')
        with self.assertRaises(ValueError):physical.closed_baseline(a)
    def test_changed_history_binding_reject(self):
        a=self.admission();(self.root/'history.jsonl').write_text('[]')
        with self.assertRaises(ValueError):physical.closed_baseline(a)
    def test_wrong_source_reject(self):
        self.end['source']=dict(path='wrong',bytes=0,sha256='wrong')
        with self.assertRaises(ValueError):physical.closed_baseline(self.admission())

class FluidSourceTests(unittest.TestCase):
    def test_empty_admission_rejects(self):
        with self.assertRaises(ValueError):fluid.admission({})
    def test_checked_routes_reject_old_shape(self):
        with patch.object(fluid,'verified',return_value=dict(schema='rank-local-sixteen-node-baffle-routes-v1')):
            with self.assertRaises(ValueError):fluid.checked_routes({})
    def test_closed_owner_needs_actual_exit(self):
        with patch.object(fluid,'verified',return_value=dict(normalNativeClosurePassed=True,actualLauncherExitCode=1)):
            with self.assertRaises(ValueError):fluid.closed_owner({},16)
    def test_unlaunched_no_imported_engine(self):
        self.assertFalse(any(n.startswith('ansys.') for n in sys.modules))
    def test_flow_is_separate_from_preparation(self):
        for name in ('run_refined_registration.py','refined_runtime.py','refined_physical.py'):
            self.assertNotIn('dual_time_iterate',(HERE/name).read_text())
    def test_prepare_restore_precedes_actual_fluid(self):
        tree=ast.parse(Path(fluid.__file__).read_text());main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        calls=[(n.lineno,ast.unparse(n.func)) for n in ast.walk(main) if isinstance(n,ast.Call)]
        flow=next(n for n,name in calls if name=='execute_fluid')
        restore=[n for n,name in calls if name=='runtime.restore_T0'];preview=next(n for n,name in calls if name=='runtime.preview')
        self.assertEqual(len(restore),2);self.assertLess(min(restore),preview);self.assertLess(preview,max(restore));self.assertLess(max(restore),flow)
    def test_constant_100us_600_and_recorded_both_signed_loads(self):
        tree=ast.parse(Path(fluid.__file__).read_text());solve=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and ast.unparse(n.func).endswith('.dual_time_iterate'))
        self.assertEqual({x.arg:ast.literal_eval(x.value) for x in solve.keywords},{'time_step_count':1,'max_iter_per_step':600})
        source=Path(fluid.__file__).read_text();self.assertIn("('forces','moments')",source);self.assertIn("('x','y','z')",source)
    def test_no_kill_or_old_registration_invocation(self):
        source=Path(fluid.__file__).read_text()+ (HERE/'refined_runtime.py').read_text()
        self.assertNotIn('taskkill',source);self.assertNotIn("mods['registration']",source);self.assertNotIn("mods['physical']",source)

if __name__=='__main__':unittest.main(verbosity=2)
