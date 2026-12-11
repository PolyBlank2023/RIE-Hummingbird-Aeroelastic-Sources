"""Export reconstructed legacy meshes/passive rates only; no native flow imports."""
from pathlib import Path
import json,hashlib,time
from datetime import datetime,timezone
import numpy as np
import legacy_geometry_provider as provider
HERE=Path(__file__).resolve().parent
def bind(p):
    p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def main():
    out=HERE/'geometry_export';out.mkdir(exist_ok=False);t0=time.perf_counter()
    times=np.arange(81,dtype=float)*.002;files=[];checks=[]
    for ns,nc in [(12,6),(20,8)]:
        frames=[];rates=[]
        for t in times:
            x,v=provider.positions_and_rates(float(t),span_panels=ns,chord_panels=nc)
            frames.append([x[s+'_world_m']for s in ('left','right')]);rates.append([v[s]for s in ('left','right')])
        vertices=np.array(frames);velocities=np.array(rates)
        assert vertices.shape==(81,2,ns+1,nc+1,3) and np.isfinite(vertices).all()and np.isfinite(velocities).all()
        assert np.max(np.abs(vertices[0]-vertices[20]))<1e-14
        assert np.max(np.abs(provider.frame(.007,span_panels=ns,chord_panels=nc)['elastic_mesh_world_m']['left']))==0
        checks.append(dict(grid=[ns,nc],periodicGeometryMaxErrorM=float(np.max(np.abs(vertices[0]-vertices[20]))),elasticFeedbackExactlyZero=True))
        dest=out/f'legacy_reconstructed_C1_{ns}x{nc}_geometry_SI.npz'
        s,e=provider.parameter_coordinates(ns,nc)
        np.savez_compressed(dest,time_s=times,vertices_world_m=vertices,prescribed_velocity_centered_difference_mps=velocities,span_fraction=s,chord_fraction=e,cg_world_m=np.array([.0097,0.,0.]))
        files.append(bind(dest))
    receipt=dict(schema='legacy-C1-reconstructed-SI-geometry-passive-rate-export-v1',completedUtc=datetime.now(timezone.utc).isoformat(),provider=bind(HERE/'legacy_geometry_provider.py'),geometryOnlyReference=bind(HERE/'geometry_reference_v2/readiness.json'),archivalForces=bind(HERE/'archived_C1_signed_forces_SI.csv'),times=81,clockS=[0.,.16],stepS=.002,files=files,checks=checks,elapsedS=time.perf_counter()-t0,nativeOrCFDExecuted=False,sharpyExecuted=False,exactHistoricalExecutedMeshRecovered=False,scope='Reconstructed available legacy prescribed geometry, not original S6 executed mesh; passive centered-difference rates are not solver velocity/force evidence.',velocityMethod='Centered periodic geometric derivative with1e-7s half-step; only passive output. Future aero replay owns its actual discrete velocity operator.',gridOrder='time,side[left,right],spanroot-to-tip,chordU-to-L,xyz',panelCornerOrder='[s,c],[s+1,c],[s+1,c+1],[s,c+1]; current native left-span reversal remains its own explicit index map',ambientWorldMps=[-.45,0.,0.],commonCGWorldM=[.0097,0.,0.])
    p=out/'export_receipt.json';p.write_text(json.dumps(receipt,indent=2)+'\n')
    base=json.loads((HERE.parent/'source/legacy_manifest_v1.json').read_text())
    manifest={'schema':'controlled-old-C1-geometry-provider-ready-v2','createdUtc':datetime.now(timezone.utc).isoformat(),'protectedPreviousManifest':bind(HERE.parent/'source/legacy_manifest_v1.json'),'provider':bind(HERE/'legacy_geometry_provider.py'),'geometryOnlyReadiness':bind(HERE/'geometry_reference_v2/readiness.json'),'geometryOnlyAuditSource':bind(HERE/'prepare_geometry_reference.py'),'exportSource':bind(HERE/'export_geometry_packet.py'),'geometryExports':files,'exportReceipt':bind(p),'archivalForceExport':bind(HERE/'archived_C1_signed_forces_SI.csv'),'availablePteraActualFlowDirectionWorld':[-.45,0.,0.],'historicalExecutedSourceAndMeshRecovered':False,'nativeOrCFDExecuted':False,'newSourceChanges':['Source-only pureNumPy reconstruction of available three-section geometry.','Requested12/20×6/8 grids with absolute24deg tip twist, rather than unavailable matching historical wrapper.','Actual available-Ptera geometry audit only; no flow Problem/solver or SHARPy import/call.','Ambient metadata corrected from available OperatingPoint actualvInf to WORLD−.45X, consistent with serialized archive.']}
    m=HERE.parent/'source/legacy_manifest_v2.json';m.write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'manifest':bind(m),'receipt':bind(p),'provider':bind(HERE/'legacy_geometry_provider.py'),'elapsedS':receipt['elapsedS']}))
if __name__=='__main__':main()
