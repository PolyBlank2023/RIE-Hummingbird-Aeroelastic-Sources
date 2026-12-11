"""Focused actual geometry/configuration and operational fixtures; no solvers."""
from __future__ import annotations
import ast
from contextlib import redirect_stdout
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import family_support as support
import family_interface as interface_module
from family_configuration import FamilyConfig, BASE_CONFIG, study

spec = importlib.util.spec_from_file_location("nan_families_geometry_fixtures", support.EV / "test_elastic_interface.py")
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
ROWS = study()["caseMatrix"]


def config(row):
    values = json.loads(BASE_CONFIG.read_text(encoding="utf-8-sig"))
    values.update(steps_per_cycle=640, cycle_count=3,
                  case_dat=row["caseDat"], frequency_hz=row["frequencyHz"])
    return FamilyConfig.from_dict(values)


class GeometryAndFrozenMethod(unittest.TestCase):
    def setUp(self):
        guard = patch.dict(sys.modules, {"modern_external_bridge": SimpleNamespace(MeshFrame=fixtures.Mesh)})
        guard.start()
        self.addCleanup(guard.stop)

    def test_fresh_control_geometry_rates_and_generalized_loads_exact(self):
        values = fixtures.config()
        values["cycle_count"] = 3
        old = interface_module.frozen.ElasticRigInterface(values)
        new = interface_module.FamilyRigInterface(config(ROWS[0]))
        self.assertEqual(old.initialize_request(), new.initialize_request())
        for step in (0, 1, 137, 829, 1703, 2560, 5117, 7680):
            for scale in (0., 1.):
                t, states = fixtures.state_at(new, step, scale)
                a, b = old.frame_at(t, states), new.frame_at(t, states)
                for side in ("left", "right"):
                    for channel in (side + "_world_m",):
                        np.testing.assert_array_equal(getattr(a, channel), getattr(b, channel))
                    np.testing.assert_array_equal(a.elastic_mesh_world_m[side], b.elastic_mesh_world_m[side])
                    np.testing.assert_array_equal(a.elastic_rate_world_mps[side], b.elastic_rate_world_mps[side])
                    for x, y in zip(old.elastic_jacobians_at(side, t), new.elastic_jacobians_at(side, t)):
                        np.testing.assert_array_equal(x, y)
                raw = fixtures.actual_raw(a)
                p, pe = old.loads_from_raw(raw, states, t)
                q, qe = new.loads_from_raw(raw, states, t)
                for side in ("left", "right"):
                    np.testing.assert_array_equal(p[side], q[side])
                    self.assertEqual(pe[side], qe[side])

    def test_all_29_actual_geometry_channels_and_native_init_payloads(self):
        for row in ROWS:
            i = interface_module.FamilyRigInterface(config(row))
            g = row["geometry"]
            area = interface_module.frozen._frozen.material_geometry.planform_area(i.case)
            self.assertAlmostEqual(i.case.semi_span_m, g["lengthMm"] / 1000, places=15)
            self.assertAlmostEqual(i.case.root_chord_m, g["rootChordMm"] / 1000, places=15)
            self.assertAlmostEqual(i.case.tip_chord_m, g["tipChordMm"] / 1000, places=15)
            self.assertEqual(i.case.camber_angle_deg, g["modelCamberDeg"])
            self.assertAlmostEqual(area * 1e6, g["actualNominalAreaMm2"], places=10)
            self.assertEqual(i.dt, 1 / (row["frequencyHz"] * 640))
            self.assertEqual(i.resolved["num_intervals"], 1920)
            self.assertEqual(i.resolved["max_wake_rows"], 1280)
            for side in ("left", "right"):
                req = i.initialize_request()[side]
                self.assertEqual(req["spanM"], i.case.semi_span_m)
                self.assertEqual(req["meanChordM"], area / i.case.semi_span_m)
                self.assertEqual(req["dtS"], i.dt / 4)
                self.assertEqual(req["numSteps"], 7680)
                self.assertEqual(req["elements"], 10)
            t, states = fixtures.state_at(i, 829)
            frame = i.frame_at(t, states)
            for side in ("left", "right"):
                a = getattr(frame, side + "_world_m")
                self.assertEqual(a.shape, (21, 9, 3))
                self.assertTrue(np.isfinite(a).all())
                self.assertTrue(np.isfinite(frame.elastic_rate_world_mps[side]).all())

    def test_beta_is_consumed_by_actual_membrane_mesh_not_only_metadata(self):
        rows = [row for row in ROWS if not row["control"] and row["geometry"]["lengthMm"] == 70
                and row["geometry"]["rootChordMm"] == 25 and row["geometry"]["tipChordMm"] == 25]
        self.assertEqual({row["geometry"]["modelCamberDeg"] for row in rows}, {5, 10, 15, 18, 20, 22})
        peak = []
        for row in sorted(rows, key=lambda r: r["geometry"]["modelCamberDeg"]):
            i = interface_module.FamilyRigInterface(config(row))
            points = interface_module.frozen._frozen.material_geometry.neutral_wing_mesh(i.case, "right", 21, 9).points
            peak.append(max(p[2] for strip in points for p in strip))
        self.assertTrue(all(b > a for a, b in zip(peak, peak[1:])))

    def test_unrelated_settings_and_undeclared_geometry_rejected(self):
        base = config(ROWS[0])
        from dataclasses import replace
        for key, value in (("stiffness_scale", 1.), ("membrane_flexibility", .2),
                           ("span_panels", 12), ("chord_panels", 6),
                           ("structural_substeps", 2), ("steps_per_cycle", 320),
                           ("cycle_count", 1), ("flap_amplitude_deg", 80),
                           ("frequency_hz", 21.), ("case_dat", str(HERE / "case.dat"))):
            with self.assertRaises(ValueError):
                replace(base, **{key: value}).resolved()

    def test_exact_copy_inverse_and_numerical_loop_ast(self):
        journal = support.load(HERE / "copy_journal.json")
        for item in journal["files"]:
            value = Path(item["new"]).read_text(encoding="utf-8")
            self.assertEqual(support.sha(item["original"]), item["originalSha256"])
            for row in reversed(item["changes"]):
                self.assertEqual(value.count(row["new"]), row["count"])
                value = value.replace(row["new"], row["old"])
            self.assertEqual(value, Path(item["original"]).read_text(encoding="utf-8"))
        old = ast.parse((support.AR / "coupled_backend_ar.py").read_text(encoding="utf-8"))
        new = ast.parse((HERE / "coupled_backend_families.py").read_text(encoding="utf-8"))
        a = {n.name: n for n in old.body if isinstance(n, ast.FunctionDef)}
        b = {n.name: n for n in new.body if isinstance(n, ast.FunctionDef)}
        for name in a.keys() - {"source_bindings", "run"}:
            self.assertEqual(ast.dump(a[name]), ast.dump(b[name]), name)
        loops = lambda node: [ast.dump(n) for n in ast.walk(node) if isinstance(n, (ast.For, ast.While))]
        self.assertEqual(loops(a["run"]), loops(b["run"]))


