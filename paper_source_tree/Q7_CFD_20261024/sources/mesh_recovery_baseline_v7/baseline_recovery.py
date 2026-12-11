"""Private baseline replay adapter; unchanged whole V2 qualification recipe."""
from pathlib import Path
import copy, sys, types
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
Q=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'baseline_settings_replay_diag_v2'))
import baseline_settings_diagnostic_v2 as diag
v6=diag.v1.v6
v5=v6.v5
v4=v6.v4
recovery,legacy,encoding_compat=v6.recovery,v6.legacy,v6.encoding_compat
binding,require,read,verified=v6.binding,v6.require,v6.read,v6.verified
copy_serial_capture=v6.copy_serial_capture
CANDIDATE=v6.CANDIDATE
READY=HERE/'SOURCE_READY.json'
PRIVATE_MODULE_NAME='q7_exact_v2_whole_recipe_baseline_recovery_v7'
DIAGNOSTIC=Q/'runs/p_fd741c4d2b7f/actual_baseline_settings_diagnostic_receipt.json'
DIAGNOSTIC_EXIT=Q/'analysis/actual_zero_step_settings_v2_command_exit_20261025.json'
DIAGNOSTIC_ASSESSMENT=Q/'analysis/independent_actual_diag_v2_assessment_20261025T101004Z_c169acdb/ACTUAL_RESULT_ASSESSMENT.json'
DIAGNOSTIC_REVIEW=Q/'analysis/independent_baseline_settings_diag_v2_review_20261025T100034Z_7b30b611/SOURCE_REVIEW.json'


def validate_diagnostic():
    """File-only retained actual result validation; never supplies live state."""
    p=verified(binding(DIAGNOSTIC));end=verified(binding(DIAGNOSTIC_EXIT))
    require(p.get('schema')=='actual-baseline-settings-readback-replay-diagnostic-v2' and p.get('diagnosticPassed') is True
        and p.get('source')==binding(diag.__file__) and p.get('sourceReadiness')==binding(diag.READY)
        and p.get('readbackCompatibilityContract')==binding(diag.CONTRACT), 'Exact actual DiagV2 source/result required')
    require(p.get('priorV6SettingsFailure')==binding(diag.v1.V6_FAILURE) and p.get('priorV1InactiveSolidFailure')==binding(diag.PRIOR_FAILURE)
        and p.get('retainedSuccessfulSerialOwner')==binding(diag.v1.SERIAL_OWNER), 'Prior incomplete/failed/successful-prefix outcomes changed')
    require(p.get('meshQualificationEstablished') is False and p.get('fluidExecuted') is False
        and p.get('physicalAccuracyQualified') is False and p.get('oldOutcomeUnknown') is True, 'Settings diagnostic must not become mesh/scientific or historical completion')
    require(end.get('schema')=='actual-root-zero-step-settings-diagnostic-v2-command-exit-v1'
        and end.get('actualTerminalToolResult',{}).get('exit_code')==0 and end.get('actualParentExitCode')==0
        and binding(end['actualDiagnosticReceipt'])==binding(DIAGNOSTIC)
        and end.get('actualDiagnosticReceiptSha256')==binding(DIAGNOSTIC)['sha256'], 'Actual retained diagnostic command terminal0 required')
    owner=verified(p['actualNormalOwnerExit']);body=verified(p['actualDiagnosticBody'])
    require(owner.get('success') is True and owner.get('normalNativeClosurePassed') is True and owner.get('actualLauncherExitCode')==0
        and owner.get('actualRetainedPopenWaitReturned') is True and owner.get('ownershipReleased') is True
        and owner.get('processorCount')==16 and owner.get('allFreshHostSolversConfirmedAbsent') is True
        and owner.get('actualOtherHostSolversAfterClosure')==[] and end.get('actualOwnerExitSha256')==p['actualNormalOwnerExit']['sha256'], 'Actual diagnostic normal16owner0 required')
    require(body.get('schema')=='actual-zero-step-baseline-settings-replay-body-v2' and body.get('passedOriginalStrictSettingsGate') is True
        and body.get('rawAfterExactlyEqualsProfileReference') is True and body.get('rawInactiveSolidErrorPreserved') is True
        and body.get('rawSolidStateInvented') is False and body.get('actualClockS')==0 and body.get('actualCompletedSteps')==0
        and all(body.get(key)==0 for key in ('fluidStepsExecuted','meshMotionStepsExecuted','initializationCallsExecuted'))
        and body.get('refinedMeshLoaded') is False and body.get('meshQualificationEstablished') is False, 'Actual settings-only body gates required')
    before=verified(body['actualBefore'])['rawBefore'];after=verified(body['actualAfter'])['rawAfter']
    for raw,key in ((before,'actualBeforeSolidAbsenceProof'),(after,'actualAfterSolidAbsenceProof')):
        require(diag.quiescent_original_checks(raw)==verified(body[key]), 'Retained complete raw absence proof differs')
    rows=verified(body['actualBeforeDifferences'])
    require(len(rows)==13 and diag.leaf_differences(before['settings'],after['settings'])==rows, 'Actual exactly13 historical before differences required')
    diag.check_recorded_differences(rows,read(diag.v1.ALLOWLIST))
    reference=read(diag.r.PROFILE)['referenceSettings']
    require(diag.canon(after['settings'])==diag.canon(reference)==diag.canon(verified(body['actualStrictGateSettings'])), 'Actual raw after/reference/strict-gate equality required')
    require(body['originalCaseData']==read(diag.r.PROFILE)['referenceInitialCaseData'], 'Actual diagnostic original pair differs')
    return p


