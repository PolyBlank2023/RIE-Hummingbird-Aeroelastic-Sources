"""Explicit current-owner C16 knot/midpoint capture plus offline replay comparison.
Default plan has no engine operations. ROOT may call run_capture(...) inside its
fresh owned Fluent console. CLI --compare is offline only. Captures/manifest
inputs remain immutable; no load/repartition/UDF recompile/flow/automatic reset.
"""
import argparse,csv,datetime as dt,hashlib,json,math,re,shutil,time,uuid
from pathlib import Path

PACKET=Path('D:/A_paper_revision_RIE/ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d')
POINTS=(('t0','smoke_t0',0.0),('knot_0001','smoke_knot_0001',6.25e-5),('midpoint_1p5','smoke_midpoint_1p5',9.375e-5))
TOL=1e-12
CAPTURE_SYMBOL='hb_capture_baffle_membership_parallel16_v1::capture16'
CALLBACK_PATTERN=re.compile(r'HB_PARALLEL16_CALLBACK rank=(\d+) compute_nodes=(\d+) side=(\d+) thread=(\d+) time=([\d.eE+\-]+) unique=(\d+) faces=(\d+) occurrences=(\d+)(?: moved_occurrences=(\d+) skipped_occurrences=(\d+))? empty_local=(\d+) runtime_qualified=0')

def require(condition,message):
    if not condition:raise ValueError(message)

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def bind(path):
    p=Path(path).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))

def rows(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))

def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def save_new(path,value):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')

def route_model(route_directory):
    route_directory=Path(route_directory).resolve();manifest_path=route_directory/'parallel16_route_manifest.json';manifest=load(manifest_path)
    require(manifest.get('schema')=='rank-local-sixteen-node-baffle-routes-v1'
        and manifest.get('coverage',{}).get('completeSerialBoundaryUnionVerified') is True,'Actual complete-boundary C16 route manifest required')
    outputs=manifest.get('outputs',[])
    require(len(outputs)==64 and len({Path(r['path']).resolve() for r in outputs})==64,'Exactly64 distinct route/ready CSV outputs required')
    for r in outputs:
        p=Path(r['path']).resolve();require(p.parent==route_directory and p.is_file() and sha(p)==r['sha256'],'Actual route bytes/path changed')
    bindings,members,routes={},{},{}
    for rank in range(16):
        for r in rows(route_directory/f'node_bindings_parallel16_rank_{rank}.csv'):
            key=rank,int(r['side']),int(r['node_id']);require(key not in bindings,'Duplicate rank-local binding');bindings[key]=r
        for r in rows(route_directory/f'node_thread_membership_parallel16_rank_{rank}.csv'):
            key=rank,int(r['side']),int(r['thread_id']);members.setdefault(key,set()).add(int(r['node_id']))
        for r in rows(route_directory/f'wing_threads_parallel16_rank_{rank}.csv'):
            key=rank,int(r['side']),int(r['thread_id']);require(key not in routes,'Duplicate rank-local wall route')
            routes[key]=int(r['shadow_thread_id']),int(r['local_face_count']),int(r['local_node_occurrences'])
    perrank=manifest.get('perRank',[])
    require(len(perrank)==16 and {r['rank'] for r in perrank}==set(range(16)),'Sixteen manifest rank summaries required')
    require(len(routes)==64 and len(bindings)>0 and len(bindings)==sum(int(r['bindingCount']) for r in perrank),'Actual binding/route counts disagree with manifest')
    for r in perrank:require(sum(k[0]==r['rank'] for k in bindings)==r['bindingCount'],'Actual per-rank binding count changed')
    for key,(shadow,faces,occ) in routes.items():
        require(faces>=0 and occ==3*faces and (key[0],key[1],shadow) in routes
            and routes[(key[0],key[1],shadow)][0]==key[2],'Invalid actual reciprocal T3 route')
        require((faces==0)==(len(members.get(key,set()))==0),'Actual empty local route/member disagreement')
    return manifest_path,manifest,bindings,members,routes

def capture_paths(runtime):
    return [Path(runtime)/f'baffle_capture_{stem}_rank_{rank}.csv' for rank in range(16) for stem in ('nodes','complete')]

