"""Run lightweight checks and freeze source-only readiness; no admission/engine."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys
sys.dont_write_bytecode=True
import write_root_admission as w
HERE=Path(__file__).resolve().parent
PY=Path('C:/Program Files/ANSYS Inc/v261/commonfiles/CPython/3_10/winx64/Release/python/python.exe')

def main():
    sources=[w.binding(HERE/name) for name in ('write_root_admission.py','test_root_admission.py','freeze_source.py','ROOT_COMMANDS.txt')]
    before=w.pinned_evidence()
    runs=[]
    for args in ([str(HERE/'test_root_admission.py')],[str(HERE/'write_root_admission.py')]):
        command=[str(PY),'-B',*args]
        p=subprocess.run(command,capture_output=True,text=True)
        runs.append(dict(command=command,actualExitCode=p.returncode,stdout=p.stdout,stderr=p.stderr))
    w.require(all(x['actualExitCode']==0 for x in runs),'Actual source/dry check failed')
    w.require('Ran 23 tests' in runs[0]['stderr'],'Expected focused test count differs')
    w.require(json.loads(runs[1]['stdout'])['admissionWritten'] is False,'Dry mode wrote an admission')
    w.require(before==w.pinned_evidence(),'Frozen evidence changed during source checks')
    w.require(all(w.binding(b['path'])==b for b in sources),'New helper source changed during source checks')
    receipt=dict(schema='root-admission-writer-source-check-v1',createdUtc=datetime.now(timezone.utc).isoformat(),
                 fixtureOnly=True,engineLaunched=False,admissionWritten=False,actualTestsPassed=23,actualChecks=runs,
                 sourceBindings=sources,frozenEvidenceBindings=before,usedV2V3SourcesUnchanged=True)
    target=HERE/'source_test_receipt.json';w.recovery.save(target,receipt)
    ready=dict(schema='root-admission-writer-source-ready-v1',createdUtc=receipt['createdUtc'],sourceFixtureChecksPassed=True,
               engineLaunched=False,admissionWritten=False,sourceBindings=sources,immutableEvidence=before,
               tests=w.binding(target),originalPrimeOutcomesUnchanged=[1,3221225786],
               actualRegistrationAndFluidOutcomesNotClaimed=True)
    path=HERE/'SOURCE_READY.json';w.recovery.save(path,ready)
    print(json.dumps(dict(readiness=w.binding(path),sourceTestReceipt=w.binding(target),engineLaunched=False,admissionWritten=False)))

if __name__=='__main__':main()
