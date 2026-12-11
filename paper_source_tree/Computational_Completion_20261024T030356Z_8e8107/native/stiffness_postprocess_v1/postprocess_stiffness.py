"""Closed-record postprocessing only; no solver launch, data repair or paper edits."""
from pathlib import Path
import argparse
import csv
import datetime
import hashlib
import json
import math
import sys
import uuid

ROOT = Path(__file__).resolve().parent
CONT = ROOT.parent / 'stiffness_continuation_v1'
FROZEN = ROOT.parent / 'stiffness_v1'
READY_SHA = '9cb4231087723fd6e857be642a8ebfa0c9213321ddbf871e8a7d08781b3cdcbc'
REVIEW = CONT / 'evidence/independent_review_20261024T045643Z_a9ebafc2/independent_review_receipt.json'
REVIEW_SHA = '5419fbab6eda3fcbddcfbc3a7c76adb028ee1b33306aa96063159f859da34ef8'
LOADS = ('Fx_N', 'Fy_N', 'Fz_N', 'Mx_Nm', 'My_Nm', 'Mz_Nm')
FACTORS = {'nominal': 1., 'half': .5, 'double': 2.}
G_MN_PER_GF = 9.80665


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def bind(path):
    path = Path(path).resolve(); digest = hashlib.sha256(); size = 0
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(data); size += len(data)
    return dict(path=str(path), sha256=digest.hexdigest(), bytes=size)


def verify(entry):
    actual = bind(entry['path'])
    require(actual['sha256'] == entry['sha256'] and actual['bytes'] == entry['bytes'], 'Output/source binding changed: ' + entry['path'])
    return Path(entry['path']).resolve()


def verify_map(values):
    for path, value in values.items():
        verify(dict(value, path=path))


def save(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def csv_rows(path, count=None):
    with Path(path).open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream); rows = []
        require(reader.fieldnames is not None and len(reader.fieldnames) == len(set(reader.fieldnames)), 'Missing/duplicate telemetry columns')
        for raw in reader:
            require(None not in raw and all(value is not None for value in raw.values()), 'Malformed telemetry row')
            row = {name: float(value) for name, value in raw.items()}
            require(all(math.isfinite(value) for value in row.values()), 'Nonfinite recorded telemetry')
            rows.append(row)
    require(count is None or len(rows) == count, 'Incomplete declared telemetry horizon')
    return rows


def write_csv(path, rows):
    require(bool(rows), 'Refuse an empty result table')
    with Path(path).open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


def validate_full_documents(receipt, terminal, owner, campaign):
    """Independent pure admission shape; a prior sequence1 is not a full gate."""
    require(receipt.get('schema') == 'owned-effective-stiffness-continuation-v1'
            and receipt.get('phase') == 'full' and receipt.get('status') == 'completed'
            and receipt.get('actualDriverExitCode') == 0 and receipt.get('ownershipReleased') is True
            and receipt.get('allTwoFullVariantsActuallyPassed') is True,
            'Need a complete actually closed full campaign; prefixes/resource stops are not results')
    require(terminal.get('schema') == 'retained-effective-stiffness-continuation-supervisor-v1'
            and terminal.get('phase') == 'full' and terminal.get('actualRetainedPopenWaitReturned') is True
            and terminal.get('actualExitCode') == 0
            and terminal.get('campaignToken') == receipt.get('campaignToken')
            and Path(terminal.get('campaign', '')).resolve() == Path(campaign).resolve(),
            'Need this fresh full supervisor actual retained0')
    require(owner.get('status') == 'completed' and owner.get('campaignToken') == receipt.get('campaignToken')
            and owner.get('grants') == receipt.get('grants'), 'Full owner/grants disagree with closure')
    require(receipt.get('maximumWorkers') == 2 and receipt.get('numbaThreads') == 8
            and receipt.get('blasAndOpenMPThreads') == 1
            and receipt.get('referencedNominalOnly') is True and receipt.get('newNominalRecordingProduced') is False
            and receipt.get('originalAggregateExitCodePreserved') == 1,
            'Thread/pool or referenced-only provenance changed')
    require(set(receipt.get('completed', {})) == {'half', 'double'} and len(receipt.get('grants', {})) == 2,
            'Require exactly the two fresh full variants')
    outputs = []
    for label, item in receipt['completed'].items():
        output = Path(item['output']).resolve(); outputs.append(str(output).casefold())
        grant = receipt['grants'].get(item.get('workerToken'), {})
        require(output.is_relative_to((FROZEN / 'runs').resolve()) and grant.get('label') == label
                and grant.get('phase') == 'full' and grant.get('status') == 'completed'
                and grant.get('actualExitCode') == 0 and grant.get('campaignToken') == receipt.get('campaignToken'),
                'Full variant has wrong phase, namespace or actual grant exit')
    require(len(set(outputs)) == 2, 'Duplicate full result identity')