def verify_ready():
    v6.verify_ready();diag.verify_ready();ready=read(READY)
    require(ready.get('schema')=='q7-baseline-replay-recovery-source-readiness-v7' and ready.get('sourceFixtureChecksPassed') is True
        and ready.get('engineLaunched') is False, 'Frozen source-only V7 required')
    for b in ready['sourceBindings']+ready['immutableDependencies']:require(binding(b['path'])==b, 'V7 source/evidence changed')
    validate_diagnostic()
    return ready


def pre_admission(a,driver,schema):
    verify_ready()
    require(a.get('baselineReplaySourceReadiness')==binding(READY) and a.get('actualSettingsDiagnostic')==binding(DIAGNOSTIC)
        and a.get('actualSettingsDiagnosticCommandExit')==binding(DIAGNOSTIC_EXIT), 'V7 source and actual successful diagnostic/terminal0 required')
    review=verified(a['baselineReplayIndependentReview'])
    require(review.get('schema')=='q7-baseline-replay-recovery-source-review-v7' and review.get('passed') is True
        and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False, 'Independent V7 source review required')
    require(a.get('settingsDiagnosticV2SourceReadiness')==binding(diag.READY)
        and a.get('settingsDiagnosticV2IndependentReview')==binding(DIAGNOSTIC_REVIEW)
        and a.get('priorV6SettingsFailure')==binding(diag.v1.V6_FAILURE)
        and a.get('priorV1InactiveSolidFailure')==binding(diag.PRIOR_FAILURE)
        and a.get('retainedSuccessfulSerialOwner')==binding(diag.v1.SERIAL_OWNER)
        and a.get('readbackCompatibilityContract')==binding(diag.CONTRACT), 'Exact diagnostic and prior failure/prefix provenance required')
    require(a.get('baselineReplayAndAbsenceCompatibilityOnly') is True and a.get('freshWholeSerialAnd16Qualification') is True,
        'Only procedural baseline compatibility plus wholly fresh qualification admitted')
    return v6.pre_admission(a,driver,schema)


