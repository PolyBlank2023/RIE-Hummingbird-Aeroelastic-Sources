"""Source/mock preparation only. No Native/Docker/Fluent command is launched."""
from pathlib import Path
import datetime
import json
import os
import re
import subprocess
import uuid
from continuation_common import ROOT, FROZEN, NATIVE_PYTHON, bound, write_new, require, collect_nominal_reference, operational_sources


def main():
    require(not (ROOT / 'SOURCE_READY.json').exists(), 'Readiness is immutable; preserve any prior attempt')
    proof = ROOT / 'trusted_nominal_prefix_reference.json'
    reference = collect_nominal_reference()
    if proof.exists():
        require(json.loads(proof.read_text(encoding='utf-8')) == reference, 'An existing reference differs; preserve it')
    else:
        write_new(proof, reference)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:8]
    evidence = ROOT / 'evidence' / ('checks_' + stamp); evidence.mkdir(parents=True, exist_ok=False)
    command = [str(NATIVE_PYTHON), '-B', '-m', 'unittest', 'discover', '-s', str(ROOT / 'tests'), '-v']
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', OMP_NUM_THREADS='1')
    stdout = evidence / 'tests.stdout.log'; stderr = evidence / 'tests.stderr.log'
    with stdout.open('w', encoding='utf-8') as out, stderr.open('w', encoding='utf-8') as err:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        while True:
            try: actual = process.wait(timeout=50); break
            except subprocess.TimeoutExpired: pass
    match = re.search(r'Ran (\d+) tests?', stderr.read_text(encoding='utf-8'))
    receipt = dict(schema='actual-effective-stiffness-continuation-source-checks-v1',
        createdUtc=datetime.datetime.now(datetime.timezone.utc).isoformat(), command=command,
        actualRetainedPopenWaitReturned=True, actualExitCode=actual, observedTestCount=int(match[1]) if match else None,
        stdout=bound(stdout), stderr=bound(stderr), mockEvidenceOnly=True, nativeExecuted=False,
        operationalSourceBindings=operational_sources(), originalSourceReadiness=bound(FROZEN / 'SOURCE_READY.json'),
        trustedNominalReference=bound(proof))
    receipt_path = evidence / 'readiness_receipt.json'; write_new(receipt_path, receipt)
    require(actual == 0 and match is not None, 'Source/mock tests failed; logs preserved')
    ready = dict(schema='effective-stiffness-continuation-source-readiness-v1', sourceChecksPassed=True,
        nativeExecuted=False, operationalSourceBindings=receipt['operationalSourceBindings'],
        originalSourceReadiness=receipt['originalSourceReadiness'], trustedNominalReference=bound(proof),
        actualSourceChecks=bound(receipt_path), actualRetainedTestExitCode=actual,
        freshNominalRecordingRequired=False, originalAggregateExitCodePreserved=1,
        maximumWorkers=2, numbaThreads=8, blasAndOpenMPThreads=1)
    write_new(ROOT / 'SOURCE_READY.json', ready)
    print(json.dumps(dict(readiness=bound(ROOT / 'SOURCE_READY.json'), actualChecks=bound(receipt_path), tests=int(match[1]), nativeLaunched=False), indent=2))
    return 0


if __name__ == '__main__': raise SystemExit(main())
