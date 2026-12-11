"""Blocked-native CPU/Temp fault tests; original full scientific AST is exercised."""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import ast,copy,csv,io,json,os,sys,tempfile,unittest
import fresh_capture as f
import freshness_fluid_runner as driver
sys.path.insert(0,str(f.pc8.HERE))
from test_routes_v8 import SavedCaptureFixture


class ScientificIdentity(unittest.TestCase):
    def test_only_explicit_freshness_ast_nodes_differ_from_frozen_capture(self):
        _,changes,node=f.build_capture_geometry();self.assertEqual(set(changes.values()),{1})
        original=next(n for n in ast.parse(Path(f.producer8.r.__file__).read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='capture_geometry')
        result=copy.deepcopy(node);result.body=[n for n in result.body if not (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='_v9_guard' for t in n.targets))]
        result.body=result.body[:-1]+result.body[-1].body
        class Reverse(ast.NodeTransformer):
            def visit_Expr(self,n):
                if isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute) and isinstance(n.value.func.value,ast.Name) and n.value.func.value.id=='_v9_guard':
                    if n.value.func.attr=='hold_fresh':return ast.parse('assert source.is_file() and source.stat().st_ino != old_ids[source.name]').body[0]
                    return None
                return self.generic_visit(n)
            def visit_Call(self,n):
                n.keywords=[k for k in n.keywords if k.arg not in ('identityComparisonScope','historicalPreMoveIDsRecordedButNotCompared','heldCurrentObjectFreshnessProof')]
                return self.generic_visit(n)
        result=Reverse().visit(result)
        self.assertEqual(ast.dump(result,include_attributes=False),ast.dump(original,include_attributes=False))
    def test_private_runner_only_capture_changes_and_execute_fluid_code_is_exact(self):
        original=f.producer8.r;before=dict(vars(original));private=f.private_runner()
        self.assertIsNot(private,original)
        for key,value in before.items():
            if key not in ('__name__','capture_geometry'):self.assertIs(vars(private)[key],value)
        self.assertEqual(vars(original),before);fn=f.execute_fluid_function(private);body=f.producer8.original.execute_fluid
        self.assertIs(fn.__code__,body.__code__);self.assertIs(fn.__defaults__,body.__defaults__);self.assertIs(fn.__closure__,body.__closure__)
        self.assertEqual({k for k,v in body.__globals__.items() if fn.__globals__.get(k) is not v},{'r'})
    def test_prior50767_and_four_misses_are_not_admitted_as_control(self):
        result=f.validate_prior_failure();self.assertEqual(result['actualRetainedToolSession'],50767);self.assertFalse(result['completeFluidResult'])
    def test_inherited_v8_preparation_admission_is_exact_code_with_new_schema_route(self):
        class Stop(Exception):pass
        with patch.object(f,'pre_admission',side_effect=Stop('V9 all-guard dispatch')) as called:
            with self.assertRaisesRegex(Stop,'V9 all-guard'):driver.admission({'TEST_ONLY':True})
        called.assert_called_once_with({'TEST_ONLY':True},driver.__file__,driver.SCHEMA)
        self.assertEqual(driver.inherited_admission()[1],{'schema':1,'prime':1})
    def test_extra_v9_flags_and_source_provenance_precede_all_unchanged_v8_guards(self):
        bound=lambda path:dict(path=str(path))
        a=dict(captureFreshnessIndependentReview={'path':'TEST_REVIEW'},captureCompilerOrMesherExecutedNow=False)
        for key,path in (('captureFreshnessSourceReadiness',f.READY),('priorV8FluidFreshnessFailure',f.FAILURE),('priorV8FailedFluidOwner',f.FAILED_OWNER),
                ('priorV8PartialFluidHistory',f.PARTIAL_HISTORY),('actualV8FreshnessDiagnosis',f.DIAGNOSIS),('independentV8FreshnessFailureAssessment',f.ASSESSMENT)):a[key]=bound(path)
        flags=('reuseQualifiedV8PreparationOnly','historicalPreMoveIDsNotStableObjectIDs','heldReadOnlyObjectIdentityRequired',
            'all32CapturePathsAbsentBeforeUDFRequired','fullOriginalGeometryAndResidualGatesRetained','failedFourStepsAreNotNumericalControl')
        for key in flags:a[key]=True
        review=dict(schema='q7-held-file-freshness-source-review-v9',passed=True,sourceReadiness=bound(f.READY),engineLaunched=False)
        with patch.object(f,'verify_ready'),patch.object(f,'binding',side_effect=bound),patch.object(f,'verified',return_value=review), \
                patch.object(f.pc8,'pre_admission',return_value='ALL_PRIOR_GUARDS') as guard:
            self.assertEqual(f.pre_admission(a,'TEST_DRIVER','TEST_SCHEMA'),'ALL_PRIOR_GUARDS');guard.assert_called_once_with(a,'TEST_DRIVER','TEST_SCHEMA')
            for key in flags:
                bad=copy.deepcopy(a);bad[key]=False
                with self.assertRaises(ValueError):f.pre_admission(bad,'TEST_DRIVER','TEST_SCHEMA')
            bad=copy.deepcopy(a);bad['captureCompilerOrMesherExecutedNow']=True
            with self.assertRaises(ValueError):f.pre_admission(bad,'TEST_DRIVER','TEST_SCHEMA')