def preserve_runtime_captures(runtime,destination,protected,assignment):
    present=[p for p in capture_paths(runtime) if p.exists()]
    require(present,'Expected actual current rank capture files')
    require(not destination.exists(),'Preserve prior smoke snapshot directory')
    require(all(p.resolve() not in protected for p in present),'Runtime capture is an immutable manifest input: use fresh unbound current capture copies, never move bound evidence')
    destination.mkdir();inputs=[]
    for p in present:
        require(p.parent.resolve()==Path(runtime).resolve() and p.is_file(),'Unexpected capture source')
        before=bind(p);target=destination/p.name
        shutil.move(str(p),str(target));require(sha(target)==before['sha256'],'Actual capture changed while preserving')
        inputs.append(dict(sourceBeforeMove=before,snapshot=bind(target)))
    target=destination/assignment.name;shutil.copy2(assignment,target);require(sha(target)==sha(assignment),'Assignment changed while preserving')
    return inputs

def callback_receipt(text,at,routes,members):
    found={};duplicates=0
    for m in CALLBACK_PATTERN.finditer(text):
        rank,count,side,tid=int(m[1]),int(m[2]),int(m[3]),int(m[4]);when=float(m[5])
        if abs(when-at)>TOL:continue
        key=rank,side,tid;unique,faces,occ=int(m[6]),int(m[7]),int(m[8]);empty=int(m[11])
        require(count==16 and key in routes and all(math.isfinite(v) for v in (when,)),'Unexpected actual callback identity/time')
        require(routes[key][1:]==(faces,occ) and unique==len(members.get(key,set())) and empty==int(faces==0),
            'Actual callback local coverage or explicit empty receipt differs from routes')
        moved=None if m[9] is None else int(m[9]);skipped=None if m[10] is None else int(m[10])
        require((faces==0 and moved is None and skipped is None) or
            (faces>0 and moved is not None and skipped is not None and moved+skipped==occ),'Actual callback moved/skipped occurrence accounting invalid')
        if key in found:duplicates+=1
        found[key]=dict(rank=rank,side=side,threadId=tid,timeS=when,uniqueNodes=unique,faces=faces,nodeOccurrences=occ,
            movedOccurrences=moved,skippedOccurrences=skipped,explicitEmptyLocal=bool(empty))
    require(set(found)==set(routes),'Actual64 wall/shadow callbacks, including empty local routes, not all observed at requested time')
    return dict(timeS=at,all64ActualLocalCallbacksObserved=True,callbackRouteCount=len(found),duplicateCallbackObservations=duplicates,
        records=[found[k] for k in sorted(found)],runtimePhysicalQualificationClaimed=False)

