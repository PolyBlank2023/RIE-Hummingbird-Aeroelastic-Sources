"""Bounded fluid only; optional native wall-field acquisition explicitly omitted."""
from pathlib import Path
import argparse,json,types
import wall_diagnostic_isolation as pc
from wall_diagnostic_isolation import binding,require,read,verified
producer9=pc.producer9
original=pc.original
SCHEMA='authorized-q7-wall-diagnostic-isolated-fluid-v10'
verify_ready=pc.verify_ready
closed_held_geometry=producer9.closed_held_geometry


def inherited_admission():
    old=producer9.inherited_admission
    return types.FunctionType(old.__code__,dict(old.__globals__,SCHEMA=SCHEMA,__file__=__file__),old.__name__,old.__defaults__,old.__closure__)()


def admission(a):
    class CaptureContext:
        def __getattr__(self,name):return getattr(pc.capture9,name)
        def pre_admission(self,value,driver,schema):return pc.pre_admission(value,driver,schema)
    old=producer9.admission
    namespace=dict(old.__globals__,pc=CaptureContext(),SCHEMA=SCHEMA,__file__=__file__,inherited_admission=inherited_admission)
    return types.FunctionType(old.__code__,namespace,old.__name__,old.__defaults__,old.__closure__)(a)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run',action='store_true');parser.add_argument('--admission',type=Path);args=parser.parse_args()
    pc.verify_ready();r=pc.private_runner();profile=r.planned_profile(100);_,delta=inherited_admission()
    if not args.run:
        print(json.dumps(dict(sourceReady=True,engineLaunched=False,nativeFileHandleOpened=False,optionalScalarAPICalled=False,
            serialOrMeshQualificationRepeated=False,privateExecuteFluidGlobalSubstitutions=pc.PRIVATE_GLOBAL_SUBSTITUTIONS,boundedAdmissionDeltas=delta)));return
    require(args.admission is not None,'Fresh independently reviewed V10 fluid-only root admission required');a=read(args.admission);prepared,baseline=admission(a)
    r.assert_no_native_overlap();require(not pc.legacy.host_inventory(),'Another engine prevents fluid admission')
    mods={k:r.load('q7v10fluid_'+k,b) for k,b in profile['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    serial_evidence=prepared['serialEvidence'];serial={k:Path(serial_evidence[k]['path'])for k in ('assignment','capture','complete','case','context')};serial['output']=Path(serial_evidence['registrationOutput'])
    template=prepared['actualOriginalPhysicalTemplate'];helpers=pc.encoding_compat.helpers(pc.legacy);runtime=pc.pc8.private_runtime()
    with r.Owner(profile,compiler) as o:
        o.record('actual_V10_wall_diagnostic_isolation_fluid_admission',dict(rootAdmission=binding(args.admission),sourceReadiness=binding(pc.READY),
            heldFreshnessSourceReadiness=binding(pc.capture9.READY),actualQualifiedV8Preparation=a['postInitializationRoutesPreparationReceipt'],
            priorActualV9ReferenceFailure=a['priorActualV9ReferenceFailure'],priorV9FailedFluidOwner=a['priorV9FailedFluidOwner'],
            priorV9PartialFluidHistory=a['priorV9PartialFluidHistory'],independentV9ReferenceFailureAssessment=a['independentV9ReferenceFailureAssessment'],
            independentV9CheckpointReferenceSourceTrace=a['independentV9CheckpointReferenceSourceTrace'],
            priorV8FluidFreshnessFailure=a['priorV8FluidFreshnessFailure'],priorV8FailedFluidOwner=a['priorV8FailedFluidOwner'],priorV8PartialFluidHistory=a['priorV8PartialFluidHistory'],
            optionalNativeWallDiagnosticsOmitted=True,nativeWallOrYplusResultsProduced=False,privateExecuteFluidGlobalSubstitutions=pc.PRIVATE_GLOBAL_SUBSTITUTIONS,
            wallScalarGettersCauseProven=False,actualFailedReferenceLeafKnown=False,referenceValuesResetOrExcluded=False,
            oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],baselineAssessment=baseline,
            originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,oldActualToolExitCode=None,oldActualOwnerExitCode=None,
            oldNormalClosureClaimed=False,oldAttemptIncomplete=True,serialOrMeshQualificationRepeated=False,newCompilerOrMesherExecuted=False))
        initial=runtime.restore_T0(o,r,mods,prepared['actualInitializedCaseData'],serial,template,helpers,'fresh_owner_initial16')
        own=runtime.save_T0(o,r,mods,'own_refined_fluid_true_T0');preview=runtime.preview(o,r,mods,initial,'fresh_owner_full_requested_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,helpers,'fresh_owner_post_preview16')
        r.save(o.out/'actual_refined_fluid_start_receipt.json',dict(actualPreview=preview,actualRestoredTrueT0Pair=own,actualFinalFresh64Routes=final['manifest'],
            actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],baselineAssessment=baseline,
            noClockOnlyReset=True,old378NodeMapperUsed=False,fluidStepsExecuted=0,actualClockS=0,actualCompletedSteps=0,
            heldFreshnessSourceReadiness=binding(pc.capture9.READY),wallIsolationSourceReadiness=binding(pc.READY),optionalNativeWallDiagnosticsOmitted=True))
        execute=pc.execute_fluid_function(r,o,mods['settingsReader'],profile);execute(o,profile,mods,final)
        snapshots=execute._v10_evidence.finish();omissions=[x['receipt']for x in execute._v10_evidence.omissions]
        pc.verify_ready();r.source_preflight()
    owner=o.out/'actual_owner_exit.json';original.closed_owner(binding(owner),16)
    proofs=[closed_held_geometry(path)for path in sorted(o.out.glob('*/actual_geometry_comparison.json'))]
    require(len(proofs)==4+2*len(profile['offKnotCaptureSteps']),'Every original restored/preview/fluid capture requires exact V9 held proof')
    target=o.out/'actual_wall_diagnostic_isolated_fluid_end_receipt.json'
    result=dict(schema='actual-wall-diagnostic-isolated-bounded-fluid-result-v10',source=binding(__file__),sourceReadiness=binding(pc.READY),
        heldFreshnessSourceReadiness=binding(pc.capture9.READY),originalV8SourceReadiness=binding(pc.pc8.READY),
        underlyingActualFluidReceipt=binding(o.out/'actual_refined_fluid_end_receipt.json'),actualNormalFluentOwnerExit=binding(owner),originalV2FluidSource=binding(original.__file__),
        actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],actualHeldCaptureProofs=proofs,actualReferenceSnapshotSummary=snapshots,
        actualOmittedWallDiagnosticReceipts=omissions,omittedWallDiagnosticCheckpointSteps=profile['checkpointSteps'],
        originalExecuteFluidCodeObjectReused=True,originalReferenceGuardBodyAndComparisonExecuted=True,privateExecuteFluidGlobalSubstitutions=pc.PRIVATE_GLOBAL_SUBSTITUTIONS,
        optionalNativeWallDiagnosticsOmitted=True,nativeWallOrYplusResultsProduced=False,omittedDiagnosticChangesOnlyDataAcquisition=True,
        referenceValuesResetOrExcluded=False,wallScalarGettersCauseProven=False,actualFailedReferenceLeafKnown=False,numericalMathOrThresholdChanged=False,
        priorActualV9ReferenceFailure=a['priorActualV9ReferenceFailure'],priorV9FailedFluidOwner=a['priorV9FailedFluidOwner'],priorV9PartialFluidHistory=a['priorV9PartialFluidHistory'],
        independentV9ReferenceFailureAssessment=a['independentV9ReferenceFailureAssessment'],independentV9CheckpointReferenceSourceTrace=a['independentV9CheckpointReferenceSourceTrace'],
        priorTwentyReturnedFluidSteps=20,priorTwentyStrictMissSteps=list(range(1,21)),failedTwentyStepsNotAdmittedAsControl=True,
        priorV8FluidFreshnessFailure=a['priorV8FluidFreshnessFailure'],priorV8FailedFluidOwner=a['priorV8FailedFluidOwner'],priorV8PartialFluidHistory=a['priorV8PartialFluidHistory'],
        priorReturnedFluidSteps=4,priorContinuityAndStrictMissSteps=[1,2,3,4],failedFourStepsNotAdmittedAsControl=True,
        oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
        serialOrMeshQualificationRepeated=False,newCompilerOrMesherExecuted=False,originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,
        originalPrimeNormalExitZeroClaimed=False,oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
        historicalNormalCaptureRuntimeZeroClaimed=False,fullCycleAdmitted=False,physicalAccuracyQualified=False,scientificAssessmentPending=True)
    pc.recovery.save(target,result);print(json.dumps(dict(actualFluidReceipt=binding(target),actualNormalFluentExit=0,originalPrimeExits=[1,3221225786],fullCycleAdmitted=False)))


if __name__=='__main__':main()
