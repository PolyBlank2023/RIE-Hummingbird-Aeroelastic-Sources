"""Zero-step baseline numerical replay with independently proven solid absence."""
from pathlib import Path
from types import FunctionType, SimpleNamespace
import argparse, copy, json, sys
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'baseline_settings_replay_diag_v1'))
import baseline_settings_diagnostic as v1
import cell_zone_compat as compat
from baseline_settings_diagnostic import binding, require, read, verified, canon, normalized, leaf_differences, check_recorded_differences, recorded_replay_function
r = v1.r
READY = HERE/'SOURCE_READY.json'
CONTRACT = HERE/'SDK_SOURCE_CONTRACT.json'
PRIOR_FAILURE = v1.Q/'analysis/actual_zero_step_settings_inactive_solid_failure_20261025.json'
PRIOR_OWNER = v1.Q/'runs/p_86b97a224113/actual_owner_exit.json'
SCHEMA = 'authorized-q7-baseline-settings-replay-diagnostic-v2'


def verify_ready():
    v1.verify_ready(); ready = read(READY)
    require(ready.get('schema')=='q7-baseline-settings-replay-diagnostic-source-readiness-v2'
        and ready.get('sourceFixtureChecksPassed') is True and ready.get('engineLaunched') is False, 'Frozen source-only DiagV2 required')
    for b in ready['sourceBindings']+ready['immutableDependencies']: require(binding(b['path'])==b, 'DiagV2 source/evidence changed')
    return ready


def admission(a):
    verify_ready()
    require(a.get('settingsDiagnosticV2SourceReadiness')==binding(READY)
        and a.get('priorV1InactiveSolidFailure')==binding(PRIOR_FAILURE) and a.get('readbackCompatibilityContract')==binding(CONTRACT)
        and a.get('rootAuthorizedProvenInactiveSolidReadback') is True, 'New source, actual V1 failure, compatibility contract and explicit root scope required')
    review = verified(a['settingsDiagnosticV2IndependentReview'])
    require(review.get('schema')=='q7-baseline-settings-replay-diagnostic-source-review-v2' and review.get('passed') is True
        and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False, 'Independent DiagV2 source review required')
    failure = verified(a['priorV1InactiveSolidFailure']); owner = read(PRIOR_OWNER)
    require(failure.get('schema')=='actual-root-zero-step-settings-inactive-solid-readback-failure-v1'
        and failure.get('actualTerminalResult',{}).get('exit_code')==1 and failure.get('actualOwnerSuccess') is False
        and failure.get('actualRootCommandExitCode')==1 and failure.get('recordedNumericsReplayExecuted') is False
        and failure.get('settingsGateBypassed') is False and failure.get('refinedQualificationClaimed') is False,
        'Prior diagnostic failure must remain failed before replay')
    require(owner.get('success') is False and owner.get('normalNativeClosurePassed') is True and owner.get('actualLauncherExitCode')==0
        and owner.get('ownershipReleased') is True and owner.get('actualRetainedPopenWaitReturned') is True, 'Actual prior failed diagnostic normal closure0 required')
    def route_original_guards(value, driver, schema):
        require(driver==v1.__file__ and schema==v1.SCHEMA, 'Original V1 final admission dispatch changed')
        return v1.v6.pre_admission(value,__file__,SCHEMA)
    # Exact V1 code/defaults/closure: all V1 fields, zero-step and provenance gates
    # are retained. Only its final driver/schema identity selects this new driver.
    namespace = dict(v1.admission.__globals__,v6=SimpleNamespace(pre_admission=route_original_guards))
    inherited = FunctionType(v1.admission.__code__,namespace,v1.admission.__name__,v1.admission.__defaults__,v1.admission.__closure__)
    return inherited(a)