def validate_assessment(assessment, label, nominal_config, config):
    require(assessment.get('schema') == 'closed-effective-stiffness-sensitivity-v1'
            and assessment.get('phase') == 'full' and assessment.get('label') == label
            and assessment.get('completedFullSensitivityCase') is True and assessment.get('admitContinuation') is True
            and assessment.get('interfaceStoppingCriteriaUnchanged') is True
            and (assessment.get('actualIntervals'), assessment.get('actualFrames'), assessment.get('actualQuarterRows')) == (1920, 1921, 7681),
            'Full assessment/count/stopping criteria failed')
    factor = FACTORS[label]
    require(assessment.get('stiffnessScaleFactor') == factor
            and config == dict(nominal_config, stiffness_scale=nominal_config['stiffness_scale'] * factor),
            'Inputs differ beyond the declared uniform effective stiffness multiplier')
    require(assessment.get('nativeSectionMaximumMassErrorKgM') == 0., 'Recorded mass changed')
    for field in ('nativeSectionMaximumStiffnessError', 'maximumNativeNodeDeformationDifferenceM',
                  'maximumMeshDifferenceM', 'maximumSignedForceVectorDifferenceN'):
        value = assessment.get(field)
        require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0.,
                'Nonfinite/invalid actual assessment diagnostic: ' + field)
    for field in ('physicalValidationEstablished', 'settledPeriodicityEstablished',
                  'materialOrRodConstitutiveValidationEstablished', 'nativeNewtonResidualHistoryAvailable'):
        require(assessment.get(field) is False, 'Unsupported physical/structural/periodicity qualification changed')


def validate_outer_documents(outer, closure, campaign):
    require(outer.get('schema') == 'root-observed-retained-exec-actual-exit-v1'
            and outer.get('tool') == 'tools.write_stdin' and type(outer.get('retainedSessionId')) is int
            and outer['retainedSessionId'] > 0 and outer.get('actualExitCode') == 0
            and 'exit_code 0' in outer.get('actualExitWitness', '') and 'chunk_id' in outer.get('actualExitWitness', ''),
            'A genuine root-observed outer full-only retained exit0 is required')
    require(closure.get('schema') == 'actual-retained-effective-stiffness-sequence-v1'
            and closure.get('phase') == 'full' and closure.get('inProcessSupervisorReturnCode') == 0
            and closure.get('completedAllRequestedPhases') is True
            and closure.get('allDurablyRegisteredPhaseProcessesActuallyWaited') is True
            and closure.get('durablyRegisteredLaunchedPhases') == ['full']
            and closure.get('operationalException') is None,
            'Outer exit does not bind a successful full-only supervisor closure')
    witnesses = closure.get('phaseActualExitWitnesses', [])
    require(len(witnesses) == 1 and witnesses[0].get('phase') == 'full'
            and witnesses[0].get('actualRetainedPopenWaitReturned') is True
            and witnesses[0].get('actualExitCode') == 0
            and Path(witnesses[0].get('campaign', '')).resolve() == Path(campaign).resolve(),
            'The outer supervisor does not witness this actual full campaign0')
    returned = outer.get('returnedOutput', {})
    require(returned.get('actualExitCode') == 0 and Path(returned.get('full', '')).resolve() == Path(campaign).resolve(),
            'Outer returned result points to another/nonzero campaign')


