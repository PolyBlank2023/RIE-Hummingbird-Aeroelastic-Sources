"""CPU/file fixtures: actual original key/member/1e-12 capture gate is executed."""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import collections,copy,csv,json,sys,tempfile,types,unittest
import routes_recovery as p
import register_routes_recovery as registration
import routes_fluid_runner as fluid


class PrivateImports(unittest.TestCase):
    def tearDown(self):sys.modules.pop(p.PRIVATE_MODULE_NAME,None)
    def test_exact_v2_code_and_v7_capture_with_private_cached_builtins(self):
        original=sys.modules['refined_runtime'];fn=p.build_recipe(object(),object())
        self.assertIs(fn.__code__,p.legacy.run.__code__);self.assertIs(fn.__defaults__,p.legacy.run.__defaults__);self.assertIs(fn.__closure__,p.legacy.run.__closure__)
        self.assertIs(fn.__globals__['physical'].capture_baseline,p.v7.capture_baseline)
        self.assertIs(sys.modules['refined_runtime'],original);self.assertIs(fn.__globals__,sys.modules[p.PRIVATE_MODULE_NAME].__dict__)
        self.assertIs(fn.__builtins__,fn.__globals__['__builtins__']);self.assertIsNot(fn.__builtins__,p.legacy.run.__builtins__)
        imported=fn.__builtins__['__import__']('refined_runtime');self.assertIsNot(imported,original)
        self.assertIs(imported.preview,original.preview);self.assertIs(imported.unload_runtime_libraries,original.unload_runtime_libraries)
        self.assertIs(fn.__builtins__['__import__']('json'),json)
        self.assertIs(fn.__builtins__['__import__']('refined_runtime',fromlist=('TEST',)),original)
        helper=eval('sys.modules[__name__]',fn.__globals__);self.assertIs(helper,sys.modules[p.PRIVATE_MODULE_NAME])
    def test_only_three_private_runtime_function_overrides(self):
        module=p.private_runtime();changed={name for name,value in vars(p.original_runtime).items() if vars(module).get(name) is not value}
        self.assertEqual(changed,{'__name__','register16','restore_T0','save_T0'})
        self.assertIs(module.preview,p.original_runtime.preview)
    def test_actual_whole_v2_code_uses_private_runtime_import(self):
        seen=[]
        class Stop(Exception):pass
        def admit(a):seen.append('admission');raise Stop()
        sentinel=types.ModuleType('TEST_ONLY_PRIVATE_RUNTIME')
        with patch.object(p,'private_runtime',return_value=sentinel),patch.dict(p.legacy.run.__globals__,{'verify_ready':lambda:None}):fn=p.build_recipe(admit,object())
        with self.assertRaises(Stop):fn({'TEST_ONLY':True})
        self.assertEqual(seen,['admission']);self.assertIs(fn.__builtins__['__import__']('refined_runtime'),sentinel)


