"""Independent read-only native T0 / actual Fluent HDF surface-area check.

No solver, mesh generator, interpolation, or production helper is imported.
Parent and shadow areas are reported separately; shadows are never added to
the physical one-sided wing area. Missing prepared cases remain pending.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, sys
sys.path.insert(0, 'D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020/analysis_deps')
import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('D:/RIEfc/ffb4f5b46/initialized_fluid_t0.cas.h5')
CASES = [f'r{r:03d}_f{f}' for r in (60, 70, 80) for f in (20, 25, 30)]


def bind(path):
    p = Path(path)
    with p.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    return {'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest}


def area(triangles):
    return np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0],
                                   triangles[:, 2] - triangles[:, 0]), axis=1) / 2


def native_triangles(ns, nc):
    # Same diagonal a-c in every recorded quadrilateral; winding is immaterial
    # to this unsigned area comparison but the exact face vertex sets are checked.
    tri = []
    for i in range(ns - 1):
        for j in range(nc - 1):
            a, b, c, d = i * nc + j, (i + 1) * nc + j, (i + 1) * nc + j + 1, i * nc + j + 1
            tri.extend(((a, b, c), (a, c, d)))
    return np.asarray(tri, dtype=int)


def sorted_faces(faces):
    return sorted(tuple(sorted(int(i) for i in row)) for row in faces)


def check_case(case, positions):
    folder = ROOT / 'motion' / case
    receipt = folder / 'initial_mesh.json'
    exported = json.loads((folder / 'export_manifest.json').read_text(encoding='utf-8'))
    readback = json.loads((folder / 'readback_verification.json').read_text(encoding='utf-8'))
    assert readback['verificationPassed']
    assert bind(folder / 'export_manifest.json')['sha256'] == readback['manifest']['sha256']
    position_binding = bind(folder / 'positions_world_m.npy')
    assert position_binding['sha256'] == exported['outputs']['positions_world_m.npy']['sha256']
    ns, nc = positions.shape[1:3]
    expected_tri = native_triangles(ns, nc)
    expected_faces = sorted_faces(expected_tri)
    native_flat = positions.reshape(-1, 3)
    native_area = [float(area(side.reshape(-1, 3)[expected_tri]).sum()) for side in positions]
    result = {'case': case, 'recordedPositions': bind(folder / 'positions_world_m.npy'),
              'recordedT0Float64Sha256': hashlib.sha256(positions.tobytes()).hexdigest(),
              'exportManifest': bind(folder / 'export_manifest.json'),
              'independentMotionReadback': bind(folder / 'readback_verification.json'),
              'nativeT0SurfaceShape': list(positions.shape), 'nativeT0AreaM2BySide': native_area,
              'nativeT0QuadFacesPerWing': (ns - 1) * (nc - 1), 'nativeT0TrianglesPerWing': len(expected_tri)}
    if receipt.exists():
        prepared = json.loads(receipt.read_text(encoding='utf-8'))
        hdf_path = Path(prepared['case']['path'])
        actual = bind(hdf_path)
        assert actual['sha256'] == prepared['case']['sha256']
        assert actual['bytes'] == prepared['case']['bytes']
        result['initialMeshReceipt'] = bind(receipt)
        result['initialHdfSelection'] = 'actual file bound by initial_mesh.json'
    elif case.startswith('r070_'):
        hdf_path = BASE
        result['initialHdfSelection'] = 'unchanged baseline HDF; independently matched to actual recorded T0 below'
    else:
        result.update(status='pending', reason='No initial_mesh.json available for this case; no geometry or solver was launched by this check.')
        return result
    result['actualInitialCase'] = bind(hdf_path)
    with h5py.File(hdf_path, 'r') as h:
        coords = h['meshes/1/nodes/coords/4'][:]
        nodes = h['meshes/1/faces/nodes/1/nodes'][:].astype(np.int64) - 1
        counts = h['meshes/1/faces/nodes/1/nnodes'][:].astype(np.int64)
        starts = np.r_[0, np.cumsum(counts)]
        topology = h['meshes/1/faces/zoneTopology']
        zones, minimum, maximum = [topology[key][:].astype(np.int64) for key in ('id', 'minId', 'maxId')]
        shadows = topology['shadowZoneId'][:].astype(np.int64)
        cells = h['meshes/1/cells/zoneTopology']
        cell_ranges = sorted((int(lo), int(hi)) for lo, hi in zip(cells['minId'][:], cells['maxId'][:]))
        cell_count = sum(hi - lo + 1 for lo, hi in cell_ranges)
        cell_type = cells['cellType'][:].tolist()
        owner_ids = h['meshes/1/cells/partition/1/owner-cell-ids'][:]
        assert cell_count == 145303 and len(owner_ids) == cell_count
        # Fluent's owner-cell-ids contains ownership metadata, not the global
        # cell-ID enumeration. Count cells from the actual topology ranges and
        # independently corroborate the complete partition-array length.
        assert cell_ranges[0][0] == 1 and cell_ranges[-1][1] == cell_count
        assert all(a[1] + 1 == b[0] for a, b in zip(cell_ranges, cell_ranges[1:]))
        assert len(coords) == 25867
        zone_results = []
        for zone in (2, 7, 5, 8):
            k = list(zones).index(zone)
            lo, hi = int(minimum[k] - 1), int(maximum[k])
            assert np.all(counts[lo:hi] == 3)
            faces = nodes[starts[lo]:starts[hi]].reshape(-1, 3)
            assert len(faces) == len(expected_tri) == 320
            unique = np.unique(faces)
            delta = coords[unique, None, :] - native_flat[None, :, :]
            squared = np.einsum('ijk,ijk->ij', delta, delta)
            matched = np.argmin(squared, axis=1)
            max_error = float(np.sqrt(squared[np.arange(len(unique)), matched]).max())
            assert max_error < 1e-12 and len(np.unique(matched)) == ns * nc == 189
            sides = np.unique(matched // (ns * nc))
            assert len(sides) == 1
            side = int(sides[0])
            lookup = dict(zip(unique.tolist(), matched.tolist()))
            local_faces = np.asarray([[lookup[int(i)] % (ns * nc) for i in face] for face in faces])
            assert sorted_faces(local_faces) == expected_faces
            actual_area = float(area(coords[faces]).sum())
            expected_area = native_area[side]
            area_error = actual_area - expected_area
            assert abs(area_error) < 1e-15
            zone_results.append({'zoneId': zone, 'shadowZoneId': int(shadows[k]),
                'role': 'physical parent' if zone in (2, 7) else 'shadow (separately reported, not added to physical area)',
                'nativeSideIndex': side, 'nativeSide': ('left', 'right')[side],
                'triangleFaces': len(faces), 'uniqueSurfaceVertices': len(unique),
                'maximumVertexDistanceToRecordedT0M': max_error,
                'coordinatesBitwiseEqualToRecordedT0': bool(coords[unique].tobytes() == native_flat[matched].tobytes()),
                'nativeQuadDiagonal': 'a-c, a=(i,j), c=(i+1,j+1)',
                'actualHdfTriangleVertexSetsMatchNativeQuadSplit': True,
                'actualHdfAreaM2': actual_area, 'nativeT0QuadTriangleAreaM2': expected_area,
                'actualMinusNativeAreaM2': area_error})
        assert sorted(z['nativeSideIndex'] for z in zone_results if z['zoneId'] in (2, 7)) == [0, 1]
        assert sorted(z['nativeSideIndex'] for z in zone_results if z['zoneId'] in (5, 8)) == [0, 1]
        for parent, shadow in ((2, 5), (7, 8)):
            a = next(z for z in zone_results if z['zoneId'] == parent)
            b = next(z for z in zone_results if z['zoneId'] == shadow)
            assert a['shadowZoneId'] == shadow and b['shadowZoneId'] == parent
            assert a['nativeSideIndex'] == b['nativeSideIndex']
            assert abs(a['actualHdfAreaM2'] - b['actualHdfAreaM2']) < 1e-15
    result.update(status='passed', meshCells=cell_count, meshNodes=len(coords),
        actualHdfGlobalCellIdRanges=cell_ranges, globalCellRangesContiguousAndNonoverlapping=True,
        actualHdfPartitionOwnerArrayLength=len(owner_ids), ownerArrayNotTreatedAsGlobalCellIds=True,
        actualHdfCellTypeCodes=cell_type, nativeT0SurfaceShape=list(positions.shape),
        nativeT0QuadFacesPerWing=(ns - 1) * (nc - 1), nativeT0TrianglesPerWing=len(expected_tri),
        nativeT0AreaM2BySide=native_area, zones=zone_results,
        physicalAreaCounting='Use parent zone 2 once and parent zone 7 once; shadow zones 5/8 are separately reported coincident sides and are not additional one-sided physical surface area.',
        preparedGeometryMatchesActualRecordedT0=True)
    assert result['actualInitialCase'] == bind(hdf_path)
    result['actualInitialHdfUnchangedDuringCheck'] = True
    return result


def main():
    t0 = {}
    for case in CASES:
        path = ROOT / 'motion' / case / 'positions_world_m.npy'
        if path.exists():
            t0[case] = np.load(path, mmap_mode='r')[0].copy()
    span_checks = []
    for span in (60, 70, 80):
        cases = [f'r{span:03d}_f{f}' for f in (20, 25, 30)]
        present = [case for case in cases if case in t0]
        equal = len(present) == 3 and all(t0[present[0]].tobytes() == t0[case].tobytes() for case in present[1:])
        if len(present) == 3:
            assert equal
        span_checks.append({'spanMm': span, 'cases': cases, 'available': present,
                            'allThreeFrequenciesT0CoordinatesBitwiseEqual': equal})
    cases = [check_case(case, t0[case]) if case in t0 else {'case': case, 'status': 'pending', 'reason': 'Motion packet not yet exported.'} for case in CASES]
    pending = [case['case'] for case in cases if case['status'] == 'pending']
    result = {'schema': 'independent-recorded-t0-initial-hdf-surface-check-v1',
        'createdUtc': datetime.now(timezone.utc).isoformat(), 'checker': bind(__file__),
        'checkedWithoutImportingProductionMeshOrSolverHelpers': True,
        'nativeOrFluentSolverLaunched': False, 'expectedCellsEveryCheckedCase': 145303,
        'vertexToleranceM': 1e-12, 'areaAbsoluteToleranceM2': 1e-15,
        'surfaceAreaMethod': 'Unsigned triangle cross-product area; each native recorded quadrilateral split along a-c; actual HDF vertex sets independently verified equal to this triangulation.',
        'frequencyT0Equality': span_checks, 'checkedCases': cases,
        'passedCaseCount': sum(case['status'] == 'passed' for case in cases), 'pendingCases': pending,
        'allAvailableActualHdfsPassed': True, 'allNineCaseHdfsAvailableAndPassed': not pending}
    destination = ROOT / 'analysis' / 'independent_initial_surface_check.json'
    destination.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'receipt': str(destination), 'passedCaseCount': result['passedCaseCount'],
                      'pendingCases': pending, 'receiptBinding': bind(destination)}), flush=True)


if __name__ == '__main__':
    main()