def self_ready():
    ready = read(ROOT / 'SOURCE_READY.json')
    require(ready.get('sourceChecksPassed') is True and ready.get('nativeExecuted') is False,
            'Postprocessor source/mock readiness is missing')
    verify_map(ready['sourceBindings'])
    expected = {str(p.resolve()) for p in [*ROOT.glob('*.py'), *ROOT.glob('*.md'), *ROOT.glob('tests/*.py')]}
    require(set(ready['sourceBindings']) == expected, 'Postprocessor source envelope omits/changes files')
    verify(ready['actualSourceChecks'])
    tests = read(ready['actualSourceChecks']['path'])
    require(tests.get('actualRetainedPopenWaitReturned') is True and tests.get('actualExitCode') == 0,
            'Postprocessor actual source-check exit0 is missing')


def load_admitted(full_campaign, outer_exit):
    campaign = Path(full_campaign).resolve()
    require(campaign.parent == (CONT / 'runs').resolve(), 'Full campaign is outside the reviewed continuation')
    # Refuse before reading any large recording when actual full closure is absent.
    receipt = read(campaign / 'execution_receipt.json')
    terminal = read(campaign / 'actual_retained_driver_exit.json')
    owner = read(campaign / 'campaign_owner.json')
    validate_full_documents(receipt, terminal, owner, campaign)
    outer_path = Path(outer_exit).resolve()
    require(outer_path.parent.parent == (CONT / 'evidence').resolve()
            and outer_path.name == 'root_retained_exec_actual_exit.json', 'Outer exit escaped its actual supervisor evidence directory')
    outer = read(outer_path)
    closure_path = verify(outer['inProcessClosure'])
    require(closure_path == outer_path.parent / 'sequence_actual_exit.json', 'Outer closure is not from the same supervisor directory')
    closure = read(closure_path)
    validate_outer_documents(outer, closure, campaign)
    require(Path(outer['returnedOutput']['evidence']).resolve() == outer_path.parent, 'Outer evidence namespace differs')
    full_witness_path = verify(closure['phaseActualExitWitnesses'][0]['binding'])
    require(full_witness_path == outer_path.parent / 'full_actual_exit.json'
            and bind(full_witness_path)['sha256'] == bind(campaign / 'actual_retained_driver_exit.json')['sha256'],
            'Outer full witness differs from the actual campaign parent exit')
    require(bind(CONT / 'SOURCE_READY.json')['sha256'] == READY_SHA and bind(REVIEW)['sha256'] == REVIEW_SHA,
            'The reviewed continuation implementation binding changed')
    sys.path.insert(0, str(CONT))
    import continuation_common as continuation
    ready, nominal_prefix = continuation.verify_ready()
    require(receipt['operationalSourceBindings'] == ready['operationalSourceBindings']
            and receipt['referencedNominal'] == nominal_prefix, 'Full operational/reference envelope differs')
    numerical = continuation.original.verify_ready()['sourceBindings']
    require(receipt['numericalSourceBindings'] == numerical == owner['sourceBindings'], 'Full numerical envelope differs')
    verify_map(numerical)
    verify(receipt['sourceReadiness'])
    prefix = receipt['prefixEvidence']; verify(prefix); verify(prefix['actualRetainedDriverExit'])
    prefix_receipt, _ = continuation.qualified_remaining_prefix(Path(prefix['path']).parent)
    require(prefix_receipt['referencedNominal'] == receipt['referencedNominal'], 'Full uses another nominal/prefix contract')
    baseline = continuation.original.baseline_reference()
    require(receipt['fullNominalReference'] == baseline, 'The referenced full nominal identity changed')
    nominal = Path(baseline['path']); qualification = baseline['qualification']
    verify_map(qualification['output_bindings'])  # streaming; includes original full raw hash
    verify(qualification['worker_result_binding']); verify(qualification['actual_parent_exit_binding'])
    nominal_config = read(nominal / 'resolved_config.json')
    require(nominal_config['steps_per_cycle'] == 640 and nominal_config['cycle_count'] == 3,
            'Nominal resolution/horizon differs')
    rows = {'nominal': nominal}; assessments = {}
    old_outputs = {str(nominal.resolve()).casefold(), *[str(Path(x['output']).resolve()).casefold() for x in prefix_receipt['completed'].values()]}
    for label, item in receipt['completed'].items():
        require(str(Path(item['output']).resolve()).casefold() not in old_outputs, 'Reused nominal/prefix identity as full')
        for key in ('actualParentExit', 'assessment', 'workerResult'):
            verify(item[key])
        grant = receipt['grants'][item['workerToken']]
        continuation.frozen_driver.closed_child(item['output'], 0, grant, item['workerToken'], numerical)
        path = Path(item['output']); assessment = read(path / 'stiffness_assessment.json')
        validate_assessment(assessment, label, nominal_config, read(path / 'resolved_config.json'))
        rows[label] = path; assessments[label] = assessment
    continuation.validate_concurrency(receipt['concurrentNativeObservation'], [read(rows[label] / 'worker_ownership.json') for label in ('half', 'double')])
    continuation.frozen_driver.private_caches([read(rows[label] / 'worker_result.json') for label in ('half', 'double')])
    criteria = read(continuation.original.support().CRITERIA)['sourceEquivalence']
    return rows, assessments, nominal_config, criteria, dict(
        actualFullReceipt=bind(campaign / 'execution_receipt.json'), actualFullSupervisorExit=bind(campaign / 'actual_retained_driver_exit.json'),
        actualOuterFullOnlySupervisorExit=bind(outer_path), actualOuterInProcessClosure=bind(closure_path),
        actualPrefixReceipt=bind(Path(prefix['path'])), actualPrefixSupervisorExit=bind(Path(prefix['actualRetainedDriverExit']['path'])),
        originalFullNominalValidation=baseline['finalValidationManifest'],
        referencedNominalPrefix=bind(CONT / 'trusted_nominal_prefix_reference.json'),
        reviewedContinuationReadiness=bind(CONT / 'SOURCE_READY.json'), reviewedContinuation=bind(REVIEW),
        originalFailedSequenceIsNotRequiredToBecomeZero=True)


