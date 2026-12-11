"""Actual sixteen-rank capture -> local routes, using unchanged actual serial bindings.

No Fluent/SDK/table import, mesh movement, global NODE_ID assumption or solver.
Capture all ranks after final partitioning; never reuse serial numeric identities.
"""
from pathlib import Path
import argparse, csv, hashlib, importlib.util, itertools, json, math, sys

HERE = Path(__file__).resolve().parent
PACKET = Path('D:/A_paper_revision_RIE/ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d')
SERIAL_CHECKER = Path('D:/A_paper_revision_RIE/Reviewer_Remaining_Evidence_20261018/baffle_registration_candidate_20261018T003000Z/check_baffle_eligibility.py')
COORD_TOL = 1e-12

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def rows(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))

def write_csv(path, header, values):
    with path.open('x', encoding='ascii', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(values)

def integer(value):
    # CSV canonical integer syntax; no float/int truncation.
    text = str(value)
    require(text == str(int(text)), 'Noncanonical integer capture field')
    return int(text)

def xyz(row):
    point = tuple(float(row[key]) for key in ('x_m', 'y_m', 'z_m'))
    require(all(math.isfinite(value) for value in point), 'Nonfinite captured coordinate')
    return point

def canonical_face(sequence):
    require(len(sequence) >= 3 and len(set(sequence)) == len(sequence), 'Degenerate/repeated-node captured face')
    # Cyclic rotations preserve orientation; reversal is deliberately NOT allowed.
    return min(tuple(sequence[index:] + sequence[:index]) for index in range(len(sequence)))

def validate_and_build(assignments, serial_capture, serial_complete, serial_bindings, registration, captures, completes):
    """Pure bounded mapper; fixtures must be labelled synthetic by the caller.

    Authoritative serial validator remains unchanged. Actual parallel IDs are
    scoped to rank; rank-local duplicate/shared wall-shadow IDs remain explicit.
    """
    spec = importlib.util.spec_from_file_location('hb_unchanged_serial_checker_parallel16', SERIAL_CHECKER)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    checker.check(assignments, serial_capture, serial_complete, serial_bindings, registration)
    zones = {integer(row['thread_id']): integer(row['side']) for row in assignments}
    require(len(zones) == 4 and all(list(zones.values()).count(side) == 2 for side in (0,1)),
            'This sixteen-rank candidate requires exactly the actual wall/shadow pair for each wing')
    serial_done = {integer(row['thread_id']): row for row in serial_complete}
    bindings = {(integer(row['side']), integer(row['node_id'])):
                (integer(row['span_cell']), integer(row['chord_cell']), float(row['span_weight']),
                 float(row['chord_weight']), float(row['normal_offset_m'])) for row in serial_bindings}

    # Canonical reference vertices are geometric, not Fluent identities. A
    # coincident wall/shadow or partition copy must use the same exact binding.
    bins = {}
    reference = []
    def locate(side, point, create=False, binding=None):
        key = tuple(math.floor(value / COORD_TOL) for value in point)
        matches = []
        for offset in itertools.product((-1, 0, 1), repeat=3):
            shifted = tuple(a+b for a,b in zip(key, offset))
            for index in bins.get((side, shifted), []):
                if max(abs(a-b) for a,b in zip(reference[index]['xyz'], point)) <= COORD_TOL:
                    matches.append(index)
        require(len(matches) <= 1, 'Ambiguous reference coordinates within the unchanged coordinate tolerance')
        if matches:
            index = matches[0]
            if binding is not None:
                require(reference[index]['binding'] == binding,
                        'Coincident serial nodes have different bindings; diagnose explicitly before MPI')
            return index
        require(create, 'Actual partition coordinate is not on the complete actual serial boundary')
        index = len(reference)
        reference.append({'side': side, 'xyz': point, 'binding': binding})
        bins.setdefault((side, key), []).append(index)
        return index

    serial_faces = {zone: {} for zone in zones}
    serial_vertices = {zone: set() for zone in zones}
    for row in serial_capture:
        side, zone, node, face = (integer(row[key]) for key in ('side','thread_id','node_id','face_id'))
        index = locate(side, xyz(row), create=True, binding=bindings[side,node])
        serial_faces[zone].setdefault(face, []).append(index)
        serial_vertices[zone].add(index)
    serial_face_sets = {zone: {canonical_face(sequence) for sequence in faces.values()}
                        for zone, faces in serial_faces.items()}
    for zone in zones:
        require(len(serial_face_sets[zone]) == integer(serial_done[zone]['face_count']),
                'Serial oriented faces are duplicated/ambiguous')

    require(set(captures) == set(range(16)) == set(completes), 'Exactly sixteen distinct rank capture/completion pairs required')
    union_faces = {zone: set() for zone in zones}
    union_vertices = {zone: set() for zone in zones}
    prepared = {}
    for rank in range(16):
        done = {}
        for row in completes[rank]:
            require(integer(row['rank']) == rank and integer(row['compute_nodes']) == 16, 'Wrong completion rank/count')
            zone, side = integer(row['thread_id']), integer(row['side'])
            require(zone in zones and zones[zone] == side and zone not in done, 'Wrong/duplicate local completed zone')
            require(integer(row['complete']) == 1, 'Incomplete rank capture')
            require(integer(row['shadow_thread_id']) == integer(serial_done[zone]['shadow_thread_id']), 'Shadow relation changed after partition')
            face_count, occurrences = integer(row['face_count']), integer(row['node_occurrences'])
            require(face_count >= 0 and occurrences >= 0 and (face_count == 0) == (occurrences == 0), 'Invalid empty-local completion counts')
            done[zone] = (face_count, occurrences)
        require(set(done) == set(zones), 'Missing local completed zone, including required empty-local receipts')
        local_faces = {zone: {} for zone in zones}
        membership = {zone: set() for zone in zones}
        local_bindings = {}
        id_side = {}
        occurrence_count = {zone: 0 for zone in zones}
        for row in captures[rank]:
            require(integer(row['rank']) == rank and integer(row['compute_nodes']) == 16, 'Wrong capture rank/count')
            side, zone, node, face, ordinal = (integer(row[key]) for key in ('side','thread_id','node_id','face_id','node_ordinal'))
            require(zone in zones and zones[zone] == side and min(node,face,ordinal) >= 0, 'Wrong local identity/side')
            require(integer(row['shadow_thread_id']) == integer(serial_done[zone]['shadow_thread_id']), 'Captured shadow changed')
            require(node not in id_side or id_side[node] == side, 'Local NODE_ID aliases left/right')
            id_side[node] = side
            point = xyz(row)
            index = locate(side, point)
            require(index in serial_vertices[zone], 'Node is on wrong actual wing thread')
            key = (side,node)
            value = (*reference[index]['binding'], *point)
            require(key not in local_bindings or
                    (local_bindings[key][:5] == value[:5] and max(abs(a-b) for a,b in zip(local_bindings[key][5:], point)) <= COORD_TOL),
                    'One rank-local NODE_ID has inconsistent coordinates/bindings')
            local_bindings[key] = value
            sequence = local_faces[zone].setdefault(face, {})
            require(ordinal not in sequence, 'Repeated actual face/node ordinal')
            sequence[ordinal] = index
            membership[zone].add(node)
            union_vertices[zone].add(index)
            occurrence_count[zone] += 1
        local_face_sets = {zone: set() for zone in zones}
        for zone in zones:
            require((len(local_faces[zone]), occurrence_count[zone]) == done[zone], 'Local face/occurrence capture is truncated')
            for sequence in local_faces[zone].values():
                require(set(sequence) == set(range(len(sequence))), 'Missing/reordered face node ordinal')
                face = canonical_face([sequence[index] for index in range(len(sequence))])
                require(face in serial_face_sets[zone], 'Actual oriented face/winding differs from serial boundary')
                require(face not in local_face_sets[zone], 'Duplicated local actual oriented face')
                local_face_sets[zone].add(face)
            union_faces[zone].update(local_face_sets[zone])
        require(len(local_bindings) <= 200000 and sum(map(len,membership.values())) <= 400000, 'Unchanged motion capacity exceeded')
        prepared[rank] = {
            'routes': [(zones[zone], zone, integer(serial_done[zone]['shadow_thread_id']), *done[zone]) for zone in sorted(zones)],
            'bindings': [(*key,*value) for key,value in sorted(local_bindings.items())],
            'members': [(zones[zone],zone,node) for zone in sorted(zones) for node in sorted(membership[zone])],
            'summary': {'rank':rank,'bindingCount':len(local_bindings),
                        'perZone':[{'threadId':zone,'side':zones[zone],'faces':done[zone][0],
                                    'nodeOccurrences':done[zone][1], 'uniqueNodes':len(membership[zone]),
                                    'emptyLocal':done[zone][0] == 0} for zone in sorted(zones)]}}
    for zone in zones:
        require(union_faces[zone] == serial_face_sets[zone] and union_vertices[zone] == serial_vertices[zone],
                'Sixteen-rank union does not cover the COMPLETE actual serial oriented wing boundary')
    return prepared, {'completeSerialBoundaryUnionVerified': True,
                      'globalNodeIdScopeAssumed': False, 'rankLocalIdentityScopeOnly': True,
                      'perZone':[{'threadId':zone,'side':zones[zone],
                                  'orientedFaceCount':len(union_faces[zone]),
                                  'geometricVertexCount':len(union_vertices[zone])} for zone in sorted(zones)]}

def validate_actual_context(context):
    """Metadata gate only; root still supplies independently observed actual capture evidence."""
    require(context.get('synthetic') is False, 'Production preparation rejects synthetic or unclassified captures')
    require(context.get('captureOrigin') == 'actual_fluent_final_partition_sixteen_rank_capture',
            'Actual final-partition sixteen-rank capture origin required; old maps are not inputs')
    require(context.get('capturedAfterFinalPartitioning') is True, 'Fresh capture after final partitioning required')
    require(context.get('capturedRanks') == list(range(16)), 'Explicit complete actual rank set 0..15 required')
    require(context.get('captureSourceSha256') == sha(HERE/'capture_parallel16.c'),
            'Actual capture must bind this sixteen-rank capture source')
    require(isinstance(context.get('captureRunId'),str) and len(context['captureRunId']) >= 16,
            'Distinct actual capture-run identity required')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',action='store_true',help='Source-only plan; no capture/case/SDK/engine reads')
    for name in ('assignment','serial-capture','serial-complete','serial-bindings','serial-registration',
                 'capture-directory','context','serial-case','partitioned-case','output'):
        parser.add_argument('--'+name, type=Path)
    args = parser.parse_args()
    if args.plan or len(sys.argv) == 1:
        print(json.dumps({'schema':'parallel16-source-plan-v1','candidate':str(HERE),
                          'computeNodesRequired':16,'expectedInputBindingCount':39,'sourceOnly':True,'engineInvoked':False,
                          'next':'After serial closure compile/load separate candidate; obtain actual sixteen-rank T0 captures and run this preparer with all ten explicit path arguments.',
                          'runtimeAdmissionGranted':False}))
        return
    require(all(getattr(args,name.replace('-','_')) is not None for name in
                ('assignment','serial-capture','serial-complete','serial-bindings','serial-registration',
                 'capture-directory','context','serial-case','partitioned-case','output')),
            'All ten explicit path arguments are required for actual route preparation')
    require(not args.output.exists(), 'Use a fresh output directory; preserve all earlier routes')
    policy = json.loads((HERE/'source_bindings.json').read_text())
    for item in policy['externalSources']+policy['candidateSources']:
        require(sha(item['path']) == item['sha256'], 'Bound unchanged serial source changed')
    context = json.loads(args.context.read_text(encoding='utf-8-sig'))
    require(context.get('compute_nodes') == 16 and context.get('dimension') == 3, 'Actual sixteen-rank 3D context required')
    require(context.get('node_id_scope') == 'rank_local_capture_no_global_assumption', 'Explicit rank-local identity scope required')
    validate_actual_context(context)
    for key in ('repartitioning_disabled','dynamic_load_balancing_disabled','remeshing_disabled','layering_disabled'):
        require(context.get(key) is True, key+' must be explicitly true')
    paths = [args.assignment,args.serial_capture,args.serial_complete,args.serial_bindings,args.serial_registration,
             args.serial_case,args.partitioned_case]
    captures, completes = {}, {}
    for rank in range(16):
        capture = args.capture_directory/f'baffle_capture_nodes_rank_{rank}.csv'
        complete = args.capture_directory/f'baffle_capture_complete_rank_{rank}.csv'
        paths.extend((capture,complete))
        captures[rank], completes[rank] = rows(capture), rows(complete)
    require(len(paths) == 39, 'Sixteen-rank input contract is exactly 7 base inputs plus 32 actual rank files')
    expected = context.get('inputBindings')
    require(isinstance(expected,list) and len(expected) == len(paths), 'Exact input context binding set required')
    require(len({str(path.resolve()) for path in paths}) == len(paths), 'Each capture/case evidence path must be distinct')
    require(len({str(Path(item['path']).resolve()) for item in expected}) == len(expected), 'Duplicate context input binding path')
    require({str(Path(item['path']).resolve()):item['sha256'] for item in expected} ==
            {str(path.resolve()):sha(path) for path in paths}, 'Actual capture/case input hashes do not match the complete context')
    registration = json.loads(args.serial_registration.read_text(encoding='utf-8-sig'))
    require(registration['captured_nodes_sha256'] == sha(args.serial_capture) and
            registration['bindings_sha256'] == sha(args.serial_bindings), 'Serial registration does not bind this actual capture')
    require(registration['registration_source_sha256'] == sha(PACKET/'register_surface_nodes_original.py') and
            registration['source_transfer_manifest_sha256'] == sha(PACKET/'transfer_manifest.json'), 'Different original registrar or replay source')
    prepared, coverage = validate_and_build(rows(args.assignment),rows(args.serial_capture),rows(args.serial_complete),
                                            rows(args.serial_bindings),registration,captures,completes)
    args.output.mkdir(parents=True)
    for rank, value in prepared.items():
        write_csv(args.output/f'wing_threads_parallel16_rank_{rank}.csv',
                  ['side','thread_id','shadow_thread_id','local_face_count','local_node_occurrences'],value['routes'])
        write_csv(args.output/f'node_bindings_parallel16_rank_{rank}.csv',
                  ['side','node_id','span_cell','chord_cell','span_weight','chord_weight','normal_offset_m','x0_m','y0_m','z0_m'],value['bindings'])
        write_csv(args.output/f'node_thread_membership_parallel16_rank_{rank}.csv',
                  ['side','thread_id','node_id'],value['members'])
        write_csv(args.output/f'parallel16_ready_rank_{rank}.csv',['rank','compute_nodes','source_ready'],[(rank,16,1)])
    report = {'schema':'rank-local-sixteen-node-baffle-routes-v1','captureClassification':'declared_actual_fresh_sixteen_rank_capture',
              'inputBindings':expected+[{'path':str(args.context.resolve()),'sha256':sha(args.context)}],
              'sourceBindings':policy,'coverage':coverage,'perRank':[prepared[rank]['summary'] for rank in range(16)],
              'outputs':[{'path':str(path.resolve()),'sha256':sha(path)} for path in sorted(args.output.glob('*.csv'))],
              'runtimeAdmissionGranted':False,'FluentSixteenRankMotionValidated':False,'flowIterations':0,
              'scope':'Source preparation and actual capture coverage only. Compile/load, rank scheduling, shared-node exchange, actual knot/midpoint/fullclock coordinate and volume-quality preview remain required.'}
    (args.output/'parallel16_route_manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'output':str(args.output),'completeSerialBoundaryUnionVerified':True,'runtimeAdmissionGranted':False}))

if __name__ == '__main__':
    main()
