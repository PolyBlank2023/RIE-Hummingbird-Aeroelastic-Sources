"""Zero-step original-T0 settings readback/replay diagnostic; dry by default."""
from pathlib import Path
import argparse, ast, copy, json, sys
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
Q = HERE.parents[1]
V6 = HERE.parent/'mesh_recovery_namespace_v6'
sys.path.insert(0, str(V6))
import namespace_recovery as v6
from namespace_recovery import binding, require, read, verified
import runner as r
READY = HERE/'SOURCE_READY.json'
ALLOWLIST = HERE/'HISTORICAL_ALLOWLIST.json'
V6_FAILURE = Q/'analysis/actual_V6_settings_gate_failure_20261025.json'
SERIAL_OWNER = Q/'runs/p_207be9b13d2e/actual_owner_exit.json'
SCHEMA = 'authorized-q7-baseline-settings-replay-diagnostic-v1'


def canon(value): return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def normalized(value, allowed_save_names):
    """The original disabled-save-path exception, on a copy; no other changes."""
    result = copy.deepcopy(value); cylinder = result['dynamicMesh']['options']['in_cylinder']
    require(cylinder['enabled'] is False and cylinder['write_in_cylinder_ouput']['enabled'] is False, 'Only disabled save metadata may differ')
    save = cylinder['write_in_cylinder_ouput']; require(save['file_name'] in allowed_save_names, 'Unknown disabled save metadata path')
    save['file_name'] = 'EXACT_DISABLED_SAVE_METADATA'
    return result


def leaf_differences(before, after, path=()):
    rows = []
    if isinstance(before,dict) and isinstance(after,dict):
        for key in sorted(set(before)|set(after)):
            if key not in before or key not in after:
                row = dict(path=list(path+(key,)),beforePresent=key in before,afterPresent=key in after)
                if key in before: row['beforeValue'] = copy.deepcopy(before[key])
                if key in after: row['afterValue'] = copy.deepcopy(after[key])
                rows.append(row)
            else: rows += leaf_differences(before[key],after[key],path+(key,))
    elif isinstance(before,list) and isinstance(after,list) and len(before)==len(after):
        for index,(a,b) in enumerate(zip(before,after)): rows += leaf_differences(a,b,path+(index,))
    elif canon(before) != canon(after):
        rows.append(dict(path=list(path),beforePresent=True,beforeValue=copy.deepcopy(before),afterPresent=True,afterValue=copy.deepcopy(after)))
    return rows


def check_recorded_differences(rows, specification):
    require(specification.get('schema')=='historical-piso-to-simple-method-control-allowlist-v1'
            and specification.get('historicalSourceSpecificationOnly') is True and len(specification['entries'])==13,
            'Exact historical13-path source specification required')
    allowed = {tuple(row['path']): row for row in specification['entries']}
    require(len(allowed)==13, 'Historical path list contains duplicates')
    for row in rows:
        require(tuple(row['path']) in allowed and canon(row)==canon(allowed[tuple(row['path'])]),
                'Unexpected before-setting difference: '+repr(row['path']))
    return rows


def snapshot(o, reader):
    """Preserve query errors and all successful raw observations before checks."""
    queries = dict(settings=lambda:reader.actual_settings(o.session),hiddenFlags=lambda:r.hidden(o.session),
        flowTimeS=lambda:float(o.session.scheme.eval("(rpgetvar 'flow-time)")),completedSteps=lambda:reader.completed_time_steps(o.session),
        iterating=lambda:o.session.settings.solution.run_calculation.iterating(),
        initialDefaults=lambda:o.session.settings.solution.initialization.defaults.get_state(),
        initialReferenceFrame=lambda:o.session.settings.solution.initialization.reference_frame.get_state(),
        cellFluid=lambda:o.session.settings.setup.cell_zone_conditions.fluid.get_state(),
        cellSolid=lambda:o.session.settings.setup.cell_zone_conditions.solid.get_state(),
        operating=lambda:o.session.settings.setup.general.operating_conditions.get_state(),
        referenceValues=lambda:o.session.settings.setup.reference_values.get_state())
    result = dict(queryErrors={})
    for name, query in queries.items():
        try: result[name] = query()
        except Exception as error: result['queryErrors'][name] = dict(type=type(error).__name__,message=str(error))
    return result