def trapezoidal_mean(rows, field):
    require(len(rows) >= 2, 'Too few samples for an actual mean')
    duration = rows[-1]['time_s'] - rows[0]['time_s']
    require(duration > 0., 'Nonpositive recorded duration')
    return math.fsum((b['time_s'] - a['time_s']) * (a[field] + b[field]) * .5 for a, b in zip(rows, rows[1:])) / duration


def make_tables(histories, quarters):
    require(set(histories) == set(quarters) == set(FACTORS), 'All three unique full cases are required')
    expected_times = [row['time_s'] for row in histories['nominal']]
    expected_quarters = [row['time_s'] for row in quarters['nominal']]
    require(len(expected_times) == 1921 and len(expected_quarters) == 7681, 'Full clock/horizon is incomplete')
    load_rows, deformation_rows, history_rows = [], [], []
    for label, factor in FACTORS.items():
        h, q = histories[label], quarters[label]
        require(all(math.isfinite(value) for row in h + q for value in row.values()), 'Nonfinite actual history/deformation telemetry')
        require([row['time_s'] for row in h] == expected_times and [row['time_s'] for row in q] == expected_quarters,
                'Cases do not share identical actual clocks')
        for row in h:
            history_rows.append(dict(label=label, stiffness_multiplier=factor, **row))
        for cycle in range(3):
            hcycle = h[cycle * 640:(cycle + 1) * 640 + 1]
            # Exactly the original half-open2560-quarter sample convention for RMS.
            qcycle = q[cycle * 2560:(cycle + 1) * 2560]
            for field in LOADS:
                values = [row[field] for row in hcycle]
                require(all(math.isfinite(value) for value in values), 'Nonfinite signed load')
                load_rows.append(dict(label=label, stiffness_multiplier=factor, cycle=cycle + 1,
                    start_s=hcycle[0]['time_s'], end_s=hcycle[-1]['time_s'], quantity=field,
                    unit='N' if field.endswith('_N') else 'N m',
                    time_weighted_signed_mean=trapezoidal_mean(hcycle, field), minimum=min(values), maximum=max(values)))
            for side in ('left', 'right'):
                row = dict(label=label, stiffness_multiplier=factor, cycle=cycle + 1, side=side,
                    maximum_absolute_native_beam_z_m=max(x[side + '_max_beam_z_m'] for x in hcycle))
                for name, unit in (('tip_z_m', 'm'), ('tip_velocity_z_mps', 'mps'), ('tip_acceleration_z_mps2', 'mps2')):
                    values = [x[side + '_' + name] for x in qcycle]
                    row[name + '_minimum'] = min(values); row[name + '_maximum'] = max(values)
                    row[name + '_rms'] = math.sqrt(math.fsum(x*x for x in values) / len(values))
                deformation_rows.append(row)
    changes = []
    for label, factor in FACTORS.items():
        for field in LOADS:
            bycycle = {row['cycle']: row['time_weighted_signed_mean'] for row in load_rows if row['label'] == label and row['quantity'] == field}
            delta = bycycle[3] - bycycle[2]
            changes.append(dict(label=label, stiffness_multiplier=factor, quantity=field,
                cycle1_signed_mean=bycycle[1], cycle2_signed_mean=bycycle[2], cycle3_signed_mean=bycycle[3],
                cycle3_minus_cycle2_signed=delta,
                absolute_relative_cycle2_to_cycle3_percent=None if bycycle[2] == 0. else 100. * abs(delta) / abs(bycycle[2]),
                interpretation='Dependent deterministic startup cycles; no CI, periodicity or stability claim'))
    return load_rows, deformation_rows, changes, history_rows