class OperationalBoundaries(unittest.TestCase):
    def test_original_resource_floors_unchanged(self):
        with patch.object(support, "resources", return_value=dict(availablePhysicalGiB=40., commitHeadroomGiB=25., DfreeGiB=51.)):
            self.assertEqual(support.admit(29)["DfreeRequiredGiB"], 50.)
        for values in (dict(availablePhysicalGiB=7.99, commitHeadroomGiB=25., DfreeGiB=51.),
                       dict(availablePhysicalGiB=40., commitHeadroomGiB=5.99, DfreeGiB=51.),
                       dict(availablePhysicalGiB=40., commitHeadroomGiB=25., DfreeGiB=49.99)):
            with patch.object(support, "resources", return_value=values), self.assertRaises(RuntimeError):
                support.admit(1)

    def test_dry_driver_queries_no_resources_processes_docker_or_backend(self):
        spec = importlib.util.spec_from_file_location("nan_families_dry_driver", HERE / "run_study.py")
        driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        with patch.object(support, "resources", side_effect=AssertionError("resource query in dry run")), \
             patch.object(support, "native_inventory", side_effect=AssertionError("Docker query in dry run")), \
             patch.object(support, "fluent_closed", side_effect=AssertionError("process query in dry run")), \
             patch.object(driver, "backend_module", side_effect=AssertionError("native import in dry run")), \
             redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(driver.main([]), 0)
        plan = json.loads(stream.getvalue())
        self.assertEqual(len(plan["plannedCases"]), 29)
        self.assertFalse(plan["nativeLaunched"])
        self.assertFalse(plan["resourceAndProcessQueriesPerformed"])

    def test_missing_or_unproven_fluent_closure_rejected_without_observation(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            support.fluent_closed(HERE / "not-a-real-proof.json")

    def test_actual_closure_contract_accepts_resource_exit_not_scientific_pass(self):
        # Synthetic file/metadata fixtures only. No host/Docker/process queries.
        with tempfile.TemporaryDirectory(dir=HERE, prefix="closure_fixture_") as folder:
            new = Path(folder) / "new"
            old = Path(folder) / "old"
            (new / "analysis").mkdir(parents=True)
            (new / "sources").mkdir()
            (old / "runs/one").mkdir(parents=True)
            waiter = new / "sources/wait_then_run_native.py"
            waiter.write_text("# source-only closure fixture\n", encoding="utf-8")
            source = old / "registration.json"
            source.write_text("{}", encoding="utf-8")
            bind = lambda p: {"path": str(p), **support.binding(p)}
            rows = [dict(label="driver_" + str(i), pid=100 + i,
                         rawCreationFILETIME=134370550785925331 + i,
                         image="fixture-python.exe", sourceReceipt=bind(source)) for i in range(3)]
            registration = new / "analysis/registration.json"
            registration.write_text(json.dumps(dict(aggregateDrivers=rows)), encoding="utf-8")
            owner = old / "runs/one/owner.json"
            owner.write_text(json.dumps(dict(label="case", solverLaunched=True,
                                             ownershipReleased=True, actualLauncherExitCode=1)), encoding="utf-8")
            proof = dict(schema="actual-current-fluent-driver-resource-closure-v1",
                         campaignRoot=str(old), newStudyRoot=str(new),
                         allAggregateDriversActuallyExited=True,
                         aggregateDrivers=[dict(row, actualExitCode=1,
                                                exitReadFromRetainedProcessHandle=True) for row in rows],
                         actualSolverOwnerCount=1,
                         allLaunchedSolverOwnersOwnershipReleased=True,
                         solverOwnerReceipts=[dict(binding=bind(owner), label="case",
                                                   actualLauncherExitCode=1, forcedCleanupRecorded=True)],
                         resourceClosureOnly=True, noCFDScientificGatePromoted=True,
                         sourceBinding=bind(waiter), registration=bind(registration))
            path = new / "analysis/current_fluent_drivers_actual_closure.json"
            path.write_text(json.dumps(proof), encoding="utf-8")
            with patch.object(support, "ROOT", new), patch.object(support, "FLUENT", old), \
                 patch.object(support, "fresh_fluent_process_absence", return_value={"actualProcesses": []}):
                self.assertTrue(support.fluent_closed(path)["resourceClosureOnly"])
                bad = copy.deepcopy(proof)
                bad["aggregateDrivers"][1]["exitReadFromRetainedProcessHandle"] = False
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    support.fluent_closed(path)
                path.write_text(json.dumps(proof), encoding="utf-8")
                owner.write_text(json.dumps(dict(label="case", solverLaunched=True,
                                                 ownershipReleased=False, actualLauncherExitCode=1)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    support.fluent_closed(path)

    def test_native_packages_not_imported_by_source_checks(self):
        self.assertFalse(any(name == "pterasoftware" or name.startswith("pterasoftware.")
                             or name == "sharpy" or name.startswith("sharpy.") for name in sys.modules))


def main():
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    receipt = dict(schema="nan-five-family-source-geometry-checks-v1", completedUtc=support.utc(),
                   sourceChecksPassed=result.wasSuccessful(), nativeExecuted=False,
                   checksRun=result.testsRun, failureCount=len(result.failures), errorCount=len(result.errors),
                   checksLog=stream.getvalue(), actualGeometryInputsChecked=len(ROWS),
                   noNativeSolverOrPteraImport=True,
                   sourceBindings=support.source_bindings(include_readiness=False))
    support.write(HERE / "source_checks.json", receipt)
    print(json.dumps({key: receipt[key] for key in ("sourceChecksPassed", "nativeExecuted", "checksRun", "failureCount", "errorCount")}))
    if not result.wasSuccessful():
        print(stream.getvalue())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
