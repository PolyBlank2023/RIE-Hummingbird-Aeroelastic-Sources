"""Finish source-bound offline replay packet after its verification passes."""
from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,importlib.util,json,shutil
import numpy as np
OUT=Path(__file__).resolve().parent
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(p,v):Path(p).write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
m=load(OUT/'export_manifest.json');v=load(OUT/'offline_replay_verification.json');assert v['allChecksPassed']
guard=load(OUT/'tests/registration_weight_guard_test.json');assert guard['checksFailed']==0 and guard['checksPassed']==6
assert guard['newPacketCSourceSha256']==sha(OUT/'recorded_surface_grid_motion_elastic12_v1.c')
run=Path(m['sourceRun']);manifest=load(run/'run_manifest.json')
for name in ['history.csv','metrics.json']:
 source=run/name;assert sha(source)==manifest['outputs'][name]['sha256'];shutil.copy2(source,OUT/'source_snapshots'/name)
donor=Path(r'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native')
snap_path=donor/'snapshot_manifest.json';assert manifest['sourceBindings'][str(snap_path)]['sha256']==sha(snap_path)
frames=donor/'v5_app/frames.py';row=next(x for x in load(snap_path)['rows'] if x['path']=='v5_app/frames.py');assert row['sha256']==sha(frames)
shutil.copy2(frames,OUT/'source_snapshots/coordinate_contract_frames.py')
dump(OUT/'coordinate_and_source_binding.json',{'schema':'current-elastic12-world-identity-transfer-v1','closedRunManifestSha256':sha(run/'run_manifest.json'),'closedRawFramesSha256':m['rawSource']['sha256'],'closedDonorManifestSha256':sha(snap_path),'coordinateSource':{'path':str(frames),'sha256':sha(frames)},'coordinateContractVersion':'v5-coordinate-contract-4','mapping':'FluentglobalXYZ=recordedSIWORLDxyz identity; no extra reflection/rotation/CG subtraction','physicalNoseRegistrationUnresolved':True,'rightOutwardSpan':'numericBODY+Y','leftOutwardSpan':'numericBODY-Y','materialChord':'positiveL-to-U','sourceCgWorldM':[0,0,.2],'physicalAmbientWorldMps':[0,0,0],'nativeMarkerWorldMps':[0,0,-2],'markerIsCFDAmbient':False,'sourceBindingForHistory':manifest['outputs']['history.csv'],'nativeInputOverrides':None})
# Reuse preserved inverse-bilinear registrar exactly, with clearly synthetic IDs only.
positions=np.load(OUT/'recorded/positions_world_m.npy',mmap_mode='r')
obj=(OUT/'reference_surface_t0.obj').read_text(encoding='ascii').splitlines()
obj_vertices=np.asarray([[float(v) for v in line.split()[1:]] for line in obj if line.startswith('v ')])
obj_faces=[[int(v) for v in line.split()[1:]] for line in obj if line.startswith('f ')]
assert np.array_equal(obj_vertices,positions[0].reshape(-1,3)) and len(obj_faces)==320
expected_faces=[[side*189+a*9+b+1 for a,b in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]] for side in range(2) for i in range(20) for j in range(8)]
assert obj_faces==expected_faces
patches=np.stack([positions[0,:,:-1,:-1],positions[0,:,1:,:-1],positions[0,:,:-1,1:],positions[0,:,1:,1:]],axis=-2)
dump(OUT/'reference_bilinear_patches_t0.json',{'schema':'recorded-initial-bilinear-wall-patches-v1','sourceExportManifestSha256':sha(OUT/'export_manifest.json'),'coordinateFrame':'Absolute SI WORLD; identity','sides':['left','right'],'controlPointOrder':['p00','p10','p01','p11'],'controlPointsShape':list(patches.shape),'controlPointsWorldM':patches.tolist(),'surfaceEquation':'(1-u)(1-v)p00+u(1-v)p10+(1-u)v*p01+uv*p11','tensorBSplineRepresentation':{'degreeU':1,'degreeV':1,'knotsU':[0,0,1,1],'knotsV':[0,0,1,1],'weights':'all1'},'meaning':'The explicit bilinear transfer surface inferred between recorded vertices, not a measured continuous film shape. OBJ quads preserve corners/topology; automatic triangulation need not preserve these patch interiors.','actualVolumeMeshGenerated':False})
dump(OUT/'tests/initial_surface_asset_check.json',{'objVertices':378,'objFaces':320,'allObjVerticesEqualRecordedFrame0':True,'allObjFaceIndicesMatchRecordedTopology':True,'bilinearPatchControlShape':list(patches.shape),'sourceInitialPositionArraySha256':__import__('hashlib').sha256(np.asarray(positions[0]).tobytes()).hexdigest(),'physicalContinuousShapeValidation':False,'actualCFDMeshGenerated':False})
capture=OUT/'tests/SYNTHETIC_reference_vertices_NOT_Fluent.csv'
with capture.open('w',encoding='ascii',newline='') as f:
 writer=csv.writer(f);writer.writerow(['side','node_id','x_m','y_m','z_m'])
 for side in range(2):
  for i in range(21):
   for j in range(9):writer.writerow([side,i*9+j+1,*positions[0,side,i,j]])
