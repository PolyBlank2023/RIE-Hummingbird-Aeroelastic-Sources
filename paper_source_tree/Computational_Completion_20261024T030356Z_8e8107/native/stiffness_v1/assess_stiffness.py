"""Closed32-interval pilot/full1920-interval descriptive assessment only."""
from __future__ import annotations
import csv
import gzip
import json
import math
from pathlib import Path
import sys
import numpy as np
from study_common import ORIGINAL, ROOT, FACTORS, read, support, write_new


def validate_completion(case, intervals):
    case = Path(case)
    manifest, metrics, own = [read(case / name) for name in
                              ('run_manifest.json', 'metrics.json', 'worker_ownership.json')]
    if not (manifest.get('status') == 'completed' and own.get('nativeClosed') is True
            and own.get('actualDockerClientExitCode') == 0
            and own.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True
            and metrics.get('acceptedPhysicalIntervals') == intervals
            and metrics.get('acceptedRecordedFrames') == intervals + 1
            and metrics.get('acceptedRecordedNativeQuarterRows') == 4 * intervals + 1
            and metrics.get('completeFullResearchHorizon') is (intervals == 1920)):
        raise ValueError('Actual completed horizon or owned native closure is missing')
    return manifest


def column_rows(path, expected):
    with Path(path).open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    if len(rows) != expected:
        raise ValueError('Actual telemetry row count differs: ' + str(path))
    values = {name: np.asarray([float(row[name]) for row in rows]) for name in reader.fieldnames}
    if not all(np.isfinite(array).all() for array in values.values()):
        raise ValueError('Nonfinite actual telemetry')
    return values


