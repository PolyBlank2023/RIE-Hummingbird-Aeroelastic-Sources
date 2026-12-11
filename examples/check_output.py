"""Check the recorded outputs of the portable smoke example, using only stdlib.

This checks file/clock/load/geometry/worker consistency. It does not establish
numerical convergence, full paper reproduction, physical validation or hover.
No solver modules are imported and no processes or containers are started.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import struct
import zlib


MAX_JSON_BYTES = 16 * 1024 * 1024
MAX_FRAME_BYTES = 8 * 1024 * 1024
MAX_PNG_BYTES = 64 * 1024 * 1024
SIDES = ('left', 'right')


class InvalidOutput(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InvalidOutput(message)


def number(value, label):
    require(type(value) in (int, float) and math.isfinite(value), label + ' must be a finite number')
    return float(value)


def integer(value, label, minimum=0):
    require(type(value) is int and value >= minimum, label + ' must be an integer >= ' + str(minimum))
    return value


def vector(value, label):
    require(isinstance(value, list) and len(value) == 3, label + ' must contain three components')
    return [number(v, label) for v in value]


def close(actual, expected, label, *, absolute=1e-10, relative=1e-7):
    actual = number(actual, label)
    expected = number(expected, label)
    require(math.isclose(actual, expected, abs_tol=absolute, rel_tol=relative), label + ' differs from its recorded counterpart')


def finite_tree(value, label):
    if isinstance(value, dict):
        for key, child in value.items():
            finite_tree(child, label + '.' + str(key))
    elif isinstance(value, list):
        for child in value:
            finite_tree(child, label)
    elif type(value) in (int, float):
        number(value, label)


def read_json(path):
    require(path.stat().st_size <= MAX_JSON_BYTES, path.name + ' exceeds the smoke-check size limit')
    with path.open(encoding='utf-8') as stream:
        return json.load(stream)


def matrix3(value, rows, label):
    require(isinstance(value, list) and len(value) == rows, label + ' has the wrong row count')
    return [vector(v, label) for v in value]


def mesh_points(value, span_panels, chord_panels, label):
    require(isinstance(value, list) and len(value) == span_panels + 1, label + ' has the wrong span node count')
    points = []
    for row in value:
        points.extend(matrix3(row, chord_panels + 1, label))
    return points


def png_info(path):
    require(0 < path.stat().st_size <= MAX_PNG_BYTES, 'loads.png is absent, empty or too large')
    raw = path.read_bytes()
    require(raw[:8] == b'\x89PNG\r\n\x1a\n', 'loads.png does not have a PNG signature')
    offset, header, compressed, ended = 8, None, [], False
    while offset < len(raw):
        require(offset + 12 <= len(raw), 'Truncated PNG chunk')
        size = struct.unpack('>I', raw[offset:offset+4])[0]
        kind = raw[offset+4:offset+8]
        end = offset + 12 + size
        require(end <= len(raw), 'Truncated PNG payload')
        data = raw[offset+8:offset+8+size]
        crc = struct.unpack('>I', raw[offset+8+size:end])[0]
        require(zlib.crc32(kind+data) & 0xffffffff == crc, 'PNG chunk CRC mismatch')
        if header is None:
            require(kind == b'IHDR' and size == 13, 'PNG must start with a valid IHDR')
            header = struct.unpack('>IIBBBBB', data)
        elif kind == b'IHDR':
            raise InvalidOutput('Duplicate PNG header')
        if kind == b'IDAT':
            compressed.append(data)
        if kind == b'IEND':
            require(size == 0 and end == len(raw), 'Invalid PNG ending')
            ended = True
            break
        offset = end
    require(ended and header is not None and compressed, 'PNG has no complete image data')
    width, height, bits, colour, compression, filtering, interlace = header
    require(0 < width <= 20000 and 0 < height <= 20000, 'PNG dimensions are invalid')
    require(bits == 8 and colour in (0, 2, 3, 4, 6) and compression == filtering == interlace == 0,
            'Expected the example\'s non-interlaced 8-bit PNG plot')
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    row_bytes = width * channels + 1
    expected = row_bytes * height
    require(expected <= MAX_PNG_BYTES, 'PNG decompressed data exceeds the smoke-check limit')
    decoder = zlib.decompressobj()
    pixels = decoder.decompress(b''.join(compressed), expected + 1)
    require(len(pixels) == expected and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
            'PNG compressed image data is incomplete or inconsistent with its dimensions')
    require(all(pixels[i] <= 4 for i in range(0, expected, row_bytes)), 'PNG row filter is invalid')
    return {'width': width, 'height': height, 'bytes': len(raw), 'crcAndCompressedDataPassed': True}


def check(output, expected_frames):
    require(output.is_dir(), 'Output directory does not exist')
    summary = read_json(output/'summary.json')
    require(summary.get('schema') == 'rie-portable-minimal-example-1', 'Wrong example output schema')
    mode = summary.get('mode')
    require(mode in ('rigid', 'coupled'), 'Expected rigid or coupled mode')
    require(summary.get('status') == 'completed' and summary.get('failure') is None, 'Example did not complete successfully')
    for key in ('nativeFramesRequested', 'completedNativeFrames'):
        require(integer(summary[key], key, 2) == expected_frames, key + ' differs from --expected-frames')
    dt = number(summary['nativeDtS'], 'nativeDtS')
    structural_dt = number(summary['structuralDtS'], 'structuralDtS')
    close(dt, .001, 'Documented 1 ms native step', absolute=1e-15, relative=0.)
    close(structural_dt, dt/4, 'Four structural quarters per native interval', absolute=1e-15, relative=0.)
    close(summary['completedDurationS'], (expected_frames-1)*dt, 'Completed duration', absolute=1e-12, relative=0.)
    span = integer(summary['spanPanels'], 'spanPanels', 1)
    chord = integer(summary['chordPanels'], 'chordPanels', 1)
    beam_nodes = 2*integer(summary['beamElements'], 'beamElements', 1)+1
    frequency = number(summary['frequencyHz'], 'frequencyHz')
    require(frequency > 0., 'Frequency must be positive')
    require(summary.get('structuralFeedbackEnabled') is (mode == 'coupled'), 'Mode/feedback flag mismatch')
    for key in ('actualNativeSignedSixLoadsUsed', 'leftAndRightSolvedIndependently', 'vehicleFixed', 'notFullSameTimeIterativeReferenceReproduction'):
        require(summary.get(key) is True, 'Missing documented example contract: ' + key)
    for key in ('numericalConvergenceEstablished', 'physicalValidationEstablished', 'flightOrHoverClaim', 'supportBodyIntegratorUsed', 'controllerEnabled'):
        require(summary.get(key) is False, 'Unexpected qualification/body-control claim: ' + key)

    initial_points, motion, max_beam = {}, {s: 0. for s in SIDES}, {s: 0. for s in SIDES}
    nonzero_wing_loads = {s: False for s in SIDES}
    max_force = max_moment = max_wake_gamma = pair_force_error = pair_moment_error = 0.
    previous_rows = {s: 0 for s in SIDES}
    first_cg = None
    fields = ['step', 'time_s', 'phase_rad', 'Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm',
              'left_Fx_N', 'left_Fy_N', 'left_Fz_N', 'right_Fx_N', 'right_Fy_N', 'right_Fz_N',
              'maximum_elastic_beam_z_m', 'linear_residual']
    count = 0
    with (output/'loads.csv').open(encoding='utf-8', newline='') as csv_file, (output/'frames.jsonl').open(encoding='utf-8') as frames:
        rows = csv.DictReader(csv_file)
        require(rows.fieldnames is not None and len(set(rows.fieldnames)) == len(rows.fieldnames)
                and set(fields) <= set(rows.fieldnames), 'CSV columns are missing or duplicated')
        while True:
            line = frames.readline(MAX_FRAME_BYTES+1)
            if not line:
                break
            require(len(line.encode('utf-8')) <= MAX_FRAME_BYTES, 'JSONL frame exceeds the bounded smoke-check size')
            require(count < expected_frames, 'Extra JSONL frame')
            frame = json.loads(line)
            finite_tree(frame, 'frame')
            step = integer(frame['step'], 'Native frame step')
            require(step == count, 'Native frame steps are missing, duplicated or out of order')
            time_s = number(frame['timestampS'], 'Frame time')
            close(time_s, count*dt, 'Monotonic native clock', absolute=1e-12, relative=0.)
            close(frame['unwrappedPhaseRad'], 2*math.pi*frequency*time_s, 'Native phase clock', absolute=1e-10, relative=1e-10)
            require(frame.get('minimalExampleMode') == mode and frame.get('missionQualified') is False, 'Frame mode/qualification mismatch')
            force = vector(frame['forceWorldN'], 'Pair force')
            moment = vector(frame['momentAboutCgWorldNm'], 'Pair moment')
            max_force = max(max_force, *map(abs, force))
            max_moment = max(max_moment, *map(abs, moment))
            cg = vector(frame['cgWorldM'], 'Fixed-body CG')
            first_cg = cg if first_cg is None else first_cg
            require(cg == first_cg, 'The documented fixed-body example moved its CG')
            require(set(frame['wings']) == set(SIDES) and set(frame['meshesWorldM']) == set(SIDES), 'Both separate wings/meshes are required')
            side_forces, side_moments, centres = [], [], []
            elastic_max = 0.
            for side in SIDES:
                wing = frame['wings'][side]
                wf, wm = vector(wing['forceWorldN'], side+' force'), vector(wing['momentAboutCgWorldNm'], side+' moment')
                side_forces.append(wf); side_moments.append(wm)
                nonzero_wing_loads[side] |= max(map(abs, wf)) > 1e-14
                points = mesh_points(frame['meshesWorldM'][side], span, chord, side+' mesh')
                centres.append([sum(v[j] for v in points)/len(points) for j in range(3)])
                if count == 0:
                    initial_points[side] = points
                motion[side] = max(motion[side], max(math.dist(a, b) for a, b in zip(points, initial_points[side])))
                panels = wing['panels']
                require(isinstance(panels, list) and len(panels) == span*chord, side+' panel count mismatch')
                ids = set()
                pf, pm = [0., 0., 0.], [0., 0., 0.]
                for panel in panels:
                    ids.add((integer(panel['spanIndex'], 'Panel span index'), integer(panel['chordIndex'], 'Panel chord index')))
                    require(number(panel['areaM2'], 'Panel area') > 0., 'Panel area is not positive')
                    vector(panel['centerWorldM'], 'Panel centre')
                    number(panel['signedPteraNormalPressurePa'], 'Signed normal-load density')
                    for j, val in enumerate(vector(panel['forceWorldN'], 'Panel force')): pf[j] += val
                    for j, val in enumerate(vector(panel['momentAboutCgWorldNm'], 'Panel moment')): pm[j] += val
                require(ids == {(i, j) for i in range(span) for j in range(chord)}, side+' panel indices are not independent and complete')
                for j in range(3):
                    close(pf[j], wf[j], side+' panel-force sum')
                    close(pm[j], wm[j], side+' panel-moment sum')
                circulation = wing['boundCirculationM2ps']
                require(isinstance(circulation, list) and len(circulation) == len(panels), side+' bound circulation count mismatch')
                for value in circulation: number(value, 'Bound circulation')
                wake = wing['wake']; wake_rows = integer(wake['rows'], side+' wake rows')
                require(wake_rows >= previous_rows[side] and wake_rows <= integer(summary['wakeMaxRows'], 'wakeMaxRows', 1), side+' wake row history is inconsistent')
                require(count != 0 or wake_rows == 0, 'Expected a cold-start wake at frame zero')
                previous_rows[side] = wake_rows
                vertices, gamma, ages = wake['verticesWorldM'], wake['circulationPteraOrientationM2ps'], wake['ageS']
                require(wake.get('geometryExported') is True and len(vertices) == len(gamma) == len(ages) == wake_rows*span, side+' wake geometry/load/age counts differ')
                for quad in vertices: matrix3(quad, 4, 'Wake panel corners')
                for value in gamma: max_wake_gamma = max(max_wake_gamma, abs(number(value, 'Wake circulation')))
                for value in ages: require(number(value, 'Wake age') > 0., 'Shed wake ages must be positive')
                if mode == 'coupled':
                    state = frame['liveStructuralStates'][side]
                    require(integer(state['step'], 'Structural step') == count*4, 'Structural/native frame step mismatch')
                    close(state['timestampS'], time_s, 'Structural/native frame clock', absolute=1e-12, relative=0.)
                    require(state.get('backend') == 'SHARPy NonLinearDynamicPrescribedStep', 'Unexpected structural backend')
                    nodes = matrix3(state['nodesAM'], beam_nodes, side+' beam nodes')
                    reference = matrix3(state['referenceNodesAM'], beam_nodes, side+' beam reference')
                    z = max(abs(a[2]-b[2]) for a,b in zip(nodes, reference))
                    max_beam[side] = max(max_beam[side], z); elastic_max = max(elastic_max, z)
            require(math.dist(*centres) > 1e-9, 'Left/right meshes occupy the same place')
            for j in range(3):
                summed = sum(v[j] for v in side_forces); pair_force_error = max(pair_force_error, abs(summed-force[j]))
                close(summed, force[j], 'Left/right pair-force sum')
                summed = sum(v[j] for v in side_moments); pair_moment_error = max(pair_moment_error, abs(summed-moment[j]))
                close(summed, moment[j], 'Left/right pair-moment sum')
            close(frame['maximumElasticBeamZM'], elastic_max, 'Recorded beam displacement')
            row = next(rows, None)
            require(row is not None and None not in row, 'CSV row is missing or malformed')
            require(int(row['step']) == count, 'CSV step differs from JSONL')
            values = [time_s, frame['unwrappedPhaseRad'], *force, *moment, *side_forces[0], *side_forces[1],
                      frame['maximumElasticBeamZM'], frame['numericalDiagnostics']['relativeLinearResidual']]
            require(frame['numericalDiagnostics'].get('linearSolveCompleted') is True, 'Native linear solve did not complete')
            for name, value in zip(fields[1:], values):
                close(float(row[name]), value, 'CSV '+name, absolute=1e-12, relative=1e-10)
            count += 1
        require(next(rows, None) is None, 'CSV contains extra rows')
    require(count == expected_frames, 'JSONL frame count differs from --expected-frames')
    require(max_force > 1e-14 and max_moment > 1e-14 and all(nonzero_wing_loads.values()), 'Recorded native force/moment histories are trivial')
    require(all(v > 1e-10 for v in motion.values()), 'Wing geometry did not move')
    require(all(v > 0 for v in previous_rows.values()), 'No shed wake geometry recorded')
    if expected_frames >= 3:
        require(max_wake_gamma > 1e-14, 'Shed wake circulation is trivial')

    intervals = read_json(output/'structural_intervals.json')
    require(isinstance(intervals, list), 'Structural interval record is not a list')
    quarters = 0
    if mode == 'coupled':
        require(len(intervals) == expected_frames-1, 'Coupled structural interval count mismatch')
        for i, interval in enumerate(intervals):
            require(integer(interval['sourceNativeStep'], 'Structural source native step') == i, 'Structural load-source interval order mismatch')
            steps = interval['completedSubsteps']
            require(isinstance(steps, list) and len(steps) == 4, 'Each native interval must have four paired structural quarters')
            require(set(interval['loadTransfer']) == set(SIDES), 'Both independent structural load transfers are required')
            for transfer in interval['loadTransfer'].values():
                finite_tree(transfer, 'Load transfer')
                require(max(map(abs, vector(transfer['forceResidualN'], 'Transfer force residual'))) <= 1e-8, 'Panel-corner force closure failed')
                require(max(map(abs, vector(transfer['momentResidualNm'], 'Transfer moment residual'))) <= 1e-8, 'Panel-corner moment closure failed')
            for j, step in enumerate(steps, 1):
                require(integer(step['index'], 'Structural quarter index', 1) == j, 'Structural quarter order mismatch')
                close(step['timestampS'], i*dt+j*structural_dt, 'Structural quarter timestamp', absolute=1e-12, relative=0.)
                quarters += 1
        owner = read_json(output/'worker_ownership.json')
        require(owner.get('createdByThisExample') is True and owner.get('closed') is True, 'Structural worker ownership/closure record failed')
        require(type(owner.get('actualClientExitCode')) is int and owner['actualClientExitCode'] == 0, 'Structural worker did not exit successfully')
        require(type(summary.get('structuralWorkerExitCode')) is int and summary['structuralWorkerExitCode'] == 0, 'Summary structural exit differs')
        require(isinstance(owner.get('containerName'), str) and re.fullmatch(r'v5-experimental-bounded-[0-9a-f]{12}', owner['containerName']), 'Unexpected example worker identity')
        require(all(v > 1e-12 for v in max_beam.values()), 'Both SHARPy beams must show nonzero elastic response')
    else:
        require(intervals == [] and summary.get('structuralWorkerExitCode') is None, 'Rigid example claims structural work')
        require(not (output/'worker_ownership.json').exists(), 'Rigid output contains an unexpected worker record')
    require(integer(summary['completedPairedStructuralSubsteps'], 'Summary paired structural quarters') == quarters, 'Summary structural quarter count differs')
    plot = png_info(output/'loads.png')
    return {'schema': 'rie-portable-example-output-smoke-check-1', 'passed': True, 'mode': mode,
            'nativeFramesVerified': count, 'completedDurationS': (count-1)*dt, 'nativeDtS': dt,
            'pairedStructuralSubstepsVerified': quarters, 'maximumWingPointMotionM': motion,
            'maximumElasticBeamZM': max_beam, 'maximumAbsolutePairForceN': max_force,
            'maximumAbsolutePairMomentNm': max_moment, 'maximumPairForceSumErrorN': pair_force_error,
            'maximumPairMomentSumErrorNm': pair_moment_error, 'finalWakeRows': previous_rows, 'plot': plot,
            'scope': 'Recorded-output smoke consistency only; no solver import or new native execution.',
            'numericalConvergenceEstablished': False, 'physicalValidationEstablished': False,
            'fullPaperReproductionEstablished': False, 'flightOrHoverClaim': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='Fresh output directory created by run_minimal.py')
    parser.add_argument('--expected-frames', type=int, default=12, help='Expected native frame count (default: 12)')
    args = parser.parse_args()
    if args.expected_frames < 2:
        parser.error('--expected-frames must be at least 2')
    try:
        result = check(args.output, args.expected_frames)
    except (OSError, ValueError, KeyError, TypeError, StopIteration, struct.error, zlib.error) as exc:
        print(json.dumps({'schema': 'rie-portable-example-output-smoke-check-1', 'passed': False,
                          'error': str(exc), 'scope': 'Recorded-output smoke consistency; no native solver execution.'}, indent=2))
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
