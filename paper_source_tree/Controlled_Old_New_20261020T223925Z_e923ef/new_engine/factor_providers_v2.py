"""Phase2 adapters, independent of all frozen phase1 sources.

Reconstructed legacy geometry is a compound prescribed-geometry bridge using
the CURRENT aerodynamic kernel. It is not the missing executed old solver.
"""
from pathlib import Path
import importlib.util
import math
import numpy as np
import aerodynamic_replay as core
import factor_providers as reviewed

HERE=Path(__file__).resolve().parent
LEGACY=HERE.parent/'old_engine/legacy_geometry_provider.py'


def _legacy_module():
    spec=importlib.util.spec_from_file_location('controlled_legacy_numpy_provider',LEGACY)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def make_provider(prefix_manifest,factor='baseline',value=None):
    if factor!='legacy_reconstructed_geometry':
        return reviewed.make_provider(prefix_manifest,factor,value)
    if value not in (None,{'spanPanels':20,'chordPanels':8}):
        raise ValueError('Legacy bridge requires explicitly reviewed current20x8 grid')
    p=core.make_provider(prefix_manifest,'baseline')
    elastic_module,_=core.imports();legacy=_legacy_module()
    reference_cg=np.asarray(p['cfg'].position_world_m,dtype=float)
    if not np.array_equal(reference_cg,np.asarray((0.,0.,.2))):
        raise ValueError('Frozen common WORLD moment reference changed')
    translation=reference_cg-np.asarray((.0097,0.,0.))
    def frame(source_step):
        row=p['rows'][source_step];time=float(row['timeS'])
        result=legacy.frame(time,span_panels=20,chord_panels=8,
                            overrides={'translation_world_m':translation.tolist()})
        if not np.array_equal(np.asarray(result['cg_world_m']),reference_cg):
            raise ValueError('Legacy geometry moment reference mismatch')
        return elastic_module.ElasticMeshFrame(time,2*math.pi*p['cfg'].frequency_hz*time,
            result['left_world_m'],result['right_world_m'],tuple(reference_cg),
            result['elastic_mesh_world_m'],result['elastic_rate_world_mps'],
            {'provider':'available-legacy-prescribed-geometry/current-aerodynamic-kernel bridge',
             'exactHistoricalSourceOrGeometryRecovered':False,
             'recordedCurrentStructuralResponseUsed':False,
             'zeroElasticFieldsRepresentPrescribedLegacyGeometry':True,
             'commonMomentReferenceWorldM':reference_cg.tolist(),
             'translationAppliedWorldM':translation.tolist(),
             'legacyGeometryProvenance':result['provenance']})
    p.update(frame=frame,factor=factor,value=value,
        changes={'geometryProvider':'available legacy three-section prescribed construction',
            'grid':[20,8],'ambientWorldMpsUnchanged':[0.,0.,0.],
            'commonMomentReferenceWorldM':reference_cg.tolist(),
            'rigTranslationWorldM':translation.tolist(),
            'beamResponse':'not used; prescribed old-style geometry, exact zero elastic fields'},
        scope='compound reconstructed legacy geometry under the frozen current kernel/current zero ambient; not exact historical reproduction or single geometric-factor attribution')
    return p
