"""Operational/source tests only. No native solver or ownership lock is started."""
import ast
from copy import deepcopy
import json
import math
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import run_family as driver


def function_node(path, name):
    return next(n for n in ast.parse(Path(path).read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name == name)


def operational_budget():
    node = function_node(driver.ROOT/"coupled_backend_ops.py", "operational_wall_budget")
    namespace = {"math": math}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "<host-only-budget-function>", "exec"), namespace)
    return namespace["operational_wall_budget"]


class NormalizeOperationalRun(ast.NodeTransformer):
    metadata = {"numericalRuntimeRoot", "originalConfigurationWallBudgetS", "effectiveOperationalWallBudgetS",
                "operationalWallBudgetOverrideS", "operationalOverrideScope"}

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        if node.name == "run":
            self.asserted_new_arg = node.args.args[-1].arg == "wall_budget_s"
            if self.asserted_new_arg:
                node.args.args.pop()
                node.args.defaults.pop()
        return node

    def visit_Assign(self, node):
        if any(isinstance(t, ast.Name) and t.id == "effective_wall_budget_s" for t in node.targets):
            return None
        return self.generic_visit(node)

    def visit_Expr(self, node):
        if (isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                and node.value.func.id == "validate_generated_output_paths"):
            return None
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id == "effective_wall_budget_s":
            return ast.Attribute(value=ast.Name(id="cfg", ctx=ast.Load()), attr="wall_budget_s", ctx=ast.Load())
        return node

    def visit_Dict(self, node):
        node = self.generic_visit(node)
        kept = [(key, value) for key, value in zip(node.keys, node.values)
                if not isinstance(key, ast.Constant) or key.value not in self.metadata]
        node.keys, node.values = [k for k, v in kept], [v for k, v in kept]
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and key.value == "schema" and isinstance(value, ast.Constant):
                if value.value == "native-same-time-coupled-family-host-operations-v1":
                    value.value = "native-same-time-coupled-experiment-v3-canonical-clock-1"
        return node


class HostOnlyTests(unittest.TestCase):
    def test_only_operational_run_differences_from_executed_v3(self):
        original = function_node(driver.NUMERICAL_RUNTIME/"coupled_backend.py", "run")
        overlay = function_node(driver.ROOT/"coupled_backend_ops.py", "run")
        normalizer = NormalizeOperationalRun()
        normalized = normalizer.visit(deepcopy(overlay))
        self.assertTrue(normalizer.asserted_new_arg)
        self.assertEqual(ast.dump(original, include_attributes=False), ast.dump(normalized, include_attributes=False))

    def test_native_replay_load_mapping_and_signed_checks_unchanged(self):
        for name in ("compare_native_arrays", "four_quarter_replay_proof", "_wrench", "_owned_container_absence"):
            a = function_node(driver.NUMERICAL_RUNTIME/"coupled_backend.py", name)
            b = function_node(driver.ROOT/"coupled_backend_ops.py", name)
            self.assertEqual(ast.dump(a, include_attributes=False), ast.dump(b, include_attributes=False))

    def test_wall_budget_accepts_only_finite_positive_seconds(self):
        budget = operational_budget()
        self.assertEqual(budget(3600., None), 3600.)
        self.assertEqual(budget(3600., 10800), 10800.)
        self.assertEqual(budget(3600., 21600), 21600.)
        self.assertEqual(budget(3600., 43200), 43200.)
        for value in (0., -1., float("nan"), float("inf"), True, "3600"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                budget(3600., value)

    def test_guard_boundary_uses_real_elapsed_seconds_without_time_rescaling(self):
        run = function_node(driver.ROOT/"coupled_backend_ops.py", "run")
        guard = next(n for n in run.body if isinstance(n, ast.FunctionDef) and n.name == "budget")
        clock = SimpleNamespace(perf_counter=lambda: 30.)
        namespace = {"time": clock, "started": 10., "effective_wall_budget_s": 20.}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[guard], type_ignores=[])),
                     "<actual-operational-wall-guard>", "exec"), namespace)
        namespace["budget"]("boundary")
        clock.perf_counter = lambda: 30.0001
        with self.assertRaises(TimeoutError):
            namespace["budget"]("over boundary")

    def test_cli_requires_explicit_finite_budgets_and_no_extra_proof_case(self):
        with self.assertRaises(Exception):
            driver.positive_seconds("nan")
        with self.assertRaises(Exception):
            driver.positive_seconds("-1")
        self.assertEqual([n for _, n in driver.FAMILY], [160, 320, 640])
        self.assertTrue(all("transaction" not in label for label, _ in driver.FAMILY))
        self.assertFalse(any(p.parent == driver.NUMERICAL_RUNTIME for p in driver.LOCKS))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8")


