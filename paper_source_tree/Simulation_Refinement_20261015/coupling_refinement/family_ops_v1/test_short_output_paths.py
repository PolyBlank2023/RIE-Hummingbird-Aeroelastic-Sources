"""Actual project-only filesystem regression; no simulation/native initialization."""
import ast
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock

import run_family as ops


def actual_path_guard():
    tree = ast.parse((ops.ROOT/"coupled_backend_ops.py").read_text())
    nodes = [node for node in tree.body if
        isinstance(node, ast.FunctionDef) and node.name == "validate_generated_output_paths" or
        isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and
            t.id == "GENERATED_OUTPUT_RELATIVE_PATHS" for t in node.targets)]
    namespace = {"Path": Path}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 "<actual-project-output-path-guard>", "exec"), namespace)
    return namespace["validate_generated_output_paths"], namespace["GENERATED_OUTPUT_RELATIVE_PATHS"]


class ShortOutputPathTests(unittest.TestCase):
    def test_actual_longest_generated_paths_and_gzip_files_work(self):
        guard, tails = actual_path_guard()
        maximum_production_length = 0
        with tempfile.TemporaryDirectory(prefix="filesystem_probe_", dir=ops.ROOT) as directory:
            for campaign, case in (("s_"+"a"*16, "g_"+"b"*16),
                                   ("f_"+"a"*16, "n160_"+"b"*16),
                                   ("f_"+"a"*16, "n320_"+"b"*16),
                                   ("f_"+"a"*16, "n640_"+"b"*16)):
                production = ops.ROOT/"runs"/campaign/case
                self.assertLessEqual(guard(production), 240)
                maximum_production_length = max(maximum_production_length, guard(production))
                output = Path(directory)/campaign/case
                self.assertLessEqual(guard(output), 240)
                for relative in tails:
                    path = output/relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if path.suffix == ".gz":
                        with gzip.open(path, "wt", encoding="utf-8") as stream:
                            stream.write(json.dumps({"MANUFACTURED_FILESYSTEM_PROBE_ONLY": True})+"\n")
                        with gzip.open(path, "rt", encoding="utf-8") as stream:
                            self.assertTrue(json.loads(stream.readline())["MANUFACTURED_FILESYSTEM_PROBE_ONLY"])
                    else:
                        path.write_text("MANUFACTURED FILESYSTEM PROBE ONLY; no native result\n", encoding="utf-8")
                        self.assertTrue(path.exists())
        self.assertEqual(maximum_production_length, 190)

    def test_path_guard_rejects_old_long_label_before_filesystem_or_native_work(self):
        guard, _ = actual_path_guard()
        old = (ops.ROOT/"runs"/("shortgateops1_20261015T174415Z_"+"a"*32)
               /("coupled320_three_cycles_fresh_7200s_"+"b"*32))
        with self.assertRaisesRegex(ValueError, "240 characters"):
            guard(old)
        self.assertFalse(old.exists())

    def test_short_folders_keep_full_uuid_identities_in_both_host_drivers(self):
        for filename in ("run_short_gate.py", "run_family.py"):
            tree = ast.parse((ops.ROOT/filename).read_text())
            main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
            wanted = {"run_uuid", "identity", "output", "case_uuid", "case_identity", "destination"}
            nodes = sorted([node for node in ast.walk(main) if isinstance(node, ast.Assign)
                and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in wanted], key=lambda node: node.lineno)
            namespace = {"uuid": SimpleNamespace(uuid4=Mock(side_effect=[SimpleNamespace(hex="a"*32),
                                                                        SimpleNamespace(hex="b"*32)])),
                         "datetime": datetime, "timezone": timezone, "ROOT": ops.ROOT,
                         "ops": SimpleNamespace(ROOT=ops.ROOT), "label": "coupled160_twelve_cycles", "n": 160}
            exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                         "<actual-host-path-label-assignments>", "exec"), namespace)
            self.assertTrue(namespace["identity"].endswith("a"*32))
            self.assertTrue(namespace["case_identity"].endswith("b"*32))
            self.assertTrue(namespace["output"].name.endswith("a"*16))
            self.assertTrue(namespace["destination"].name.endswith("b"*16))
            self.assertLess(len(namespace["destination"].name), 24)


if __name__ == "__main__":
    unittest.main(verbosity=2)