def run_capture(session,record,runtime,owner_output,route_directory,smoke_directory):
    """ROOT explicit call only: actual T0 capture,62.5us mesh step,capture,31.25us,capture."""
    runtime,owner_output,route_directory,smoke_directory=[Path(p).resolve() for p in (runtime,owner_output,route_directory,smoke_directory)]
    require(Path.cwd().resolve()==runtime,'Use actual retained ROOT-owned Fluent CWD')
    state=load(owner_output/'console_stage.json')
    require(state.get('sessionReady') is True and state.get('processorCount')==16 and state.get('ownershipReleased') is False
        and Path(state['runtime']).resolve()==runtime,'Actual active sixteen-rank owner required')
    require(smoke_directory.is_relative_to(owner_output) and not smoke_directory.exists(),'Fresh smoke output under actual owner required')
    require(abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14,'Untouched actual T0 required')
    mp,manifest,bindings,members,routes=route_model(route_directory)
    protected={Path(r['path']).resolve() for r in manifest.get('inputBindings',[])+manifest.get('outputs',[])}|{mp.resolve()}
    assignment=runtime/'wing_zone_membership.csv';require(assignment.is_file(),'Actual current wing assignment required')
    expected_assignment={(k[1],k[2]) for k in routes};actual_assignment={(int(r['side']),int(r['thread_id'])) for r in rows(assignment)}
    require(actual_assignment==expected_assignment and len(actual_assignment)==4,'Current actual wing assignment differs from C16 routes')
    par=session.settings.parallel;dm=session.settings.setup.dynamic_mesh
    require(par.partition.auto.case_file.get_state() is False and par.load_balance.dynamic_mesh.use.get_state() is False
        and par.load_balance.mesh_adaption.use.get_state() is False and dm.methods.remeshing.enabled.get_state() is False
        and dm.methods.layering.enabled.get_state() is False,'Actual partition/topology must remain frozen')
    require(dm.enabled.get_state() is True,'Actual configured dynamic mesh required')
    info=session.fields.field_info.get_surfaces_info();zones=dm.dynamic_zones.get_state()
    for side,tid in actual_assignment:
        names=[n for n,v in info.items() if int(v['zone_id'])==tid and v['zone_type']=='wall'];require(len(names)==1,'Actual physical wall route absent')
        entries=[v for v in zones.values() if v['zone']==names[0]]
        hook=('hb_baffle_left_parallel16_v1' if side==0 else 'hb_baffle_right_parallel16_v1')+'::motion16'
        require(len(entries)==1 and entries[0]['type']=='user-defined' and entries[0]['motion']['motion_def']==hook
            and entries[0]['motion']['exclude_motion_bc'] is False and entries[0]['motion']['relative_motion']['enabled'] is False,'Actual four wall/shadow motion hooks differ')
    transcript=owner_output/'actual_fluent_transcript.log';require(transcript.is_file(),'Actual owner transcript required for32callback receipts')
    smoke_directory.mkdir();initial=dict(schema='actual-sixteen-rank-smoke-capture-sequence-v1',status='running',
        owner=str(owner_output),runtime=str(runtime),routeManifest=bind(mp),source=bind(__file__),
        expectedTimesS=[p[2] for p in POINTS],points=[],meshOnly=True,fluidStepsExecuted=0)
    save_new(smoke_directory/'capture_started.json',initial)
    if any(p.exists() for p in capture_paths(runtime)):
        archived=preserve_runtime_captures(runtime,smoke_directory/'preexisting_runtime_captures',protected,assignment)
        save_new(smoke_directory/'preexisting_capture_preservation.json',archived)
    try:
        for index,(label,directory,at) in enumerate(POINTS):
            cb=None
            if index:
                delta=at-POINTS[index-1][2];start=transcript.stat().st_size
                record('actual16_smoke_'+label+'_mesh_step',dm.mesh_motion(dt=delta,steps=1,display_grid=False,display_frequency=1,
                    save_picture=False,enable_autosave=False,update_mesh_interfaces=False,update_overset_interfaces=False,update_monitors=False))
                # Read only this completed step's append, bounded to16MiB. A
                # brief transcript flush retry never triggers solver calls.
                deadline=time.monotonic()+1.0;last=None;callback_error=None
                while True:
                    end=transcript.stat().st_size;require(end-start<=16*1024*1024,'Unexpectedly large single mesh-step transcript append')
                    with transcript.open('rb') as f:f.seek(start);segment=f.read(end-start)
                    text=segment.decode('utf-8',errors='replace')
                    try:cb=callback_receipt(text,at,routes,members);break
                    except ValueError as error:
                        last=error
                        if time.monotonic()>=deadline:callback_error=last;break
                        time.sleep(.1)
                rawpath=smoke_directory/(label+'_actual_mesh_step_transcript.log');rawpath.write_bytes(segment)
                if callback_error is not None:
                    save_new(smoke_directory/(label+'_failed_callback_receipt.json'),dict(actualTranscriptSegment=bind(rawpath),
                        sourceTranscript=str(transcript),startByte=start,endByte=end,requestedTimeS=at,
                        actualMeshStepNormallyReturned=True,passed=False,error=str(callback_error)))
                    raise callback_error
                cb.update(actualTranscriptSegment=bind(rawpath),sourceTranscript=str(transcript),startByte=start,endByte=end,
                    actualMeshStepNormallyReturned=True,actualSchemeFlowTimeS=float(session.scheme.eval("(rpgetvar 'flow-time)")))
                save_new(smoke_directory/(label+'_callback_receipt.json'),cb)
                record('actual16_smoke_'+label+'_callback_receipts',cb)
            record('actual16_smoke_'+label+'_actual_capture',session.execute_tui('/define/user-defined/execute-on-demand "'+CAPTURE_SYMBOL+'"'))
            require(all(p.is_file() for p in capture_paths(runtime)),'All32 actual rank CSVs required after C16 capture')
            saved=preserve_runtime_captures(runtime,smoke_directory/directory,protected,assignment)
            point=dict(label=label,directory=directory,declaredMeshTimeS=at,actualSchemeFlowTimeS=float(session.scheme.eval("(rpgetvar 'flow-time)")),
                captures=saved,assignment=bind(smoke_directory/directory/assignment.name),callbackReceipt=None if cb is None else bind(smoke_directory/(label+'_callback_receipt.json')))
            initial['points'].append(point);save_new(smoke_directory/(label+'_capture_receipt.json'),point)
        initial.update(status='completed',finishedUtc=dt.datetime.now(dt.timezone.utc).isoformat(),
            leftAtMidpointMeshTimeS=POINTS[-1][2],offlinePositionComparisonPending=True,
            fullHorizonQualified=False,CFDAdmissionGranted=False,automaticT0ReloadPerformed=False,
            nextStep='Separate offline comparison, then explicit fresh T0 reload/current-ID capture/routes/cache reset before full preview or fluid')
        save_new(smoke_directory/'capture_sequence.json',initial);record('actual16_smoke_capture_sequence_complete',initial)
        return initial
    except BaseException as error:
        initial.update(status='failed',failure=dict(type=type(error).__name__,message=str(error)),finishedUtc=dt.datetime.now(dt.timezone.utc).isoformat())
        save_new(smoke_directory/'capture_sequence_failed.json',initial);raise