def plot_recipes():
    return dict(schema='actual-effective-stiffness-vector-plot-recipes-v1',
        dataRequirement='Only after complete_full_stiffness_dataset_admitted=true in admission.json',
        outputFormats=['PDF', 'SVG'], fitOrExtrapolation=False, uncertaintyBars=False,
        uncertaintyReason='Deterministic simulations are not experimental repeats; no invented confidence intervals.',
        palette={'nominal': '#2166ac', 'half': '#e69f00', 'double': '#0b8c83'},
        lineStyles={'nominal': '-', 'half': '--', 'double': '-.'}, markers={'nominal': 'o', 'half': '^', 'double': 's'},
        figures=[dict(name='six_signed_loads_last_cycle', layout='3x2', input='all_history.csv',
            x='Actual final-cycle time (s), retaining both endpoints', y=list(LOADS),
            instructions='Plot all six signed world forces/moments. Use explicit N and N m axes. Distinct line styles and sparse markers reveal coincident curves; never use abs or reverse signs.'),
            dict(name='signed_native_tip_deformation_and_differences', layout='2x2', input='accepted_quarters_by_case.csv',
            x='Actual final-cycle time (s)', y='Left/right signed native tip Z displacement (mm); half/double minus nominal (mm)',
            instructions='Top row overlays actual native node-minus-reference tipZ. Bottom row plots exact timestamp-matched differences. This is the retained effective-beam Z response, not full membrane shape validation.'),
            dict(name='cycle_means_and_stiffness_response', layout='1x2', input='cycle_signed_loads.csv',
            x='Cycle number1/2/3; sampled effective-stiffness multiplier0.5/1/2', y='Signed pair mean Fz (mN)',
            instructions='Connect only the three recorded dependent cycle means on the left; show three discrete C3 parameter-response points on the right. No fitted optimum, extrapolation, statistical significance or periodicity pass.')])