def rows(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


class SavedCaptureFixture:
    """The immutable observed V7 redistribution, copied only into a temp folder."""
    def __init__(self,folder):
        self.folder=folder;self.actual=p.Q/'runs/p_acd7bfa4a24a';self.current=self.actual/'actual_refined_preview_T0_geometry'
        self.profile=p.read(p.diag.r.PROFILE);self.trace=[];self.clock=0.;self.fault=None;self.count=0
        self.initial_bindings={};self.initial_members=collections.defaultdict(set);materials={}
        for rank in range(16):
            route=self.actual/'initial_new16_routes'
            for row in rows(route/f'node_bindings_parallel16_rank_{rank}.csv'):
                key=(rank,int(row['side']),int(row['node_id']));self.initial_bindings[key]=row
            for row in rows(route/f'node_thread_membership_parallel16_rank_{rank}.csv'):
                self.initial_members[(rank,int(row['side']),int(row['thread_id']))].add(int(row['node_id']))
            for row in rows(self.actual/'initial_new16_immutable_capture'/f'baffle_capture_nodes_rank_{rank}.csv'):
                key=(rank,int(row['side']),int(row['node_id']));xyz=tuple(float(row[k]) for k in ('x_m','y_m','z_m'))
                materials[(key[1],xyz)]=self.initial_bindings[key]
        self.fresh_bindings={};self.fresh_members=collections.defaultdict(set);self.fresh_routes={}
        for rank in range(16):
            for row in rows(self.current/f'baffle_capture_nodes_rank_{rank}.csv'):
                side=int(row['side']);node=int(row['node_id']);thread=int(row['thread_id']);xyz=tuple(float(row[k]) for k in ('x_m','y_m','z_m'))
                material=copy.deepcopy(materials[(side,xyz)]);material['node_id']=str(node);self.fresh_bindings[(rank,side,node)]=material
                self.fresh_members[(rank,side,thread)].add(node)
            for row in rows(self.current/f'baffle_capture_complete_rank_{rank}.csv'):
                self.fresh_routes[(rank,int(row['side']),int(row['thread_id']))]=(int(row['shadow_thread_id']),int(row['face_count']),int(row['node_occurrences']))
        out=folder/'TEST_ONLY_OUTPUT';runtime=folder/'TEST_ONLY_RUNTIME';out.mkdir();runtime.mkdir()
        session=NS(scheme=NS(eval=lambda expr:self.clock),settings=NS(solution=NS(run_calculation=NS(iterating=lambda:False))),execute_tui=self.capture)
        self.o=NS(out=out,runtime=runtime,p=self.profile,session=session,refinedPhysicalTemplate={'TEST_ONLY':True})
        self.o.record=lambda name,value:p.diag.r.save(out/(name+'_'+str(self.count)+'.json'),dict(TEST_ONLY=True,value=value))
        self.reader=NS(completed_time_steps=lambda s:0);self.mods={'settingsReader':self.reader,'smoke':NS(CAPTURE_SYMBOL='TEST_ONLY_CAPTURE',rows=rows)}
        self.runner=NS(**dict(vars(p.diag.r)))
        self.helper=NS(mesh_quality=self.quality)
        self.serial={'TEST_ONLY':True}
        self.original_manifest=out/'TEST_ONLY_OLD_MANIFEST.json';p.diag.r.save(self.original_manifest,{'TEST_ONLY':True})
        self.old=dict(context={'actualAllWallClassification':[]},manifest=p.binding(self.original_manifest),bindings=self.initial_bindings,members=self.initial_members,routes=self.fresh_routes)
    def populate(self):
        for rank in range(16):
            for stem in ('nodes','complete'):
                name=f'baffle_capture_{stem}_rank_{rank}.csv';(self.o.runtime/name).write_bytes((self.current/name).read_bytes())
    def capture(self,command):
        self.trace.append('original_geometry_capture_UDF_fixture');self.populate()
    def quality(self,o,label):
        self.trace.append('quality');p.diag.r.save(o.out/(label+'.json'),dict(TEST_ONLY=True,minimumQuality=.0106876,minimumVolumeM3=3.11245e-11))
    def register(self,o,r,helper,serial,label):
        self.trace.append('register:'+label);self.count+=1
        if self.count==1:return self.old
        self.populate();manifest=o.out/(label+'_TEST_ONLY_manifest.json');p.diag.r.save(manifest,dict(TEST_ONLY=True))
        return dict(context={'actualAllWallClassification':[]},manifest=p.binding(manifest),bindings=self.initial_bindings if self.fault=='stale' else self.fresh_bindings,
            members=self.initial_members if self.fault=='stale' else self.fresh_members,routes=self.fresh_routes)
    def save(self,o,r,mods,name):
        self.trace.append('save:'+name);pair=[]
        for ext in ('.cas.h5','.dat.h5'):
            path=o.runtime/(name+ext);path.write_text('TEST_ONLY_NOT_FLUENT_FIELDS',encoding='utf8');pair.append(p.binding(path))
        return pair
    def restore(self,o,r,mods,pair,serial,template,helper,label):
        self.trace.append('original_restore:'+label)
        value=copy.copy(self.old);value['manifest']=p.binding(self.original_manifest);return value
    def configure(self,o,r,mods,classification,template,*,initialize,label):
        self.trace.append('configureFalse');assert initialize is False
        if self.fault=='clock':self.clock=.0001
    def settings(self,o,r,reader,dt):
        self.trace.append('strict_settings');assert dt==.0001;return {'TEST_ONLY':True}


class PostSaveProof(unittest.TestCase):
    def exercise(self,folder,fault=None):
        fixture=SavedCaptureFixture(folder);fixture.fault=fault;runtime=p.private_runtime();realbinding=p.binding
        patches=[patch.object(p.original_runtime,'register16',autospec=True,side_effect=fixture.register),
            patch.object(p.original_runtime,'save_T0',autospec=True,side_effect=fixture.save),
            patch.object(p.original_runtime,'restore_T0',autospec=True,side_effect=fixture.restore),
            patch.object(p.legacy.physical,'configure',autospec=True,side_effect=fixture.configure),
            patch.object(p.legacy.physical,'settings_match',autospec=True,side_effect=fixture.settings),
            patch.object(p,'binding',side_effect=lambda path:{'TEST_ONLY':True,'path':str(path)} if Path(path)==p.READY else realbinding(path))]
        for item in patches:item.start()
        return fixture,runtime,patches
    def stop(self,patches):
        for item in reversed(patches):item.stop()
    def test_full_observed_redistribution_refresh_passes_actual_original_geometry_gate_after_save(self):
        with tempfile.TemporaryDirectory() as temp:
            f,rt,patches=self.exercise(Path(temp))
            try:
                registration=rt.register16(f.o,f.runner,f.helper,f.serial,'initial');old_binding=registration['manifest']
                pair=rt.save_T0(f.o,f.runner,f.mods,'own_T0')
                self.assertIs(registration,f.old);self.assertNotEqual(registration['manifest'],old_binding)
                self.assertEqual(len(registration['bindings']),2882);self.assertTrue(f.original_manifest.is_file())
                proof=p.read(f.o.out/'own_T0_actual_post_save_routes_receipt.json');self.assertEqual(proof['actualTrueT0Pair'],pair)
                self.assertEqual(proof['priorRegistration'],old_binding);self.assertTrue(proof['originalKeyMembershipAnd1e12GatePassed'])
                self.assertTrue(proof['actualFinalFreshGeometry']['strict1e12PositionGatePassed']);self.assertLessEqual(proof['actualFinalFreshGeometry']['maximumPositionErrorM'],1e-12)
                self.assertEqual(len(proof['actualFinalFreshGeometry']['captures']),32);self.assertEqual(len(f.fresh_routes),64)
                self.assertLess(f.trace.index('save:own_T0'),f.trace.index('register:own_T0_post_save_routes'))
                self.assertLess(f.trace.index('configureFalse'),f.trace.index('original_geometry_capture_UDF_fixture'))
            finally:self.stop(patches)
    def test_same_real_original_capture_gate_rejects_stale_registration_and_does_not_update_owned_dict(self):
        with tempfile.TemporaryDirectory() as temp:
            f,rt,patches=self.exercise(Path(temp),'stale')
            try:
                registration=rt.register16(f.o,f.runner,f.helper,f.serial,'initial');prior=registration['manifest']
                with self.assertRaises(AssertionError):rt.save_T0(f.o,f.runner,f.mods,'bad_T0')
                self.assertEqual(registration['manifest'],prior);self.assertFalse((f.o.out/'bad_T0_actual_post_save_routes_receipt.json').exists())
                self.assertTrue((f.o.out/'bad_T0_post_save_routes_final_T0_geometry/fresh_capture_file_identity.json').exists())
            finally:self.stop(patches)
    def test_nonzero_clock_after_configure_refused_before_geometry_or_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            f,rt,patches=self.exercise(Path(temp),'clock')
            try:
                rt.register16(f.o,f.runner,f.helper,f.serial,'initial')
                with self.assertRaises(ValueError):rt.save_T0(f.o,f.runner,f.mods,'bad_clock')
                self.assertNotIn('original_geometry_capture_UDF_fixture',f.trace);self.assertFalse((f.o.out/'bad_clock_actual_post_save_routes_receipt.json').exists())
            finally:self.stop(patches)
    def test_final_restore_context_then_final_save_gets_new_independent_proof(self):
        with tempfile.TemporaryDirectory() as temp:
            f,rt,patches=self.exercise(Path(temp))
            try:
                initial=rt.register16(f.o,f.runner,f.helper,f.serial,'initial');pair=rt.save_T0(f.o,f.runner,f.mods,'own_T0');initial_binding=initial['manifest']
                final=rt.restore_T0(f.o,f.runner,f.mods,pair,f.serial,f.o.refinedPhysicalTemplate,f.helper,'after_preview')
                rt.save_T0(f.o,f.runner,f.mods,'prepared_T0')
                self.assertEqual(initial['manifest'],initial_binding);self.assertNotEqual(final['manifest'],initial_binding)
                self.assertTrue((f.o.out/'prepared_T0_actual_post_save_routes_receipt.json').exists());self.assertIn('original_restore:after_preview',f.trace)
            finally:self.stop(patches)
    def test_save_without_owned_context_rejects_before_any_save(self):
        with tempfile.TemporaryDirectory() as temp:
            f,rt,patches=self.exercise(Path(temp))
            try:
                with self.assertRaises(ValueError):rt.save_T0(f.o,f.runner,f.mods,'unowned')
                self.assertFalse(any(x.startswith('save:') for x in f.trace))
            finally:self.stop(patches)


class Provenance(unittest.TestCase):
    def test_prior_failed_v7_and_successful_serial_are_not_relabelled(self):p.validate_failure()
    def test_fluid_consumer_uses_private_runtime_and_exact_original_fluid_body(self):
        self.assertIsNot(fluid.runtime,p.original_runtime);self.assertIs(fluid.runtime.preview,p.original_runtime.preview)
        self.assertIs(fluid.original.execute_fluid,__import__('refined_fluid_runner').execute_fluid)
        self.assertEqual(fluid.inherited_admission()[1],{'schema':1,'prime':1})
    def test_old_v7_wrapper_cannot_be_admitted_as_v8(self):
        with patch.object(p,'pre_admission'),patch.object(p,'verified',return_value={'schema':'actual-baseline-replay-recovery-independent-Fluent-preparation-v7'}):
            with self.assertRaises(ValueError):fluid.admission({'postInitializationRoutesPreparationReceipt':{'TEST_ONLY':True}})
    def test_all_prior_v7_guards_are_called_with_new_source_identity(self):
        bound=lambda path:{'path':str(path)};a=dict(postInitializationRoutesIndependentReview={'path':'TEST_REVIEW'},postInitializationRouteRefreshRequired=True,
            originalKeyMembershipAnd1e12GatesRetained=True,refreshRoutesAfterEveryT0Save=True)
        for key,path in (('postInitializationRoutesSourceReadiness',p.READY),('priorV7MembershipFailure',p.FAILURE),('priorV7SerialOwner',p.SERIAL_OWNER),
                ('priorV7ParallelOwner',p.PARALLEL_OWNER),('actualV7MembershipDiagnosis',p.DIAGNOSIS),('independentV7MembershipFailureAssessment',p.ASSESSMENT)):a[key]=bound(path)
        review=dict(schema='q7-post-initialization-routes-source-review-v8',passed=True,sourceReadiness=bound(p.READY),engineLaunched=False)
        with patch.object(p,'verify_ready'),patch.object(p,'binding',side_effect=bound),patch.object(p,'verified',return_value=review),patch.object(p.v7,'pre_admission',return_value='ALL_PRIOR_GUARDS') as gate:
            self.assertEqual(p.pre_admission(a,'DRIVER','SCHEMA'),'ALL_PRIOR_GUARDS');gate.assert_called_once_with(a,'DRIVER','SCHEMA')
            for key in ('postInitializationRouteRefreshRequired','originalKeyMembershipAnd1e12GatesRetained','refreshRoutesAfterEveryT0Save'):
                bad=copy.deepcopy(a);bad[key]=False
                with self.assertRaises(ValueError):p.pre_admission(bad,'DRIVER','SCHEMA')


if __name__=='__main__':unittest.main(verbosity=2)
