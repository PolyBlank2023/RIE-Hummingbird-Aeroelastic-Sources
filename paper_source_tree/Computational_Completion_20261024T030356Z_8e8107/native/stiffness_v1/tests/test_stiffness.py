"""Mock/source checks. No Native launch, Docker/process/resource queries or plots."""
from __future__ import annotations
import ast
from contextlib import redirect_stdout
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import study_common as c
import run_stiffness as driver
from assess_stiffness import validate_completion


class ParameterChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = c.baseline_reference()
        cls.inputs = c.read(Path(cls.reference['path']) / 'case.json')
        cls.resolved = c.read(Path(cls.reference['path']) / 'resolved_config.json')

    def test_nominal_exact_resolved_identity(self):
        self.assertEqual(c.parameter_class(1.).from_dict(self.inputs).resolved(), self.resolved)

    def test_half_only_stiffness(self):
        actual = c.parameter_class(.5).from_dict(self.inputs).resolved()
        self.assertEqual({k for k in actual if actual[k] != self.resolved[k]}, {'stiffness_scale'})
        self.assertEqual(actual['stiffness_scale'], .5 * self.resolved['stiffness_scale'])

    def test_double_only_stiffness(self):
        actual = c.parameter_class(2.).from_dict(self.inputs).resolved()
        self.assertEqual({k for k in actual if actual[k] != self.resolved[k]}, {'stiffness_scale'})
        self.assertEqual(actual['stiffness_scale'], 2 * self.resolved['stiffness_scale'])

    def test_undeclared_factor_rejected(self):
        for factor in (0., -1., 1.5, float('nan'), float('inf'), True):
            with self.subTest(factor=factor), self.assertRaises(ValueError): c.parameter_class(factor)

    def test_mass_thickness_change_rejected(self):
        value = dict(self.inputs, effective_beam_thickness_m=.000025)
        with self.assertRaises(ValueError): c.parameter_class(.5).from_dict(value)

    def test_nominal_film_fact_change_rejected(self):
        value = dict(self.inputs, user_film_thickness_m=.00005)
        with self.assertRaises(ValueError): c.parameter_class(2.).from_dict(value)

    def test_mesh_change_rejected(self):
        with self.assertRaises(ValueError): c.parameter_class(.5).from_dict(dict(self.inputs, span_panels=12))

    def test_time_change_rejected(self):
        with self.assertRaises(ValueError): c.parameter_class(.5).from_dict(dict(self.inputs, steps_per_cycle=320))

    def test_original_case_row_exact(self):
        self.assertEqual(c.original_row()['name'], c.BASE_NAME)
        self.assertEqual(c.original_row()['frequencyHz'], 20.)

    def test_copied_backend_bytes_and_all_function_bodies_unchanged(self):
        copied = c.ROOT / 'sources/native/copied_backend.py'
        original = c.ORIGINAL / 'coupled_backend_families.py'
        self.assertEqual(copied.read_bytes(), original.read_bytes())
        self.assertEqual(c.binding(copied)['sha256'], c.COPIED_SHA)
        self.assertEqual(ast.dump(ast.parse(copied.read_bytes())), ast.dump(ast.parse(original.read_bytes())))

    def test_output_paths_with_actual_short_uuid_labels_fit_guard(self):
        sys.path.insert(0, str(c.ORIGINAL))
        backend = c.load_backend(1., {})
        destination = c.ROOT / 'runs/s_12345678/c_12345678'
        self.assertLessEqual(backend.validate_generated_output_paths(destination), 240)

    def test_dry_plan_never_processes_or_queries_resources(self):
        with patch.object(driver, 'operations', side_effect=AssertionError('resource/process query in dry mode')), \
             patch.object(driver.subprocess, 'Popen', side_effect=AssertionError('Native in dry mode')), \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(driver.main(['--phase', 'prefix']), 0)
        value = json.loads(output.getvalue())
        self.assertFalse(value['nativeLaunched'])
        self.assertFalse(value['nominalFullRerun'])
        self.assertEqual(value['numbaThreads'], 8)

    def test_full_requires_explicit_closed_prefix(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()): driver.main(['--phase', 'full'])

    def test_invalid_thread_count_rejected(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()): driver.main(['--numba-threads', '24'])

    def test_launch_refuses_before_queries_when_readiness_missing(self):
        with patch.object(driver, 'verify_ready', side_effect=ValueError('missing sealed readiness')), \
             patch.object(driver, 'operations', side_effect=AssertionError('query before readiness')), \
             patch.object(driver.subprocess, 'Popen', side_effect=AssertionError('Native before readiness')):
            with self.assertRaisesRegex(ValueError, 'missing sealed readiness'):
                driver.main(['--phase', 'prefix', '--launch'])


class ClosureAndAdmissionChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='MOCK_STIFFNESS_')
        self.path = Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()
    def write(self, name, value): (self.path / name).write_text(json.dumps(value), encoding='utf-8')
    def fixture(self, n=32):
        self.write('run_manifest.json', {'status': 'completed'})
        self.write('metrics.json', {'acceptedPhysicalIntervals': n, 'acceptedRecordedFrames': n+1,
            'acceptedRecordedNativeQuarterRows': 4*n+1, 'completeFullResearchHorizon': n == 1920})
        self.write('worker_ownership.json', {'nativeClosed': True, 'actualDockerClientExitCode': 0,
            'ownedContainerFinalCheck': {'confirmedAbsent': True}})

    def test_declared_prefix_counts_are_not_full_result(self):
        self.fixture(); validate_completion(self.path, 32)
        with self.assertRaises(ValueError): validate_completion(self.path, 1920)

    def test_missing_quarter_rejected(self):
        self.fixture(); value=c.read(self.path/'metrics.json'); value['acceptedRecordedNativeQuarterRows']-=1
        self.write('metrics.json',value)
        with self.assertRaises(ValueError): validate_completion(self.path,32)

    def test_nonzero_native_exit_rejected(self):
        self.fixture(); value=c.read(self.path/'worker_ownership.json'); value['actualDockerClientExitCode']=1
        self.write('worker_ownership.json',value)
        with self.assertRaises(ValueError): validate_completion(self.path,32)

    def test_unconfirmed_native_absence_rejected(self):
        self.fixture(); value=c.read(self.path/'worker_ownership.json'); value['ownedContainerFinalCheck']['confirmedAbsent']=False
        self.write('worker_ownership.json',value)
        with self.assertRaises(ValueError): validate_completion(self.path,32)

    def test_false_full_horizon_rejected(self):
        self.fixture(1920); value=c.read(self.path/'metrics.json'); value['completeFullResearchHorizon']=False
        self.write('metrics.json',value)
        with self.assertRaises(ValueError): validate_completion(self.path,1920)

    def test_missing_actual_parent_exit_rejected(self):
        self.write('worker_result.json', {})
        with self.assertRaises(FileNotFoundError): driver.closed_child(self.path,0,{'phase':'prefix'},'token')

    def test_cache_all_required_keys_and_distinct(self):
        good = [{'environmentOverrides': {k: str(self.path/str(i)/k) for k in ('TEMP','TMP','NUMBA_CACHE_DIR','MPLCONFIGDIR')}} for i in range(2)]
        driver.private_caches(good)
        missing=copy.deepcopy(good);del missing[1]['environmentOverrides']['NUMBA_CACHE_DIR']
        with self.assertRaises(ValueError): driver.private_caches(missing)
        collision=copy.deepcopy(good);collision[1]['environmentOverrides']['TEMP']=collision[0]['environmentOverrides']['TEMP']
        with self.assertRaises(ValueError): driver.private_caches(collision)

    def test_original_two_worker_reservation_keeps_all_floors(self):
        ops=c.operations(); required={'availablePhysicalGiB':8+2*c.BUDGET['physicalGiB'],
            'commitHeadroomGiB':6+2*c.BUDGET['commitGiB'],'DfreeGiB':50+2*c.BUDGET['diskGiB']}
        self.assertTrue(ops.probe_pair_reservation(required,c.BUDGET)['passed'])
        for key in required:
            smaller=dict(required);smaller[key]-=.001
            self.assertFalse(ops.probe_pair_reservation(smaller,c.BUDGET)['passed'])

    def test_concurrency_cap2_is_not_cap3(self):
        ops=c.operations();resources={'availablePhysicalGiB':100.,'commitHeadroomGiB':100.,'DfreeGiB':200.}
        self.assertTrue(ops.admission(resources,1,c.BUDGET,maximum=2)['passed'])
        self.assertFalse(ops.admission(resources,2,c.BUDGET,maximum=2)['passed'])

    def test_explicit_declared_stiffness_is_not_new_material_validation(self):
        source=(c.ROOT/'assess_stiffness.py').read_text()
        self.assertIn("'materialOrRodConstitutiveValidationEstablished': False", source)
        self.assertIn("'nativeNewtonResidualHistoryAvailable': False", source)

    def test_mutated_source_binding_rejected(self):
        path=self.path/'source.txt';path.write_text('before',encoding='utf-8')
        expected=c.binding(path);path.write_text('after!',encoding='utf-8')
        with self.assertRaises(ValueError):c.verify_bindings({str(path):expected})

    def test_wrong_worker_token_rejected_before_allocation(self):
        owner={'schema':'effective-stiffness-campaign-owner-v1','status':'running',
               'coordinatorIdentity':{},'campaignToken':'MOCK','grants':{}}
        self.write('owner.json',owner)
        with self.assertRaisesRegex(ValueError,'one-use worker grant'):
            c.check_grant(self.path/'owner.json','missing','half',c.ROOT/'runs/s_12345678/c_12345678','prefix',live_check=lambda x:True)

    def test_parent_identity_failure_propagates_before_allocation(self):
        owner={'schema':'effective-stiffness-campaign-owner-v1','status':'running',
               'coordinatorIdentity':{},'campaignToken':'MOCK','grants':{}}
        self.write('owner.json',owner)
        with self.assertRaisesRegex(ValueError,'not live'):
            c.check_grant(self.path/'owner.json','missing','half',c.ROOT/'runs/s_12345678/c_12345678','prefix',
                          live_check=lambda x:(_ for _ in ()).throw(ValueError('not live')))

    def test_full_nominal_cannot_be_republished(self):
        output=c.ROOT/'runs/s_12345678/c_12345678'
        grant={'workerToken':'one','campaignToken':'MOCK','label':'nominal','phase':'full',
               'output':str(output),'status':'reserved'}
        owner={'schema':'effective-stiffness-campaign-owner-v1','status':'running',
               'coordinatorIdentity':{},'campaignToken':'MOCK','grants':{'one':grant}}
        self.write('owner.json',owner)
        with self.assertRaisesRegex(ValueError,'completed full nominal'):
            c.check_grant(self.path/'owner.json','one','nominal',output,'full',live_check=lambda x:True)


if __name__ == '__main__': unittest.main()
