"""Desktop ownership and admission tests; no solver, pip or Docker is run."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("rie_gui_jobs_under_test", ROOT / "gui/jobs.py")
jobs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = jobs
SPEC.loader.exec_module(jobs)


class NoWorkerThread:
    def __init__(self, *args, **kwargs):
        pass

    def start(self):
        pass


class JobTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / "examples").mkdir()
        (self.root / "examples/run_minimal_simulation.py").write_text("# test fixture\n", encoding="utf-8")
        (self.root / "examples/requirements.txt").write_text("numpy==2.3.2\n", encoding="utf-8")
        self.manager = jobs.JobManager(self.root, self.root / "base/python.exe")
        self.managers = [self.manager]
        self.addCleanup(self.cleanup)

    def cleanup(self):
        for manager in self.managers:
            if manager._current is not None:
                manager._release_repository_lock(manager._current)
        self.temporary.cleanup()

    def new_job(self, params=None, kind="simulation"):
        return self.manager._new_job(kind, jobs.validate_parameters(params) if kind == "simulation" else {})

    def environment(self, *, memory=True, docker=True):
        environment = self.manager._empty_environment()
        environment["dependencies"]["ready"] = True
        environment["memory"].update(admitted=memory, message="insufficient commit" if not memory else "ready")
        environment["docker"].update(image_ready=docker, message="Docker unavailable" if not docker else "ready")
        return environment

    def test_rejects_unknown_shell_values_and_nonfinite_numbers(self):
        for bad in ({"wing_case": "a; remove files"}, {"command": "anything"},
                    {"frequency_hz": float("nan")}, {"camber_scale": 0},
                    {"steps": True}, {"steps": 128}, {"mode": "rigid && command"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                jobs.validate_parameters(bad)

    def test_pythonw_uses_sibling_console_interpreter(self):
        manager = jobs.JobManager(self.root, self.root / "base/pythonw.exe")
        self.assertEqual(manager.base_python.name, "python.exe")

    @patch.object(jobs.threading, "Thread", NoWorkerThread)
    def test_immutable_requested_parameters_and_fresh_outputs(self):
        params = {"frequency_hz": 22.0}
        first = self.manager.start(params)
        params["frequency_hz"] = 40.0
        self.assertEqual(self.manager.status()["parameters"]["frequency_hz"], 22.0)
        saved = json.loads((Path(first["job_dir"]) / "requested_parameters.json").read_text())
        self.assertEqual(saved["parameters"]["frequency_hz"], 22.0)
        self.assertFalse(Path(first["output_dir"]).exists())
        self.manager._finish(self.manager._current, "cancelled")
        second = self.manager.start({"frequency_hz": 23.0})
        self.assertNotEqual(first["id"], second["id"])
        self.assertTrue(Path(first["job_dir"]).is_dir())

    @patch.object(jobs.threading, "Thread", NoWorkerThread)
    def test_one_job_across_managers_and_releases_lock(self):
        self.manager.start()
        other = jobs.JobManager(self.root, self.root / "base/python.exe")
        self.managers.append(other)
        with self.assertRaises(RuntimeError):
            other.install_environment()
        with self.assertRaises(RuntimeError):
            self.manager.start()
        self.manager._finish(self.manager._current, "cancelled")
        self.assertEqual(other.install_environment()["kind"], "setup")

    def test_repeated_cancel_only_writes_owned_marker(self):
        job = self.new_job()
        unrelated = self.root / "unrelated-container.txt"
        unrelated.write_text("keep", encoding="utf-8")
        with patch.object(jobs.subprocess, "Popen") as popen:
            self.assertEqual(self.manager.cancel()["stage"], "cancelling")
            self.assertEqual(self.manager.cancel()["stage"], "cancelling")
            popen.assert_not_called()
        self.assertTrue(job.cancel_file.is_file())
        self.assertEqual(unrelated.read_text(), "keep")

    def test_low_commit_prevents_any_native_launch(self):
        job = self.new_job({"mode": "coupled"})
        with patch.object(self.manager, "_probe_environment", return_value=self.environment(memory=False)), \
             patch.object(self.manager, "_run_logged") as run:
            self.manager._simulation_worker(job)
            run.assert_not_called()
        self.assertEqual(self.manager.status()["stage"], "failed")
        self.assertIn("commit", self.manager.status()["error"])

    def test_coupled_missing_docker_does_not_fall_back_to_rigid(self):
        job = self.new_job({"mode": "coupled"})
        with patch.object(self.manager, "_probe_environment", return_value=self.environment(docker=False)), \
             patch.object(self.manager, "_run_logged") as run:
            self.manager._simulation_worker(job)
            run.assert_not_called()
        self.assertEqual(self.manager.status()["stage"], "failed")
        self.assertIn("Coupled mode", self.manager.status()["error"])

    def test_zero_exit_and_completed_label_require_independent_validation(self):
        job = self.new_job()

        def recording(_job, command):
            self.assertIsInstance(command, list)
            self.assertEqual(command[0], str(self.manager.venv_python))
            self.assertIn("--cancel-file", command)
            job.output_dir.mkdir()
            (job.output_dir / "summary.json").write_text(json.dumps({"status": "completed", "completedNativeFrames": 12}))
            return 0

        with patch.object(self.manager, "_probe_environment", return_value=self.environment()), \
             patch.object(self.manager, "_run_logged", side_effect=recording), \
             patch.object(self.manager, "_validate_result", side_effect=ValueError("inconsistent wake data")):
            self.manager._simulation_worker(job)
        self.assertEqual(self.manager.status()["stage"], "failed")
        self.assertIn("inconsistent wake", self.manager.status()["error"])

    def test_system_site_packages_are_not_an_isolated_environment(self):
        self.manager.venv_dir.mkdir()
        probe = {"prefix": str(self.manager.venv_dir), "base_prefix": str(self.root / "base")}
        cfg = self.manager.venv_dir / "pyvenv.cfg"
        cfg.write_text("include-system-site-packages = true\n")
        self.assertFalse(self.manager._isolated_venv(probe))
        cfg.write_text("include-system-site-packages = false\n")
        self.assertTrue(self.manager._isolated_venv(probe))

    def test_setup_only_installs_to_verified_repository_venv(self):
        job = self.new_job(kind="setup")
        calls = []

        def probe(executable, wanted):
            return {"version": [3, 13, 7], "prefix": str(self.manager.venv_dir),
                    "base_prefix": str(self.root / "base"), "missing": [], "mismatched": [], "versions": {}}

        def command(_job, args):
            calls.append(args)
            if "venv" in args:
                self.manager.venv_python.parent.mkdir(parents=True)
                self.manager.venv_python.touch()
                (self.manager.venv_dir / "pyvenv.cfg").write_text("include-system-site-packages = false\n")
            return 0

        def refresh():
            self.manager._environment = self.environment()

        with patch.object(self.manager, "_probe_python", side_effect=probe), \
             patch.object(self.manager, "_run_logged", side_effect=command), \
             patch.object(self.manager, "_refresh_environment", side_effect=refresh):
            self.manager._install_worker(job)
        self.assertEqual(self.manager.status()["stage"], "completed")
        self.assertEqual(calls[0], [str(self.manager.base_python), "-I", "-B", "-m", "venv", str(self.manager.venv_dir)])
        self.assertEqual(calls[1][0], str(self.manager.venv_python))
        self.assertEqual(calls[1][-2:], ["--requirement", "examples/requirements.txt"])
        self.assertEqual(calls[2][-3:], ["pip", "--isolated", "check"])
        self.assertIn("--no-user", calls[1])

    def test_partial_results_and_frame_limits_remain_truthful(self):
        job = self.new_job()
        job.output_dir.mkdir()
        for name in ("configuration.json", "summary.json"):
            (job.output_dir / name).write_text(json.dumps({"status": "failed"}))
        (job.output_dir / "loads.csv").write_text("step,Fz_N\n0,0.001\n")
        (job.output_dir / "frames.jsonl").write_text("{\"step\":0}\n" * (jobs.MAX_FRAMES + 1))
        self.manager._finish(job, "failed", "native failed")
        result = self.manager.completed_results()
        self.assertEqual(result["job"]["stage"], "failed")
        self.assertEqual(len(result["frames"]), jobs.MAX_FRAMES)
        self.assertTrue(any("size limit" in message for message in result["errors"]))

    def test_saved_loader_never_launches_process(self):
        output = self.root / "saved"
        output.mkdir()
        summary = {"status": "completed", "nativeFramesRequested": 12, "mode": "rigid"}
        for name in ("configuration.json", "summary.json"):
            (output / name).write_text(json.dumps(summary))
        (output / "loads.csv").write_text("step,Fz_N\n0,0.001\n")
        (output / "frames.jsonl").write_text("{\"step\":0}\n")
        with patch.object(self.manager, "_validate_result", return_value={"passed": True}), \
             patch.object(jobs.subprocess, "Popen") as popen:
            result = self.manager.load_result(output)
        popen.assert_not_called()
        self.assertTrue(result["independent_validation"]["passed"])
        self.assertEqual(result["job"]["stage"], "completed")
        self.assertEqual(result["errors"], [])

    def test_present_sharpy_image_is_verified_without_network_pull(self):
        job = self.new_job(kind="setup")
        with patch.object(self.manager, "_probe_docker", return_value={"available": True, "image_ready": True}), \
             patch.object(self.manager, "_refresh_environment"), \
             patch.object(self.manager, "_run_logged") as run:
            self.manager._sharpy_setup_worker(job)
        run.assert_not_called()
        self.assertEqual(self.manager.status()["stage"], "completed")

    def test_sharpy_download_is_pinned_and_success_requires_digest_check(self):
        job = self.new_job(kind="setup")
        self.manager._environment["docker"]["image_ready"] = False
        with patch.object(self.manager, "_probe_docker", return_value={"available": True, "image_ready": False}), \
             patch.object(jobs.shutil, "which", return_value="docker-fixture"), \
             patch.object(self.manager, "_run_logged", return_value=0) as run, \
             patch.object(self.manager, "_refresh_environment"):
            self.manager._sharpy_setup_worker(job)
        run.assert_called_once_with(job, ["docker-fixture", "pull", jobs.SHARPY_IMAGE])
        self.assertEqual(self.manager.status()["stage"], "failed")
        self.assertIn("digest", self.manager.status()["error"])

    def test_saved_requested_parameters_must_match_native_configuration(self):
        with self.assertRaisesRegex(ValueError, "frequency_hz"):
            self.manager._validate_requested_configuration({"frequency_hz": 22.}, {"frequencyHz": 25.})
        with self.assertRaisesRegex(ValueError, "wing case"):
            self.manager._validate_requested_configuration({"wing_case": "S6_C1_baseline"},
                {"wingCase": "Curve_Example_105_SpanOnly"})


if __name__ == "__main__":
    unittest.main()
