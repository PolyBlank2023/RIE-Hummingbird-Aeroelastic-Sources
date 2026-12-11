"""Source-only exact source-clock and prescribed-field covariance checks."""
from pathlib import Path
import ast
import json
import numpy as np
import aerodynamic_replay as core
import factor_providers_v3 as providers

HERE=Path(__file__).resolve().parent


def run():
    p0=providers.make_provider(HERE/'reference_four_cycles_stride4/prefix_manifest.json')
    p1=providers.make_provider(HERE/'reference_four_cycles_stride4/prefix_manifest.json','fixture_covariant_ry90',True)
    r=providers.RY90;cg=np.array([0.,0.,.2]);errors={'geometryM':0.,'elasticM':0.,'elasticRateMps':0.}
    for step in [0,80,160,240,320,400,480,560,640,1280,1920,2560]:
        before=p0['frame'](step);after=p1['frame'](step)
        assert np.array_equal(np.asarray(before.cg_world_m),cg) and np.array_equal(np.asarray(after.cg_world_m),cg)
        for side in core.SIDES:
            expected=np.einsum('ab,ijb->ija',r,np.asarray(getattr(before,side+'_world_m'))-cg)+cg
            errors['geometryM']=max(errors['geometryM'],float(np.max(np.abs(np.asarray(getattr(after,side+'_world_m'))-expected))))
            for key,attr in [('elasticM','elastic_mesh_world_m'),('elasticRateMps','elastic_rate_world_mps')]:
                expected=np.einsum('ab,ijb->ija',r,np.asarray(getattr(before,attr)[side]))
                errors[key]=max(errors[key],float(np.max(np.abs(np.asarray(getattr(after,attr)[side])-expected))))
    assert max(errors.values())<1e-12
    assert np.array_equal(np.asarray(p1['cfg'].wake_marker_velocity_world_mps),r@np.asarray(p0['cfg'].wake_marker_velocity_world_mps))
    assert np.array_equal(np.asarray(p1['cfg'].physical_ambient_world_mps),r@np.asarray(p0['cfg'].physical_ambient_world_mps))
    assert np.array_equal(r@r.T,np.eye(3)) and np.linalg.det(r)==1.
    clocks=np.array([p0['rows'][step]['timeS'] for step in range(0,2561,32)])
    assert len(clocks)==81 and np.max(np.abs(clocks-np.arange(81)*.002))<1e-14
    for name in ['factor_providers_v3.py','run_current_batch_v3.py','check_phase3_sources.py']:
        ast.parse((HERE/name).read_text())
    result={'schema':'phase3-clock-and-prescribed-covariance-source-check-v1',
        'sourceChecksPassed':True,'nativeAerodynamicOrSHARPyExecuted':False,
        'properRotationDeterminant':float(np.linalg.det(r)),'maximumFieldRotationErrors':errors,
        'coRotatedWakeWorldMps':list(p1['cfg'].wake_marker_velocity_world_mps),
        'coRotatedAmbientWorldMps':list(p1['cfg'].physical_ambient_world_mps),
        'baseline20Clocks':{'frames':81,'intervalsPerCycle':20,'intervalS':.002,'lastTimeS':float(clocks[-1])},
        'aerodynamicForceCovarianceTested':False,
        'sources':[core.bind(HERE/name) for name in ['factor_providers_v3.py','run_current_batch_v3.py',
            'current_factor_matrix_v3.json','check_phase3_sources.py']]}
    core.write(HERE/'phase3_source_checks.json',result);print(json.dumps(result))


if __name__=='__main__':run()
