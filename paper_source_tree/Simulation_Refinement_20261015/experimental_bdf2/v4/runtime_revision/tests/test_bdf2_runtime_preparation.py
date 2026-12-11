"""Cache, clock, constructor, strict-guard and manifest tests. No native engine imports."""
from copy import deepcopy
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from typing import cast
import unittest
from unittest.mock import patch

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
V3=ROOT.parent
EXP=ROOT/'01_sources/donor_native/experiments/ptera_mujoco'
PTERA=EXP/'upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py'
PORT=ROOT/'02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native'
BASE=Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156')
FROZEN=BASE/'01_sources/donor_native/experiments/ptera_mujoco'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);sys.modules[name]=result;spec.loader.exec_module(result)
    return result

bounded=module('preparation_bdf2_bounded',EXP/'native_bounded_transport_runtime_20261003.py')
launcher=module('preparation_bdf2_launcher',ROOT/'scripts/run_bdf2_case.py')
tree=ast.parse(PTERA.read_text(encoding='utf-8'))
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='UnsteadyRingVortexLatticeMethodSolver')
methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
helper_names={n for n in methods if n.startswith('_bdf2') or n.startswith('_record_bdf2') or n.startswith('_capture_bdf2') or n.startswith('experimental_')}
helper_names.add('_calculate_current_movement_velocities')
slot_node=next(n for n in cls.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='__slots__' for t in n.targets))
mock_class=ast.ClassDef(name='RealSlottedDerivativeMethods',bases=[],keywords=[],decorator_list=[],
                       body=[deepcopy(slot_node)]+[deepcopy(methods[n]) for n in sorted(helper_names)])
namespace={'np':np,'cast':cast,'_EXPERIMENTAL_TEMPORAL_BRANCH_ID':'experimental-causal-bdf2-local-aero-derivatives-runtime-v3',
           '_EXPERIMENTAL_BASE_SOURCE_SHA256':'42365bc443b6aece174987b0354473297001639ea4b737ea2470a8fd623659db'}
exec(compile(ast.fix_missing_locations(ast.Module(body=[mock_class],type_ignores=[])),str(PTERA),'exec'),namespace)
Mock=namespace['RealSlottedDerivativeMethods']
locations={'collocation':'stackCpp_GP1_CgP1','right':'stackCblvpr_GP1_CgP1','front':'stackCblvpf_GP1_CgP1','left':'stackCblvpl_GP1_CgP1','back':'stackCblvpb_GP1_CgP1'}

def initial_mock():
    m=Mock();m.num_panels=2;m.delta_time=.00125;m._current_step=0;m._force_method='joukowski'
    m._bdf2_point_history={};m._bdf2_last_capture_step=-1
    m._bdf2_derivative_uses={'step':-1,'movement':{},'gamma':None};m._bdf2_native_force_parts=None
    m._last_bound_vortex_strengths=np.zeros(2);m._second_last_bound_vortex_strengths=np.zeros(2)
    return m

def position(step,index,h):
    t=step*h
    base=np.arange(6,dtype=float).reshape(2,3)/10+index
    return base+(.2+index/10)*t+(1+index/5)*t*t

def compile_class(path,name,namespace):
    node=next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,ast.ClassDef) and n.name==name)
    module_node=ast.Module(body=[ast.ImportFrom(module='__future__',names=[ast.alias(name='annotations')],level=0),deepcopy(node)],type_ignores=[])
    exec(compile(ast.fix_missing_locations(module_node),str(path),'exec'),namespace)
    return namespace[name]

