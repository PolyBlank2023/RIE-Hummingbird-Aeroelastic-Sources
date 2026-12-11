"""Index only completed, independently verified recorded-motion packets."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os

ROOT = Path(__file__).resolve().parents[1]
CASES = [f'r{r:03d}_f{f}' for r in (60, 70, 80) for f in (20, 25, 30)]

def bind(path):
    p = Path(path)
    return {'path': str(p), 'bytes': p.stat().st_size,
            'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}

packets = []
for case in CASES:
    folder = ROOT / 'motion' / case
    mpath = folder / 'export_manifest.json'
    vpath = folder / 'readback_verification.json'
    if not (mpath.exists() and vpath.exists()):
        packets.append({'case': case, 'ready': False})
        continue
    m = json.loads(mpath.read_text()); v = json.loads(vpath.read_text())
    assert v['verificationPassed'] and v['manifest']['sha256'] == bind(mpath)['sha256']
    original = json.loads((Path(m['sourceRun']) / 'run_manifest.json').read_text())
    assert original['outputs']['raw_outputs/accepted_frames.jsonl.gz']['sha256'] == m['rawSource']['sha256']
    case_dat = Path(original['studyCase']['caseDat'])
    assert bind(case_dat)['sha256'] == original['studyCase']['sha256']
    assert any(Path(b['path']) == case_dat and b['sha256'] == original['studyCase']['sha256'] for b in m['sourceBindings'])
    source = {'schema': 'closed-native-source-for-motion-packet-v1',
              'case': case, 'sourceRun': m['sourceRun'], 'sourceStatus': m['sourceStatus'],
              'sourceDriverActualExitCode': m['sourceDriverActualExitCode'],
              'rawSource': m['rawSource'], 'fullCompressedRawHashVerified': True,
              'sourceBindings': m['sourceBindings'], 'exportManifest': bind(mpath),
              'nativeOrFluentSolverLaunchedByExporter': False}
    spath = folder / 'source_manifest.json'
    raw = (json.dumps(source, indent=2) + '\n').encode('utf-8')
    if spath.exists():
        assert spath.read_bytes() == raw
    else:
        spath.write_bytes(raw)
    packets.append({'case': case, 'ready': True, 'sourceManifest': bind(spath),
                    'exportManifest': bind(mpath), 'readbackVerification': bind(vpath),
                    'acceptedEndpointFrames': m['acceptedEndpointFrames'],
                    'timeWindowS': m['timeWindowS'], 'positionsShape': m['positionsShape'],
                    'positions': m['outputs']['positions_world_m.npy'],
                    'times': m['outputs']['times_s.npy'],
                    'Ctable': m['outputs']['recorded_surface_table.h'],
                    'referenceT0Obj': m['outputs']['reference_surface_t0.obj']})
result = {'schema': 'nine-case-recorded-motion-readiness-v1',
          'createdUtc': datetime.now(timezone.utc).isoformat(),
          'expectedCases': CASES, 'readyCount': sum(p['ready'] for p in packets),
          'allNineReady': all(p['ready'] for p in packets), 'packets': packets,
          'nativeOrFluentSolverLaunchedByExporter': False}
dest = ROOT / 'analysis/motion_packet_readiness.json'
temp = dest.with_suffix('.json.pending')
temp.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
os.replace(temp, dest)
print(json.dumps({'readiness': str(dest), 'readyCount': result['readyCount'],
                  'allNineReady': result['allNineReady']}), flush=True)
