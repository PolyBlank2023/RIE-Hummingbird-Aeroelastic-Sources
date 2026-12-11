"""Export recorded full-surface positions; does not run any physical solver."""
from pathlib import Path
from datetime import datetime, timezone
import gzip, hashlib, json
import numpy as np
ROOT=Path(__file__).resolve().parent
BASE=Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156')
RUN=BASE/'04_runs/family5_effective_baseline_20261014T163734Z_2e340f26'
OUT=ROOT/'matched_udf_v1'
OUT.mkdir(exist_ok=False)
raw=RUN/'raw_outputs/frames.jsonl.gz'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with gzip.open(raw,'rt',encoding='utf-8') as f:frames=[json.loads(line) for line in f if line.strip()]
manifest=json.loads((RUN/'run_manifest.json').read_text())
assert manifest['status']=='completed'
assert sha(raw)=='4fe52051dabf0f761cb9910de529401962913f4074fe10b05c2615c22126de06'
times=np.asarray([r['timestampS'] for r in frames],float)
xyz=np.asarray([[r['meshesWorldM'][side] for side in ('left','right')] for r in frames],float)
assert xyz.shape==(481,2,21,9,3) and np.isfinite(xyz).all()
assert all(r['step']==k for k,r in enumerate(frames)) and np.all(np.diff(times)>0)
with (OUT/'recorded_surface_table.h').open('w',encoding='ascii') as f:
    f.write('/* Actual baseline recording; SI WORLD. No wrap, extrapolation or invented phase. */\n')
    f.write(f'#define HB_NT {len(times)}\n#define HB_NS 21\n#define HB_NC 9\n')
    f.write('static const double hb_times[HB_NT]='+json.dumps(times.tolist(),separators=(',',':')).replace('[','{').replace(']','}')+';\n')
    f.write('static const double hb_positions[HB_NT][2][HB_NS][HB_NC][3]='+json.dumps(xyz.tolist(),separators=(',',':')).replace('[','{').replace(']','}')+';\n')
with gzip.open(OUT/'recorded_full_motion.json.gz','wt',encoding='utf-8') as f:json.dump(dict(timesS=times.tolist(),sides=['left','right'],positionsWorldM=xyz.tolist()),f,separators=(',',':'),allow_nan=False)
evidence=dict(schema='rineng-full-native-motion-export-1',createdUtc=datetime.now(timezone.utc).isoformat(),sourceRun=str(RUN),sourceRunStatus=manifest['status'],sourceModelFingerprint=manifest['modelFingerprint'],rawFramesSha256=sha(raw),exporterSha256=sha(Path(__file__)),recordedFrames=len(times),timeWindowS=[float(times[0]),float(times[-1])],positionsShape=list(xyz.shape),tableSha256=sha(OUT/'recorded_surface_table.h'),motionSha256=sha(OUT/'recorded_full_motion.json.gz'),coordinateFrame='Absolute SI WORLD exactly as meshesWorldM; reference point not subtracted',motionTransfer='Piecewise-linear time and bilinear patch coordinates; signed normal offset only for explicitly registered numerical walls',periodWrapping=False,extrapolation=False,rawGeometryModified=False,newCFDSolution=False,sourceScope='Existing completed 20x8, 1ms Native-F5 baseline recording; not the currently running new 160-step refinement',matchedVolumeMeshAvailable=False,actualNodeBindingsAvailable=False)
(OUT/'export_manifest.json').write_text(json.dumps(evidence,indent=2)+'\n')
print(json.dumps(evidence,indent=2))
