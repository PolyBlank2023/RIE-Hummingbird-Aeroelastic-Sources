"""Export closed native accepted endpoint meshes only; never import or launch a solver."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, csv, gzip, hashlib, io, json, os
import numpy as np

CAMPAIGN = Path(__file__).resolve().parents[1]
STUDY = Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/ar_f_v1_20261018')
BASELINE_EXPORT = Path('D:/A_paper_revision_RIE/ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d')
BASELINE_RUN = Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1/runs/l_5faaf4fb26764c8d/c_878f71703d0e40c5')
SIDES = ('left', 'right')

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def bind(path):
    p = Path(path)
    return {'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p)}

def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')

class HashReader:
    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.bytes_read = 0
    def read(self, size=-1):
        chunk = self.stream.read(size)
        self.digest.update(chunk)
        self.bytes_read += len(chunk)
        return chunk
    def seekable(self):
        return False

def emit(value):
    print(json.dumps(value, allow_nan=False), flush=True)

def discover():
    cases = {}
    for path in sorted((STUDY / 'runs').glob('*/*/run_manifest.json')):
        man = read(path)
        name = man.get('studyCase', {}).get('name')
        if name and man['status'] == 'completed':
            assert name not in cases, ('Duplicate closed source', name)
            cases[name] = path.parent
    required = {f'r{r:03d}_f{f}' for r in (60, 70, 80) for f in (20, 25, 30)}
    assert set(cases) == required, ('Unexpected source case inventory', set(cases))
    return cases

def reference_files(out, first):
    ns, nc = first.shape[1:3]
    with (out / 'reference_surface_t0.obj').open('w', encoding='ascii', newline='\n') as obj, \
         (out / 'reference_vertices_t0.csv').open('w', encoding='ascii', newline='') as vertices, \
         (out / 'reference_panel_connectivity.csv').open('w', encoding='ascii', newline='') as faces:
        vw = csv.writer(vertices); fw = csv.writer(faces)
        vw.writerow(['side', 'span_row', 'chord_column', 'obj_vertex_id_1based', 'x_world_m', 'y_world_m', 'z_world_m'])
        fw.writerow(['side', 'span_cell', 'chord_cell', 'i_j', 'i1_j', 'i1_j1', 'i_j1'])
        obj.write('# Exact accepted recorded t=0 wing mid-surfaces; SI WORLD; open sheets.\n')
        for side, label in enumerate(SIDES):
            obj.write('o ' + label + '_recorded_mid_surface\n')
            for i in range(ns):
                for j in range(nc):
                    point = first[side, i, j]; vid = side * ns * nc + i * nc + j + 1
                    obj.write('v ' + ' '.join(format(float(v), '.17g') for v in point) + '\n')
                    vw.writerow([side, i, j, vid, *point])
            for i in range(ns - 1):
                for j in range(nc - 1):
                    ids = [side * ns * nc + a * nc + b + 1 for a, b in [(i,j), (i+1,j), (i+1,j+1), (i,j+1)]]
                    obj.write('f ' + ' '.join(map(str, ids)) + '\n')
                    fw.writerow([side, i, j, *ids])

def baseline_prefix_comparison(out, positions, times, run):
    old_pos_path = BASELINE_EXPORT / 'recorded/positions_world_m.npy'
    old_times_path = BASELINE_EXPORT / 'recorded/times_s.npy'
    old_positions = np.load(old_pos_path, mmap_mode='r')[:len(times)]
    old_times = np.load(old_times_path, mmap_mode='r')[:len(times)]
    new_h = np.genfromtxt(run / 'history.csv', delimiter=',', names=True)
    old_h = np.genfromtxt(BASELINE_RUN / 'history.csv', delimiter=',', names=True)[:len(times)]
    result = {'schema': 'actual-r070-f25-vs-closed-twelve-cycle-prefix-v1',
        'comparisonFrames': len(times), 'timeWindowS': [float(times[0]), float(times[-1])],
        'positionsBitwiseEqual': np.array_equal(positions, old_positions),
        'positionsMaxAbsDifferenceM': float(np.max(np.abs(positions - old_positions))),
        'timesBitwiseEqual': np.array_equal(times, old_times),
        'timesMaxAbsDifferenceS': float(np.max(np.abs(times - old_times))),
        'signedPairFzBitwiseEqual': np.array_equal(new_h['Fz_N'], old_h['Fz_N']),
        'signedPairFzMaxAbsDifferenceN': float(np.max(np.abs(new_h['Fz_N'] - old_h['Fz_N']))),
        'baselinePositions': bind(old_pos_path), 'baselineTimes': bind(old_times_path),
        'baselineHistory': bind(BASELINE_RUN / 'history.csv'),
        'baselineExportManifest': bind(BASELINE_EXPORT / 'export_manifest.json'),
        'newHistory': bind(run / 'history.csv'), 'phaseShiftOrAlignment': False,
        'CFDReuseDecision': 'Use the existing first-three-cycle CFD record only after assessing the exact prefix comparison and its original convergence limitations.'}
    dump(out / 'baseline25_prefix_comparison.json', result)
    return result

def export_case(name, run):
    out = CAMPAIGN / 'motion' / name
    out.mkdir(exist_ok=True)
    completed = out / 'export_manifest.json'
    if completed.exists():
        previous = read(completed)
        assert previous['exporterSha256'] == sha(__file__)
        for value in previous['outputs'].values():
            assert sha(value['path']) == value['sha256']
        emit({'phase': 'already_verified_complete', 'case': name, 'manifest': str(completed)})
        return previous
    assert not (out / 'positions_world_m.npy').exists(), 'Partial export exists; preserve it for diagnosis.'
    man = read(run / 'run_manifest.json'); cfg = read(run / 'resolved_config.json')
    metrics = read(run / 'metrics.json'); ownership = read(run / 'worker_ownership.json')
    terminal = read(run.parent / 'actual_subprocess_exit.json')
    assert man['status'] == 'completed' and man.get('failure') is None
    assert ownership['nativeClosed'] and ownership['actualDockerClientExitCode'] == 0
    assert terminal.get('exitCode', terminal.get('exit_code', terminal.get('returncode'))) == 0, terminal
    assert cfg['steps_per_cycle'] == 640 and cfg['cycle_count'] == 3
    nt = metrics['acceptedRecordedFrames']; intervals = metrics['acceptedPhysicalIntervals']
    assert (nt, intervals, metrics['acceptedRecordedNativeQuarterRows']) == (1921, 1920, 7681)
    assert metrics['completeFullResearchHorizon'] and metrics['completeRequestedExecutedHorizon']
    raw = run / 'raw_outputs/accepted_frames.jsonl.gz'
    raw_expected = man['outputs']['raw_outputs/accepted_frames.jsonl.gz']
    assert raw.stat().st_size == raw_expected['bytes']
    raw_stat = (raw.stat().st_size, raw.stat().st_mtime_ns)
    source_paths = [run / f for f in ['run_manifest.json', 'resolved_config.json', 'case.json', 'metrics.json', 'worker_ownership.json', 'history.csv']]
    source_paths += [run.parent / 'actual_subprocess_exit.json', run.parent / 'execution_receipt.json', Path(cfg['case_dat'])]
    sources = [bind(p) for p in source_paths]
    for p in source_paths:
        relative = p.relative_to(run).as_posix() if p.is_relative_to(run) else None
        if relative in man['outputs']:
            assert sha(p) == man['outputs'][relative]['sha256']
    pos = None; times = np.empty(nt, dtype='<f8'); phases = np.empty(nt, dtype='<f8')
    cgs = np.empty((nt, 3), dtype='<f8'); minimum_jacobian = float('inf')
    with raw.open('rb') as source, (out / 'frame_vertex_hashes.csv').open('w', newline='', encoding='ascii') as csvout:
        hashed = HashReader(source)
        stream = io.TextIOWrapper(gzip.GzipFile(fileobj=hashed, mode='rb'), encoding='utf-8')
        writer = csv.writer(csvout)
        writer.writerow(['step', 'timestamp_s', 'positions_float64_c_order_sha256'])
        for index, line in enumerate(stream):
            row = json.loads(line)
            assert index < nt and row['step'] == index
            assert row['endpointTransaction']['accepted'] is True
            if index:
                assert row['sameTimeCoupling']['converged'] is True
            xyz = np.asarray([row['meshesWorldM'][w] for w in SIDES], dtype='<f8')
            if pos is None:
                assert xyz.ndim == 4 and xyz.shape[0] == 2 and xyz.shape[-1] == 3
                ns, nc = xyz.shape[1:3]
                pos = np.lib.format.open_memmap(out / 'positions_world_m.npy', mode='w+', dtype='<f8', shape=(nt, 2, ns, nc, 3))
            assert xyz.shape == pos.shape[1:] and np.isfinite(xyz).all()
            t = float(row['timestampS']); times[index] = t
            phases[index] = float(row['unwrappedPhaseRad']); cgs[index] = row['cgWorldM']
            if index: assert t > times[index-1]
            pos[index] = xyz
            jacobian = np.linalg.norm(np.cross(xyz[:,1:,:-1]-xyz[:,:-1,:-1], xyz[:,:-1,1:]-xyz[:,:-1,:-1]), axis=-1)
            minimum_jacobian = min(minimum_jacobian, float(jacobian.min()))
            assert jacobian.min() > 1e-16
            writer.writerow([index, repr(t), hashlib.sha256(xyz.tobytes()).hexdigest()])
            if index % 640 == 0:
                emit({'phase': 'extract_actual_endpoint_meshes', 'case': name, 'frame': index, 'timeS': t})
        assert index + 1 == nt
        compressed_sha = hashed.digest.hexdigest()
        assert hashed.bytes_read == raw_expected['bytes']
    assert compressed_sha == raw_expected['sha256'], 'Full compressed raw-file hash differs from closed run manifest.'
    assert raw_stat == (raw.stat().st_size, raw.stat().st_mtime_ns)
    assert times[0] == 0 and abs(times[-1] - cfg['resolved_duration_s']) < 1e-15
    assert np.max(np.abs(np.diff(times) - cfg['resolved_native_dt_s'])) < 1e-15
    assert np.isfinite(times).all() and np.isfinite(phases).all() and np.all(cgs == [0,0,.2])
    pos.flush()
    for label, values in [('times_s', times), ('unwrapped_phase_rad', phases), ('cg_world_m', cgs)]:
        np.save(out / (label + '.npy'), values)
    reference_files(out, pos[0])
    with (out / 'recorded_surface_table.h').open('w', encoding='ascii', newline='\n') as header:
        header.write('/* Actual accepted endpoint meshes, SI WORLD. No wrap, extrapolation or reconstructed deformation. */\n')
        header.write(f'#define HB_NT {nt}\n#define HB_NS {ns}\n#define HB_NC {nc}\n')
        header.write('static const double hb_times[HB_NT]=' + json.dumps(times.tolist(), separators=(',',':')).replace('[','{').replace(']','}') + ';\n')
        header.write('static const double hb_positions[HB_NT][2][HB_NS][HB_NC][3]={\n')
        for index in range(nt):
            header.write(json.dumps(pos[index].tolist(), separators=(',',':'), allow_nan=False).replace('[','{').replace(']','}'))
            header.write(',\n' if index < nt-1 else '\n};\n')
    prefix = baseline_prefix_comparison(out, pos, times, run) if name == 'r070_f25' else None
    # The same-span 20 Hz case has exactly the same initial surface as the 25 Hz baseline.
    t0_baseline = np.load(BASELINE_EXPORT / 'recorded/positions_world_m.npy', mmap_mode='r')[0]
    t0_equal = bool(np.array_equal(pos[0], t0_baseline))
    for value in sources: assert sha(value['path']) == value['sha256']
    assert raw_stat == (raw.stat().st_size, raw.stat().st_mtime_ns)
    outputs = {p.name: bind(p) for p in sorted(out.iterdir()) if p.is_file()}
    manifest = {'schema': 'closed-nine-case-actual-endpoint-motion-export-v1',
        'createdUtc': datetime.now(timezone.utc).isoformat(), 'case': name,
        'sourceRun': str(run), 'sourceStatus': man['status'], 'sourceDriverActualExitCode': 0,
        'rawSource': {'path': str(raw), 'bytes': raw_expected['bytes'], 'sha256': compressed_sha},
        'fullCompressedRawHashMatchesClosedRunManifest': True, 'sourceBindings': sources,
        'exporter': str(Path(__file__).resolve()), 'exporterSha256': sha(__file__),
        'acceptedEndpointFrames': nt, 'acceptedAerodynamicIntervals': intervals,
        'acceptedStructuralQuarterTelemetryRows': metrics['acceptedRecordedNativeQuarterRows'],
        'quarterTelemetryNotMisrepresentedAsSurfaceCoordinates': True,
        'positionsShape': list(pos.shape), 'timeWindowS': [float(times[0]), float(times[-1])],
        'timeStepS': cfg['resolved_native_dt_s'], 'frequencyHz': cfg['frequency_hz'],
        'flapOneSidedAmplitudeDeg': cfg['flap_amplitude_deg'], 'featherAmplitudeDeg': cfg['twist_amplitude_deg'],
        'sides': list(SIDES), 'coordinateFrame': 'Absolute SI WORLD; original CG [0,0,0.2] retained',
        'minimumFirstCornerPatchJacobianNormM2': minimum_jacobian,
        'sourceAndOutputSourcesUnchanged': True, 'periodWrapping': False, 'timeWarping': False,
        'extrapolation': False, 'phaseAlignment': False, 'reconstructedDeformation': False,
        'existing25HzBaselineInitialSurfaceBitwiseEqual': t0_equal,
        'baseline25PrefixComparison': prefix,
        'nativeOrFluentSolverLaunched': False, 'FluentFlowIterations': 0,
        'actualNewFluentNodeRegistrationVerified': False,
        'limitation': 'This exports actual native accepted aerodynamic endpoint positions. It does not create unrecorded structural-quarter surface coordinates or claim CFD convergence.',
        'outputs': outputs}
    dump(completed, manifest)
    emit({'phase': 'actual_motion_export_complete', 'case': name, 'manifest': str(completed),
          'frames': nt, 'shape': list(pos.shape), 'tableBytes': (out/'recorded_surface_table.h').stat().st_size,
          'rawSha256': compressed_sha, 't0EqualsExistingBaseline25': t0_equal,
          'prefixBitwiseEqual': prefix['positionsBitwiseEqual'] if prefix else None})
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', action='append', choices=[f'r{r:03d}_f{f}' for r in (60,70,80) for f in (20,25,30)])
    args = parser.parse_args()
    cases = discover()
    order = args.case or ['r070_f20','r070_f25','r070_f30','r060_f20','r060_f25','r060_f30','r080_f20','r080_f25','r080_f30']
    exported = []
    for name in order:
        exported.append(export_case(name, cases[name]))
    dump(CAMPAIGN / 'analysis' / ('motion_export_' + ('all' if not args.case else '_'.join(args.case)) + '_receipt.json'),
         {'schema': 'actual-native-motion-extraction-batch-v1', 'cases': [x['case'] for x in exported],
          'allSourceHashesVerified': True, 'nativeOrFluentSolverLaunched': False,
          'manifests': [bind(CAMPAIGN/'motion'/x['case']/'export_manifest.json') for x in exported]})

if __name__ == '__main__':
    main()