def assess(case, reference, label, phase):
    case, reference = Path(case), Path(reference)
    factor = FACTORS[label]
    intervals = 32 if phase == 'prefix' else 1920
    manifest = validate_completion(case, intervals)
    nominal_config = read(reference / 'resolved_config.json')
    actual_config = read(case / 'resolved_config.json')
    expected = dict(nominal_config, stiffness_scale=nominal_config['stiffness_scale'] * factor)
    if actual_config != expected:
        raise ValueError('Resolved physical/numerical settings changed beyond declared stiffness')
    sys.path.insert(0, str(ORIGINAL))
    import analyze_families as original
    criteria = read(support().CRITERIA)['sourceEquivalence']
    atol, rtol = criteria['absoluteTolerance'], criteria['relativeTolerance']
    equivalent, fields, residuals = True, {}, []
    maximum_stiffness_error = maximum_mass_error = 0.
    native_deformation_difference = mesh_difference = force_difference = 0.
    with gzip.open(case / 'raw_outputs/accepted_frames.jsonl.gz', 'rt', encoding='utf-8') as a, \
         gzip.open(reference / 'raw_outputs/accepted_frames.jsonl.gz', 'rt', encoding='utf-8') as b:
        for index in range(intervals + 1):
            la, lb = a.readline(), b.readline()
            if not la or not lb:
                raise ValueError('Missing accepted physical frame')
            left, right = json.loads(la), json.loads(lb)
            if left['step'] != index or right['step'] != index or left['timestampS'] != right['timestampS']:
                raise ValueError('Actual clock/index differs from the declared nominal')
            if index:
                c = left['sameTimeCoupling']
                last = c['iterations'][-1]
                if not (c['converged'] and last['generalizedLoadGate']['passed']
                        and last['actualFullMeshChangeGate']['passed']):
                    raise ValueError('Committed endpoint failed unchanged native coupling gates')
                residuals.append({'step': index, 'time_s': left['timestampS'],
                    'iterations': c['completedIterations'],
                    'loadResidualN': last['generalizedLoadGate']['maxAbsoluteResidual'],
                    'meshChangeM': last['actualFullMeshChangeGate']['maxAbsoluteResidual'],
                    'loadToleranceRatio': last['generalizedLoadGate']['maxComponentwiseToleranceRatio'],
                    'meshToleranceRatio': last['actualFullMeshChangeGate']['maxComponentwiseToleranceRatio']})
            for side in ('left', 'right'):
                l, r = left['liveStructuralStates'][side], right['liveStructuralStates'][side]
                sd = np.asarray(l['stiffnessDiagonal']) - factor * np.asarray(r['stiffnessDiagonal'])
                maximum_stiffness_error = max(maximum_stiffness_error, float(np.max(np.abs(sd))))
                mass_error = abs(l['massPerLengthKgM'] - r['massPerLengthKgM'])
                maximum_mass_error = max(maximum_mass_error, mass_error)
                if mass_error != 0. or not np.allclose(sd, 0., atol=atol, rtol=0.):
                    raise ValueError('Native section stiffness/mass does not match the declared parameter change')
                delta_l = np.asarray(l['nodesAM']) - np.asarray(l['referenceNodesAM'])
                delta_r = np.asarray(r['nodesAM']) - np.asarray(r['referenceNodesAM'])
                native_deformation_difference = max(native_deformation_difference, float(np.max(np.abs(delta_l-delta_r))))
                mesh_difference = max(mesh_difference, float(np.max(np.abs(np.asarray(left['meshesWorldM'][side])-np.asarray(right['meshesWorldM'][side])))))
            force_difference = max(force_difference, float(np.max(np.abs(np.asarray(left['forceWorldN'])-np.asarray(right['forceWorldN'])))))
            af, bf = original.frame_fields(left), original.frame_fields(right)
            for key in af:
                x, y = np.asarray(original.numeric(af[key])), np.asarray(original.numeric(bf[key]))
                if x.shape != y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():
                    raise ValueError('Physical finite/topology guard failed: ' + key)
                difference = float(np.max(np.abs(x-y), initial=0.))
                within = bool(np.all(np.abs(x-y) <= atol + rtol*np.abs(y)))
                entry = fields.setdefault(key, {'maximumAbsDifference': 0., 'withinFrozenSourceEquivalence': True})
                entry['maximumAbsDifference'] = max(entry['maximumAbsDifference'], difference)
                entry['withinFrozenSourceEquivalence'] &= within
                equivalent &= within
        if a.readline():
            raise ValueError('The recording has more frames than its declared horizon')
    telemetry = {}
    for filename, count in (('history.csv', intervals+1), ('accepted_quarters.csv', 4*intervals+1)):
        actual = column_rows(case / filename, count)
        with (reference / filename).open(newline='', encoding='utf-8') as stream:
            reader = csv.DictReader(stream)
            ref_rows = [next(reader) for _ in range(count)]
        if set(actual) != set(reader.fieldnames):
            raise ValueError('Endpoint/quarter telemetry columns changed')
        result = {}
        for name, x in actual.items():
            y = np.asarray([float(row[name]) for row in ref_rows])
            if not np.isfinite(y).all():
                raise ValueError('Nonfinite admitted nominal telemetry')
            within = bool(np.all(np.abs(x-y) <= atol+rtol*np.abs(y)))
            result[name] = {'maximumAbsDifference': float(np.max(np.abs(x-y))), 'withinFrozenSourceEquivalence': within}
            equivalent &= within
        telemetry[filename] = result
    if label == 'nominal' and not equivalent:
        raise ValueError('Fresh nominal32prefix is not source-equivalent to the admitted closed recording')
    with (case / 'coupling_residuals_vs_time.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(residuals[0]))
        writer.writeheader(); writer.writerows(residuals)
    summary = original.summarize(case) if phase == 'full' else None
    result = {'schema': 'closed-effective-stiffness-sensitivity-v1', 'case': str(case),
        'reference': str(reference), 'label': label, 'stiffnessScaleFactor': factor,
        'phase': phase, 'actualIntervals': intervals, 'actualFrames': intervals+1,
        'actualQuarterRows': 4*intervals+1, 'completedFullSensitivityCase': phase == 'full',
        'freshNominalSourceEquivalenceRequired': label == 'nominal',
        'allPhysicalFieldsAndTelemetrySourceEquivalent': bool(equivalent),
        'sourceEquivalenceAbsoluteTolerance': atol, 'sourceEquivalenceRelativeTolerance': rtol,
        'physicalFields': fields, 'telemetry': telemetry, 'summary': summary,
        'nativeSectionMaximumStiffnessError': maximum_stiffness_error,
        'nativeSectionMaximumMassErrorKgM': maximum_mass_error,
        'maximumNativeNodeDeformationDifferenceM': native_deformation_difference,
        'maximumMeshDifferenceM': mesh_difference, 'maximumSignedForceVectorDifferenceN': force_difference,
        'interfaceStoppingCriteriaUnchanged': True, 'admitContinuation': True,
        'nativeNewtonResidualHistoryAvailable': False,
        'recordedResidualMeaning': 'Actual same-time interface load and mesh residuals; not native Newton residuals',
        'physicalValidationEstablished': False, 'settledPeriodicityEstablished': False,
        'materialOrRodConstitutiveValidationEstablished': False,
        'limitations': ['Uniform empirical effective stiffness sensitivity only; film and rod properties are not identified.',
                       'A completed prefix is not a completed3cycle result.',
                       'A nonzero difference is descriptive evidence, not a new acceptance threshold or causal variance decomposition.']}
    write_new(case / 'stiffness_assessment.json', result)
    return result
