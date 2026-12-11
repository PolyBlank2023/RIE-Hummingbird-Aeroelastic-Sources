"""Retain the actual isolated coordinator child through its real exit."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
CFD = Path('D:/A_paper_revision_RIE/Fluent_Extension_20261021T110615Z_e79eee')
PY = Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')
sys.path.insert(0,str(CFD/'sources'))
from owned_fluent import bind, save, utc
from parallel_capacity import snapshot, K


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding='utf-8-sig'))
    ready = json.loads(Path(config['sourceReadiness']).read_text(encoding='utf-8-sig'))
    assert ready['parallelSourceChecksPassed'] is True
    for path, expected in ready['sourceBindings'].items():
        actual = bind(path)
        assert actual['bytes'] == expected['bytes'] and actual['sha256'] == expected['sha256']
    h, me = snapshot(os.getpid())
    assert h and me['live']
    K.CloseHandle(h)
    command = [str(PY),'-B',str(ROOT/'coordinator/parallel_study.py'),
               '--config',str(args.config.resolve()),'--launch']
    logs = ROOT/'logs'
    logs.mkdir(exist_ok=True)
    paths = [logs/'coordinator.stdout.log', logs/'coordinator.stderr.log']
    launch = ROOT/'evidence/retained_launch_owner.json'
    with launch.open('x',encoding='utf-8') as f:
        json.dump(dict(schema='one-retained-parallel-nan-launch-v1', startedUtc=utc(),
            launcherIdentity=me,command=command,source=bind(__file__),
            readiness=bind(config['sourceReadiness'])),f,indent=2)
    environment = dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',
        NUMBA_NUM_THREADS='4',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with paths[0].open('xb') as out, paths[1].open('xb') as err:
        child = subprocess.Popen(command,stdout=out,stderr=err,stdin=subprocess.DEVNULL,
            env=environment,cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        print(json.dumps(dict(event='actual_parallel_coordinator_started',
            retainedChildPid=child.pid,command=command,stdout=str(paths[0]),stderr=str(paths[1]))),flush=True)
        code = child.wait()
    receipt = ROOT/'evidence/actual_retained_coordinator_exit.json'
    save(receipt,dict(schema='actual-retained-parallel-nan-coordinator-exit-v1',
        completedUtc=utc(),actualChildPid=child.pid,actualExitCode=code,
        actualRetainedPopenWaitReturned=True,command=command,source=bind(__file__),
        stdout=bind(paths[0]),stderr=bind(paths[1]),
        allScientificResultsRequireExecutionReceiptAndActualCaseAssessments=True))
    print(json.dumps(dict(event='actual_parallel_coordinator_exited',actualExitCode=code,
        receipt=bind(receipt))),flush=True)
    return code


if __name__=='__main__':
    raise SystemExit(main())