class RuntimePreparation(unittest.TestCase):
    def test_real_file_copy_no_links_and_frozen_original_hashes(self):
        manifest=load(ROOT/'01_sources/donor_native/snapshot_manifest.json')
        for row in manifest['rows']:
            p=ROOT/'01_sources/donor_native'/row['path']
            self.assertFalse(p.is_symlink());self.assertEqual(sha(p),row['sha256'])
            self.assertEqual(p.stat().st_nlink,1)
            if 'frozenSourcePath' in row:self.assertEqual(sha(row['frozenSourcePath']),row['frozenSourceSha256'])

    def test_point_and_actual_derivative_cache_twelve_native_clocks(self):
        m=initial_mock()
        previous_gamma=np.zeros(2);second_gamma=np.zeros(2)
        for step in range(12):
            m._current_step=step;t=step*m.delta_time
            for index,(name,attr) in enumerate(locations.items()):setattr(m,attr,position(step,index,m.delta_time))
            for index,(name,attr) in enumerate(locations.items()):
                current=getattr(m,attr);last=position(step-1,index,m.delta_time)
                older=m._bdf2_previous_movement_points(name)
                result=m._calculate_current_movement_velocities(current,last,older)
                if step==0:expected=np.zeros_like(current)
                elif step==1:expected=-(current-last)/m.delta_time
                else:expected=np.full_like(current,-((.2+index/10)+2*(1+index/5)*t))
                np.testing.assert_allclose(result,expected,rtol=0,atol=2e-12)
            current_gamma=np.array([1+t+2*t*t,-.4+.3*t-3*t*t])
            m._current_bound_vortex_strengths=current_gamma
            numerator=m._bdf2_gamma_difference()
            expected=(current_gamma-previous_gamma) if step<2 else (3*current_gamma-4*previous_gamma+second_gamma)/2
            np.testing.assert_array_equal(numerator,expected)
            m._capture_bdf2_current_points()
            diag=m.experimental_temporal_diagnostics()
            self.assertEqual(diag['step'],step);self.assertEqual(diag['pointCacheLastCaptureStep'],step)
            self.assertLessEqual(len(m._bdf2_point_history),2)
            self.assertFalse(diag['fullCoupledSecondOrderQualified'])
            self.assertEqual(diag['movementVelocityStencil'],'zero-start' if step==0 else 'backward1-starter' if step==1 else 'causal-BDF2')
            for name,attr in locations.items():
                original=getattr(m,attr);copy=m._bdf2_point_history[step][name]
                self.assertFalse(np.shares_memory(original,copy));self.assertFalse(copy.flags.writeable)
                expected_copy=copy.copy();original[:]+=10
                np.testing.assert_array_equal(copy,expected_copy)
            # The serializer consumed saved actual returns, not a post-capture derivative query.
            if step>=2:
                with self.assertRaisesRegex(ValueError,'clock mismatch'):m._bdf2_previous_movement_points('collocation')
            second_gamma=previous_gamma.copy();previous_gamma=current_gamma.copy()
            m._second_last_bound_vortex_strengths=second_gamma;m._last_bound_vortex_strengths=previous_gamma

    def test_missing_older_cache_and_capture_clock_rejected(self):
        m=initial_mock();m._current_step=2;m._bdf2_last_capture_step=1
        with self.assertRaisesRegex(ValueError,'n-2'):m._bdf2_previous_movement_points('front')
        m._current_step=3
        with self.assertRaisesRegex(ValueError,'skipped, repeated or rewound'):m._capture_bdf2_current_points()
        m._current_step=0
        with self.assertRaisesRegex(ValueError,'recorder'):m.experimental_temporal_diagnostics()

    def test_actual_contribution_copies_are_independent_and_clock_guarded(self):
        m=initial_mock();m._current_step=3
        parts=[np.arange(6,dtype=float).reshape(2,3)+i for i in range(5)]
        moments=[p*.03-i*.01 for i,p in enumerate(parts)]
        f=parts[0]+parts[1]+parts[2]+parts[3]+parts[4]
        moment=moments[0]+moments[1]+moments[2]+moments[3]+moments[4]
        m._capture_bdf2_native_force_parts(parts,moments,f,moment)
        record=m.experimental_native_force_diagnostics()
        self.assertEqual(record['step'],3)
        for p in parts+moments:p[:]+=300
        np.testing.assert_array_equal(record['nativeTotalForcesGP1N'],f)
        for p in m._bdf2_native_force_parts['forcesGP1N'].values():self.assertFalse(p.flags.writeable)
        with self.assertRaisesRegex(ValueError,'repeated or rewound'):m._capture_bdf2_native_force_parts(parts,moments,f,moment)
        m._current_step=4
        with self.assertRaisesRegex(ValueError,'current actual'):m.experimental_native_force_diagnostics()

    def test_all_lazy_guard_classes_identical_and_wrap_rejects_nminus2(self):
        a=ast.parse((FROZEN/'native_bounded_transport_runtime_20261003.py').read_text(encoding='utf-8'))
        b=ast.parse((EXP/'native_bounded_transport_runtime_20261003.py').read_text(encoding='utf-8'))
        for name in ('HistoricalNativeRead','AdjacentNativeHistory','LazyNativeArrayHistory'):
            ca=next(n for n in a.body if isinstance(n,ast.ClassDef) and n.name==name)
            cb=next(n for n in b.body if isinstance(n,ast.ClassDef) and n.name==name)
            self.assertEqual(ast.dump(ca),ast.dump(cb))
        owner=SimpleNamespace(_current_step=0,num_steps=20)
        lazy=bounded.LazyNativeArrayHistory(owner,'mock',lambda step:np.full((2,3),float(step)))
        lazy[0]
        for step in range(12):
            owner._current_step=step
            for i in range(max(0,step-1),step+2):lazy[i]
            self.assertLessEqual(len(lazy._items),3)
            if step>=2:
                with self.assertRaises(bounded.HistoricalNativeRead):lazy[step-2]
        history=bounded.AdjacentNativeHistory(object(),20)
        for i in range(1,12):history.append(object())
        self.assertEqual(history.maximum_retained,3)
        with self.assertRaises(bounded.HistoricalNativeRead):history[0]

    def test_ten_lazy_allocation_expressions_preserved(self):
        old=bounded.transformed_constructor_ast((FROZEN/'upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py').read_text(encoding='utf-8'))
        new=bounded.transformed_constructor_ast(PTERA.read_text(encoding='utf-8'))
        find=lambda tree:[ast.dump(n) for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='_bounded_native_history']
        self.assertEqual(len(find(old)),10);self.assertEqual(find(old),find(new))

    def test_strict_private_hash_guard_and_method_inventory(self):
        bounded.verify_sources()
        self.assertEqual(bounded.PINNED['upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py'],sha(PTERA))
        inventory=set(bounded.NUMERICAL_METHOD_NAMES)
        self.assertTrue(helper_names-{'_calculate_current_movement_velocities'}<=inventory)
        source=(PORT/'backend.py').read_text(encoding='utf-8')
        self.assertNotIn('super(nominal,self)',source)
        self.assertNotIn('GeneralizedBoundedSession',source)
        for call in ('experimental_temporal_diagnostics()','experimental_native_force_diagnostics()'):
            self.assertIn(call,(EXP/'modern_external_finite_core_prescribed_transport.py').read_text(encoding='utf-8'))

    def test_execute_real_adapter_mro_guard_with_source_classes_and_mock_imports(self):
        # Compile actual class bodies while providing inert import namespaces.
        # No engine package, solver instance or native kernel is imported/run.
        common={'__name__':'source_mock','np':np,'cast':cast,
                '_core':SimpleNamespace(CoreUnsteadyProblem=object)}
        upstream_scope=dict(common)
        U=compile_class(PTERA,'UnsteadyRingVortexLatticeMethodSolver',upstream_scope)
        E=compile_class(EXP/'modern_external_bridge.py','_ExternalSolver',{**common,'UnsteadyRingVortexLatticeMethodSolver':U})
        S=compile_class(EXP/'modern_external_streaming.py','_StreamingSolver',{**common,'original':SimpleNamespace(_ExternalSolver=E)})
        F=compile_class(EXP/'modern_external_finite_material_core.py','_FiniteMaterialCoreSolver',{**common,'streaming':SimpleNamespace(_StreamingSolver=S)})
        T=compile_class(EXP/'modern_external_finite_core_prescribed_transport.py','_FiniteCorePrescribedTransportSolver',{**common,'finite':SimpleNamespace(_FiniteMaterialCoreSolver=F)})
        class Session:
            def __init__(self,**kwargs):self.dt=kwargs.get('dt_s',.001);self.wake_limit=kwargs.get('max_wake_rows',64);self.retain_snapshots=False
        upstream=SimpleNamespace(__file__=str(PTERA),UnsteadyRingVortexLatticeMethodSolver=U,**common)
        retained=SimpleNamespace(__file__=str(EXP/'modern_external_finite_core_prescribed_transport.py'),
            _FiniteCorePrescribedTransportSolver=T,ModernExternalPteraFiniteCorePrescribedTransportSession=Session,
            finite=SimpleNamespace(original=SimpleNamespace(_ExternalProblem=object,MeshFrame=object)),
            MeshFrame=object,provenance=lambda:{})
        imports={'modern_external_finite_core_prescribed_transport':retained,
                 'pterasoftware.unsteady_ring_vortex_lattice_method':upstream}
        sysmock={Path(name).stem:SimpleNamespace(__file__=str(EXP/name)) for name in bounded.PINNED if '/' not in name}
        sysmock['modern_external_finite_core_prescribed_transport']=retained
        with patch.dict(sys.modules,sysmock),patch.object(bounded.importlib,'import_module',side_effect=lambda name:imports[name]):
            adapter=bounded.load_adapter()
            self.assertEqual(set(adapter.numerical_method_identity),set(bounded.NUMERICAL_METHOD_NAMES))
            self.assertTrue(all(adapter.numerical_method_identity.values()))
            session=adapter.ModernExternalPteraStreamingSession(dt_s=.000125,max_wake_rows=640)
            self.assertEqual(session.dt,.000125)

    def test_real_copied_constructor_guard_nonnominal_and_invalid(self):
        adapter_tree=ast.parse((EXP/'native_bounded_transport_runtime_20261003.py').read_text(encoding='utf-8'))
        session=next(n for n in ast.walk(adapter_tree) if isinstance(n,ast.ClassDef) and n.name=='BoundedTransportSession')
        class Parent:
            def __init__(self,**kwargs):self.dt=kwargs['dt'];self.wake_limit=kwargs['rows'];self.retain_snapshots=kwargs.get('retain_snapshots',False)
        scope={'retained':SimpleNamespace(ModernExternalPteraFiniteCorePrescribedTransportSession=Parent),
               'session_globals':{'run':lambda *a:None},'np':np}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[deepcopy(session)],type_ignores=[])),'copied_constructor_guard','exec'),scope)
        C=scope['BoundedTransportSession']
        for dt,rows in ((.001,64),(.000125,640),(.00125,80)):
            obj=C(dt=dt,rows=rows);self.assertEqual(obj.dt,dt)
        for dt,rows in ((0.,64),(-.1,64),(float('nan'),64),(float('inf'),64),(.001,0),(.001,True),(.001,2.5)):
            with self.assertRaises(ValueError):C(dt=dt,rows=rows)
        with self.assertRaises(ValueError):C(dt=.001,rows=64,retain_snapshots=True)

    def test_native_held_quarters_geometry_and_worker_sources_preserved(self):
        for rel in ('v5_app/sharpy_worker.py','v5_app/load_transfer.py','v5_app/frames.py','v5_app/geometry.py',
                    'v5_app/structural.py','scripts/experimental_bounded_beam_state.py',
                    'scripts/experimental_bounded_sharpy_worker.py','scripts/experimental_bounded_sharpy_session.py'):
            self.assertEqual(sha(ROOT/'01_sources/donor_native'/rel),sha(BASE/'01_sources/donor_native'/rel))
        self.assertEqual(sha(PORT/'fixed_kinematics.py'),sha(BASE/'02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native/fixed_kinematics.py'))
        parse=lambda p:ast.parse(Path(p).read_text(encoding='utf-8'))
        old=next(n for n in ast.walk(parse(BASE/'02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native/backend.py')) if isinstance(n,ast.FunctionDef) and n.name=='advance')
        new=next(n for n in ast.walk(parse(PORT/'backend.py')) if isinstance(n,ast.FunctionDef) and n.name=='advance')
        self.assertEqual(ast.dump(old),ast.dump(new))

    def test_launcher_dry_plan_has_own_schema_sources_and_global_locks(self):
        result=launcher.plan(ROOT/'03_cases/configs/bdf2_startup7_bounded.json')
        self.assertFalse(result['nativeLaunched'])
        self.assertEqual(result['resolved']['schema'],'rineng-experimental-bdf2-native-v4-short-cache')
        self.assertEqual(result['resolved']['num_frames'],7)
        self.assertEqual(result['resolved']['structural_substeps'],4)
        self.assertEqual(result['resolved']['span_panels'],20);self.assertEqual(result['resolved']['chord_panels'],8)
        self.assertIn(BASE/'04_runs/.native_run.lock',launcher.LOCKS)
        self.assertIn(ROOT.parents[2]/'native_campaigns/.campaign.lock',launcher.LOCKS)

    def test_fresh_lock_identity_and_active_refusal_before_popen(self):
        with tempfile.TemporaryDirectory(dir=V3,prefix='mock_ownership_') as tmp:
            paths=(Path(tmp)/'a',Path(tmp)/'b')
            owned=launcher.acquire_locks(paths,'test-owned')
            with self.assertRaises(FileExistsError):launcher.acquire_locks(paths,'test-other')
            launcher.release_locks(paths,'test-other');self.assertTrue(all(p.exists() for p in paths))
            launcher.release_locks(owned,'test-owned');self.assertFalse(any(p.exists() for p in paths))
            paths[0].write_text('{"identity":"active"}',encoding='utf-8')
            with patch.object(launcher,'LOCKS',paths),patch.object(launcher.subprocess,'Popen') as popen,patch('sys.argv',['run_bdf2_case.py','--config',str(ROOT/'03_cases/configs/bdf2_startup7_bounded.json'),'--launch']):
                with self.assertRaisesRegex(RuntimeError,'launch refused'):launcher.main()
                popen.assert_not_called()

    def test_v4_numerical_donor_sources_byte_identical_to_preserved_v3(self):
        old=ROOT.parent.parent/'v3/runtime_revision/01_sources/donor_native'
        snapshot=load(ROOT/'01_sources/donor_native/snapshot_manifest.json')
        for row in snapshot['rows']:
            self.assertEqual(sha(ROOT/'01_sources/donor_native'/row['path']),sha(old/row['path']))
        self.assertEqual(sha(PTERA),sha(old/'experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py'))

    def test_actual_non_native_numba_write_admission_and_short_runtime_budget(self):
        paths=module('preparation_v4_short_runtime_paths',PORT/'runtime_paths.py')
        admission=paths.verify_cache_admission()
        self.assertEqual(admission['actualExitCode'],0)
        self.assertLessEqual(admission['longestObservedActualTemporaryPathCharacters'],240)
        self.assertLessEqual(admission['longestConservativeProductionPathCharacters'],240)
        value=load(ROOT.parent/'cache_path_admission.json')
        self.assertFalse(value['nativeSimulationLaunched']);self.assertFalse(value['aerodynamicCalculation'])
        self.assertTrue(value['actualNumbaCacheFilesWritten'])

    def test_new_per_run_lease_actual_environment_and_source_identity_guards(self):
        paths=module('preparation_v4_lease_guards',PORT/'runtime_paths.py')
        branch_sha=sha(ROOT/'branch_manifest.json')
        lease=paths.allocate_storage_lease('mock_no_native_lease','mock_model_fingerprint',branch_sha,sha(__file__))
        environment={'BDF2_RUNTIME_LEASE':lease['leaseFile'],'TEMP':lease['tempDir'],'TMP':lease['tempDir'],
                     'NUMBA_CACHE_DIR':lease['numbaCacheDir'],'MPLCONFIGDIR':lease['mplCacheDir']}
        import os
        with patch.dict(os.environ,environment):
            actual=paths.validate_storage_lease('mock_no_native_lease','mock_model_fingerprint',branch_sha)
            self.assertTrue(actual['validatedBeforeNativeImport']);self.assertFalse(actual['staleCacheReused'])
            with self.assertRaisesRegex(ValueError,'binding mismatch'):
                paths.validate_storage_lease('wrong_identity','mock_model_fingerprint',branch_sha)
            with patch.dict(os.environ,NUMBA_CACHE_DIR=str(ROOT/'scratch/numba_cache')):
                with self.assertRaisesRegex(ValueError,'environment'):
                    paths.validate_storage_lease('mock_no_native_lease','mock_model_fingerprint',branch_sha)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(RuntimePreparation)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    receipt={'schema':'bdf2-v3-runtime-preparation-tests-1','testsRun':result.testsRun,
             'failures':len(result.failures),'errors':len(result.errors),'nativeImports':False,'nativeLaunched':False,
             'scriptSha256':sha(__file__),'sourcePteraSha256':sha(PTERA),
             'details':[str(test)+'\n'+error for test,error in result.failures+result.errors]}
    (V3/'source_mock_test_results.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