class MockBackend:
    """Current post-rename file identities, scoped to one Temp fixture only."""
    def __init__(self,env):self.env=env;self.open_count=0;self.close_count=0;self.handles={};self.info_calls=0;self.close_attempts=[]
    def open(self,path):
        if self.env.fault=='open' and self.open_count==4:raise OSError('TEST_ONLY open failure')
        self.open_count+=1;self.handles[self.open_count]=Path(path);return self.open_count
    def info(self,handle):
        self.info_calls+=1
        if self.env.fault=='info' and self.info_calls==3:raise OSError('TEST_ONLY info failure')
        path=self.handles[handle];s=path.stat()
        result=dict(volumeSerial=int(s.st_dev),fileIndex=int(s.st_ino),fileSystem='exFAT',finalPath=str(path.resolve()),size=s.st_size,lastWriteNs=s.st_mtime_ns,
            creationNs=s.st_ctime_ns,attributes=s.st_file_attributes,links=1,desiredAccess='GENERIC_READ',shareMode='FILE_SHARE_READ_ONLY',creationDisposition='OPEN_EXISTING')
        if self.env.fault=='path':result['finalPath']=str(path.with_name('TEST_ONLY_WRONG_PATH'))
        if self.env.fault=='zero':result['fileIndex']=0
        if self.env.fault=='volume':result['volumeSerial']+=1
        if self.env.fault=='ReFS':result['fileSystem']='ReFS'
        if self.env.fault=='attributes' and self.info_calls>20:result['attributes']^=1
        return result
    def close(self,handle):
        self.close_attempts.append(handle)
        if self.env.fault=='close' and handle==64:raise OSError('TEST_ONLY close failure')
        self.handles.pop(handle);self.close_count+=1


class CaptureFixture:
    def __init__(self,folder,fault=None):
        self.data=SavedCaptureFixture(folder);self.data.o.runtime=self.data.o.runtime.resolve();self.data.o.out=self.data.o.out.resolve()
        self.fault=fault;self.phase=False;self.backend=MockBackend(self);self.real_stat=Path.stat
        self.names=[f'baffle_capture_{kind}_rank_{rank}.csv' for rank in range(16) for kind in ('nodes','complete')]
        self.index={name:i for i,name in enumerate(self.names)};self.data.populate()
        self.data.o.session.execute_tui=self.execute
    def stat(self,path,*args,**kwargs):
        original=self.real_stat(path,*args,**kwargs);name=Path(path).name
        if name not in self.index:return original
        index=self.index[name];parts=Path(path).parts
        if 'preexisting_runtime_captures' in parts:identity=1000+index
        elif Path(path).parent==self.data.o.runtime:
            identity=(100+index if index in (3,10) else 2000+index) if self.phase else 100+index
            if self.phase and self.fault=='alias' and index==3:identity=1000
            if self.phase and self.fault=='duplicate' and index==1:identity=2000
        else:return original
        values={key:getattr(original,key) for key in dir(original) if key.startswith('st_')};values['st_ino']=identity
        return NS(**values)
    def execute(self,command):
        if self.fault=='TUI':raise RuntimeError('TEST_ONLY exact UDF failure')
        self.phase=True;self.data.populate()
        if self.fault=='stale':
            for name in self.names:os.utime(self.data.o.runtime/name,ns=(1,1))
        if self.fault=='hash':
            target=self.data.o.out/'TEST_geometry/preexisting_runtime_captures'/self.names[0];s=self.real_stat(target)
            raw=target.read_bytes();target.write_bytes(b'X'+raw[1:]);os.utime(target,ns=(s.st_atime_ns,s.st_mtime_ns))
        if self.fault=='geometry':
            key=next(iter(self.data.fresh_bindings));path=self.data.o.runtime/f'baffle_capture_nodes_rank_{key[0]}.csv'
            with path.open(encoding='utf-8-sig',newline='') as stream:values=list(csv.DictReader(stream));header=list(values[0])
            for row in values:
                if int(row['side'])==key[1] and int(row['node_id'])==key[2]:row['x_m']=str(float(row['x_m'])+1e-8)
            with path.open('w',encoding='ascii',newline='') as stream:writer=csv.DictWriter(stream,fieldnames=header);writer.writeheader();writer.writerows(values)
    def run(self):
        function=f.build_capture_geometry()[0];profile=self.data.profile;np=f.pc8.original_runtime.np
        positions=np.load(profile['recordedPositions']['path'],mmap_mode='r');times=np.load(profile['recordedTimes']['path'],mmap_mode='r')
        if self.fault=='copy':function.__globals__['shutil']=NS(copy2=lambda *arg:(_ for _ in ()).throw(OSError('TEST_ONLY copy failure')))
        actual_binding=f.binding
        with patch.object(Path,'stat',new=lambda path,*args,**kwargs:self.stat(path,*args,**kwargs)), \
                patch.object(f.CaptureGuard,'backend_factory',new=lambda guard:self.backend), \
                patch.object(f,'binding',side_effect=lambda path:{'path':str(path),'TEST_ONLY':True} if Path(path)==f.READY else actual_binding(path)):
            return function(self.data.o,self.data.mods['smoke'],np,positions,times,0,self.data.fresh_bindings,self.data.fresh_members,self.data.fresh_routes,'TEST_geometry')


