"""Prepare only new host operational source readiness; no native or gate reads."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import run_long as driver


def main():
    folder = ROOT/"readiness"
    folder.mkdir(exist_ok=True)
    sources = driver.source_bindings(include_readiness=False)
    for path in ROOT.glob("*.py"):
        compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")
    command = [sys.executable, "-B", "-m", "unittest", "test_long_operations", "-v"]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    (folder/"host_operations.stdout.log").write_text(result.stdout, encoding="utf-8")
    (folder/"host_operations.stderr.log").write_text(result.stderr, encoding="utf-8")
    driver.frozen.verify_bindings(sources)
    backend = driver.frozen.load_backend()
    maximum = backend.validate_generated_output_paths(driver.ORIGINAL_ROOT/"runs/l_0123456789abcdef/c_0123456789abcdef")
    readiness = {"schema": "elastic-velocity-long-source-readiness-v2", "createdUtc": datetime.now(timezone.utc).isoformat(),
        "readyForConditionalRootLongReview": result.returncode == 0, "nativeLongCandidateExecuted": False,
        "sourceBindings": sources, "sourceBindingCount": len(sources),
        "hostTests": {"command": command, "actualExitCode": result.returncode,
                      "stdoutPath": str(folder/"host_operations.stdout.log"), "stderrPath": str(folder/"host_operations.stderr.log")},
        "backendIsExactOriginalSource": True, "frozenBackendPath": str(driver.FROZEN_BACKEND),
        "frozenBackendSha256": driver.FROZEN_BACKEND_SHA, "maximumGeneratedOutputPathCharacters": maximum,
        "requestedIntervals": 7680, "requestedFrames": 7681, "requestedNativeQuarterRows": 30721,
        "operationalWallBudgetS": 86400., "originalConfigurationWallBudgetS": 3600.,
        "resourceAdmissionMinimumGiB": driver.RESOURCE_MINIMUM,
        "gateClosureAndScientificReview": "PENDING actual closed three-cycle gate and root's bound review; not read by source readiness",
        "dryPlanExecuted": False, "nativeLaunched": False, "automaticNextStage": False,
        "noPhysicalMaterialControllerOrNumericalKernelChange": True,
        "analysisExcludedFromRuntimeBindings": True,
        "originalAndWrapperBindingsVerifiedOnEveryExit": True,
        "unsafeOwnershipClosureForcesFailedStatusAndExitOne": True,
        "preservedSourceReadiness1": "provenance/readiness1/source_readiness.json",
        "sourceOnlyDoesNotEstablishNativeFidelityOrStability": True}
    driver.write(ROOT/"source_readiness.json", readiness)
    print(json.dumps({"actualHostTestExitCode": result.returncode, "sourceBindingCount": len(sources),
                      "sourceReadinessSha256": driver.frozen.sha(ROOT/"source_readiness.json"),
                      "maximumGeneratedOutputPathCharacters": maximum, "dryPlanExecuted": False, "nativeLaunched": False}))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