def manufactured_prerequisites(root):
    v1, v3 = root/"v1", root/"v3"
    component, proof = v1/"runs/component", v3/"runs/proof"
    runtime_source = root/"manufactured_runtime.py"
    runtime_source.write_text("# manufactured dependency, no engine\n", encoding="utf-8")
    source = {str(runtime_source): {"sha256": driver.sha(runtime_source), "bytes": runtime_source.stat().st_size}}
    closed = {"status": "completed", "actualDriverExitCode": 0, "ownershipReleased": True,
              "endedUtc": "2026-10-16T00:00:00Z", "sourceBindings": source}
    for folder in (component, proof):
        save(folder/"execution_receipt.json", closed)
        save(folder/"actual_retained_tool_terminal.json", {"exit_code": 0})
    save(component/"aero_only_320/run_manifest.json", {"status": "completed", "failure": None,
         "endedUtc": "closed", "completedNativeFrames": 3841})
    save(component/"structure_full_drive_320/run_manifest.json", {"status": "completed", "failure": None,
         "endedUtc": "closed", "acceptedNativeQuarterSteps": 15360})
    labels = ("transaction_identity_641", "coupled320_prefix7", "coupled320_three_cycles")
    cases = []
    for label in labels:
        folder = proof/label
        manifest = {"status": "completed", "failure": None, "endedUtc": "closed"}
        if label == labels[0]:
            manifest.update(exactAcceptedReferenceFrames=642, nativeEquivalenceEstablishedForThisPrefix=True,
                            repeatedTrialChecks=[{"endpoint": n, "passed": True} for n in (1, 2, 3, 640, 641)])
        else:
            n = 6 if label == labels[1] else 960
            manifest.update(metrics={"acceptedPhysicalIntervals": n, "acceptedRecordedFrames": n+1,
                                     "completeRequestedExecutedHorizon": True},
                            numericalCouplingPolicySha256=driver.POLICY_SHA256, resolvedConfig={"cycle_count": 3})
        save(folder/"run_manifest.json", manifest)
        cases.append({"label": label, "result": {"status": "completed", "output": str(folder)}})
    receipt = {**closed, "schema": "same-time-coupling-native-experiment-v3-canonical-clock",
               "stage": "proof", "cases": cases}
    save(proof/"execution_receipt.json", receipt)
    return v1, v3, component, proof, runtime_source


class PrerequisiteTests(unittest.TestCase):
    def test_closed_component_and_exact_canonical_proof_sources_are_required(self):
        with tempfile.TemporaryDirectory(prefix="manufactured_ops_", dir=driver.ROOT) as folder:
            v1, v3, component, proof, runtime_source = manufactured_prerequisites(Path(folder))
            with patch.object(driver, "V1", v1), patch.object(driver, "NUMERICAL_RUNTIME", v3):
                info, bindings = driver.prerequisites(component, proof)
                self.assertEqual(set(info["proofCases"]), {"transaction_identity_641", "coupled320_prefix7", "coupled320_three_cycles"})
                self.assertGreaterEqual(len(bindings), 9)
                runtime_source.write_text("# modified source\n", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "Source changed"):
                    driver.prerequisites(component, proof)

    def test_running_or_failed_proof_cannot_be_admitted(self):
        with tempfile.TemporaryDirectory(prefix="manufactured_ops_", dir=driver.ROOT) as folder:
            v1, v3, component, proof, _ = manufactured_prerequisites(Path(folder))
            receipt = driver.load(proof/"execution_receipt.json")
            receipt.update(status="running", ownershipReleased=False)
            save(proof/"execution_receipt.json", receipt)
            with patch.object(driver, "V1", v1), patch.object(driver, "NUMERICAL_RUNTIME", v3):
                with self.assertRaisesRegex(ValueError, "not completed/closed"):
                    driver.prerequisites(component, proof)

    def test_missing_three_cycle_gate_or_actual_terminal_rejected(self):
        with tempfile.TemporaryDirectory(prefix="manufactured_ops_", dir=driver.ROOT) as folder:
            v1, v3, component, proof, _ = manufactured_prerequisites(Path(folder))
            terminal = proof/"actual_retained_tool_terminal.json"
            save(terminal, {"exit_code": None, "session_id": 123})
            with patch.object(driver, "V1", v1), patch.object(driver, "NUMERICAL_RUNTIME", v3):
                with self.assertRaisesRegex(ValueError, "exit 0"):
                    driver.prerequisites(component, proof)


if __name__ == "__main__":
    unittest.main(verbosity=2)
