"""Isolated actual Ptera geometry-only audit. No Problem/solver/flow object.

Imports only frozen available_legacy copy, with D-drive cache/temp directories.
Writes actual MCL inputs and independent generated-Wing coordinate comparisons.
"""
from pathlib import Path
import os,sys,json,hashlib,time,argparse
HERE=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=HERE/'geometry_reference');args=ap.parse_args()
OUT=args.out.resolve();assert OUT.is_relative_to(HERE);OUT.mkdir(exist_ok=False)
for name in ('TEMP','TMP','NUMBA_CACHE_DIR','MPLCONFIGDIR'):
    p=OUT/name;p.mkdir();os.environ[name]=str(p)
os.environ['PYTHONDONTWRITEBYTECODE']='1'
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMBA_NUM_THREADS'):os.environ[name]='1'
sys.path.insert(0,str(HERE/'available_legacy'))
import numpy as np
import pterasoftware as ps
from legacy_geometry_helpers import _make_membrane_bulge_airfoil,_serialize_official_wing_grid
from datetime import datetime,timezone
def bind(p):
    p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
assert Path(ps.__file__).resolve().is_relative_to(HERE/'available_legacy')
foils={s:_make_membrane_bulge_airfoil(ps,16.,s)for s in (0.,.5,1.)}
mcl={'schema':'actual-available-legacy-Ptera-MCL-samples-v1','chordPanels':{}}
for nc in (6,8):
    eta=.5*(1-np.cos(np.pi*np.arange(nc+1)/nc))
    mcl['chordPanels'][str(nc)]={str(s):foils[s].get_resampled_mcl(eta).tolist()for s in foils}
(OUT/'airfoil_samples.json').write_text(json.dumps(mcl,indent=2)+'\n')
def make(side,ns,nc):
    right=side=='right';stations=(0.,.5,1.)if right else(1.,.5,0.)
    sections=[]
    for i,s in enumerate(stations):
        sections.append(ps.geometry.wing_cross_section.WingCrossSection(airfoil=foils[s],num_spanwise_panels=ns//2 if i<2 else None,chord=.0194+s*(.0108-.0194),Lp_Wcsp_Lpp=(0.,0. if i==0 else .035,0.),spanwise_spacing='cosine'if i<2 else None))
    w=ps.geometry.wing.Wing(wing_cross_sections=sections,name=side,Ler_Gs_Cgs=(0.,.015 if right else-.085,0.),symmetric=False,num_chordwise_panels=nc,chordwise_spacing='cosine')
    amplitudes=(0.,12.,12.)if right else(0.,-12.,-12.)
    ms=[ps.movements.wing_cross_section_movement.WingCrossSectionMovement(section,ampAngles_Wcsp_to_Wcs_ixyz=(0.,abs(amp),0.),periodAngles_Wcsp_to_Wcs_ixyz=(0.,.04 if amp else 0.,0.),phaseAngles_Wcsp_to_Wcs_ixyz=(0.,(90. if amp>0 else -90.) if amp else 0.,0.))for section,amp in zip(sections,amplitudes)]
    return ps.movements.wing_movement.WingMovement(base_wing=w,wing_cross_section_movements=ms,ampAngles_Gs_to_Wn_ixyz=(55.,0. if right else 24.,0.),periodAngles_Gs_to_Wn_ixyz=(.04,0. if right else .04,0.),phaseAngles_Gs_to_Wn_ixyz=(0. if right else 180.,0. if right else 90.,0.),rotationPointOffset_Gs_Ler=(0.,0. if right else .07,0.))
import legacy_geometry_provider as provider
def grid_G(wing):
    nc,ns=wing.panels.shape;g=np.empty((ns+1,nc+1,3))
    for c in range(nc):
        for s in range(ns):
            p=wing.panels[c,s]
            g[s,c]=p.Flpp_G_Cg;g[s+1,c]=p.Frpp_G_Cg
            g[s+1,c+1]=p.Brpp_G_Cg;g[s,c+1]=p.Blpp_G_Cg
    if np.mean(np.linalg.norm(g[0,:,1:],axis=1))>np.mean(np.linalg.norm(g[-1,:,1:],axis=1)):g=g[::-1]
    return g*np.array([-1.,1.,1.])+np.array([.0097,0.,0.])
cases=[];arrays={};maxerr=0.
for ns,nc in [(12,6),(20,8)]:
    moves={s:make(s,ns,nc)for s in ('left','right')}
    for t in [0.,.003,.01,.02,.027,.03,.04]:
        expected=provider.frame(t,span_panels=ns,chord_panels=nc)
        for side,m in moves.items():
            w=m.generate_wing_at_time_step(0 if t==0 else 1,1. if t==0 else t)
            w.generate_mesh(1)
            # G_Cg is already materialized by Wing.generate_mesh. GP1 caches
            # belong to an aerodynamic Problem and are deliberately not created.
            # For the single-plane zero-CG reference, G_Cg and GP1_CgP1 coincide.
            actual=grid_G(w)
            err=float(np.max(np.abs(actual-expected[side+'_world_m'])))
            maxerr=max(maxerr,err);cases.append(dict(side=side,timeS=t,spanPanels=ns,chordPanels=nc,maxComponentErrorM=err))
            arrays[f'{side}_{ns}x{nc}_{t:.3f}']=actual
op=ps.operating_point.OperatingPoint(rho=1.225,vCg__E=.45,alpha=0.,beta=0.)
R=np.array(op.T_pas_W_CgP1_to_GP1_CgP1[:3,:3]);matrix_error=float(np.max(np.abs(R-np.diag([-1.,1.,-1.]))))
np.savez_compressed(OUT/'actual_geometry_only_reference.npz',**arrays)
receipt=dict(schema='actual-available-legacy-geometry-only-verification-v1',completedUtc=datetime.now(timezone.utc).isoformat(),geometryOnly=True,flowSolverImported=False,flowOrSHARPyExecuted=False,historicalExecutedSourceRecovered=False,availablePteraPackage=bind(ps.__file__),airfoilSamples=bind(OUT/'airfoil_samples.json'),actualGeometry=bind(OUT/'actual_geometry_only_reference.npz'),provider=bind(HERE/'legacy_geometry_provider.py'),checks=cases,maxComponentErrorM=maxerr,toleranceM=1e-12,windToGPActual=R.tolist(),windToGPExpectedMaxError=matrix_error,geometryAgreementPassed=maxerr<=1e-12,windFrameCheckPassed=matrix_error<1e-14)
receipt['actualAvailableOperatingPoint']={'alphaDeg':op.alpha,'betaDeg':op.beta,'vInfLegacyGPMps':op.vInf_GP1__E.tolist(),'vInfWorldMps':(np.array([-1.,1.,1.])*op.vInf_GP1__E).tolist(),'archivedSerializedFlowDirection':[-1.,0.,0.],'actualWorldVsArchiveDirectionMatched':bool(np.max(np.abs(np.array([-1.,1.,1.])*op.vInf_GP1__E-np.array([-.45,0.,0.])))<1e-14)}
(OUT/'geometry_provider_source.py').write_bytes((HERE/'legacy_geometry_provider.py').read_bytes())
(OUT/'readiness.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:receipt[k]for k in ['maxComponentErrorM','geometryAgreementPassed','windToGPExpectedMaxError','windFrameCheckPassed']}))
if maxerr>1e-12 or matrix_error>1e-14:sys.exit(2)
