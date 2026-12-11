"""Source/mock ownership tests and real separate-process cache isolation.

No aerodynamic/structural solver or Docker container is launched. These checks
cannot qualify a native scientific result; the real post-control two-container
prefix gate remains mandatory before parallel design cases.
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid
from types import SimpleNamespace

import worker_common as common
from worker_common import binding, read, write_new

HERE = Path(__file__).resolve().parent


def child(root, token):
    # Import only the protected original ownership helper. It does not launch a
    # native engine, attach a container or acquire/change any global lease.
    sys.path.insert(0, str(common.NAN_ROOT / "sources/native"))
    import family_support
    output = Path(root) / ("child_output_" + token)
    env = family_support.fresh_environment("mock-isolation/" + token, output, {})
    ready = Path(root) / (token + ".ready.json")
    write_new(ready, {"token": token, "pid": os.getpid(), "identity": common.process_identity(os.getpid()),
                      "env": env, "cacheRoot": str(Path(env["TEMP"]).parent)})
    start = time.monotonic()
    while not (Path(root) / "release").exists():
        if time.monotonic() - start > 60:
            raise TimeoutError("Mock process release not received")
        time.sleep(.05)
    return 0


class GrantTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="grant_", dir=HERE / "test_outputs")
        self.root = Path(self.directory.name)
        self.fake_nan = self.root / "nan"
        self.source = self.root / "source.txt"
        self.source.write_text("frozen mock source", encoding="utf-8")
        self.owner_path = self.root / "owner.json"
        self.token = "a" * 32
        self.campaign = "campaign_" + "b" * 32
        self.output = self.fake_nan / "runs/p_fresh/c_fresh"
        self.owner = {"schema": common.OWNER_SCHEMA, "status": "running",
            "campaignToken": self.campaign,
            "coordinatorIdentity": {"pid": 123, "rawCreationFILETIME": 456, "image": "mock.exe"},
            "sourceBindings": {str(self.source.resolve()): binding(self.source)},
            "grants": {self.token: {"workerToken": self.token, "campaignToken": self.campaign,
                "case": "control", "output": str(self.output), "status": "reserved"}}}
        self.owner_path.write_text(json.dumps(self.owner), encoding="utf-8")
        self.patcher = patch.object(common, "NAN_ROOT", self.fake_nan)
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.directory.cleanup()

    def validate(self, **changes):
        args = dict(owner_path=self.owner_path, case="control", output=self.output,
                    worker_token=self.token, live_check=lambda identity: identity)
        args.update(changes)
        return common.validate_grant(**args)

    def mutate(self, fn):
        fn(self.owner)
        self.owner_path.write_text(json.dumps(self.owner), encoding="utf-8")

    def test_exact_fresh_grant_passes(self):
        owner, grant = self.validate()
        self.assertEqual(owner["campaignToken"], self.campaign)
        self.assertEqual(grant["case"], "control")

    def test_other_case_rejected(self):
        with self.assertRaises(ValueError): self.validate(case="other")

    def test_other_output_rejected(self):
        with self.assertRaises(ValueError): self.validate(output=self.output.with_name("other"))

    def test_unregistered_token_rejected(self):
        with self.assertRaises(ValueError): self.validate(worker_token="c" * 32)

    def test_probe_role_cannot_be_smuggled(self):
        with self.assertRaises(ValueError): self.validate(isolation_probe=True)

    def test_stopped_owner_rejected(self):
        self.mutate(lambda owner: owner.update(status="completed"))
        with self.assertRaises(ValueError): self.validate()

    def test_changed_source_rejected(self):
        self.source.write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError): self.validate()

    def test_existing_output_rejected(self):
        self.output.mkdir(parents=True)
        with self.assertRaises(ValueError): self.validate()

    def test_missing_completed_control_argument_rejected(self):
        self.mutate(lambda owner: owner["grants"][self.token].update(control="some_control"))
        with self.assertRaises(ValueError): self.validate()

    def test_nonlive_coordinator_rejected(self):
        def reject(identity): raise ValueError("mock nonlive")
        with self.assertRaises(ValueError): self.validate(live_check=reject)

    def test_case_path_cannot_escape_study_runs(self):
        escape = self.root / "outside/c_fresh"
        self.mutate(lambda owner: owner["grants"][self.token].update(output=str(escape)))
        with self.assertRaises(ValueError): self.validate(output=escape)

    def test_duplicate_claim_is_exclusively_rejected(self):
        path = self.root / "claim.json"
        write_new(path, {"worker": "first"})
        with self.assertRaises(FileExistsError): write_new(path, {"worker": "duplicate"})
        self.assertEqual(read(path)["worker"], "first")

    def test_parent_control_exit_witness_required(self):
        with self.assertRaises(ValueError):
            common.verify_control_parent_exit(self.owner, self.root / "control", {"workerToken": "q"})

    def trusted_fixture(self):
        control = self.fake_nan / "runs/p_prior/c_completed_control"
        control.mkdir(parents=True)
        for name in ("run_manifest.json", "sensitivity_assessment.json"):
            (control / name).write_text(json.dumps({"mockFixtureOnly": True}), encoding="utf-8")
        source_bindings = {str(self.source.resolve()): binding(self.source)}
        outputs = {str(control / name): binding(control / name)
                   for name in ("run_manifest.json", "sensitivity_assessment.json")}
        result = {"campaignToken": "closed_prior_campaign", "workerToken": "old_control_worker",
                  "adapterSourceBindings": source_bindings, "outputBindings": outputs}
        (control / "worker_result.json").write_text(json.dumps(result), encoding="utf-8")
        parent = {"schema": "actual-retained-isolated-nan-child-exit-v1",
                  "actualRetainedPopenWaitReturned": True, "actualExitCode": 0,
                  "campaignToken": result["campaignToken"], "workerToken": result["workerToken"],
                  "output": str(control)}
        (control / "actual_retained_child_exit.json").write_text(json.dumps(parent), encoding="utf-8")
        def bound(path): return {"path": str(Path(path).resolve()), **binding(path)}
        barrier = self.root / "old_barrier.json"
        barrier.write_text(json.dumps({"mockFixtureOnly": True}), encoding="utf-8")
        probes = []
        for index in (1, 2):
            path = self.root / ("old_probe_" + str(index) + ".json")
            path.write_text(json.dumps({"mockFixtureOnly": True}), encoding="utf-8")
            probes.append(bound(path))
        isolation = self.root / "old_isolation.json"
        isolation.write_text(json.dumps({"schema": "actual-closed-parallel-native-isolation-v1",
            "nativeParallelIsolationPassed": True, "bothActualRetainedChildExitCodesZero": True,
            "bothPrefixSourceEquivalent": True, "actualConcurrentNativeContainersProven": bound(barrier),
            "probeResults": probes}), encoding="utf-8")
        reference = {"schema": "verified-closed-nan-control-reference-v1", "controlOutput": str(control),
            "sourceCampaignToken": result["campaignToken"],
            "workerResultBinding": bound(control / "worker_result.json"),
            "actualParentExitBinding": bound(control / "actual_retained_child_exit.json"),
            "assessmentBinding": bound(control / "sensitivity_assessment.json"),
            "manifestBinding": bound(control / "run_manifest.json"),
            "outputBindings": outputs, "sourceBindings": source_bindings,
            "nativeIsolationAssessmentBinding": bound(isolation)}
        path = self.root / "trusted_reference.json"
        path.write_text(json.dumps(reference), encoding="utf-8")
        ref_binding = bound(path)
        owner = {"campaignToken": "fresh_recovery_campaign", "trustedControlReference": ref_binding,
                 "sourceBindings": {str(path.resolve()): binding(path)},
                 "closedControlExecution": reference["actualParentExitBinding"]}
        grant = {"trustedControlReference": ref_binding}
        return owner, grant, control, result, path

    def test_prior_campaign_control_rejected_without_explicit_grant_reference(self):
        owner, grant, control, result, path = self.trusted_fixture()
        with self.assertRaises(ValueError):
            common.verify_trusted_control_reference(owner, {}, control, result)

    def test_prior_closed_reference_metadata_exact_bindings_pass(self):
        owner, grant, control, result, path = self.trusted_fixture()
        verified = common.verify_trusted_control_reference(owner, grant, control, result)
        execution = common.verify_control_parent_exit(owner, control, result, trusted_reference=verified)
        self.assertEqual(execution["campaignToken"], result["campaignToken"])

    def test_prior_reference_actual_parent_nonzero_rejected(self):
        owner, grant, control, result, path = self.trusted_fixture()
        parent = control / "actual_retained_child_exit.json"
        value = read(parent)
        value["actualExitCode"] = 1
        parent.write_text(json.dumps(value), encoding="utf-8")
        with self.assertRaises(ValueError):
            common.verify_trusted_control_reference(owner, grant, control, result)

    def test_prior_reference_must_be_sealed_by_new_packet(self):
        owner, grant, control, result, path = self.trusted_fixture()
        owner["sourceBindings"] = {}
        with self.assertRaises(ValueError):
            common.verify_trusted_control_reference(owner, grant, control, result)

    def test_prior_reference_source_mutation_rejected(self):
        owner, grant, control, result, path = self.trusted_fixture()
        self.source.write_text("changed protected original source", encoding="utf-8")
        with self.assertRaises(ValueError):
            common.verify_trusted_control_reference(owner, grant, control, result)

    def mock_prefix(self, perturb=False):
        import numpy as np
        from probe_analysis import compare_prefix
        case, control = self.root / "case", self.root / "control"
        criteria = self.root / "criteria.json"
        criteria.write_text(json.dumps({"sourceEquivalence": {
            "absoluteTolerance": 1e-12, "relativeTolerance": 1e-10}}), encoding="utf-8")
        for directory, length in ((case, 3), (control, 5)):
            (directory / "raw_outputs").mkdir(parents=True)
            with gzip.open(directory / "raw_outputs/accepted_frames.jsonl.gz", "wt", encoding="utf-8") as stream:
                for i in range(length):
                    frame = {"step": i, "timestampS": i * .001, "unwrappedPhaseRad": i * .1,
                             "physical": [i, i + (1e-3 if perturb and directory == case and i == 1 else 0)],
                             "sameTimeCoupling": {"converged": True, "iterations": [{
                                 "generalizedLoadGate": {"passed": True},
                                 "actualFullMeshChangeGate": {"passed": True}}]}}
                    stream.write(json.dumps(frame) + "\n")
            for name, count in (("history.csv", length), ("accepted_quarters.csv", (length-1)*4+1)):
                with (directory / name).open("w", newline="", encoding="utf-8") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(["step", "time_s", "actual"])
                    writer.writerows((i, i * .00025, i * .02) for i in range(count))
        fake = SimpleNamespace(frame_fields=lambda frame: {"physical": frame["physical"]},
                               numeric=lambda values: np.asarray(values).ravel().tolist())
        return compare_prefix(case, control, fake, criteria)

    def test_mock_prefix_uses_exact_three_frames_nine_quarters(self):
        result = self.mock_prefix()
        self.assertTrue(result["sourceEquivalencePassed"])
        self.assertEqual(result["comparedAcceptedFrames"], 3)
        self.assertEqual(result["comparedAcceptedQuarterRows"], 9)
        self.assertFalse(result["fullStudyCaseCompleted"])

    def test_mock_prefix_detects_physical_field_difference(self):
        self.assertFalse(self.mock_prefix(perturb=True)["sourceEquivalencePassed"])

    def test_mock_probe_barrier_releases_only_exact_two_worker_tokens(self):
        from run_worker import probe_transport
        class FakeSession:
            def __init__(self):
                self.name = "v5-coupling-guard-mock-only"
                self.process = SimpleNamespace(pid=999, poll=lambda: None)
            def __enter__(self): return self
            def close(self): raise AssertionError("Valid mock barrier should not close transport")
        identity = common.process_identity(os.getpid())
        owner = {"campaignToken": self.campaign, "coordinatorIdentity": identity}
        args = SimpleNamespace(worker_token=self.token, output=self.root / "probe",
                               campaign_owner=self.owner_path)
        args.output.mkdir()
        write_new(self.root / "probe_barrier_release.json", {
            "schema": "isolated-nan-probe-release-v1", "campaignToken": self.campaign,
            "workerTokens": [self.token, "d" * 32],
            "actualConcurrentDockerPresenceConfirmed": True})
        wrapped = probe_transport(FakeSession, args, owner)
        session = wrapped()
        self.assertIs(session.__enter__(), session)
        ready = read(args.output / "probe_ready.json")
        self.assertEqual(ready["workerToken"], self.token)
        self.assertEqual(ready["containerName"], session.name)


def actual_process_cache_check(root):
    directory = Path(root) / ("processes_" + uuid.uuid4().hex[:10])
    directory.mkdir()
    tokens = ["first_" + uuid.uuid4().hex[:8], "second_" + uuid.uuid4().hex[:8]]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="1", OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="4")
    processes = []
    try:
        for token in tokens:
            command = [sys.executable, "-B", str(Path(__file__).resolve()), "--child", str(directory), token]
            processes.append(subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                             text=True, env=env, creationflags=subprocess.CREATE_NO_WINDOW))
        started = time.monotonic()
        while not all((directory / (token + ".ready.json")).exists() for token in tokens):
            if any(process.poll() is not None for process in processes):
                raise RuntimeError("Mock isolation child exited before both were ready")
            if time.monotonic() - started > 60:
                raise TimeoutError("Mock children did not become ready")
            time.sleep(.05)
        ready = [read(directory / (token + ".ready.json")) for token in tokens]
        assert len({row["pid"] for row in ready}) == 2
        assert len({row["cacheRoot"] for row in ready}) == 2
        for key in ("TEMP", "TMP", "NUMBA_CACHE_DIR", "MPLCONFIGDIR"):
            assert len({row["env"][key] for row in ready}) == 2
            assert all(Path(row["env"][key]).is_dir() for row in ready)
        assert all(process.poll() is None for process in processes)
        (directory / "release").write_text("release mock processes only\n", encoding="utf-8")
        results = []
        for process in processes:
            stdout, stderr = process.communicate(timeout=30)
            results.append(dict(actualExitCode=process.returncode, retainedPopenWaitReturned=True,
                                launcherPid=process.pid, stdout=stdout, stderr=stderr))
        assert all(row["actualExitCode"] == 0 for row in results)
        return dict(actualTwoOSProcessesOverlapped=True, distinctPrivateCacheDirectories=True,
                    childReadiness=ready, actualRetainedExits=results,
                    nativeSolverLaunched=False, scientificEquivalenceEstablished=False)
    finally:
        (directory / "release").write_text("release mock processes only\n", encoding="utf-8")
        for process in processes:
            if process.poll() is None:
                process.wait(timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child", nargs=2)
    args = parser.parse_args()
    if args.child:
        return child(*args.child)
    out = HERE / "test_outputs"
    out.mkdir(exist_ok=True)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(GrantTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    process_evidence = actual_process_cache_check(out) if result.wasSuccessful() else None
    receipt = dict(schema="isolated-nan-worker-source-mock-checks-v1", checkedUtc=common.utc(),
                   testsRun=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                   sourceMockChecksPassed=result.wasSuccessful(), actualProcessCacheCheck=process_evidence,
                   nativeExecuted=False, nativeParallelEquivalenceProven=False,
                   realPostControlTwoContainerProbeRequired=True,
                   workerSources={str(path.resolve()): binding(path) for path in HERE.glob("*.py")})
    target = out / ("worker_checks_" + uuid.uuid4().hex[:10] + ".json")
    write_new(target, receipt)
    print(json.dumps({"receipt": str(target), "sourceMockChecksPassed": result.wasSuccessful(),
                      "nativeExecuted": False}), flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