def diagnostic(campaign):
    path = Path(campaign).resolve()
    require(path.is_relative_to((CONT / 'runs').resolve()) or path.is_relative_to((FROZEN / 'runs').resolve()), 'Diagnostic path escaped these experiment roots')
    receipt = read(path / 'execution_receipt.json')
    cases = []
    for token, grant in receipt.get('grants', {}).items():
        output = Path(grant['output'])
        require(output.resolve().is_relative_to((FROZEN / 'runs').resolve()), 'Diagnostic grant output escaped the numerical namespace')
        item = dict(label=grant.get('label'), phase=grant.get('phase'), output=str(output), grantStatus=grant.get('status'),
                    actualParentExit=None, workerStatus=None, assessmentAdmitContinuation=None, fullResultQualified=False)
        for name, field, key in [('actual_retained_child_exit.json', 'actualParentExit', 'actualExitCode'),
                                  ('worker_result.json', 'workerStatus', 'status'),
                                  ('stiffness_assessment.json', 'assessmentAdmitContinuation', 'admitContinuation')]:
            p = output / name
            if p.exists(): item[field] = read(p).get(key)
        cases.append(item)
    return dict(schema='diagnostic-only-effective-stiffness-campaign-report-v1',
        complete_full_stiffness_dataset_admitted=False, diagnosticOnly=True, scientificResultPromotion=False,
        campaignReceipt=bind(path / 'execution_receipt.json'), phase=receipt.get('phase'), aggregateStatus=receipt.get('status'),
        actualRecordedDriverExitCode=receipt.get('actualDriverExitCode'), failure=receipt.get('failure'), cases=cases,
        limitation='Partial, failed or prefix evidence is preserved as diagnostics; no full means, plots or successful sensitivity claim are produced.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--full-campaign', type=Path)
    modes.add_argument('--diagnostic-campaign', type=Path)
    parser.add_argument('--outer-exit', type=Path, help='Required actual root-observed full-only supervisor exit0')
    args = parser.parse_args(argv)
    if args.full_campaign and args.outer_exit is None:
        parser.error('--full-campaign requires --outer-exit; inner0 cannot replace the actual outer witness')
    self_ready()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:8]
    if args.diagnostic_campaign:
        result = diagnostic(args.diagnostic_campaign)
        output = ROOT / 'outputs' / ('diagnostic_' + stamp); output.mkdir(parents=True, exist_ok=False)
        save(output / 'diagnostic_only.json', result)
        print(json.dumps(dict(diagnosticOnly=True, admitted=False, report=bind(output / 'diagnostic_only.json')), indent=2)); return 0
    cases, assessments, config, criteria, evidence = load_admitted(args.full_campaign, args.outer_exit)
    histories = {label: csv_rows(path / 'history.csv', 1921) for label, path in cases.items()}
    quarters = {label: csv_rows(path / 'accepted_quarters.csv', 7681) for label, path in cases.items()}
    loads, deformations, changes, all_history = make_tables(histories, quarters)
    atol, rtol = criteria['absoluteTolerance'], criteria['relativeTolerance']
    for label in FACTORS:
        summary = assessments[label]['summary'] if label != 'nominal' else read(cases[label] / 'sensitivity_assessment.json')['summary']
        expected = summary['cycles']
        actual = [row for row in loads if row['label'] == label and row['quantity'] == 'Fz_N']
        require(all(math.isclose(a['time_weighted_signed_mean'], b['signedMeanLiftN'], rel_tol=rtol, abs_tol=atol) for a, b in zip(actual, expected)) and len(expected) == 3,
                'Recomputed signed lift differs from unchanged original assessment summary')
    output = ROOT / 'outputs' / ('admitted_' + stamp); output.mkdir(parents=True, exist_ok=False)
    write_csv(output / 'cycle_signed_loads.csv', loads)
    write_csv(output / 'cycle_deformation.csv', deformations)
    write_csv(output / 'cycle_changes.csv', changes)
    write_csv(output / 'all_history.csv', all_history)
    write_csv(output / 'accepted_quarters_by_case.csv', [dict(label=label, stiffness_multiplier=FACTORS[label], **row) for label, rows in quarters.items() for row in rows])
    summaries = []
    c3_nominal = {row['quantity']: row['time_weighted_signed_mean'] for row in loads if row['label'] == 'nominal' and row['cycle'] == 3}
    for label, factor in FACTORS.items():
        c3 = {row['quantity']: row['time_weighted_signed_mean'] for row in loads if row['label'] == label and row['cycle'] == 3}
        assessment = assessments.get(label)
        row = dict(label=label, stiffness_multiplier=factor, effective_stiffness_scale=config['stiffness_scale']*factor,
            signed_C3_mean_Fz_mN=c3['Fz_N']*1000., signed_C3_mean_Fz_gf=c3['Fz_N']*1000./G_MN_PER_GF,
            C3_mean_Fz_difference_from_nominal_N=c3['Fz_N']-c3_nominal['Fz_N'],
            maximum_absolute_native_node_displacement_component_difference_from_nominal_m=assessment['maximumNativeNodeDeformationDifferenceM'] if assessment else 0.,
            maximum_absolute_mesh_coordinate_difference_from_nominal_m=assessment['maximumMeshDifferenceM'] if assessment else 0.,
            maximum_absolute_force_component_difference_from_nominal_N=assessment['maximumSignedForceVectorDifferenceN'] if assessment else 0.,
            native_section_mass_error_kg_per_m=assessment['nativeSectionMaximumMassErrorKgM'] if assessment else None,
            native_stiffness_diagonal_scaling_max_error_original_mixed_units=assessment['nativeSectionMaximumStiffnessError'] if assessment else None)
        for field in LOADS:
            row['C3_mean_' + field] = c3[field]
            row['max_recorded_' + field + '_difference_from_nominal'] = max(abs(a[field]-b[field]) for a,b in zip(histories[label], histories['nominal']))
        summaries.append(row)
    write_csv(output / 'parameter_response_summary.csv', summaries)
    residuals = []
    for label in ('half', 'double'):
        residuals.extend(dict(label=label, stiffness_multiplier=FACTORS[label], **row) for row in csv_rows(cases[label] / 'coupling_residuals_vs_time.csv', 1920))
    write_csv(output / 'interface_residuals_variants.csv', residuals)
    save(output / 'vector_plot_recipes.json', plot_recipes())
    save(output / 'admission.json', dict(schema='complete-closed-effective-stiffness-postprocess-v1',
        complete_full_stiffness_dataset_admitted=True, mockEvidenceOnly=False, evidence=evidence,
        numericalCaseBindings={label: {'path': str(path), 'history': bind(path/'history.csv'), 'quarters': bind(path/'accepted_quarters.csv'), 'resolvedConfig': bind(path/'resolved_config.json')} for label,path in cases.items()},
        unchangedCycleWindows='C1[0:640],C2[640:1280],C3[1280:1920], both endpoints; trapezoidal time means. Quarter min/max/RMS use original half-open2560 samples/cycle.',
        cycleChangeDefinition='100*abs(C3-C2)/abs(C2), undefined/blank when C2=0; descriptive, not a convergence threshold.',
        actualCaseCount=3, newlyRecordedFullVariantCount=2, referencedFullNominalCount=1,
        quantities='All six signed world load components and actual native effective-beam Z/tip telemetry. No sign flips or surrogate membrane geometry.',
        physicalValidationEstablished=False, settledPeriodicityEstablished=False,
        nativeNewtonResidualHistoryAvailable=False,
        interfaceResidualMeaning='Actual coupled interface load/mesh residuals; no native Newton residual claim. Nominal did not export this dedicated CSV.',
        noConfidenceIntervalsOrIndependentReplicatesClaimed=True, noMaterialOrRodConstitutiveIdentificationClaimed=True,
        postprocessorSource=bind(__file__), generatedOutputs={p.name: bind(p) for p in output.iterdir() if p.is_file()}))
    print(json.dumps(dict(admitted=True, output=str(output), admission=bind(output/'admission.json')), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
