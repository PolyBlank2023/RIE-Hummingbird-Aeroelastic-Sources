"""CPU/file-only private-recipe dispatch regression and provenance checks."""
from pathlib import Path
import ast, copy, sys, types, unittest
from unittest.mock import patch
import namespace_recovery as p
import register_namespace_recovery as registration
import namespace_fluid_runner as fluid


class Dispatched(Exception): pass


class PrivateRecipe(unittest.TestCase):
    def tearDown(self): sys.modules.pop(p.PRIVATE_MODULE_NAME, None)

    def test_actual_legacy_globals_contain_registered_conflicting_name(self):
        old_name = p.legacy.run.__globals__['__name__']
        self.assertIn(old_name, sys.modules)
        recipe = types.ModuleType('TEST_ONLY_FRESH_MODULE')
        recipe.__dict__.update(p.legacy.run.__globals__)
        self.assertEqual(recipe.__name__, old_name)

    def test_constructed_function_keeps_exact_v2_code_defaults_closure(self):
        admit = object(); owner = object(); fn = p.build_recipe(admit, owner)
        self.assertIs(fn.__code__, p.legacy.run.__code__)
        self.assertIs(fn.__defaults__, p.legacy.run.__defaults__)
        self.assertIs(fn.__closure__, p.legacy.run.__closure__)
        self.assertIs(fn.__globals__['admission'], admit)
        self.assertIs(fn.__globals__['owner_class'], owner)
        self.assertIs(fn.__globals__['run_cli'], p.encoding_compat.run_cli)
        self.assertIs(fn.__globals__['compile_serial_capture'], p.v4.copy_serial_capture)

    def test_rank16_helper_lookup_is_the_constructed_private_module(self):
        original = sys.modules[p.legacy.run.__globals__['__name__']]
        fn = p.build_recipe(object(), object())
        name = fn.__globals__['__name__']
        self.assertEqual(name, p.PRIVATE_MODULE_NAME)
        self.assertEqual(fn.__module__, name)
        self.assertIs(sys.modules[name].__dict__, fn.__globals__)
        self.assertEqual(sys.modules[name].__name__, name)
        # This is the exact lookup used by V2 before runtime.register16.
        helper = eval('sys.modules[__name__]', fn.__globals__)
        self.assertIs(helper, sys.modules[p.PRIVATE_MODULE_NAME])
        self.assertIs(sys.modules[p.legacy.run.__globals__['__name__']], original)

    def test_constructed_actual_v2_function_reaches_mocked_admission(self):
        observed = []
        def admit(a): observed.append(a); raise Dispatched('actual V2 admission dispatch reached')
        with patch.dict(p.legacy.run.__globals__, {'verify_ready': lambda: None}):
            fn = p.build_recipe(admit, object())
        fixture = {'TEST_ONLY': True}
        with self.assertRaisesRegex(Dispatched, 'actual V2 admission'): fn(fixture)
        self.assertEqual(observed, [fixture])

    def test_actual_v6_wrapper_constructs_and_dispatches_actual_private_recipe(self):
        with patch.object(p, 'pre_admission', return_value=({}, {})), \
                patch.dict(p.legacy.run.__globals__, {'verify_ready': lambda: None}), \
                patch.object(registration, 'admission', side_effect=Dispatched('V6 run_recipe dispatched')) as admitted:
            with self.assertRaisesRegex(Dispatched, 'V6 run_recipe dispatched'):
                registration.run({'TEST_ONLY': True}, Path('TEST_ONLY_NOT_AN_ADMISSION'))
        admitted.assert_called_once_with({'TEST_ONLY': True})
        self.assertEqual(sys.modules[p.PRIVATE_MODULE_NAME].__name__, p.PRIVATE_MODULE_NAME)

    def test_existing_private_module_is_never_overwritten(self):
        existing = types.ModuleType(p.PRIVATE_MODULE_NAME); sys.modules[p.PRIVATE_MODULE_NAME] = existing
        with self.assertRaises(ValueError): p.build_recipe(object(), object())
        self.assertIs(sys.modules[p.PRIVATE_MODULE_NAME], existing)


