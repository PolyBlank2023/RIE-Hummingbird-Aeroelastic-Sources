"""Receipt-serialization regression only; no engine or native driver execution."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

import numpy as np

import run_refinement_sequence as driver


class DriverReceiptTests(unittest.TestCase):
    def test_mesh_frame_and_numpy_failure_evidence_survive_common_writer(self):
        mesh = np.array([[[0., 0., .2], [0.01, 0., .2]],
                         [[0., .07, .2], [.01, .07, .2001]]])
        frame = SimpleNamespace(timestamp_s=.00125, phase_rad=.19634954084936207,
                                left_world_m=mesh, right_world_m=mesh.copy(),
                                cg_world_m=(0., 0., .2))
        evidence = {"cases": [{"result": {"status": "failed", "failure": {
            "lastControllerResult": {"finalTrial": {"frame": frame},
                                     "Qnew": {"left": np.zeros((2, 6)),
                                              "right": np.ones((2, 6))}},
            "nativeScalar": np.float64(1.0842021724855044e-19)}}}]}
        with tempfile.TemporaryDirectory(prefix="manufactured_receipt_", dir=driver.ROOT) as directory:
            path = Path(directory)/"execution_receipt.json"
            driver.write(path, evidence)
            saved = json.loads(path.read_text(encoding="utf-8"))
        failure = saved["cases"][0]["result"]["failure"]
        stored = failure["lastControllerResult"]["finalTrial"]["frame"]
        self.assertEqual(stored["timestampS"], frame.timestamp_s)
        self.assertEqual(stored["phaseRad"], frame.phase_rad)
        self.assertEqual(stored["meshesWorldM"]["left"], mesh.tolist())
        self.assertEqual(failure["nativeScalar"], float(evidence["cases"][0]["result"]["failure"]["nativeScalar"]))
        self.assertIs(evidence["cases"][0]["result"]["failure"]["lastControllerResult"]["finalTrial"]["frame"], frame)
        np.testing.assert_array_equal(frame.left_world_m, mesh)

    def test_every_common_writer_call_uses_the_sanitizing_wrapper(self):
        tree = ast.parse(Path(driver.__file__).read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id == "common_write"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(ast.unparse(calls[0].args[1]), "json_ready(value)")
        self.assertEqual(driver.ROOT.name, "v3")


if __name__ == "__main__":
    unittest.main(verbosity=2)
