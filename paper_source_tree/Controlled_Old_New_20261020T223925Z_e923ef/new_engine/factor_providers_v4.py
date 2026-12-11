"""Single missing2x2 cell: uniform chord feather plus physical Ry90 fixture."""
from dataclasses import replace
import numpy as np
import aerodynamic_replay as core
import factor_providers as uniform_provider
from factor_providers_v3 import RY90,QRY90


def make_provider(prefix_manifest,factor='uniform_chord_ry90',value=None):
    if factor!='uniform_chord_ry90' or value is not None:
        raise ValueError('Only prospective uniform-chord/Ry90 cell admitted')
    p=uniform_provider.make_provider(prefix_manifest,'chord_feather_weights',[1.,0.])
    original_frame=p['frame'];module,_=core.imports();cg=np.asarray(p['cfg'].position_world_m)
    def frame(source_step):
        f=original_frame(source_step)
        if not np.array_equal(np.asarray(f.cg_world_m),cg):raise ValueError('Common moment reference changed')
        positions={side:np.einsum('ab,ijb->ija',RY90,np.asarray(getattr(f,side+'_world_m'))-cg)+cg for side in core.SIDES}
        elastic={side:np.einsum('ab,ijb->ija',RY90,np.asarray(f.elastic_mesh_world_m[side])) for side in core.SIDES}
        rates={side:np.einsum('ab,ijb->ija',RY90,np.asarray(f.elastic_rate_world_mps[side])) for side in core.SIDES}
        return module.ElasticMeshFrame(f.timestamp_s,f.phase_rad,positions['left'],positions['right'],tuple(cg),
            elastic,rates,{'provider':'uniform chord feather with outer physical properRy90',
                'fixedRecordedStructuralResponse':True,'properRotationWorld':RY90.tolist(),
                'wakeAndAmbientHeldFixedWORLD':True,'commonMomentReferenceWorldM':cg.tolist()})
    p.update(frame=frame,cfg=replace(p['cfg'],quaternion_body_to_world=QRY90),factor=factor,value=value,
        changes={'chordFeatherWeights':[1.,0.],'physicalFixtureQuaternion':QRY90,
            'wakeMarkerWorldMpsUnchanged':list(p['cfg'].wake_marker_velocity_world_mps),
            'ambientWorldMpsUnchanged':list(p['cfg'].physical_ambient_world_mps),
            'commonMomentReferenceWorldM':cg.tolist()},
        scope='Missing2x2 interaction cell, uniform chord feather plus physicalRy90; compare to matched fixtureRy90 and uniform/current controls, not one-factor effect relative to baseline. Fixed recorded q/qdot; no SHARPy re-solve.')
    p['cfg'].resolved()
    return p