def snapshot(o, reader):
    value = v1.snapshot(o,reader)
    try: value['cellZoneReadback'] = compat.collect(o.session)
    except Exception as error:
        # Preserve unexpected collector failures too, before any validation/set.
        value['cellZoneReadback'] = dict(schema='actual-public-cell-zone-readback-v1',queryErrors={
            'collector':dict(type=type(error).__name__,message=str(error))})
    return value


def quiescent_original_checks(value):
    require(value.get('queryErrors')=={'cellSolid':compat.INACTIVE_ERROR} and 'cellSolid' not in value,
        'Only exact preserved inactive solid getter error may use independent absence proof')
    proof = compat.prove_absence(value['cellZoneReadback'],value.get('cellFluid'),value['queryErrors']['cellSolid'])
    require(type(value['completedSteps']) is int and value['completedSteps']==0 and abs(value['flowTimeS'])<1e-14
        and value['iterating'] is False, 'Actual idle original T0 required')
    for key in ('pressure','x-velocity','y-velocity','z-velocity'):
        require(key in value['initialDefaults'] and float(value['initialDefaults'][key])==0., 'Original quiescent initialization default differs')
    require(value['initialReferenceFrame']=='absolute', 'Original absolute initialization frame required')
    return proof


class DiagnosticOwner(v1.DiagnosticOwner):
    def __init__(self,p,compiler):
        super().__init__(p,compiler)
        self.state.update(schema='actual-q7-zero-step-baseline-settings-diagnostic-owner-v2',provenInactiveSolidReadback=True)


