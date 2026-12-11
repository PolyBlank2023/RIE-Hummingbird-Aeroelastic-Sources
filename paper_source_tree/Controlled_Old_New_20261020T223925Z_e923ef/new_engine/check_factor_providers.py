"""Geometry-only checks; no aerodynamic/SHARPy solver is executed."""
from pathlib import Path
import copy
import json
import numpy as np
import aerodynamic_replay as core
import factor_providers as factors

HERE=Path(__file__).resolve().parent


def run():
    prefix=HERE/'reference_four_cycles_stride4/prefix_manifest.json'
    baseline=core.make_provider(prefix)
    equivalent=factors.make_provider(prefix,'chord_feather_weights',[.2,.8])
    uniform=factors.make_provider(prefix,'chord_feather_weights',[1.,0.])
    zero_camber=factors.make_provider(prefix,'camber_angle_deg',0.)
    sampled=[0,80,160,240,320,400,480,560,640,1280,1920,2560]
    errors={'positionM':0.,'elasticDisplacementM':0.,'elasticRateMps':0.}
    min_area=float('inf');root_error=0.
    for step in sampled:
        b=baseline['frame'](step);a=equivalent['frame'](step);u=uniform['frame'](step)
        zero_camber['frame'](step)
        for side in core.SIDES:
            points=np.asarray(getattr(u,side+'_world_m'))
            base_points=np.asarray(getattr(b,side+'_world_m'))
            root_error=max(root_error,float(np.max(np.abs(points[0]-base_points[0]))))
            for key,left,right in [('positionM',getattr(a,side+'_world_m'),getattr(b,side+'_world_m')),
                ('elasticDisplacementM',a.elastic_mesh_world_m[side],b.elastic_mesh_world_m[side]),
                ('elasticRateMps',a.elastic_rate_world_mps[side],b.elastic_rate_world_mps[side])]:
                errors[key]=max(errors[key],float(np.max(np.abs(np.asarray(left)-np.asarray(right)))))
            fl,fr=points[:-1,:-1],points[1:,:-1]
            bl,br=points[:-1,1:],points[1:,1:]
            area=.5*(np.linalg.norm(np.cross(fr-fl,bl-fl),axis=-1)+np.linalg.norm(np.cross(bl-br,fr-br),axis=-1))
            assert np.isfinite(area).all() and np.min(area)>0.
            min_area=min(min_area,float(np.min(area)))
    assert errors['positionM']<1e-12 and errors['elasticDisplacementM']<1e-12 and errors['elasticRateMps']<1e-10
    assert root_error<1e-12
    # Independent rate witness: prescribed q(t)=q0+(t-t0)qdot. Neither the
    # neighbouring historical q nor an unrelated recorded velocity is reused.
    # A finer mathematical fixture clock permits central differences without
    # a structural solve; it is not an added physical/numerical result.
    interface=uniform['interface'];quarter=interface.dt/4/1024
    interface.dt/=1024
    n0=122880;t0=n0*quarter;states=baseline['rows'][80]['liveStructuralStates']
    s=np.linspace(0,1,len(states['left']['nodesAM']))
    q0=1e-4*np.sin(np.pi*s);qdot=.002*s*(1-s)
    for key,n in [(900001,n0-1),(900002,n0),(900003,n0+1)]:
        time=n*quarter;native=copy.deepcopy(states)
        for side in core.SIDES:
            value=native[side];reference=np.asarray(value['referenceNodesAM'])
            nodes=reference.copy();nodes[:,2]+=q0+(time-t0)*qdot
            velocity=np.zeros_like(nodes);velocity[:,2]=qdot
            value.update(nodesAM=nodes.tolist(),velocityAMps=velocity.tolist(),
                         accelerationAMps2=np.zeros_like(nodes).tolist(),step=n,timestampS=time)
        uniform['rows'][key]={'timeS':time,'liveStructuralStates':native}
    before=uniform['frame'](900001);centre=uniform['frame'](900002);after=uniform['frame'](900003)
    rate_errors={}
    for side in core.SIDES:
        finite_difference=(np.asarray(after.elastic_mesh_world_m[side])-np.asarray(before.elastic_mesh_world_m[side]))/(2*quarter)
        error=float(np.max(np.abs(finite_difference-np.asarray(centre.elastic_rate_world_mps[side]))))
        assert error<1e-8
        rate_errors[side]=error
    result={'schema':'current-factor-geometry-and-analytic-rate-check-v1','sourceOnly':True,
            'aerodynamicOrSHARPySolverExecuted':False,
            'sources':[core.bind(HERE/'factor_providers.py'),core.bind(__file__),core.bind(prefix)],
            'currentLawControlWeights':[.2,.8],'controlSampledSourceSteps':sampled,
            'maximumControlDifferences':errors,'uniformWeights':[1.,0.],
            'uniformCommonRootMaximumDifferenceM':root_error,'uniformMinimumPanelAreaM2':min_area,
            'rateFixture':{'meaning':'independent linear q(t), known qdot; q advanced consistently at both finite-difference times',
                           'centralDifferenceStepS':quarter,'maxAbsoluteElasticRateDifferenceMps':rate_errors},
            'checksPassed':True,'nativeOrPhysicalQualificationClaimed':False}
    core.write(HERE/'factor_provider_source_checks.json',result)
    print(json.dumps(result))


if __name__=='__main__':run()