class ActualFailure(unittest.TestCase):
    def test_actual_v5_failure_preserved_as_source_failure(self):
        value = p.validate_failure(p.read(p.FAILURE))
        self.assertEqual(value['actualToolResult']['exit_code'], 1)
        self.assertFalse(value['newFluentOwnerInstantiated'])

    def test_no_fabricated_v5_normal0_or_numerical_result(self):
        for key in ('legacyRecipeDispatched', 'newFluentOwnerInstantiated', 'newFluentEngineLaunched', 'newNumericalResultCreated'):
            with self.subTest(key=key):
                value = p.read(p.FAILURE); value[key] = True
                with self.assertRaises(ValueError): p.validate_failure(value)
        value = p.read(p.FAILURE); value['actualToolResult']['exit_code'] = 0
        with self.assertRaises(ValueError): p.validate_failure(value)

    def test_old_outcomes_cannot_be_recovered_by_v6(self):
        value = p.read(p.FAILURE); value['oldOutcomeUnknown'] = False
        with self.assertRaises(ValueError): p.validate_failure(value)

    def test_wrong_source_or_trace_rejected(self):
        for key,val in (('sourceSha256','wrong'), ('source', str(p.HERE/'wrong.py'))):
            with self.subTest(key=key):
                value = p.read(p.FAILURE); value[key] = val
                with self.assertRaises(ValueError): p.validate_failure(value)
        value = p.read(p.FAILURE); value['actualToolResult']['output'] = 'TEST_ONLY_OTHER_FAILURE'
        with self.assertRaises(ValueError): p.validate_failure(value)


class UnchangedGates(unittest.TestCase):
    def test_common_pre_admission_delegates_original_v5_gate(self):
        ready = {'path': str(p.READY)}; failed = {'path': str(p.FAILURE)}
        a = dict(namespaceSourceReadiness=ready, priorV5NamespaceFailure=failed, namespaceIndependentReview={'path':'TEST_REVIEW'},
            namespaceRepairIsProceduralOnly=True, priorV5FailureIsNotNumerical=True)
        review = dict(schema='q7-private-namespace-recovery-source-review-v6', passed=True, sourceReadiness=ready, engineLaunched=False)
        with patch.object(p,'verify_ready'), patch.object(p,'binding',side_effect=lambda path:{'path':str(path)}), \
                patch.object(p,'verified',return_value=review), patch.object(p.v5,'pre_admission',side_effect=Dispatched('unchanged V5 gate')) as original:
            with self.assertRaisesRegex(Dispatched,'unchanged V5 gate'): p.pre_admission(a,'TEST_DRIVER','TEST_SCHEMA')
        original.assert_called_once_with(a,'TEST_DRIVER','TEST_SCHEMA')

    def test_exact_original_fluid_body_and_two_admission_deltas(self):
        self.assertIs(fluid.original.execute_fluid, __import__('refined_fluid_runner').execute_fluid)
        _, changes = fluid.inherited_admission(); self.assertEqual(changes, {'schema':1,'prime':1})

    def test_v5_preparation_is_not_impersonated_as_v6(self):
        wrong = dict(schema='actual-owner-loss-capture-independent-Fluent-preparation-v5', sourceReadiness={'path':str(p.READY)})
        with patch.object(p,'pre_admission'), patch.object(p,'verified',return_value=wrong), \
                patch.object(fluid,'binding',side_effect=lambda path:{'path':str(path)}):
            with self.assertRaises(ValueError): fluid.admission({'namespacePreparationReceipt':{'path':'TEST_OLD_V5_WRAPPER'}})

    def test_namespace_repair_has_no_process_api(self):
        tree = ast.parse(Path(p.__file__).read_text()); calls = {ast.unparse(x.func) for x in ast.walk(tree) if isinstance(x,ast.Call)}
        self.assertFalse(any(x.startswith(('subprocess.','ctypes.','os.system','socket.create_connection')) for x in calls))


if __name__ == '__main__': unittest.main(verbosity=2)
