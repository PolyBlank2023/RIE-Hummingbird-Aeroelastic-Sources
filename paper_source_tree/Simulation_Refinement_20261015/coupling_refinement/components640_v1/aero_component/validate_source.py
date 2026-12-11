"""Source and geometry tests only: no native aero run and no SHARPy import."""
import ast
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('aero_component_under_test', HERE / 'run_aero_component.py')
component = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = component
spec.loader.exec_module(component)


def main():
    import numpy as np
    source = (HERE / 'run_aero_component.py').read_text(encoding='utf-8')
    ast.parse(source)
    bindings = component.source_bindings()
    config, resolved = component.resolved_configuration()
    assert resolved['num_frames'] == 7681
    assert resolved['num_intervals'] == 7680
    assert resolved['resolved_native_dt_s'] == .0000625
    assert resolved['max_wake_rows'] == 1280
    assert resolved['resolved_duration_s'] == .48
    assert config.span_panels == 20 and config.chord_panels == 8
    assert tuple(config.physical_ambient_world_mps) == (0, 0, 0)
    assert tuple(config.wake_marker_velocity_world_mps) == (0, 0, -2)

    class Mesh:
        def __init__(self, timestamp_s, phase_rad, left, right, cg_world_m):
            self.timestamp_s, self.phase_rad = timestamp_s, phase_rad
            self.left_world_m, self.right_world_m = np.asarray(left), np.asarray(right)
            self.cg_world_m = cg_world_m

    geometry, reference, drive_metadata, endpoint, drive = component.make_geometry(config, resolved, SimpleNamespace(MeshFrame=Mesh))
    g0, g1, g_quarter = geometry(0), geometry(640), geometry(160)
    assert g0.left_world_m.shape == (21, 9, 3)
    assert g0.right_world_m.shape == (21, 9, 3)
    assert np.max(np.abs(g0.left_world_m - g1.left_world_m)) < 1e-14
    assert np.max(np.abs(g0.right_world_m - g1.right_world_m)) < 1e-14
    assert np.max(np.abs(g0.right_world_m - g_quarter.right_world_m)) > .01
    assert drive_metadata['initializeRequest']['left']['dtS'] == .000015625
    assert drive_metadata['initializeRequest']['left']['numSteps'] == 30720
    assert np.asarray(drive_metadata['referenceNodesAM']).shape == (21, 3)
    assert drive_metadata['initializeRequest']['left']['initialFrameMotion']['gravityAppliedToBodyHere'] is False

    # A synthetic conservative panel force makes a nonzero generalized drive.
    # This tests retained Jacobian/load timing with no aerodynamic evaluation.
    wings = {}
    for side, mesh in [('left', g0.left_world_m), ('right', g0.right_world_m)]:
        corners = mesh[[0, 1, 1, 0], [0, 0, 1, 1]]
        centre = corners.mean(axis=0)
        force = np.asarray([.2, .1, .3])
        moment = np.cross(centre - np.asarray(g0.cg_world_m), force)
        wings[side] = {'panels': [{'spanIndex': 0, 'chordIndex': 0,
                                  'forceWorldN': force.tolist(), 'momentAboutCgWorldNm': moment.tolist()}],
                       'forceWorldN': force.tolist(), 'momentAboutCgWorldNm': moment.tolist()}
    raw = {'step': 0, 'timestampS': 0., 'unwrappedPhaseRad': 0., 'wings': wings,
           'meshesWorldM': {'left': g0.left_world_m, 'right': g0.right_world_m}}
    start = endpoint(raw)
    successor = geometry(1)
    next_raw = {**raw, 'step': 1, 'timestampS': successor.timestamp_s,
                'unwrappedPhaseRad': successor.phase_rad,
                'meshesWorldM': {'left': successor.left_world_m, 'right': successor.right_world_m}}
    item = drive(start, endpoint(next_raw))
    assert len(item['structuralSubsteps']) == 4
    for side in ('left', 'right'):
        assert item['startEndpoint']['loadTransfer'][side]['maxAbsNonzeroGeometryJacobian'] > 0
        loads = np.asarray(item['structuralSubsteps'][0]['request'][side]['loadsA'])
        assert loads.shape == (21, 6)
        assert np.max(np.abs(loads[:, 2])) > 0
        assert np.max(np.abs(np.delete(loads, 2, axis=1))) == 0
        assert np.max(np.abs(item['startEndpoint']['loadTransfer'][side]['forceResidualN'])) < 1e-12
        assert np.max(np.abs(item['startEndpoint']['loadTransfer'][side]['momentResidualNm'])) < 1e-12
    for j, quarter in enumerate(item['structuralSubsteps'], 1):
        assert quarter['timestampS'] == j * .000015625
        expected = (1-j/4)*np.asarray(item['startEndpoint']['generalizedLoadsA']['left'])+j/4*np.asarray(item['endEndpoint']['generalizedLoadsA']['left'])
        np.testing.assert_array_equal(np.asarray(quarter['request']['left']['loadsA']), expected)
        assert np.isclose(quarter['request']['left']['phaseRad'], 2 * np.pi * 25 * quarter['timestampS'], rtol=0, atol=1e-15)
    assert not any(n == 'sharpy' or n.startswith('sharpy.')
                   or n.endswith('experimental_bounded_sharpy_session') for n in sys.modules)
    assert 'pterasoftware.unsteady_ring_vortex_lattice_method' not in sys.modules
    print(json.dumps({'status': 'source_and_geometry_validation_passed',
                      'frozenDonorRowsVerified': bindings['allDonorSnapshotRowsVerified'],
                      'nativeAeroRuns': 0, 'nativeStructuralRuns': 0,
                      'assertionGroups': ['exact frozen inputs', 'complete 12-cycle clock',
                                          'periodic flapping geometry', 'nonzero work-conjugate load map',
                                          'four matched endpoint-ramp frame requests with gravity',
                                          'no native engine imports or launches']}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
