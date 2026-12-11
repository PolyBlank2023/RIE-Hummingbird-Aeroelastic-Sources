"""Inspect exactly one preserved native frame; no native execution or archive scan."""
import gzip
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('aero_component_preserved_check', HERE / 'run_aero_component.py')
component = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = component
spec.loader.exec_module(component)
ARCHIVE = component.FROZEN / '04_runs/bdf2v4_qd684a303_time320_20261015T085003Z_dcef6a4da1464a13ad21dcda4dd6b0fe/raw_outputs/frames.jsonl.gz'


def main():
    import numpy as np
    with gzip.open(ARCHIVE, 'rt', encoding='utf-8') as stream:
        raw = json.loads(next(stream))
    assert raw['step'] == 0
    config, resolved = component.resolved_configuration()

    class Mesh:
        def __init__(self, timestamp_s, phase_rad, left, right, cg_world_m):
            self.timestamp_s, self.phase_rad = timestamp_s, phase_rad
            self.left_world_m, self.right_world_m = np.asarray(left), np.asarray(right)
            self.cg_world_m = cg_world_m

    geometry, reference, metadata, drive = component.make_geometry(config, resolved, SimpleNamespace(MeshFrame=Mesh))
    ours = geometry(0)
    errors = {}
    for side in ('left', 'right'):
        assert isinstance(raw['wings'][side], dict)
        assert len(raw['wings'][side]['panels']) == 160
        assert len(raw['wings'][side]['boundCirculationM2ps']) == 160
        assert raw['wings'][side]['wake']['rows'] == 0
        errors[side] = float(np.max(np.abs(getattr(ours, side + '_world_m') - np.asarray(raw['meshesWorldM'][side]))))
        assert errors[side] < 1e-15
    temporal = raw['experimentalTemporalDiagnostics']
    assert temporal['step'] == 0
    assert temporal['branchId'] == resolved['temporal_algorithm_branch']
    assert temporal['gammaDerivativeNumeratorDivisorS'] == .000125
    assert np.asarray(temporal['actualGammaDerivativeNumeratorM2ps']).shape == (320,)
    assert set(temporal['actualMovementReturnValuesPteraMps']) == {'collocation', 'right', 'front', 'left', 'back'}
    for values in temporal['actualMovementReturnValuesPteraMps'].values():
        assert np.asarray(values).shape == (320, 3)
    parts = raw['actualNativeForceAssemblyParts']
    for group in ('forcesGP1N', 'momentsGP1AboutCgP1Nm'):
        assert set(parts[group]) == {'right_leg', 'front_leg', 'left_leg', 'back_leg', 'unsteady'}
        for values in parts[group].values():
            assert np.asarray(values).shape == (320, 3)
    prepared_drive = drive(raw)
    for side in ('left', 'right'):
        assert prepared_drive['loadTransfer'][side]['maxAbsNonzeroGeometryJacobian'] > 0
        assert np.asarray(prepared_drive['structuralSubsteps'][0]['request'][side]['loadsA']).shape == (21, 6)
    assert not any(n == 'sharpy' or n.startswith('sharpy.') for n in sys.modules)
    assert 'pterasoftware.unsteady_ring_vortex_lattice_method' not in sys.modules
    print(json.dumps({'status': 'preserved_first_frame_schema_and_geometry_passed',
                      'archive': str(ARCHIVE), 'framesRead': 1,
                      'geometryMaxAbsErrorM': errors,
                      'nativeAeroRuns': 0, 'nativeStructuralRuns': 0}, indent=2))


if __name__ == '__main__':
    main()
