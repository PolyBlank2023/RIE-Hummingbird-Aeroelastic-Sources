"""Independently compare actual Fluent-compiled arithmetic with raw native data."""
from pathlib import Path
from datetime import datetime,timezone
import csv,gzip,hashlib,json
import numpy as np
ROOT=Path(__file__).resolve().parent
RUN=Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156/04_runs/family5_effective_baseline_20261014T163734Z_2e340f26')
OUT=sorted(ROOT.glob('compile_probe_*/execution_receipt.json'))[-1].parent
execution=json.loads((OUT/'execution_receipt.json').read_text())
assert execution['actualExitCode']==0 and execution['probeMarkerObserved'] and not execution['journalErrorObserved']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
raw=RUN/'raw_outputs/frames.jsonl.gz'
with gzip.open(raw,'rt',encoding='utf-8') as f:frames=[json.loads(line) for line in f if line.strip()]
times=np.asarray([r['timestampS'] for r in frames])
xyz=np.asarray([[r['meshesWorldM'][side] for side in ('left','right')] for r in frames])
with (OUT/'udf_interpolation_probe.csv').open(newline='') as f:rows=list(csv.DictReader(f))
maximum=0.;intervals=set();sides=set();sampled_times=set();offsets=set()
for r in rows:
    t=float(r['time_s']);side=int(r['side']);i=int(r['span_cell']);j=int(r['chord_cell']);u=float(r['u']);v=float(r['v']);offset=float(r['normal_offset_m'])
    k=min(int(np.searchsorted(times,t,side='right'))-1,len(times)-2)
    alpha=(t-times[k])/(times[k+1]-times[k])
    grid=(1-alpha)*xyz[k,side]+alpha*xyz[k+1,side]
    p00,p10,p01,p11=grid[i,j],grid[i+1,j],grid[i,j+1],grid[i+1,j+1]
    expected=(1-u)*(1-v)*p00+u*(1-v)*p10+(1-u)*v*p01+u*v*p11
    ds=(1-v)*(p10-p00)+v*(p11-p01);dc=(1-u)*(p01-p00)+u*(p11-p10)
    normal=np.cross(ds,dc);expected+=offset*normal/np.linalg.norm(normal)
    actual=np.array([float(r[c]) for c in ['x_m','y_m','z_m']])
    maximum=max(maximum,float(np.max(np.abs(actual-expected))))
    intervals.add(int(r['interval']));sides.add(side);sampled_times.add(t);offsets.add(offset)
tolerance=1e-12
checks=dict(actualFluentExitZero=execution['actualExitCode']==0,compiledHostAndNodeLibraries=len(execution['compiledLibraries'])==2,probeRows=len(rows)==9610,all480Intervals=intervals==set(range(480)),bothWings=sides=={0,1},allKnotAndMidpointTimes=len(sampled_times)==961,zeroAndSignedNormalOffsets=offsets=={0.,.0005,-.0005},geometryTolerance=maximum<=tolerance,rawShaUnchanged=sha(raw)=='4fe52051dabf0f761cb9910de529401962913f4074fe10b05c2615c22126de06')
receipt=dict(schema='rineng-fluent-compiled-position-probe-1',createdUtc=datetime.now(timezone.utc).isoformat(),compileRun=str(OUT),executionReceiptSha256=sha(OUT/'execution_receipt.json'),probeSha256=sha(OUT/'udf_interpolation_probe.csv'),sourceRawFramesSha256=sha(raw),checks=checks,checksPassed=sum(checks.values()),checksFailed=sum(not v for v in checks.values()),probeRows=len(rows),maximumPositionComponentErrorM=maximum,absoluteToleranceM=tolerance,actualMeshMotionExecuted=False,actualMeshNodeVelocityVerified=False,CFDFlowIterations=0,matchedGeometryMeshingComplete=False,physicalAccuracyEstablished=False,scope='Actual Fluent 26.1 host/node compile, load and arithmetic function execution; no case or grid-motion hook was exercised.')
(ROOT/'matched_udf_v1/compiled_probe_verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
raise SystemExit(0 if all(checks.values()) else 1)