def quiescent_original_checks(value):
    require(not value['queryErrors'], 'Settings/clock/defaults query incomplete; raw snapshot preserved')
    require(value['completedSteps']==0 and abs(value['flowTimeS'])<1e-14 and value['iterating'] is False, 'Actual idle original T0 required')
    require(len(value['cellFluid'])==1 and not value['cellSolid'], 'Sole original fluid volume required')
    for key in ('pressure','x-velocity','y-velocity','z-velocity'):
        require(key in value['initialDefaults'] and float(value['initialDefaults'][key])==0., 'Original quiescent initialization default differs')
    require(value['initialReferenceFrame']=='absolute', 'Original absolute initialization frame required')


def recorded_replay_function():
    """Select only exact existing baseline600 statements; no geometry/save/dt."""
    tree = ast.parse(Path(r.__file__).read_text())
    original = next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='configure_reference')
    expected = ast.parse("""method=s.settings.solution.methods.p_v_coupling.flow_scheme
assert 'SIMPLE' in method.allowed_values()
method.set_state('SIMPLE')
s.settings.solution.methods.set_state(o.p['referenceSettings']['methods'])
s.settings.solution.controls.set_state(o.p['referenceSettings']['controls'])
if hidden(s)!=o.p['referenceHiddenFlags']:
    assert o.p['referenceHiddenFlags']==dict(zip(FLAGS,(False,True)))
    s.tui.solve.set.gradient_options.pressure_reconstruction_type('no')
""").body
    targets = {ast.dump(n,include_attributes=False) for n in expected}
    selected = [copy.deepcopy(n) for n in original.body if ast.dump(n,include_attributes=False) in targets]
    require([ast.dump(n,include_attributes=False) for n in selected]==[ast.dump(n,include_attributes=False) for n in expected],
            'Original recorded numeric replay statements changed')
    node = ast.parse('def replay(o):\n    s=o.session\n').body[0]
    node.body += selected
    namespace = dict(vars(r))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(__file__),'exec'),namespace)
    return namespace['replay']


def verify_ready():
    v6.verify_ready(); ready = read(READY)
    require(ready.get('schema')=='q7-baseline-settings-replay-diagnostic-source-readiness-v1' and ready.get('sourceFixtureChecksPassed') is True
            and ready.get('engineLaunched') is False, 'Frozen source-only settings diagnostic required')
    for b in ready['sourceBindings']+ready['immutableDependencies']: require(binding(b['path'])==b, 'Diagnostic source/evidence changed')
    specification = read(ALLOWLIST); require(specification.get('historicalSourceSpecificationOnly') is True and len(specification['entries'])==13, 'Historical-only13-path specification required')
    return ready


def admission(a):
    verify_ready()
    require(a.get('settingsDiagnosticSourceReadiness')==binding(READY) and a.get('priorV6SettingsFailure')==binding(V6_FAILURE)
            and a.get('retainedSuccessfulSerialOwner')==binding(SERIAL_OWNER), 'Actual diagnostic source/V6 failure/serial provenance required')
    review = verified(a['settingsDiagnosticIndependentReview'])
    require(review.get('schema')=='q7-baseline-settings-replay-diagnostic-source-review-v1' and review.get('passed') is True
            and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False, 'Independent diagnostic source review required')
    require(a.get('rootAuthorizedZeroStepSettingsDiagnostic') is True and type(a.get('processorCount')) is int and a.get('processorCount')==16
            and a.get('dtS')==.00025 and all(type(a.get(key)) is int and a[key]==0 for key in ('steps','fluidSteps','meshMotionSteps','initializationCalls')),
            'Only16-rank250us zero-step/readback diagnostic admitted')
    require(all(a.get(key) is True for key in ('applyOnlyRecordedReferenceNumerics','rejectUnrecordedDifferences','doNotRepeatSerialCapture'))
            and a.get('rootAuthorizedMeshOnly') is not True and a.get('rootAuthorizedFluidPilot') is not True, 'No mesh/fluid/serial-retry authorization')
    failed = verified(a['priorV6SettingsFailure']); serial = verified(a['retainedSuccessfulSerialOwner'])
    require(failed.get('actualTerminalToolResult',{}).get('exit_code')==1 and failed.get('actualSerialOwnerSuccess') is True
            and failed.get('actualParallelOwnerSuccess') is False and failed.get('actualSerialLauncherExitCode')==0
            and failed.get('actualParallelLauncherExitCode')==0 and failed.get('refinedQualificationComplete') is False and failed.get('fluidExecuted') is False,
            'Preserve the actual incomplete V6 outcome')
    require(serial.get('success') is True and serial.get('normalNativeClosurePassed') is True and serial.get('actualLauncherExitCode')==0
            and serial.get('actualRetainedPopenWaitReturned') is True and serial.get('ownershipReleased') is True and serial.get('processorCount')==1
            and serial.get('allFreshHostSolversConfirmedAbsent') is True and serial.get('actualOtherHostSolversAfterClosure')==[],
            'Actual completed serial prefix must remain successful normal0')
    return v6.pre_admission(a,__file__,SCHEMA)


