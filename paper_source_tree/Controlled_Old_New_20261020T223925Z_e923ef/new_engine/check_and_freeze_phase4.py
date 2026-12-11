"""Bounded source-only rotation/root/actual-q-rate proof for the final2x2 cell."""
from pathlib import Path
import ast
import copy
import json
import numpy as np
import aerodynamic_replay as core
import factor_providers as reviewed
import factor_providers_v4 as cell

HERE=Path(__file__).resolve().parent


def main():
    previous=json.loads((HERE/'batch_readiness_v3.json').read_text());core.verify_bindings(previous['bindings'])
    prefix=HERE/'reference_four_cycles_stride4/prefix_manifest.json'
    p=cell.make_provider(prefix);u=reviewed.make_provider(prefix,'chord_feather_weights',[1.,0.])
    fixture=core.make_provider(prefix,'fixture_quaternion',cell.QRY90)
    cg=np.array([0.,0.,.2]);r=cell.RY90;rooterror=0.;inverseerror=0.;rateerror=0.;areaerror=0.
    for step in [0,80,160,240,320,400,480,560,640,1280,1920,2560]:
        f=p['frame'](step);source=u['frame'](step);control=fixture['frame'](step)
        for side in core.SIDES:
            x=np.asarray(getattr(f,side+'_world_m'));y=np.asarray(getattr(source,side+'_world_m'))
            inverse=np.einsum('ab,ijb->ija',r.T,x-cg)+cg
            inverseerror=max(inverseerror,float(np.max(np.abs(inverse-y))))
            rooterror=max(rooterror,float(np.max(np.abs(x[0]-np.asarray(getattr(control,side+'_world_m'))[0]))))
            rateerror=max(rateerror,float(np.max(np.abs(np.einsum('ab,ijb->ija',r.T,f.elastic_rate_world_mps[side])-source.elastic_rate_world_mps[side]))))
            cross=lambda z:np.cross(z[1:,:-1]-z[:-1,:-1],z[:-1,1:]-z[:-1,:-1])
            areaerror=max(areaerror,float(np.max(np.abs(np.linalg.norm(cross(x),axis=-1)-np.linalg.norm(cross(y),axis=-1)))))
    assert inverseerror<1e-12 and rooterror<1e-12 and rateerror<1e-12 and areaerror<1e-15
    assert p['cfg'].wake_marker_velocity_world_mps==fixture['cfg'].wake_marker_velocity_world_mps
    assert p['cfg'].physical_ambient_world_mps==fixture['cfg'].physical_ambient_world_mps
    interface=p['interface'];quarter=interface.dt/4/1024;interface.dt/=1024
    actual=p['rows'][80];t0=actual['timeS'];n0=round(t0/quarter);frames={};zero_frames={}
    for offset in (-1,0,1):
        time=(n0+offset)*quarter;native=copy.deepcopy(actual['liveStructuralStates']);zero=copy.deepcopy(native)
        for side in core.SIDES:
            reference=np.asarray(native[side]['referenceNodesAM']);q0=np.asarray(native[side]['nodesAM'])[:,2]-reference[:,2]
            qdot=np.asarray(native[side]['velocityAMps'])[:,2];nodes=reference.copy();nodes[:,2]+=q0+(time-t0)*qdot
            velocity=np.zeros_like(nodes);velocity[:,2]=qdot
            native[side].update(nodesAM=nodes.tolist(),velocityAMps=velocity.tolist(),step=n0+offset,timestampS=time)
            zero[side].update(nodesAM=reference.tolist(),velocityAMps=np.zeros_like(nodes).tolist(),step=n0+offset,timestampS=time)
        p['rows'][930001+offset]={'timeS':time,'liveStructuralStates':native}
        p['rows'][940001+offset]={'timeS':time,'liveStructuralStates':zero}
        frames[offset]=p['frame'](930001+offset);zero_frames[offset]=p['frame'](940001+offset)
    fd_errors={}
    for side in core.SIDES:
        e=lambda offset:np.asarray(getattr(frames[offset],side+'_world_m'))-np.asarray(getattr(zero_frames[offset],side+'_world_m'))
        error=float(np.max(np.abs((e(1)-e(-1))/(2*quarter)-frames[0].elastic_rate_world_mps[side])))
        assert error<1e-8;fd_errors[side]=error
    additions=['factor_providers_v4.py','run_current_batch_v4.py','current_factor_matrix_v4.json','check_and_freeze_phase4.py']
    for name in additions:
        if name.endswith('.py'):ast.parse((HERE/name).read_text())
    result={'schema':'missing2x2-cell-source-readiness-v1','sourceChecksPassed':True,
        'bindings':previous['bindings']+[core.bind(HERE/name) for name in additions],
        'nativeAerodynamicOrSHARPyExecuted':False,'actualNativeResultAvailable':False,
        'sourceChecks':{'inverseRotationMaximumPositionErrorM':inverseerror,'maximumRootDifferenceFromFixtureM':rooterror,
            'inverseRotationMaximumElasticRateErrorMps':rateerror,'maximumTriangleDoubleAreaErrorM2':areaerror,
            'actualQRateFixtureSourceStep':80,'actualQRateFixtureTimeS':t0,'consistentQEvolutionUsed':True,
            'actualQRateFullMinusZeroGeometryFDErrorsMps':fd_errors,'FDStepS':quarter},
        'interactionContrast':'(uniform_chord_ry90_80-fixture_ry90)-(uniform_chord80-baseline), matched80intervals/cycle, cycle4',
        'singleFactorRelativeToBaselineClaimed':False,'exactHistoricalReproductionClaimed':False,
        'actualClosedExactWitness':previous['actualClosedExactWitness']}
    core.write(HERE/'batch_readiness_v4.json',result);print(json.dumps({'readiness':core.bind(HERE/'batch_readiness_v4.json'),'checks':result['sourceChecks']}))


if __name__=='__main__':main()
