"""Execute one coordinator-granted Nan case in a separate native Python process.

Dry by default. --launch requires a live creation-bound owner, an exact one-use
grant, source bindings and the original global leases held by that coordinator.
The aerodynamic/structural backend, model, numerical settings and analysis are
imported unchanged from the protected Nan source packet.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout, redirect_stderr
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

from worker_common import (NAN_ROOT, NATIVE_PYTHON, binding, process_identity, read,
                           utc, validate_grant, verify_bindings,
                           verify_closed_control, verify_control_parent_exit,
                           verify_trusted_control_reference,
                           require_live_identity, write_atomic, write_new)

HERE = Path(__file__).resolve().parent
ORIGINAL = NAN_ROOT / "sources/native"
OUTPUT_BINDINGS = ("run_manifest.json", "resolved_config.json", "history.csv",
                   "accepted_quarters.csv", "sensitivity_assessment.json",
                   "raw_outputs/accepted_frames.jsonl.gz", "metrics.json",
                   "worker_ownership.json")


def load_original():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ORIGINAL))
    import family_support as support
    import run_study
    if Path(support.__file__).resolve() != (ORIGINAL / "family_support.py").resolve():
        raise ValueError("Original ownership/numerical source import escaped its bound path")
    if Path(run_study.__file__).resolve() != (ORIGINAL / "run_study.py").resolve():
        raise ValueError("Original backend loader import escaped its bound path")
    return support, run_study


def check_original_sources(owner, support):
    source_ready = read(ORIGINAL / "SOURCE_READY.json")
    if not (source_ready.get("sourceChecksPassed") is True
            and source_ready.get("nativeExecuted") is False
            and source_ready.get("sourceMockGeometryChecksPassed") is True):
        raise ValueError("Original source readiness checks are absent")
    verify_bindings(source_ready["sourceBindings"])
    sources = support.source_bindings()
    for path, expected in sources.items():
        if owner["sourceBindings"].get(path) != expected:
            raise ValueError("Coordinator does not bind every original source: " + path)
    for path in (HERE / "run_worker.py", HERE / "worker_common.py", HERE / "probe_analysis.py"):
        if owner["sourceBindings"].get(str(path.resolve())) != binding(path):
            raise ValueError("Coordinator does not bind this worker adapter: " + str(path))
    return sources


def check_global_leases(owner, support):
    for path in support.LOCKS:
        lease = read(path)
        if (lease.get("identity") != owner["campaignToken"]
                or lease.get("pid") != owner["coordinatorIdentity"]["pid"]):
            raise ValueError("Original global lease is not held by the actual coordinator: " + str(path))
    foreign = [str(path) for path in support.FOREIGN_LOCKS if path.exists()]
    if foreign:
        raise ValueError("Foreign native leases must be preserved: " + json.dumps(foreign))


def probe_transport(original_class, args, owner):
    """Add only a start barrier; original transport/SHARPy model remains inherited."""
    class SimultaneousProbeSession(original_class):
        def __enter__(self):
            entered = super().__enter__()
            ready = dict(schema="isolated-nan-probe-ready-v1", createdUtc=utc(),
                         campaignToken=owner["campaignToken"], workerToken=args.worker_token,
                         containerName=self.name, dockerClientPid=self.process.pid,
                         processIdentity=process_identity(os.getpid()))
            write_new(args.output.resolve() / "probe_ready.json", ready)
            release_path = args.campaign_owner.resolve().parent / "probe_barrier_release.json"
            started = time.monotonic()
            try:
                while True:
                    require_live_identity(owner["coordinatorIdentity"])
                    if self.process.poll() is not None:
                        raise RuntimeError("Owned probe Docker client exited before concurrent release")
                    abort_path = release_path.with_name("probe_barrier_abort.json")
                    if abort_path.exists():
                        abort = read(abort_path)
                        if (abort.get("schema") != "isolated-nan-probe-abort-v1"
                                or abort.get("campaignToken") != owner["campaignToken"]
                                or args.worker_token not in abort.get("workerTokens", [])):
                            raise ValueError("Probe abort receipt is not bound to this owned diagnostic")
                        raise RuntimeError("Owned diagnostic aborted before barrier release: " + abort["reason"])
                    if release_path.exists():
                        release = read(release_path)
                        if not (release.get("schema") == "isolated-nan-probe-release-v1"
                                and release.get("campaignToken") == owner["campaignToken"]
                                and args.worker_token in release.get("workerTokens", [])
                                and len(set(release["workerTokens"])) == 3
                                and release.get("requiredIsolationWorkers") == 3
                                and owner.get("requiredIsolationWorkers") == 3
                                and release.get("actualConcurrentDockerPresenceConfirmed") is True):
                            raise ValueError("Simultaneous probe barrier is not valid for this campaign")
                        return entered
                    if time.monotonic() - started > 300:
                        raise TimeoutError("Simultaneous probe barrier did not release in 300 seconds")
                    time.sleep(.25)
            except BaseException:
                self.close()
                from run_study import support as original_support
                final = original_support.frozen.absent(self.name)
                write_atomic(args.output.resolve() / "worker_ownership.json",
                             dict(containerName=self.name, dockerClientPid=self.process.pid,
                                  nativeClosed=self.process.poll() is not None,
                                  actualDockerClientExitCode=self.process.poll(),
                                  ownedContainerFinalCheck=final,
                                  status="probe_start_barrier_failed_after_owned_close"))
                raise
    return SimultaneousProbeSession


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--campaign-owner", required=True, type=Path)
    parser.add_argument("--worker-token", required=True)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--isolation-probe", action="store_true")
    args = parser.parse_args(argv)
    output = args.output.resolve()
    owner, grant = validate_grant(args.campaign_owner, args.case, output,
                                  args.worker_token, args.control,
                                  isolation_probe=args.isolation_probe)
    support, original_driver = load_original()
    sources = check_original_sources(owner, support)
    study = read(NAN_ROOT / "study.json")
    rows = [row for row in study["caseMatrix"] if row["name"] == args.case]
    if len(rows) != 1:
        raise ValueError("The worker must execute one exact predeclared case")
    row = rows[0]
    if args.isolation_probe and (not row["control"] or args.control is None):
        raise ValueError("Real isolation probes require unchanged control input and completed full control")
    if not args.isolation_probe and bool(row["control"]) != (args.control is None):
        raise ValueError("Only the fresh control may run without a completed control")
    if args.control is not None:
        control_result = verify_closed_control(args.control)
        trusted_reference = verify_trusted_control_reference(owner, grant, args.control, control_result)
        verify_control_parent_exit(owner, args.control, control_result,
                                   trusted_reference=trusted_reference)
    plan = dict(schema="isolated-nan-worker-plan-v1", createdUtc=utc(),
                nativeLaunched=False, case=args.case, output=str(output),
                workerToken=args.worker_token, campaignToken=owner["campaignToken"],
                originalNumericalSourcePacket=str(ORIGINAL),
                isolationProbe=args.isolation_probe,
                modelOrResolutionChanged=False, sourceBindingsVerified=True,
                explicitLaunchRequired=True)
    if not args.launch:
        print(json.dumps(plan, indent=2), flush=True)
        return 0
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise ValueError("The exact pinned native Python is required")
    check_global_leases(owner, support)
    claim_path = args.campaign_owner.resolve().parent / "worker_claims" / (args.worker_token + ".json")
    claim = dict(schema="one-use-isolated-nan-worker-claim-v1", createdUtc=utc(),
                 case=args.case, output=str(output), workerToken=args.worker_token,
                 campaignToken=owner["campaignToken"], processIdentity=process_identity(os.getpid()))
    write_new(claim_path, claim)
    result = dict(schema="isolated-nan-worker-result-v1", startedUtc=utc(),
                  case=args.case, output=str(output), workerToken=args.worker_token,
                  campaignToken=owner["campaignToken"], control=bool(row["control"] and not args.isolation_probe),
                  isolationProbe=args.isolation_probe,
                  role="isolation_probe" if args.isolation_probe else "study_case",
                  processIdentity=claim["processIdentity"], status="failed",
                  actualDriverExitCode=1, ownershipReleased=False, nativeLaunched=False,
                  actualRetainedParentExitRequired=True, modelOrResolutionChanged=False,
                  originalSources=sources, adapterSourceBindings=owner["sourceBindings"])
    code = 1
    try:
        result["resourceAdmission"] = support.admit(1)
        result["baseline"] = support.baseline_closed()
        # Separate OS processes keep environment, imported modules, native state,
        # NumPy/Numba state and callbacks disjoint. Existing helper creates unique
        # D: cache roots without touching any original or other worker cache.
        environment = support.fresh_environment(owner["campaignToken"] + "/" + args.worker_token,
                                                 output, owner["sourceBindings"])
        result["environmentOverrides"] = environment
        backend = original_driver.backend_module()
        if args.isolation_probe:
            backend.GuardedSharpySession = probe_transport(backend.GuardedSharpySession, args, owner)
        backend.validate_generated_output_paths(output)
        verify_bindings(owner["sourceBindings"])
        result["nativeLaunched"] = True
        print(json.dumps({"phase": "isolated_native_case_started", **plan,
                          "nativeLaunched": True, "environmentOverrides": environment}), flush=True)
        returned = backend.run(output, steps_per_cycle=640, cycles=3,
                               interval_limit=2 if args.isolation_probe else None,
                               policy_path=support.CPL / "v3/coupling_policy.json",
                               wall_budget_s=study["wallBudgetPerCaseS"], study_case=row)
        result["nativeResult"] = returned
        verify_bindings(owner["sourceBindings"])
        own = read(output / "worker_ownership.json")
        closed = (own.get("nativeClosed") is True
                  and own.get("actualDockerClientExitCode") == 0
                  and own.get("ownedContainerFinalCheck", {}).get("confirmedAbsent") is True)
        result["ownershipReleased"] = closed
        if returned.get("status") != "completed" or not closed:
            raise RuntimeError("Actual native case or owned worker closure failed; preserve all evidence")
        import analyze_families
        if args.isolation_probe:
            from probe_analysis import compare_prefix
            metrics = read(output / "metrics.json")
            if not (metrics.get("acceptedPhysicalIntervals") == 2
                    and metrics.get("acceptedRecordedFrames") == 3
                    and metrics.get("acceptedRecordedNativeQuarterRows") == 9
                    and metrics.get("completeFullResearchHorizon") is False):
                raise ValueError("Actual probe prefix counts/horizon differ from declaration")
            assessment = compare_prefix(output, args.control, analyze_families, support.CRITERIA)
            write_new(output / "probe_assessment.json", assessment)
            result["assessmentPassed"] = assessment["sourceEquivalencePassed"]
        else:
            assessment = analyze_families.analyze(output, support.BASELINE if row["control"] else args.control,
                                                 control=bool(row["control"]))
            result["assessmentPassed"] = bool(assessment.get("admitNextCase"))
        if not result["assessmentPassed"]:
            raise RuntimeError("Full physical source-equivalence control failed; design cases forbidden")
        names = [name for name in OUTPUT_BINDINGS if not args.isolation_probe or name != "sensitivity_assessment.json"]
        if args.isolation_probe:
            names.extend(("probe_assessment.json", "probe_ready.json"))
        result["outputBindings"] = {str(output / name): binding(output / name) for name in names}
        verify_bindings(owner["sourceBindings"])
        result.update(status="completed_probe" if args.isolation_probe else "completed", actualDriverExitCode=0)
        code = 0
    except BaseException as error:
        result["failure"] = dict(type=type(error).__name__, message=str(error),
                                  traceback=traceback.format_exc())
        ownership_file = output / "worker_ownership.json"
        if ownership_file.exists():
            own = read(ownership_file)
            result["ownershipReleased"] = bool(own.get("nativeClosed")
                and own.get("actualDockerClientExitCode") == 0
                and own.get("ownedContainerFinalCheck", {}).get("confirmedAbsent"))
        elif not result["nativeLaunched"]:
            result["ownershipReleased"] = True
    finally:
        # An admitted failed case is retained under its fresh output name. This
        # is never a resume point and is never silently retried under another ID.
        output.mkdir(parents=True, exist_ok=True)
        result["endedUtc"] = utc()
        write_new(output / "worker_result.json", result)
    print(json.dumps({"phase": "isolated_native_case_returned", "case": args.case,
                      "workerToken": args.worker_token, "output": str(output),
                      "status": result["status"], "returnCode": code,
                      "ownershipReleased": result["ownershipReleased"]}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
