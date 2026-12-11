"""Fresh whole serial/16 mesh qualification with verified baseline compatibility."""
from pathlib import Path
import argparse,json
import routes_recovery as pc
from routes_recovery import recovery,legacy,encoding_compat,binding,require
import refined_fluid_runner as original
SCHEMA='authorized-q7-post-initialization-routes-registration-v8'
verify_ready=pc.verify_ready


def admission(a):
    m,_=pc.pre_admission(a,__file__,SCHEMA)
    require(a.get('rootAuthorizedMeshOnly') is True and a.get('rootAuthorizedFluidPilot') is not True
        and a.get('processorCounts')==[1,16] and all(type(rank) is int for rank in a['processorCounts'])
        and type(a.get('steps')) is int and a['steps']==100
        and a.get('dtS')==.0001 and a.get('maxInnerIterations')==600, 'Only fresh whole serial+16/100-step mesh qualification admitted')
    return m


def run(a,path):
    owners=[];_,absence=pc.pre_admission(a,__file__,SCHEMA)
    def owner_factory(r):
        Base=legacy.owner_class(r)
        class FreshOwner(Base):
            def __init__(self,p,compiler,rank):super().__init__(p,compiler,rank);owners.append(self)
            def __enter__(self):
                value=super().__enter__()
                self.record('actual_V8_whole_fresh_qualification_admission',dict(rootAdmission=binding(path),sourceReadiness=binding(pc.READY),
                    actualVerifiedSettingsDiagnostic=a['actualSettingsDiagnostic'],actualDiagnosticCommandExit=a['actualSettingsDiagnosticCommandExit'],
                    priorV6SettingsFailure=a['priorV6SettingsFailure'],priorV1InactiveSolidFailure=a['priorV1InactiveSolidFailure'],
                    retainedEarlierSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],earlierSerialEvidenceReused=False,
                    originalPrimeReceipt=a['primeReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
                    originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,normalPrimeExitZeroClaimed=False,
                    currentPrimeAbsence=absence,oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
                    priorV5NamespaceFailure=a['priorV5NamespaceFailure'],baselineReplayAndAbsenceCompatibilityOnly=True,
                    oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
                    captureCandidate=binding(pc.CANDIDATE),serialCaptureCompileExecutedNow=False,historicalNormalCaptureRuntimeZeroClaimed=False))
                return value
        return FreshOwner
    encoding_compat.install();run_recipe=pc.build_recipe(admission,owner_factory);run_recipe(a)
    require(len(owners)==2 and [o.rank for o in owners]==[1,16], 'Actual wholly fresh serial then16 ownership required')
    closed=[]
    for o in owners:
        witness=o.out/'actual_owner_exit.json';original.closed_owner(binding(witness),o.rank);closed.append(binding(witness))
    serial=owners[0];copyproof=serial.out/'actual_precompiled_capture_copy.json';reuse=pc.verified(binding(copyproof))
    require(reuse.get('actualCompilerExecutedNow') is False and reuse.get('oldGeometryOrMappingCopied') is False, 'No new compiler or old geometry/map reuse')
    raw=owners[1].out/'actual_refined_preparation_receipt.json';value=pc.verified(binding(raw))
    require(value['actualPrimeReceipt']==a['primeReceipt'] and value['actualSerialOwner']==closed[0]
        and value.get('source')==binding(legacy.__file__) and value.get('sourceReadiness')==binding(recovery.V2/'SOURCE_READY.json'), 'Exact whole V2 recipe/source/new serial linkage required')
    baseline=owners[1].out/'actual_baseline_reference_replay_receipt.json';actual_baseline=pc.verified(binding(baseline))
    require(actual_baseline.get('source')==binding(pc.v7.__file__) and actual_baseline.get('sourceReadiness')==binding(pc.v7.READY)
        and actual_baseline.get('actualVerifiedDiagnostic')==a['actualSettingsDiagnostic']
        and actual_baseline.get('originalStrictSettingsGatePassed') is True and actual_baseline.get('rawAfterExactlyEqualsProfileReference') is True
        and actual_baseline.get('rawSolidStateInvented') is False, 'Actual new private baseline adapter gates missing')
    post_saves=[]
    for name,registration,pair in (('own_quiescent_refined100us_T0',value['actualInitialRegistration'],value['actualPrePreviewInitializedCaseData']),
            ('prepared_refined100us_T0',value['actualFinalRegistration'],value['actualInitializedCaseData'])):
        receipt=binding(owners[1].out/(name+'_actual_post_save_routes_receipt.json'))
        pc.check_post_save_receipt(receipt,registration,pair);post_saves.append(receipt)
    result=dict(schema='actual-post-initialization-routes-independent-Fluent-preparation-v8',source=binding(__file__),sourceReadiness=binding(pc.READY),
        originalV2Readiness=binding(recovery.V2/'SOURCE_READY.json'),originalV3Readiness=binding(recovery.READY),exactReusedRecipeSource=binding(legacy.__file__),
        originalV6Readiness=binding(pc.v6.READY),rootAdmission=binding(path),oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
        meshExportRecoveryAudit=a['meshExportRecoveryAudit'],priorV5NamespaceFailure=a['priorV5NamespaceFailure'],
        priorV6SettingsFailure=a['priorV6SettingsFailure'],priorV1InactiveSolidFailure=a['priorV1InactiveSolidFailure'],
        retainedEarlierSuccessfulSerialOwner=a['retainedSuccessfulSerialOwner'],earlierSerialEvidenceReused=False,
        actualVerifiedSettingsDiagnostic=a['actualSettingsDiagnostic'],actualDiagnosticCommandExit=a['actualSettingsDiagnosticCommandExit'],
        readbackCompatibilityContract=a['readbackCompatibilityContract'],actualPrivateBaselineReplay=binding(baseline),
        originalV7Readiness=binding(pc.v7.READY),priorV7MembershipFailure=a['priorV7MembershipFailure'],priorV7SerialOwner=a['priorV7SerialOwner'],
        priorV7ParallelOwner=a['priorV7ParallelOwner'],actualV7MembershipDiagnosis=a['actualV7MembershipDiagnosis'],
        independentV7MembershipFailureAssessment=a['independentV7MembershipFailureAssessment'],actualPostSaveRouteProofs=post_saves,
        V7BaselineCaptureFunctionReused=True,originalRuntimePreviewFunctionUnchanged=True,originalRuntimeRestoreFunctionObjectInvoked=True,
        privateRuntimeOverrideNames=['register16','restore_T0','save_T0'],postSaveRoutesRefreshedAndProved=True,
        baselineReplayAndAbsenceCompatibilityOnly=True,exactWholeV2RecipeReused=True,otherPhysicalFunctionsAndOriginalRuntimeBodiesUnchanged=True,
        oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
        originalPrimeReceipt=a['primeReceipt'],originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,originalPrimeNormalExitZeroClaimed=False,
        actualSerialOwnerExit=closed[0],actualParallelOwnerExit=closed[1],actualV2RecipePreparation=binding(raw),actualSerialCaptureReuse=binding(copyproof),
        serialCaptureCompiledNow=False,historicalNormalCaptureRuntimeZeroClaimed=False,historicalIntentionalCaptureEngineExitCode=1,
        actualNewGeometryCapturedAndRegistered=True,actualPreview=value['actualPreview'],actualFinalRegistration=value['actualFinalRegistration'],
        actualInitializedCaseData=value['actualInitializedCaseData'],independentFluentImportQualityMaterialAndMotionGatesPassed=True,
        fluidStepsExecuted=0,CFDAllowed=False,proceduralRecoveryIsNotScientificPass=True,geometryOrThresholdChanged=False,
        explicitMissingCodecAliasSource=binding(encoding_compat.__file__))
    target=owners[1].out/'actual_post_initialization_routes_preparation_receipt.json';recovery.save(target,result)
    print(json.dumps(dict(postInitializationRoutesPreparation=binding(target),actualNewNormalFluentExits=[0,0],originalPrimeExits=[1,3221225786],historicalCaptureEngineExit=1,CFDAllowed=False)))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare',action='store_true');parser.add_argument('--admission',type=Path);args=parser.parse_args()
    verify_ready()
    if not args.prepare:print(json.dumps(dict(sourceReady=True,engineLaunched=False,source=binding(__file__),compileExecuted=False)));return
    require(args.admission is not None, 'Fresh separately reviewed V8 mesh-only admission required');run(pc.read(args.admission),args.admission)


if __name__=='__main__':main()