class DiagnosticOwner(r.Owner):
    def __init__(self,p,compiler):
        super().__init__(p,compiler)
        self.state.update(schema='actual-q7-zero-step-baseline-settings-diagnostic-owner-v1',fluidAdmission=False,
            requestedFluidSteps=0,requestedMeshMotionSteps=0,requestedInitializationCalls=0)


def run(a, path):
    admission(a); profile = r.planned_profile(100)
    reader = r.load('baseline_diagnostic_exact_settings_reader',profile['unchangedSourceDependencies']['settingsReader'])
    guard = r.load('baseline_diagnostic_exact_compiler_guard',profile['unchangedSourceDependencies']['compilerGuard'])
    compiler = guard.closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    pair = profile['referenceInitialCaseData']; case = next(b for b in pair if b['path'].endswith('.cas.h5'))
    expected = copy.deepcopy(profile['referenceSettings']); expected['timeStepS'] = .00025
    with DiagnosticOwner(profile,compiler) as o:
        o.record('actual_zero_step_settings_diagnostic_admission',dict(rootAdmission=binding(path),sourceReadiness=binding(READY),
            priorV6SettingsFailure=a['priorV6SettingsFailure'],retainedSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],
            oldHistoricalOutcomeUnknown=True,meshOrFluidQualificationClaimed=False))
        for b in pair: require(binding(b['path'])==b, 'Exact original T0 case/data changed')
        o.record('actual_read_original_T0_only',o.session.settings.file.read(file_type='case-data',file_name=case['path']))
        before = snapshot(o,reader)
        before_path = o.out/'actual_before_and_expected_settings.json'
        r.save(before_path,dict(schema='actual-zero-step-baseline-settings-before-v1',rawBefore=before,expectedSettings=expected,
            sourceProfile=binding(r.PROFILE),originalCaseData=pair,fieldScope='Original hashes,clock,initialization defaults/frame; no all-cell uniformity claim'))
        r.save(o.out/'actual_before_raw_leaf_differences.json',leaf_differences(before.get('settings'),expected))
        quiescent_original_checks(before)
        require(before['hiddenFlags'] in (dict(zip(r.FLAGS,(False,True))),dict(zip(r.FLAGS,(True,True)))), 'Unexpected hidden pressure mode; no write permitted')
        differences = leaf_differences(normalized(before['settings'],o.allowedSaveNames),normalized(expected,o.allowedSaveNames))
        difference_path = o.out/'actual_before_leaf_differences.json'; r.save(difference_path,differences)
        check_recorded_differences(differences,read(ALLOWLIST))
        replay = recorded_replay_function()
        o.record('actual_original_recorded_numerics_replay_about_to_run',dict(source=binding(r.__file__),function='configure_reference',
            selectedStatements=6,fullFunctionCalled=False,geometryConfigureCalled=False,dtChanged=False,originalBefore=binding(before_path),leafDifferences=binding(difference_path)))
        try: replay(o)
        finally:
            after = snapshot(o,reader)
            after_path = o.out/'actual_after_and_expected_settings.json'
            r.save(after_path,dict(schema='actual-zero-step-baseline-settings-after-v1',rawAfter=after,expectedSettings=expected,
                rawAfterExactlyEqualsProfileReference=canon(after.get('settings'))==canon(profile['referenceSettings']),actualTreeCanonicalized=False))
            r.save(o.out/'actual_after_raw_leaf_differences.json',leaf_differences(after.get('settings'),expected))
        quiescent_original_checks(after)
        for key in ('initialDefaults','initialReferenceFrame','cellFluid','cellSolid','operating','referenceValues'):
            require(canon(before[key])==canon(after[key]), 'Replay changed non-numeric original context: '+key)
        class RecordingReader:
            @staticmethod
            def actual_settings(session):
                value = reader.actual_settings(session); r.save(o.out/'actual_settings_used_by_original_strict_gate.json',value); return value
        actual = r.settings_match(o,RecordingReader,.00025)
        require(canon(actual)==canon(after['settings']), 'Settings changed between saved after snapshot and original gate')
        require(canon(r.hidden(o.session))==canon(profile['referenceHiddenFlags']), 'Original frozen hidden flags required')
        result = dict(schema='actual-zero-step-baseline-settings-replay-body-v1',passedOriginalStrictSettingsGate=True,
            originalCaseData=pair,actualBefore=binding(before_path),actualBeforeDifferences=binding(difference_path),actualAfter=binding(after_path),
            actualStrictGateSettings=binding(o.out/'actual_settings_used_by_original_strict_gate.json'),
            rawAfterExactlyEqualsProfileReference=canon(after['settings'])==canon(profile['referenceSettings']),
            originalQuiescentDefaultsAndAbsoluteFramePassed=True,allCellFieldUniformityClaimed=False,
            actualClockS=after['flowTimeS'],actualCompletedSteps=after['completedSteps'],fluidStepsExecuted=0,meshMotionStepsExecuted=0,initializationCallsExecuted=0,
            refinedMeshLoaded=False,serialCaptureRepeated=False,meshQualificationEstablished=False,CFDQualified=False,physicalAccuracyQualified=False)
        r.save(o.out/'actual_zero_step_settings_replay_body.json',result)
    owner = o.out/'actual_owner_exit.json'; closed = r.read(owner)
    require(closed.get('success') is True and closed.get('normalNativeClosurePassed') is True and closed.get('actualLauncherExitCode')==0
            and closed.get('actualRetainedPopenWaitReturned') is True and closed.get('ownershipReleased') is True
            and closed.get('allFreshHostSolversConfirmedAbsent') is True and closed.get('actualOtherHostSolversAfterClosure')==[]
            and closed.get('processorCount')==16, 'Actual natural successful diagnostic owner0 required')
    target = o.out/'actual_baseline_settings_diagnostic_receipt.json'
    r.save(target,dict(schema='actual-baseline-settings-readback-replay-diagnostic-v1',source=binding(__file__),sourceReadiness=binding(READY),
        rootAdmission=binding(path),actualDiagnosticBody=binding(o.out/'actual_zero_step_settings_replay_body.json'),actualNormalOwnerExit=binding(owner),
        priorV6SettingsFailure=a['priorV6SettingsFailure'],retainedSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],
        diagnosticPassed=True,meshQualificationEstablished=False,fluidExecuted=False,physicalAccuracyQualified=False,oldOutcomeUnknown=True))
    print(json.dumps(dict(actualSettingsDiagnostic=binding(target),actualNormalFluentExit=0,meshQualificationEstablished=False,fluidExecuted=False)))


def main():
    cli = argparse.ArgumentParser(description=__doc__); cli.add_argument('--diagnose',action='store_true'); cli.add_argument('--admission',type=Path); args = cli.parse_args()
    verify_ready()
    if not args.diagnose:
        print(json.dumps(dict(sourceReady=True,engineLaunched=False,settingsRead=False,settingsChanged=False))); return
    require(args.admission is not None, 'Fresh separately reviewed zero-step root admission required')
    run(read(args.admission),args.admission)


if __name__=='__main__': main()
