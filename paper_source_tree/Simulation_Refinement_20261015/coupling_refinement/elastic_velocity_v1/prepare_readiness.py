"""Engine-free source/test readiness. Never invokes a native solver or Docker."""
from __future__ import annotations

from datetime import datetime, timezone
import difflib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import run_candidate as driver


def main():
    directory = ROOT / "readiness"
    directory.mkdir(exist_ok=True)
    sources = driver.source_bindings(include_readiness=False)
    # Compile source in memory: no cache, no engine and no environment mutation.
    own_python = sorted(ROOT.glob("*.py"))
    for path in own_python:
        compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")
    test_command = [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(ROOT), "-p", "test_*.py", "-v"]
    completed = subprocess.run(test_command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    (directory / "source_mock_tests.stdout.log").write_text(completed.stdout, encoding="utf-8")
    (directory / "source_mock_tests.stderr.log").write_text(completed.stderr, encoding="utf-8")
    driver.verify_bindings(sources)
    backend = driver.load_backend()
    generated = ROOT / "runs/p_0123456789abcdef/c_0123456789abcdef"
    longest = backend.validate_generated_output_paths(generated)
    old = (driver.OPS / "coupled_backend_ops.py").read_text(encoding="utf-8").splitlines(True)
    new = (ROOT / "coupled_backend_elastic.py").read_text(encoding="utf-8").splitlines(True)
    delta = "".join(difflib.unified_diff(old, new, fromfile="immutable_OPS/coupled_backend_ops.py",
                                          tofile="elastic_velocity_v1/coupled_backend_elastic.py"))
    (directory / "host_backend_delta.patch").write_text(delta, encoding="utf-8")
    receipt = {"schema": "elastic-velocity-source-readiness-v1", "createdUtc": datetime.now(timezone.utc).isoformat(),
        "readyForRootNativePrefixReview": completed.returncode == 0, "nativeCandidateExecuted": False,
        "sourceBindings": sources, "sourceBindingCount": len(sources),
        "tests": {"command": test_command, "actualExitCode": completed.returncode,
                  "stdoutPath": str(directory/"source_mock_tests.stdout.log"),
                  "stderrPath": str(directory/"source_mock_tests.stderr.log")},
        "maximumGeneratedOutputPathCharacters": longest, "generatedPathLimit": 240,
        "caseSchema": "native-elastic-velocity-coupled-v1", "campaignSchema": driver.SCHEMA,
        "prospectiveStages": [{"stage": "prefix", "stepsPerCycle": 640, "cycles": 3, "executedIntervals": 32},
                              {"stage": "gate", "stepsPerCycle": 640, "cycles": 3, "executedIntervals": 1920,
                               "requiresFreshClosedPrefixAndRootScientificReview": True}],
        "numericalCouplingPolicySha256": driver.POLICY_SHA256,
        "physicalParametersChanged": False, "GammaDerivativeChanged": False,
        "sourceAndMockTestsEstablishNativeFidelity": False,
        "nativeFidelityAndScientificResult": "PENDING fresh owned native prefix and separately reviewed gate",
        "allPreviousExecutedSourcesPreserved": True,
        "analysisExcludedFromRuntimeBindings": True,
        "knownLimits": ["Effective beam model, not qualified measured polyimide/CFRP membrane",
                        "Inviscid UVLM, not viscous CFD", "Convergence policy has load and geometry gates; no new velocity convergence threshold",
                        "Native kernels and Gamma BDF2 retained; elastic point-velocity contract deliberately changes"]}
    driver.write(ROOT / "source_readiness.json", receipt)
    print(json.dumps({"actualTestExitCode": completed.returncode, "sourceBindingCount": len(sources),
                      "sourceReadinessSha256": driver.sha(ROOT/"source_readiness.json"),
                      "maximumGeneratedOutputPathCharacters": longest}))
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