def run(a,path):
    admission(a); profile = r.planned_profile(100)
    reader = r.load('baseline_diagnostic_v2_exact_settings_reader',profile['unchangedSourceDependencies']['settingsReader'])
    guard = r.load('baseline_diagnostic_v2_exact_compiler_guard',profile['unchangedSourceDependencies']['compilerGuard'])
    compiler = guard.closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    pair = profile['referenceInitialCaseData']; case = next(b for b in pair if b['path'].endswith('.cas.h5'))
    expected = copy.deepcopy(profile['referenceSettings']); expected['timeStepS'] = .00025
    with DiagnosticOwner(profile,compiler) as o:
        o.record('actual_zero_step_settings_diagnostic_admission',dict(rootAdmission=binding(path),sourceReadiness=binding(READY),
            priorV6SettingsFailure=a['priorV6SettingsFailure'],retainedSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],
            priorV1InactiveSolidFailure=a['priorV1InactiveSolidFailure'],readbackCompatibilityContract=binding(CONTRACT),
            oldHistoricalOutcomeUnknown=True,meshOrFluidQualificationClaimed=False))
        for b in pair: require(binding(b['path'])==b, 'Exact original T0 case/data changed')
        o.record('actual_read_original_T0_only',o.session.settings.file.read(file_type='case-data',file_name=case['path']))
        before = snapshot(o,reader); before_path = o.out/'actual_before_and_expected_settings.json'
        r.save(before_path,dict(schema='actual-zero-step-baseline-settings-before-v2',rawBefore=before,expectedSettings=expected,
            sourceProfile=binding(r.PROFILE),originalCaseData=pair,readbackCompatibilityContract=binding(CONTRACT),
            fieldScope='Original hashes,clock,initialization defaults/frame; no all-cell uniformity claim'))
        r.save(o.out/'actual_before_raw_leaf_differences.json',leaf_differences(before.get('settings'),expected))
        before_proof = quiescent_original_checks(before); before_proof_path = o.out/'actual_before_cell_zone_absence_proof.json'
        r.save(before_proof_path,before_proof)
        require(before['hiddenFlags'] in (dict(zip(r.FLAGS,(False,True))),dict(zip(r.FLAGS,(True,True)))), 'Unexpected hidden pressure mode; no write permitted')
        differences = leaf_differences(normalized(before['settings'],o.allowedSaveNames),normalized(expected,o.allowedSaveNames))
        difference_path = o.out/'actual_before_leaf_differences.json'; r.save(difference_path,differences)
        check_recorded_differences(differences,read(v1.ALLOWLIST)); replay = recorded_replay_function()
        o.record('actual_original_recorded_numerics_replay_about_to_run',dict(source=binding(r.__file__),function='configure_reference',
            selectedStatements=6,fullFunctionCalled=False,geometryConfigureCalled=False,dtChanged=False,
            originalBefore=binding(before_path),leafDifferences=binding(difference_path),solidAbsenceProof=binding(before_proof_path)))
        try: replay(o)
        finally:
            after = snapshot(o,reader); after_path = o.out/'actual_after_and_expected_settings.json'
            r.save(after_path,dict(schema='actual-zero-step-baseline-settings-after-v2',rawAfter=after,expectedSettings=expected,
                rawAfterExactlyEqualsProfileReference=canon(after.get('settings'))==canon(profile['referenceSettings']),actualTreeCanonicalized=False))
            r.save(o.out/'actual_after_raw_leaf_differences.json',leaf_differences(after.get('settings'),expected))
        after_proof = quiescent_original_checks(after); after_proof_path = o.out/'actual_after_cell_zone_absence_proof.json'; r.save(after_proof_path,after_proof)
        for key in ('initialDefaults','initialReferenceFrame','cellFluid','operating','referenceValues','cellZoneReadback'):
            require(canon(before[key])==canon(after[key]), 'Replay changed non-numeric original context: '+key)
        require(canon(before_proof)==canon(after_proof), 'Proven original solid absence changed during numeric replay')
        class RecordingReader:
            @staticmethod
            def actual_settings(session):
                value = reader.actual_settings(session); r.save(o.out/'actual_settings_used_by_original_strict_gate.json',value); return value
        actual = r.settings_match(o,RecordingReader,.00025)
        require(canon(actual)==canon(after['settings']), 'Settings changed between saved after snapshot and original gate')
        require(canon(r.hidden(o.session))==canon(profile['referenceHiddenFlags']), 'Original frozen hidden flags required')
        result = dict(schema='actual-zero-step-baseline-settings-replay-body-v2',passedOriginalStrictSettingsGate=True,
            originalCaseData=pair,actualBefore=binding(before_path),actualBeforeDifferences=binding(difference_path),actualAfter=binding(after_path),
            actualBeforeSolidAbsenceProof=binding(before_proof_path),actualAfterSolidAbsenceProof=binding(after_proof_path),
            readbackCompatibilityContract=binding(CONTRACT),rawInactiveSolidErrorPreserved=True,rawSolidStateInvented=False,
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
    r.save(target,dict(schema='actual-baseline-settings-readback-replay-diagnostic-v2',source=binding(__file__),sourceReadiness=binding(READY),
        rootAdmission=binding(path),actualDiagnosticBody=binding(o.out/'actual_zero_step_settings_replay_body.json'),actualNormalOwnerExit=binding(owner),
        priorV6SettingsFailure=a['priorV6SettingsFailure'],retainedSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],
        priorV1InactiveSolidFailure=a['priorV1InactiveSolidFailure'],readbackCompatibilityContract=binding(CONTRACT),
        diagnosticPassed=True,meshQualificationEstablished=False,fluidExecuted=False,physicalAccuracyQualified=False,oldOutcomeUnknown=True))
    print(json.dumps(dict(actualSettingsDiagnostic=binding(target),actualNormalFluentExit=0,meshQualificationEstablished=False,fluidExecuted=False)))


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--diagnose',action='store_true'); parser.add_argument('--admission',type=Path); args=parser.parse_args()
    verify_ready()
    if not args.diagnose:
        print(json.dumps(dict(sourceReady=True,engineLaunched=False,settingsRead=False,settingsChanged=False,zoneInventoryQueried=False))); return
    require(args.admission is not None, 'Fresh separately reviewed zero-step DiagV2 root admission required')
    run(read(args.admission),args.admission)


if __name__=='__main__': main()