registrar=OUT/'register_surface_nodes_original.py'
spec=importlib.util.spec_from_file_location('packet_source_registrar',registrar);reg=importlib.util.module_from_spec(spec);spec.loader.exec_module(reg)
test_out=OUT/'tests/SYNTHETIC_registration_NOT_Fluent'
result=reg.register(OUT,capture,test_out,tolerance_m=1e-8,max_normal_offset_m=1e-10)
assert result['unique_nodes']==378 and result['maximum_tangential_error_m']<=1e-8 and result['maximum_normal_offset_m']<=1e-10
dump(OUT/'tests/synthetic_registration_scope.json',{'syntheticInputOnly':True,'actualFluentNodeIDsRecovered':False,'actualCFDWallNodeBindingAdmitted':False,'sourceScriptSha256':sha(registrar),'inputSha256':sha(capture),'resultManifestSha256':sha(test_out/'registration_manifest.json'),'uniqueVertices':378,'maximumTangentialErrorM':result['maximum_tangential_error_m'],'maximumNormalOffsetM':result['maximum_normal_offset_m'],'actualFluentNodeMotionVerified':False,'noActiveRegistrationCopiedToPacketRoot':True})
report=f"""Current elastic-rate 12-cycle one-way Fluent replay packet

Source: {m['sourceRun']}
Accepted-recording SHA-256: {m['rawSource']['sha256']}

This packet contains all 7,681 accepted frames from the completed current model: both wings, 0–0.480 s, at 62.5 microseconds per aerodynamic step. It references the protected 4.06 GB accepted source; neither that file nor the 16.86 GB trial source was copied. No Fluent session, CFD calculation, native simulation or active camber-study code was started or changed.

Each wing retains its actual 21 × 9 vertex grid (20 × 8 panels), including the full prescribed and elastic motion. Absolute SI WORLD coordinates remain unchanged, including the fixed CG at [0, 0, 0.2] m. There is no rigid fit, discarded deformation, extra ramp, periodic reset, extrapolation, force scaling or coordinate reflection. The right wing's outward span is numeric BODY +Y and the left wing's is BODY −Y. The frozen coordinate contract leaves physical nose/+X registration unresolved.

Physical ambient velocity is [0, 0, 0] m/s. The native wake marker [0, 0, −2] m/s is a separate potential-flow transport rule; do not use it as a CFD inlet. The UDF prescribes no force, pressure or native wake. The exact signed six-component history in source_snapshots/history.csv is retained only as a comparison reference.

The initial OBJ, vertex and connectivity files preserve the recorded grid corners and topology. reference_bilinear_patches_t0.json supplies the exact bilinear reconstruction used by the transfer between those corners; automatic OBJ triangulation may change patch interiors. These are surface inputs, not a matched volume mesh or a measurement of continuous film shape. They do not establish physical film/rod mechanics. The source uses an effective beam; measured PI/CFRP properties, connected film/rods and pretension remain unqualified.

Verification completed here

An independent decoder rechecked every recorded position, elastic displacement and actual elastic-rate array against the original compressed source and derived arrays. Every emitted C-table coordinate was parsed back and compared.

A standalone LLVM/Clang DLL compiled the exact UDF position function with a read-only pointer to the complete table. Signed ±0.5 mm offsets are arithmetic test inputs, not a chosen wall or film thickness. It checked 2,903,418 recorded vertices and 153,610 time/patch/offset probes. Maximum component differences were {v['maximumRecordedVertexComponentDifferenceM']:.17g} m at vertices and {v['maximumIndependentInterpolationComponentDifferenceM']:.17g} m for interpolation, against 1e-12 m. Reordered repeated calls, finite-horizon rejection, endpoint-roundoff handling and all 12 recorded cycle boundaries were checked. Actual boundary deformation was preserved; equality to phase zero or a prior cycle was not imposed.

Synthetic registration tested all 378 initial vertices with the unchanged inverse-bilinear registrar. Those IDs are explicitly synthetic. No actual Fluent wall nodes were registered, and no operational wing_threads.csv or node_bindings.csv is supplied. The new packet also rejects nonfinite registration weights. Six standalone C parser tests reproduced the inherited NaN bypass and verified its correction; registration_guard_change.json records the input-guard change without altering valid position arithmetic or the original source.

This standalone scalar DLL is not a Fluent host/node UDF compile or grid-motion execution. The earlier 9,610 Fluent arithmetic probes used the older 481-frame recording and do not validate this new input.

Velocity limit

The UDF interpolates recorded mid-surface positions linearly in time. An explicitly admitted normal-offset wall would also follow the changing normalized patch normal. Mid-surface interval secants and velocity jumps differ from the recorded native analytic elastic rates. offline_replay_verification.json quantifies the elastic-component difference for each wing. It does not establish equivalence of the complete prescribed-plus-elastic wall velocity. No unrecorded structural-quarter surface is invented. Exact position playback does not establish fluid-grid velocity accuracy, periodicity, structural stability or viscous-force accuracy.

Next steps — none executed

1. Create a NEW matched volume mesh at t = 0 from reference_surface_t0.obj. Preserve its actual mid-surface and WORLD coordinates. The archived finite-wall Wing startup and rigid overset meshes have different geometry. Select and qualify the fluid domain, wall representation and volume grid.

2. In a fresh D-drive working copy, compile/load this new source and run its arithmetic-only probe:
   & 'C:/Program Files/ANSYS Inc/v261/fluent/ntbin/win64/fluent.exe' 3ddp -g -t1 -i './compile_and_probe_NOT_RUN.jou'
   The expected probe count is 153610. Exactly one compute node is admitted. This command has not run; no new-input Fluent compile or licence success is claimed. Preserve its actual terminal, source/header hashes and two library hashes in execution_receipt.json using the old compile_matched_udf.py receipt contract. Then run verify_actual_Fluent_probe_LATER.py --compile-run NEW_COMPILE_DIRECTORY; that verifier is prepared but has not been exercised against a new Fluent run.

3. Load the NEW matched initial case, identify its actual left/right wall thread IDs and create wing_threads.csv. Run the prepared node-capture journal:
   /define/user-defined/execute-on-demand "hb_dump_registration_nodes_v1::libhb_elastic12_v1"
   The matching case and wall IDs are prerequisites; they are absent here.

4. Register those actual captured nodes into a NEW output directory:
   & 'C:/Users/Jiabao.AN20/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' -B './register_surface_nodes_original.py' --transfer-dir '.' --node-csv 'NEW_ACTUAL_registration_nodes.csv' --output 'NEW_ACTUAL_registration' --tolerance-m 1e-8 --max-normal-offset-m 1e-10
   These example guards apply to a zero-offset mid-surface. A finite numerical wall requires separately declared and verified geometry; do not inherit the old 1 mm wall.

5. After complete actual-node coverage is verified, use its accepted node_bindings.csv in the fresh Fluent working directory. Hook the actual left/right wall zones to hb_elastic12_left_v1 and hb_elastic12_right_v1. Adjacent cells must deform. Automatic remeshing and new node IDs are not admitted. This source admits one registered wall thread per wing; any shadow or multiple-wall behavior must be verified on the actual case. Hook/preview commands depend on the new mesh and cannot be completed from this packet alone.

6. Before fluid iterations, run a mesh-only preview over 0–0.48 s. Record actual node positions and velocities at knots and intermediate times, clock correctness, repeated-callback behavior, complete coverage, signed volumes and cell quality. Offline arithmetic does not prove these actual hook/volume properties.

7. Fluid calculations then require mesh/time/inner convergence, transition/near-wall assessment and velocity-representation qualification. Export all six signed forces/moments about CG [0, 0, 0.2] m, separating pressure and viscous loads and checking mass/momentum balance. Compare with current Native-F5 only after fluid settling; 0.36–0.48 s is the proposed source window. Two-way aeroelastic CFD and physical validation remain open. No CFD force result or viscous wake was generated here.

Retained source settings: 25 Hz, 70 mm semi-span, 19.4/10.8 mm root/tip chords, 55° one-sided flap, 24° feather, 20 × 8 aerodynamic panels, 640 aerodynamic steps per cycle and four structural quarters. The actual resolved steps are 6.25e-5 s and 1.5625e-5 s; the recording is authoritative over the configuration's retained nominal native_dt_s = 0.001.

Files

export_manifest.json binds the closed source and prior generator/probe provenance.
offline_replay_verification.json records current offline checks and velocity metrics.
coordinate_and_source_binding.json binds the frozen coordinate contract.
recorded/*.npy and derived_reference.jsonl.gz retain the full motion, rates and clock.
recorded_surface_table.h contains every position/time for the UDF.
recorded_surface_grid_motion_elastic12_v1.c is new source, uncompiled in Fluent.
register_surface_nodes_original.py is copied byte-for-byte; tests/SYNTHETIC* are fixtures.
packet_manifest.json binds every final payload file and reports the actual footprint.

No old libudf.dll is supplied or loaded. No large raw-data archive is duplicated.
"""
(OUT/'READ_FIRST.txt').write_text(report,encoding='utf8',newline='\n')
files=[]
for p in sorted(OUT.rglob('*')):
 if p.is_file() and p.name!='packet_manifest.json':files.append({'path':str(p.relative_to(OUT)).replace('\\','/'),'bytes':p.stat().st_size,'sha256':sha(p)})
total=sum(x['bytes'] for x in files)
dump(OUT/'packet_manifest.json',{'schema':'source-bound-current-elastic12-replay-packet-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'files':files,'payloadBytes':total,'payloadGiB':total/1024**3,'rawNativeSourceCopied':False,'newNativeOrFluentRun':False,'hasActualFluentNodeBinding':False,'hasMatchedVolumeMesh':False,'CFDResults':0,'standaloneArithmeticCompilerFilesBytes':sum(x['bytes'] for x in files if x['path'].startswith('tests/offline_'))})
print(json.dumps({'packet':str(OUT),'payloadFiles':len(files),'payloadBytes':total,'payloadGiB':total/1024**3,'syntheticRegistrationVertices':378,'actualFluentMeshMotionExecuted':False}),flush=True)
