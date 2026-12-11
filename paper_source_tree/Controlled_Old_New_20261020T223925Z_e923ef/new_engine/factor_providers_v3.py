"""Optional prescribed-wake rotational-covariance diagnostic, not calibration."""
from dataclasses import replace
import math
import numpy as np
import aerodynamic_replay as core
import factor_providers_v2 as previous

RY90=np.array(((0.,0.,1.),(0.,1.,0.),(-1.,0.,0.)))
QRY90=[math.sqrt(.5),0.,math.sqrt(.5),0.]


def make_provider(prefix_manifest,factor='baseline',value=None):
    if factor!='fixture_covariant_ry90':
        return previous.make_provider(prefix_manifest,factor,value)
    if value not in (None,True):raise ValueError('Explicit reviewed Ry90 covariance probe only')
    p=core.make_provider(prefix_manifest,'fixture_quaternion',QRY90)
    before=p['cfg']
    wake=tuple(RY90@np.asarray(before.wake_marker_velocity_world_mps))
    ambient=tuple(RY90@np.asarray(before.physical_ambient_world_mps))
    p['cfg']=replace(before,wake_marker_velocity_world_mps=wake,physical_ambient_world_mps=ambient)
    p['cfg'].resolved()
    p.update(factor=factor,value=value,
        changes={'fixtureQuaternion':QRY90,'properRotationWorld':RY90.tolist(),
            'wakeMarkerBeforeWorldMps':list(before.wake_marker_velocity_world_mps),
            'wakeMarkerAfterWorldMps':list(wake),
            'ambientBeforeWorldMps':list(before.physical_ambient_world_mps),
            'ambientAfterWorldMps':list(ambient),
            'commonMomentReferenceWorldM':list(before.position_world_m)},
        scope='rotational-covariance diagnostic: current geometry/elastic fields/physical ambient/prescribed wake rotated together; fixed recorded beam response; compare all force/moment vectors under the declared proper rotation, not WORLD Fz alone')
    return p