def capture_baseline(o,r,reader):
    """NEW private override: exact verified readback/replay, then original template."""
    require(binding(r.__file__)==binding(diag.r.__file__), 'Unchanged original runner source required')
    pair=o.p['referenceInitialCaseData'];case=next(b for b in pair if b['path'].endswith('.cas.h5'))
    for b in pair:require(binding(b['path'])==b, 'Frozen original T0 changed')
    o.record('actual_V7_read_original_T0_only',o.session.settings.file.read(file_type='case-data',file_name=case['path']))
    expected=copy.deepcopy(o.p['referenceSettings']);require(expected['timeStepS']==.00025, 'Original baseline-capture250us required')
    before=diag.snapshot(o,reader);before_path=o.out/'actual_baseline_before_and_expected_settings.json'
    r.save(before_path,dict(schema='actual-v7-baseline-before-v1',rawBefore=before,expectedSettings=expected,
        sourceProfile=binding(r.PROFILE),originalCaseData=pair,verifiedDiagnostic=binding(DIAGNOSTIC),readbackCompatibilityContract=binding(diag.CONTRACT)))
    r.save(o.out/'actual_baseline_before_raw_leaf_differences.json',diag.leaf_differences(before.get('settings'),expected))
    before_proof=diag.quiescent_original_checks(before);before_proof_path=o.out/'actual_baseline_before_absence_proof.json';r.save(before_proof_path,before_proof)
    require(before['hiddenFlags'] in (dict(zip(r.FLAGS,(False,True))),dict(zip(r.FLAGS,(True,True)))), 'Unexpected hidden pressure mode; no setter permitted')
    differences=diag.leaf_differences(diag.normalized(before['settings'],o.allowedSaveNames),diag.normalized(expected,o.allowedSaveNames))
    diff_path=o.out/'actual_baseline_before_leaf_differences.json';r.save(diff_path,differences)
    diag.check_recorded_differences(differences,read(diag.v1.ALLOWLIST));replay=diag.recorded_replay_function()
    o.record('actual_V7_original_recorded_numerics_replay_about_to_run',dict(source=binding(r.__file__),function='configure_reference',
        selectedStatements=6,fullFunctionCalled=False,geometryConfigureCalled=False,dtChanged=False,originalBefore=binding(before_path),
        leafDifferences=binding(diff_path),solidAbsenceProof=binding(before_proof_path),actualVerifiedDiagnostic=binding(DIAGNOSTIC)))
    try:replay(o)
    finally:
        after=diag.snapshot(o,reader);after_path=o.out/'actual_baseline_after_and_expected_settings.json'
        r.save(after_path,dict(schema='actual-v7-baseline-after-v1',rawAfter=after,expectedSettings=expected,
            rawAfterExactlyEqualsProfileReference=diag.canon(after.get('settings'))==diag.canon(o.p['referenceSettings']),actualTreeCanonicalized=False))
        r.save(o.out/'actual_baseline_after_raw_leaf_differences.json',diag.leaf_differences(after.get('settings'),expected))
    after_proof=diag.quiescent_original_checks(after);after_proof_path=o.out/'actual_baseline_after_absence_proof.json';r.save(after_proof_path,after_proof)
    for key in ('initialDefaults','initialReferenceFrame','cellFluid','operating','referenceValues','cellZoneReadback'):
        require(diag.canon(before[key])==diag.canon(after[key]), 'Baseline replay changed nonnumeric context: '+key)
    require(diag.canon(before_proof)==diag.canon(after_proof), 'Original solid absence changed')
    class RecordingReader:
        @staticmethod
        def actual_settings(session):
            value=reader.actual_settings(session);r.save(o.out/'actual_baseline_settings_used_by_original_strict_gate.json',value);return value
    actual=r.settings_match(o,RecordingReader,.00025)
    require(diag.canon(actual)==diag.canon(after['settings']), 'Saved after differs from original strict gate read')
    require(diag.canon(after['settings'])==diag.canon(o.p['referenceSettings']), 'Raw actual baseline template must exactly equal frozen reference')
    require(diag.canon(r.hidden(o.session))==diag.canon(o.p['referenceHiddenFlags']), 'Original hidden flags required')
    result=dict(schema='actual-original-T0-physical-template-v1',originalCaseData=pair,settings=actual,
        operating=after['operating'],cellFluid=after['cellFluid'],referenceValues=after['referenceValues'],initialDefaults=after['initialDefaults'],
        originalInitialFrame=after['initialReferenceFrame'],flowTimeS=after['flowTimeS'],completedSteps=after['completedSteps'])
    evidence=dict(schema='actual-v7-original-baseline-replay-evidence-v1',source=binding(__file__),sourceReadiness=binding(READY),
        actualVerifiedDiagnostic=binding(DIAGNOSTIC),actualDiagnosticCommandExit=binding(DIAGNOSTIC_EXIT),readbackCompatibilityContract=binding(diag.CONTRACT),
        actualBefore=binding(before_path),actualAfter=binding(after_path),actualBeforeDifferences=binding(diff_path),
        actualBeforeSolidAbsenceProof=binding(before_proof_path),actualAfterSolidAbsenceProof=binding(after_proof_path),
        actualStrictGateSettings=binding(o.out/'actual_baseline_settings_used_by_original_strict_gate.json'),rawAfterExactlyEqualsProfileReference=True,
        originalStrictSettingsGatePassed=True,rawSolidStateInvented=False,allCellFieldUniformityClaimed=False,
        actualClockS=after['flowTimeS'],actualCompletedSteps=after['completedSteps'],fluidStepsExecutedHere=0,meshMotionStepsExecutedHere=0,initializationCallsExecutedHere=0)
    r.save(o.out/'actual_baseline_reference_replay_receipt.json',evidence)
    o.record('actual_original_T0_physical_template',result)
    return result


def private_physical():
    module=types.ModuleType('q7_private_baseline_physical_v7')
    module.__dict__.update(vars(legacy.physical));module.__dict__.update(__name__='q7_private_baseline_physical_v7',capture_baseline=capture_baseline)
    return module


def build_recipe(admission_function,owner_factory):
    # Reuse the exact reviewed V6 constructor, independently stable V7 name.
    constructor=types.FunctionType(v6.build_recipe.__code__,dict(v6.build_recipe.__globals__,PRIVATE_MODULE_NAME=PRIVATE_MODULE_NAME),
        v6.build_recipe.__name__,v6.build_recipe.__defaults__,v6.build_recipe.__closure__)
    recipe=constructor(admission_function,owner_factory)
    recipe.__globals__['physical']=private_physical()
    require(recipe.__code__ is legacy.run.__code__ and recipe.__globals__['__name__']==PRIVATE_MODULE_NAME
        and sys.modules[PRIVATE_MODULE_NAME].__dict__ is recipe.__globals__, 'Exact whole V2 code and stable private V7 identity required')
    return recipe