def expected(position_frames, times, at, row):
    k = int(np.searchsorted(times, at, side="right")) - 1
    k = max(0, min(k, 1))
    q = (at - times[k]) / (times[k+1] - times[k])
    side, i, j = (int(row[name]) for name in ("side", "span_cell", "chord_cell"))
    u, v, offset = (float(row[name]) for name in ("span_weight", "chord_weight", "normal_offset_m"))
    assert abs(offset) <= 1e-10 and 0 <= u <= 1 and 0 <= v <= 1
    cells = []
    for di, dj in ((0, 0), (1, 0), (0, 1), (1, 1)):
        cells.append((1-q)*position_frames[k, side, i+di, j+dj] + q*position_frames[k+1, side, i+di, j+dj])
    c = np.asarray(cells)
    answer = np.zeros(3)
    for p, weight in enumerate(((1-u)*(1-v), u*(1-v), (1-u)*v, u*v)):
        answer += weight*c[p]
    ds = (1-v)*(c[1]-c[0]) + v*(c[3]-c[2])
    dc = (1-u)*(c[2]-c[0]) + u*(c[3]-c[1])
    normal = np.cross(ds, dc)
    assert np.linalg.norm(normal) > 1e-16
    return answer + offset*normal/np.linalg.norm(normal)

def compare(owner_output,route_directory,smoke_directory,comparison_output):
    global np
    import numpy as np
    owner_output,ROUTES,CONSOLE,output=[Path(p).resolve() for p in (owner_output,route_directory,smoke_directory,comparison_output)]
    require(not output.exists(),"Use a fresh comparison output directory")
    sequence=load(CONSOLE/"capture_sequence.json")
    require(sequence.get("status")=="completed" and Path(sequence["owner"]).resolve()==owner_output
        and sequence["source"]["sha256"]==sha(__file__),"Actual completed smoke capture sequence/current source required")
    model_path,model_manifest,model_bindings,model_members,model_routes=route_model(ROUTES)
    require(Path(sequence['routeManifest']['path']).resolve()==model_path and sequence['routeManifest']['sha256']==sha(model_path),
        'Offline route manifest differs from the actual capture sequence')
    require(CONSOLE.is_relative_to(owner_output) and [(p['label'],p['directory'],p['declaredMeshTimeS']) for p in sequence['points']]==list(POINTS),
        'Actual smoke point order/times/output binding differs')
    for point in sequence['points']:
        require(len(point['captures'])==32 and {Path(e['snapshot']['path']).resolve() for e in point['captures']}==
            set(capture_paths(CONSOLE/point['directory'])),'Actual point must bind all32 permanent rank CSVs')
    callback_reports=[]
    for label,_,at in POINTS[1:]:
        receipt=load(CONSOLE/(label+"_callback_receipt.json"));raw=Path(receipt["actualTranscriptSegment"]["path"])
        require(raw.parent==CONSOLE and sha(raw)==receipt["actualTranscriptSegment"]["sha256"],"Actual callback transcript segment changed")
        callback_reports.append(callback_receipt(raw.read_text(encoding="utf-8"),at,model_routes,model_members))
    required = [CONSOLE / directory / name for _, directory, _ in POINTS
                for name in ["wing_zone_membership.csv"] +
                ["baffle_capture_%s_rank_%d.csv" % (stem, rank) for rank in range(16) for stem in ("nodes", "complete")]]
    require(all(path.is_file() for path in required),'Actual complete smoke bundles required; no active-frame polling')
    output.mkdir()
    for point in sequence["points"]:
        for entry in point["captures"]:
            b=entry["snapshot"];require(sha(b["path"])==b["sha256"],"Actual capture no longer matches completed sequence")
    inputs = []
    for _, directory, _ in POINTS:
        target_directory = output / directory
        target_directory.mkdir()
        for source in [path for path in required if path.parent.name == directory]:
            before = sha(source)
            target = target_directory / source.name
            shutil.copyfile(source, target)
            assert before == sha(target) == sha(source), "Capture changed during snapshot"
            inputs.append({"path": str(source), "snapshot": str(target), "sha256": before})
    manifest = json.loads((ROUTES / "parallel16_route_manifest.json").read_text())
    assert manifest["coverage"]["completeSerialBoundaryUnionVerified"] is True
    for item in manifest["outputs"]:
        assert sha(item["path"]) == item["sha256"]
    position_path = PACKET / "recorded/positions_world_m.npy"
    times_path = PACKET / "recorded/times_s.npy"
    positions = np.load(position_path, mmap_mode="r")
    times = np.load(times_path, mmap_mode="r")
    assert positions.shape == (7681, 2, 21, 9, 3)
    assert list(times[:3]) == [0.0, 6.25e-5, .000125]
    frames = np.array(positions[:3], copy=True)
    np.save(output / "recorded_frames_0_1_2.npy", frames)
    frame_times = np.array(times[:3], copy=True)
    bindings, members, routes = {}, {}, {}
    for rank in range(16):
        for row in rows(ROUTES / ("node_bindings_parallel16_rank_%d.csv" % rank)):
            key = rank, int(row["side"]), int(row["node_id"])
            assert key not in bindings
            bindings[key] = row
        for row in rows(ROUTES / ("node_thread_membership_parallel16_rank_%d.csv" % rank)):
            members.setdefault((rank, int(row["side"]), int(row["thread_id"])), set()).add(int(row["node_id"]))
        for row in rows(ROUTES / ("wing_threads_parallel16_rank_%d.csv" % rank)):
            key = rank, int(row["side"]), int(row["thread_id"])
            routes[key] = (int(row["shadow_thread_id"]), int(row["local_face_count"]), int(row["local_node_occurrences"]))
    assert len(bindings)==len(model_bindings) and len(routes)==64
    assert bindings==model_bindings and routes==model_routes and members==model_members
    actual, expected_points, reports, all_csv_rows = {}, {}, [], []
    for label, directory, at in POINTS:
        coordinates, seen_members, face_ordinals, counts, completed = {}, {}, {}, {}, {}
        for rank in range(16):
            for row in rows(output / directory / ("baffle_capture_complete_rank_%d.csv" % rank)):
                assert int(row["rank"]) == rank and int(row["compute_nodes"]) == 16 and int(row["complete"]) == 1
                key = rank, int(row["side"]), int(row["thread_id"])
                value = int(row["shadow_thread_id"]), int(row["face_count"]), int(row["node_occurrences"])
                assert key not in completed and routes[key] == value
                completed[key] = value
            for row in rows(output / directory / ("baffle_capture_nodes_rank_%d.csv" % rank)):
                assert int(row["rank"]) == rank and int(row["compute_nodes"]) == 16
                side, tid, nid, face, ordinal = (int(row[name]) for name in
                    ("side", "thread_id", "node_id", "face_id", "node_ordinal"))
                key, route_key = (rank, side, nid), (rank, side, tid)
                assert key in bindings and int(row["shadow_thread_id"]) == routes[route_key][0]
                xyz = np.array([float(row[name]) for name in ("x_m", "y_m", "z_m")])
                assert np.isfinite(xyz).all()
                if key in coordinates:
                    assert np.max(np.abs(coordinates[key] - xyz)) <= TOL
                coordinates[key] = xyz
                seen_members.setdefault(route_key, set()).add(nid)
                ordinal_set = face_ordinals.setdefault((*route_key, face), set())
                assert ordinal not in ordinal_set
                ordinal_set.add(ordinal)
                counts[route_key] = counts.get(route_key, 0) + 1
        assert set(coordinates) == set(bindings) and completed == routes
        for key, (_, face_count, occurrence_count) in routes.items():
            assert seen_members.get(key, set()) == members.get(key, set())
            faces = [value for face_key, value in face_ordinals.items() if face_key[:3] == key]
            assert len(faces) == face_count and counts.get(key, 0) == occurrence_count
            assert all(value == {0,1,2} for value in faces)
        expected_here = {key: expected(frames, frame_times, at, row) for key, row in bindings.items()}
        errors = np.array([coordinates[key] - expected_here[key] for key in sorted(bindings)])
        max_component = float(np.max(np.abs(errors)))
        max_euclidean = float(np.max(np.linalg.norm(errors, axis=1)))
        reports.append({"label": label, "timeS": at, "rankLocalIds": len(coordinates),
            "all64RouteCompletionsMatch": True, "exactDeclaredNodeMembership": True,
            "maximumPositionAbsoluteComponentErrorM": max_component,
            "maximumPositionEuclideanErrorM": max_euclidean,
            "strict1e12AbsolutePositionTolerancePassed": max_euclidean <= TOL,
            "perRankBindings": {str(rank): sum(key[0] == rank for key in coordinates) for rank in range(16)}})
        for key in sorted(bindings):
            all_csv_rows.append([label, at, *key, *coordinates[key], *expected_here[key], *(coordinates[key]-expected_here[key])])
        actual[label], expected_points[label] = coordinates, expected_here
    secants = []
    for (label0, _, time0), (label1, _, time1) in zip(POINTS, POINTS[1:]):
        delta = time1-time0
        error = np.array([((actual[label1][key]-actual[label0][key]) -
                           (expected_points[label1][key]-expected_points[label0][key]))/delta for key in sorted(bindings)])
        secants.append({"startLabel": label0, "endLabel": label1, "intervalS": delta,
            "maximumCaptureSecantAbsoluteComponentErrorMps": float(np.max(np.abs(error))),
            "maximumCaptureSecantEuclideanErrorMps": float(np.max(np.linalg.norm(error, axis=1))),
            "coordinateTolerancePropagatedSecantBoundMps": 2*TOL/delta,
            "withinPropagatedCoordinateTolerance": float(np.max(np.linalg.norm(error, axis=1))) <= 2*TOL/delta,
            "isSolverVelocityField": False})
    with (output / "all_actual_nodes_and_replay.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["label", "time_s", "rank", "side", "node_id", "actual_x", "actual_y", "actual_z",
                         "expected_x", "expected_y", "expected_z", "error_x", "error_y", "error_z"])
        writer.writerows(all_csv_rows)
    report = {"schema": "actual-sixteen-rank-knot-midpoint-replay-smoke-v1",
        "createdUtc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "passed": all(row["strict1e12AbsolutePositionTolerancePassed"] for row in reports)
                  and all(row["withinPropagatedCoordinateTolerance"] for row in secants),
        "strictPositionAbsoluteToleranceM": TOL, "positionComparisons": reports,
        "captureDerivedSecantComparisons": secants,
        "actualGlobalBoundaryCoveragePreviouslyVerified": True,
        "routeManifest": {"path": str(ROUTES / "parallel16_route_manifest.json"),
                          "sha256": sha(ROUTES / "parallel16_route_manifest.json")},
        "actualCaptureInputs": inputs, "selectedRecordedFramesSha256": sha(output / "recorded_frames_0_1_2.npy"),
        "recordedArray": {"path": str(position_path), "access": "read-onlymemmap,frames0..2only", "wholeArrayRehashed": False},
        "comparisonSourceSha256": sha(__file__), "allNodeCsvSha256": sha(output / "all_actual_nodes_and_replay.csv"),
        "FluentVelocityFieldCaptured": False, "FluentVelocityFieldValidated": False,
        "signedCellQualityRecomputedByThisScript": False, "fullHorizonQualified": False, "CFDForceResult": False,
        "engineInvoked": False,"actualAll64CallbackComparisons":callback_reports,
        "actualRankLocalBindingCount":len(bindings),"bindingCountTakenFromActualManifest":True}
    (output / "comparison.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({"output": str(output), "passed": report["passed"],
                      "positions": reports, "captureSecants": secants}, indent=2))
    return 0 if report["passed"] else 1


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--compare',action='store_true')
    for name in ('owner-output','route-directory','smoke-directory','output'):parser.add_argument('--'+name,type=Path)
    args=parser.parse_args(argv)
    if not args.compare:
        print(json.dumps(dict(sourceOnlyPlan=True,engineInvoked=False,rootCallable='run_capture(session,record,runtime,owner_output,route_directory,smoke_directory)',
            meshOnlyTimesS=[p[2] for p in POINTS],rankCount=16,physicalRouteCount=64,positionAbsoluteToleranceM=TOL,
            bindingCount='actual manifest; no644 constant',automaticFlow=False,automaticT0Reload=False),indent=2));return 0
    require(all((args.owner_output,args.route_directory,args.smoke_directory,args.output)),'Offline --compare needs all four explicit path arguments')
    return compare(args.owner_output,args.route_directory,args.smoke_directory,args.output)

if __name__=='__main__':raise SystemExit(main())
