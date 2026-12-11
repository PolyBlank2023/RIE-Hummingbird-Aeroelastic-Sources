"""Engine-free exact-comparison/source tests, not a native probe execution."""
import ast
from pathlib import Path
import unittest

from run_native_probe import _assert_exact, canonical_digest
from transactional_aero import TransactionError


class ProbeContractTests(unittest.TestCase):
    def test_signed_zero_and_signed_components_are_not_normalized_away(self):
        self.assertNotEqual(canonical_digest({"loads": [0., -0.]}),
                            canonical_digest({"loads": [0., 0.]}))
        with self.assertRaises(TransactionError):
            _assert_exact([1., -1.], [-1., 1.], "six-component signs")

    def test_same_dict_different_insertion_order_compares_exactly(self):
        self.assertEqual(_assert_exact({"a": [1.], "b": -2.},
                                       {"b": -2., "a": [1.]}, "canonical order"),
                         canonical_digest({"a": [1.], "b": -2.}))

    def test_probe_is_function_only_without_module_level_native_execution(self):
        source = Path(__file__).with_name("run_native_probe.py").read_text()
        tree = ast.parse(source)
        self.assertFalse(any(isinstance(n, ast.If) and "__main__" in ast.unparse(n.test)
                             for n in tree.body))
        self.assertFalse(any(isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
                             for n in tree.body))
        self.assertFalse(any(isinstance(n, ast.Import) and any(
            alias.name.startswith("sharpy") for alias in n.names) for n in ast.walk(tree)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
