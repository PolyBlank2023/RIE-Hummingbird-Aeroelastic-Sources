"""Small retained stdlib mock tests only; no Native or actual data aggregation."""
from pathlib import Path
import datetime
import json
import os
import re
import subprocess
import sys
import uuid
from postprocess_stiffness import ROOT, CONT, REVIEW, READY_SHA, REVIEW_SHA, bind, require, save


def main():
    require(not (ROOT / 'SOURCE_READY.json').exists(), 'Preserve any previous readiness')
    require(bind(CONT/'SOURCE_READY.json')['sha256'] == READY_SHA and bind(REVIEW)['sha256'] == REVIEW_SHA, 'Reviewed producer seal changed')
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]
    out = ROOT/'evidence'/('checks_'+stamp); out.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, '-B', '-m', 'unittest', 'discover', '-s', str(ROOT/'tests'), '-v']
    stdout, stderr = out/'tests.stdout.log', out/'tests.stderr.log'
    with stdout.open('w',encoding='utf-8') as a, stderr.open('w',encoding='utf-8') as b:
        process = subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=a,stderr=b,
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        while True:
            try: code=process.wait(timeout=50); break
            except subprocess.TimeoutExpired: pass
    match=re.search(r'Ran (\d+) tests?',stderr.read_text(encoding='utf-8'))
    sources={str(p.resolve()):{k:v for k,v in bind(p).items() if k!='path'} for p in [*ROOT.glob('*.py'),*ROOT.glob('*.md'),*ROOT.glob('tests/*.py')]}
    receipt=dict(schema='actual-effective-stiffness-postprocess-source-checks-v1',actualRetainedPopenWaitReturned=True,
        actualExitCode=code,observedTestCount=int(match[1]) if match else None,command=command,stdout=bind(stdout),stderr=bind(stderr),
        sourceBindings=sources,mockEvidenceOnly=True,nativeExecuted=False,actualDataAggregationExecuted=False,
        reviewedProducerReadiness=bind(CONT/'SOURCE_READY.json'),reviewedProducer=bind(REVIEW))
    rp=out/'readiness_receipt.json';save(rp,receipt)
    require(code==0 and match is not None,'Mock/source tests failed; evidence retained')
    save(ROOT/'SOURCE_READY.json',dict(schema='closed-stiffness-postprocess-source-readiness-v1',
        sourceChecksPassed=True,nativeExecuted=False,actualDataAggregationExecuted=False,
        sourceBindings=sources,actualSourceChecks=bind(rp)))
    print(json.dumps(dict(readiness=bind(ROOT/'SOURCE_READY.json'),checks=bind(rp),tests=int(match[1]),nativeLaunched=False),indent=2))


if __name__=='__main__':main()
