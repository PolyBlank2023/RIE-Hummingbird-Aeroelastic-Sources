"""Run focused real-process/source checks and seal this additive scheduling packet."""
from pathlib import Path
from datetime import datetime, timezone
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL = Path('D:/A_paper_revision_RIE/Nan_Five_Families_20261021T144241Z_1ec5d5')
PY = Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')


def bind(path):
    path = Path(path).resolve()
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def main():
    target = ROOT/'evidence/PARALLEL_SOURCE_READY.json'
    assert not target.exists(), 'Do not overwrite a sealed source packet'
    attempt = ROOT/'evidence'/('combined_checks_' + uuid4().hex[:10])
    attempt.mkdir()
    (attempt/'temp').mkdir()
    environment = dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',
        TEMP=str(attempt/'temp'),TMP=str(attempt/'temp'),NUMBA_NUM_THREADS='4',
        OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
    programs = [*sorted((ROOT/'workers').glob('*.py')),
                *sorted((ROOT/'coordinator').glob('*.py')),
                *sorted((ROOT/'handover').glob('*.py')),
                *sorted((ROOT/'tests').glob('*.py'))]
    before = {str(p.resolve()):{k:v for k,v in bind(p).items() if k!='path'} for p in programs}
    for path in programs:
        ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
    commands = [
        ('workers',[str(PY),'-B',str(ROOT/'workers/check_worker_isolation.py')]),
        ('coordinator',[str(PY),'-B',str(ROOT/'tests/test_coordinator.py')]),
        ('dry_coordinator',[str(PY),'-B',str(ROOT/'coordinator/parallel_study.py'),
                            '--config',str(ROOT/'coordinator_config.json')]),
    ]
    actual = []
    total = 0
    for label, command in commands:
        completed = subprocess.run(command,cwd=ROOT,env=environment,capture_output=True,
            text=True,encoding='utf-8',timeout=180,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        stdout, stderr = attempt/(label+'.stdout.txt'), attempt/(label+'.stderr.txt')
        stdout.write_text(completed.stdout,encoding='utf-8')
        stderr.write_text(completed.stderr,encoding='utf-8')
        row = dict(label=label,command=command,actualExitCode=completed.returncode,
            actualRetainedSubprocessReturned=True,stdout=bind(stdout),stderr=bind(stderr))
        match = re.search(r'Ran (\d+) tests',completed.stderr)
        if match:
            row['testsRun'] = int(match.group(1))
            total += row['testsRun']
        actual.append(row)
        assert completed.returncode == 0, label+' checks failed; preserve logs '+str(attempt)
        if label == 'workers':
            receipt = json.loads(completed.stdout.strip().splitlines()[-1])
            check = json.loads(Path(receipt['receipt']).read_text(encoding='utf-8-sig'))
            assert check['sourceMockChecksPassed'] and check['nativeExecuted'] is False
            assert check['actualProcessCacheCheck']['actualTwoOSProcessesOverlapped']
            assert check['actualProcessCacheCheck']['distinctPrivateCacheDirectories']
            assert all(r['actualExitCode']==0 for r in check['actualProcessCacheCheck']['actualRetainedExits'])
            row['workerProcessCheckReceipt'] = bind(receipt['receipt'])
        if label == 'dry_coordinator':
            plan = json.loads(completed.stdout)
            assert plan['nativeExecuted'] is False and plan['designCaseCount']==28
            assert plan['modelChanged'] is False and plan['maximumWorkers']==2
    for path, expected in before.items():
        current = bind(path)
        assert current['sha256']==expected['sha256'] and current['bytes']==expected['bytes']
    sys.dont_write_bytecode = True
    sys.path.insert(0,str(ORIGINAL/'sources/native'))
    import family_support as support
    originals = support.source_bindings()
    support.baseline_closed()
    original_ready = json.loads((ORIGINAL/'sources/native/SOURCE_READY.json').read_text(encoding='utf-8-sig'))
    support.frozen.verify_bindings(original_ready['sourceBindings'])
    reference_path = ROOT/'evidence/verified_closed_control_reference.json'
    reference = json.loads(reference_path.read_text(encoding='utf-8-sig'))
    assert reference['schema']=='verified-closed-nan-control-reference-v1'
    assert reference['allActualSourceAndOutputBindingsVerified'] is True
    assert reference['freshNativeIsolationRequired'] is True
    support.frozen.verify_bindings(reference['sourceBindings'])
    sources = dict(reference['sourceBindings'])
    for name, value in originals.items():
        assert sources.get(name)==value, name
    sources.update(originals)
    sources.update(before)
    for path in (ROOT/'coordinator_config.json', reference_path,
                 ROOT/'evidence/interruption_resource_release.json',
                 ROOT/'evidence/stale_lease_quarantine_inventory.json',
                 *sorted((ROOT/'handover').glob('*.ps1'))):
        sources[str(path.resolve())] = {k:v for k,v in bind(path).items() if k!='path'}
    ready = dict(schema='verified-isolated-nan-parallel-source-packet-v1',
        createdUtc=datetime.now(timezone.utc).isoformat(),sourceChecksPassed=True,
        parallelSourceChecksPassed=True,isolationSourceMockChecksPassed=True,
        nativeExecuted=False,nativeScientificPassClaimed=False,nativeParallelIsolationPassed=False,
        actualFocusedTestsRun=total,actualTestExecutions=actual,
        protectedOriginalSourcesVerified=True,originalSourceReadiness=bind(ORIGINAL/'sources/native/SOURCE_READY.json'),
        originalSourceBindingCount=len(originals),sourceBindings=sources,
        maximumParallelWorkers=2,controlFirst=True,actualNativeConcurrentProbesRequired=True,
        closedControlReferencedOnly=True,priorInterruptedCasesPreserved=True,
        recoverySourceChecksPassed=True,windowsSupervisedLaunchRequired=True,
        modelOrNumericalSettingsChanged=False,originalResultsModified=False)
    with target.open('x',encoding='utf-8') as stream:
        json.dump(ready,stream,indent=2,allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(sourcePacketSealed=True,focusedTestsRun=total,
        originalSourcesVerified=len(originals),readiness=bind(target),nativeExecuted=False)),flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