class FreshnessAndCleanup(unittest.TestCase):
    def test_actual_original_full_geometry_ast_accepts_new_objects_reusing_two_historical_pre_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture=CaptureFixture(Path(tmp));result=fixture.run();self.assertTrue(result['strict1e12PositionGatePassed']);self.assertLessEqual(result['maximumPositionErrorM'],1e-12)
            out=fixture.data.o.out/'TEST_geometry';preserved=f.read(out/'runtime_capture_preservation.json')
            self.assertEqual(sum(r['sourceFileIdentity']!=r['preservedFileIdentity'] for r in preserved),32)
            proof=f.read(out/'actual_held_current_object_freshness_proof.json');self.assertEqual(len(proof['freshHeldObjects']),32)
            historical={Path(row['sourceBeforeMove']['path']).name:row['sourceFileIdentity'] for row in preserved}
            self.assertEqual(sum(v['identity']['fileIndex']==historical[name] for name,v in proof['freshHeldObjects'].items()),2)
            self.assertTrue(proof['allFreshObjectsDisjointFromAllCurrentArchives']);self.assertEqual((fixture.backend.open_count,fixture.backend.close_count),(64,64))
            self.assertTrue(f.read(out/'actual_held_file_cleanup.json')['allAcquiredHandlesClosed'])
    def test_every_identity_query_open_copy_TUI_and_scientific_failure_closes_all_acquired_handles(self):
        for fault in ('open','info','path','zero','volume','ReFS','attributes','alias','duplicate','stale','hash','TUI','copy','geometry'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as tmp:
                fixture=CaptureFixture(Path(tmp),fault)
                with self.assertRaises((ValueError,OSError,RuntimeError,AssertionError)):fixture.run()
                self.assertEqual(fixture.backend.open_count,fixture.backend.close_count);self.assertEqual(fixture.backend.handles,{})
                out=fixture.data.o.out/'TEST_geometry';self.assertFalse((out/'actual_geometry_comparison.json').exists())
                self.assertTrue(f.read(out/'actual_held_file_cleanup.json')['allAcquiredHandlesClosed'])
    def test_close_failure_is_not_success_and_all_other_handles_still_receive_cleanup_attempts(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture=CaptureFixture(Path(tmp),'close')
            with self.assertRaises(OSError):fixture.run()
            self.assertEqual(len(fixture.backend.close_attempts),64);self.assertEqual(fixture.backend.close_count,63)
            cleanup=f.read(fixture.data.o.out/'TEST_geometry/actual_held_file_cleanup.json')
            self.assertFalse(cleanup['allAcquiredHandlesClosed']);self.assertTrue(cleanup['closeErrors'])
            fixture.backend.env.fault=None
            for handle in list(fixture.backend.handles):fixture.backend.close(handle)


if __name__=='__main__':unittest.main(verbosity=2)
