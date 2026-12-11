"""Bounded geometry-only phase2 checks; never evaluates aerodynamic loads."""
from pathlib import Path
import ast
import json
import numpy as np
import aerodynamic_replay as core
import factor_providers_v2 as providers

HERE=Path(__file__).resolve().parent


def run():
    prefix=HERE/'reference_four_cycles_stride4/prefix_manifest.json'
    p=providers.make_provider(prefix,'legacy_reconstructed_geometry',{'spanPanels':20,'chordPanels':8})
    legacy=providers._legacy_module();maximum_translation_error=0.;minimum_area=float('inf')
    maximum_distance_error=0.
    sampled=[0,80,160,240,320,400,480,560,640,1280,1920,2560]
    translation=np.array([-.0097,0.,.2])
    for step in sampled:
        f=p['frame'](step);original=legacy.frame(p['rows'][step]['timeS'],span_panels=20,chord_panels=8)
        assert np.array_equal(np.asarray(f.cg_world_m),np.array([0.,0.,.2]))
        for side in core.SIDES:
            point=np.asarray(getattr(f,side+'_world_m'));before=original[side+'_world_m']
            assert point.shape==(21,9,3) and np.isfinite(point).all()
            maximum_translation_error=max(maximum_translation_error,float(np.max(np.abs(point-(before+translation)))))
            maximum_distance_error=max(maximum_distance_error,float(np.max(np.abs(
                np.linalg.norm(np.diff(point,axis=0),axis=-1)-np.linalg.norm(np.diff(before,axis=0),axis=-1)))))
            assert np.count_nonzero(f.elastic_mesh_world_m[side])==0
            assert np.count_nonzero(f.elastic_rate_world_mps[side])==0
            fl,fr=point[:-1,:-1],point[1:,:-1];bl,br=point[:-1,1:],point[1:,1:]
            area=.5*(np.linalg.norm(np.cross(fr-fl,bl-fl),axis=-1)+np.linalg.norm(np.cross(bl-br,fr-br),axis=-1))
            assert np.isfinite(area).all() and np.min(area)>0
            minimum_area=min(minimum_area,float(np.min(area)))
    assert maximum_translation_error==0 and maximum_distance_error<1e-15
    matrix=json.loads((HERE/'current_factor_matrix_v2.json').read_text())
    assert {r['label']:r['stepsPerCycle'] for r in matrix['cases']}=={
        'uniform_chord80':80,'legacy_geometry80':80,'baseline160':160}
    for source in ['factor_providers_v2.py','run_current_batch_v2.py','check_phase2_providers.py']:
        ast.parse((HERE/source).read_text())
    result={'schema':'phase2-prescribed-geometry-source-check-v1','sourceOnly':True,
        'aerodynamicOrSHARPySolverExecuted':False,'checksPassed':True,
        'sampledSourceSteps':sampled,'commonMomentReferenceWorldM':[0.,0.,.2],
        'maximumTranslationErrorM':maximum_translation_error,
        'maximumTranslationEdgeLengthDifferenceM':maximum_distance_error,
        'minimumPanelAreaM2':minimum_area,'exactHistoricalGeometryRecovered':False,
        'legacyElasticFieldsExactlyZero':True,'legacyAmbientWorldMps':[0.,0.,0.],
        'sources':[core.bind(HERE/'factor_providers_v2.py'),core.bind(providers.LEGACY),
            core.bind(HERE/'current_factor_matrix_v2.json'),core.bind(HERE/'run_current_batch_v2.py'),core.bind(__file__)]}
    core.write(HERE/'phase2_provider_source_checks.json',result);print(json.dumps(result))


if __name__=='__main__':run()
