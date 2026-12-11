"""Read back exported arrays, all C initializers, and reference OBJ; no solver calls."""
from pathlib import Path
import argparse, csv, hashlib, json, re
import numpy as np

ROOT = Path(__file__).resolve().parents[1]

def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def verify(case):
    out = ROOT / 'motion' / case
    manifest_path = out / 'export_manifest.json'
    m = json.loads(manifest_path.read_text())
    for entry in m['outputs'].values():
        path = Path(entry['path'])
        assert path.stat().st_size == entry['bytes'] and sha(path) == entry['sha256']
    p = np.load(out / 'positions_world_m.npy', mmap_mode='r')
    t = np.load(out / 'times_s.npy')
    assert list(p.shape) == m['positionsShape'] and len(t) == p.shape[0]
    h = (out / 'recorded_surface_table.h').read_text(encoding='ascii')
    for name, value in [('HB_NT', len(t)), ('HB_NS', p.shape[2]), ('HB_NC', p.shape[3])]:
        assert re.search(r'#define\s+' + name + r'\s+' + str(value) + r'\b', h)
    start = h.index('static const double hb_times[HB_NT]=') + len('static const double hb_times[HB_NT]=')
    end = h.index(';', start)
    ct = np.asarray(json.loads(h[start:end].replace('{', '[').replace('}', ']')), dtype='<f8')
    assert np.array_equal(ct, t)
    assert ct.tobytes() == np.asarray(t, dtype='<f8').tobytes()
    prefix = 'static const double hb_positions[HB_NT][2][HB_NS][HB_NC][3]='
    start = h.index(prefix) + len(prefix); end = h.index(';', start)
    cp = np.asarray(json.loads(h[start:end].replace('{', '[').replace('}', ']')), dtype='<f8')
    assert np.array_equal(cp, p)
    assert cp.tobytes() == np.asarray(p, dtype='<f8').tobytes()
    with (out / 'frame_vertex_hashes.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(t)
    for n, row in enumerate(rows):
        assert int(row['step']) == n and float(row['timestamp_s']) == t[n]
        assert hashlib.sha256(p[n].tobytes()).hexdigest() == row['positions_float64_c_order_sha256']
    obj = (out / 'reference_surface_t0.obj').read_text(encoding='ascii').splitlines()
    vertices = np.asarray([[float(v) for v in line.split()[1:]] for line in obj if line.startswith('v ')])
    faces = [line for line in obj if line.startswith('f ')]
    assert np.array_equal(vertices, p[0].reshape(-1, 3))
    assert np.asarray(vertices, dtype='<f8').tobytes() == np.asarray(p[0].reshape(-1, 3), dtype='<f8').tobytes()
    assert len(faces) == 2 * (p.shape[2] - 1) * (p.shape[3] - 1)
    report = {'schema': 'actual-exported-motion-numeric-readback-v1', 'case': case,
        'verifier': {'path': str(Path(__file__).resolve()), 'sha256': sha(__file__)},
        'manifest': {'path': str(manifest_path), 'sha256': sha(manifest_path)},
        'verifiedOutputFiles': len(m['outputs']), 'acceptedEndpointFrames': len(t),
        'allCHeaderTimeValuesBitwiseEqualToNpy': True,
        'allCHeaderCoordinateValuesBitwiseEqualToNpy': True,
        'everyFrameVertexHashAndTimestampVerified': True,
        'allT0ObjVerticesBitwiseEqualToNpy': True,
        'T0ObjVertices': len(vertices), 'T0ObjQuadFaces': len(faces),
        'fullCompressedRawHashVerifiedDuringExtraction': m['fullCompressedRawHashMatchesClosedRunManifest'],
        'noSolverLaunch': True, 'verificationPassed': True}
    (out / 'readback_verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report), flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', action='append', required=True)
    args = parser.parse_args()
    for case in args.case:
        verify(case)
