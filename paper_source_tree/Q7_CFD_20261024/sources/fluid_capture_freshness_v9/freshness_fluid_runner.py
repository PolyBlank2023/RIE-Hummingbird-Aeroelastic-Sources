"""Fresh16 bounded fluid only, with explicit held-object freshness recovery."""
from pathlib import Path
import argparse,json,types
import fresh_capture as pc
from fresh_capture import binding,require,read,verified
producer8=pc.producer8
original=producer8.original
SCHEMA='authorized-q7-held-file-freshness-fluid-v9'
verify_ready=pc.verify_ready


def inherited_admission():
    # Same existing two procedural AST changes; only new driver/schema identity.
    old=producer8.inherited_admission
    return types.FunctionType(old.__code__,dict(old.__globals__,SCHEMA=SCHEMA,__file__=__file__),old.__name__,old.__defaults__,old.__closure__)()


def admission(a):
    class OldPrepContext:
        def __getattr__(self,name):return getattr(pc.pc8,name)
        def pre_admission(self,value,driver,schema):return pc.pre_admission(value,driver,schema)
    old=producer8.admission
    namespace=dict(old.__globals__,pc=OldPrepContext(),SCHEMA=SCHEMA,__file__=__file__,inherited_admission=inherited_admission)
    # V8 actual preparation/source checks remain EXACT. No V9 mesh preparation
    # is invented, and the four failed fluid steps cannot satisfy this gate.
    return types.FunctionType(old.__code__,namespace,old.__name__,old.__defaults__,old.__closure__)(a)


def closed_held_geometry(path):
    geometry=verified(binding(path));proof=verified(geometry['heldCurrentObjectFreshnessProof'])
    require(proof.get('schema')=='actual-v9-held-current-object-capture-freshness-v1' and proof.get('source')==binding(pc.__file__)
        and proof.get('sourceReadiness')==binding(pc.READY) and proof.get('all32PathsAbsentBeforeUDF') is True
        and proof.get('all64ContemporaryObjectsUnique') is True and proof.get('allFreshObjectsDisjointFromAllCurrentArchives') is True
        and proof.get('allHeldPathHashAndMetadataRechecked') is True,'Actual V9 full held-object freshness proof required')
    request=verified(proof['actualBeforeUDFRequest']);require(request.get('all32RuntimePathsObservedAbsent') is True
        and proof['exactUDFCallReturnedAtNs']>=request['requestedAtNs'],'Actual persisted exact-UDF chronology required')
    archives=proof['archivedHeldObjects'];fresh=proof['freshHeldObjects'];require(len(archives)==len(fresh)==32 and set(archives)==set(fresh),'All32archive/fresh names required')
    akeys={(v['identity']['volumeSerial'],v['identity']['fileIndex']) for v in archives.values()};fkeys={(v['identity']['volumeSerial'],v['identity']['fileIndex']) for v in fresh.values()}
    require(len(akeys)==len(fkeys)==32 and not (akeys&fkeys),'Current held64-object uniqueness/disjointness required')
    for name in archives:
        verified_bytes=archives[name]['bytes'];require(binding(verified_bytes['path'])==verified_bytes,'Preserved archive bytes changed')
        copied=fresh[name]['immutableCopy'];require(binding(copied['path'])==copied and copied['sha256']==fresh[name]['sha256'],'Copied held-fresh bytes changed')
    cleanup=verified(binding(Path(path).parent/'actual_held_file_cleanup.json'))
    require(cleanup.get('openedHandles')==cleanup.get('closedHandles')==64 and cleanup.get('allAcquiredHandlesClosed') is True
        and cleanup.get('closeErrors')==[],'Every actual held file handle must close')
    require(geometry.get('strict1e12PositionGatePassed') is True and geometry.get('completeCurrentRankLocalNodeAndThreadCoverage') is True
        and geometry.get('maximumPositionErrorM')<=1e-12,'Original scientific geometry gate required')
    return dict(actualGeometryComparison=binding(path),actualHeldFreshnessProof=geometry['heldCurrentObjectFreshnessProof'],actualClosedFileHandles=binding(Path(path).parent/'actual_held_file_cleanup.json'))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run',action='store_true');parser.add_argument('--admission',type=Path);args=parser.parse_args()
    pc.verify_ready();r=pc.private_runner();profile=r.planned_profile(100);_,delta=inherited_admission()
    if not args.run:
        print(json.dumps(dict(sourceReady=True,engineLaunched=False,nativeFileHandleOpened=False,serialOrMeshQualificationRepeated=False,boundedAdmissionDeltas=delta)));return
    require(args.admission is not None,'Fresh separately reviewed V9 fluid-only root admission required');a=read(args.admission);prepared,baseline=admission(a)
    r.assert_no_native_overlap();require(not pc.legacy.host_inventory(),'Another engine prevents fluid admission')
    mods={k:r.load('q7v9fluid_'+k,b) for k,b in profile['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    serial_evidence=prepared['serialEvidence'];serial={k:Path(serial_evidence[k]['path']) for k in ('assignment','capture','complete','case','context')};serial['output']=Path(serial_evidence['registrationOutput'])
    template=prepared['actualOriginalPhysicalTemplate'];helpers=pc.encoding_compat.helpers(pc.legacy);runtime=pc.pc8.private_runtime()
    with r.Owner(profile,compiler) as o:
        o.record('actual_V9_held_freshness_fluid_admission',dict(rootAdmission=binding(args.admission),sourceReadiness=binding(pc.READY),
            actualQualifiedV8Preparation=a['postInitializationRoutesPreparationReceipt'],priorV8FluidFreshnessFailure=a['priorV8FluidFreshnessFailure'],
            priorV8FailedFluidOwner=a['priorV8FailedFluidOwner'],priorV8PartialFluidHistory=a['priorV8PartialFluidHistory'],
            failedFourStepsNotAdmitted=True,actualFreshnessDiagnosis=a['actualV8FreshnessDiagnosis'],independentFailureAssessment=a['independentV8FreshnessFailureAssessment'],
            oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],baselineAssessment=baseline,
            originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,oldActualToolExitCode=None,oldActualOwnerExitCode=None,
            oldNormalClosureClaimed=False,oldAttemptIncomplete=True,captureFreshnessPrimitiveChanged=True,numericalMathOrThresholdChanged=False,
            serialOrMeshQualificationRepeated=False,newCompilerOrMesherExecuted=False))
        initial=runtime.restore_T0(o,r,mods,prepared['actualInitializedCaseData'],serial,template,helpers,'fresh_owner_initial16')
        own=runtime.save_T0(o,r,mods,'own_refined_fluid_true_T0');preview=runtime.preview(o,r,mods,initial,'fresh_owner_full_requested_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,helpers,'fresh_owner_post_preview16')
        r.save(o.out/'actual_refined_fluid_start_receipt.json',dict(actualPreview=preview,actualRestoredTrueT0Pair=own,actualFinalFresh64Routes=final['manifest'],
            actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            baselineAssessment=baseline,noClockOnlyReset=True,old378NodeMapperUsed=False,fluidStepsExecuted=0,actualClockS=0,actualCompletedSteps=0,
            heldFreshnessSourceReadiness=binding(pc.READY)))
        pc.execute_fluid_function(r)(o,profile,mods,final);pc.verify_ready();r.source_preflight()
    owner=o.out/'actual_owner_exit.json';original.closed_owner(binding(owner),16)
    proofs=[closed_held_geometry(path) for path in sorted(o.out.glob('*/actual_geometry_comparison.json'))]
    require(len(proofs)==4+2*len(profile['offKnotCaptureSteps']),'Every original restore/preview/fluid capture requires held-object proof')
    target=o.out/'actual_held_freshness_fluid_end_receipt.json'
    result=dict(schema='actual-held-file-freshness-bounded-fluid-result-v9',source=binding(__file__),sourceReadiness=binding(pc.READY),
        underlyingActualFluidReceipt=binding(o.out/'actual_refined_fluid_end_receipt.json'),actualNormalFluentOwnerExit=binding(owner),
        originalV2FluidSource=binding(original.__file__),originalV8SourceReadiness=binding(pc.pc8.READY),actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],
        actualHeldCaptureProofs=proofs,oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
        meshExportRecoveryAudit=a['meshExportRecoveryAudit'],priorV8FluidFreshnessFailure=a['priorV8FluidFreshnessFailure'],priorV8FailedFluidOwner=a['priorV8FailedFluidOwner'],
        priorV8PartialFluidHistory=a['priorV8PartialFluidHistory'],failedFourStepsNotAdmittedAsControl=True,captureFreshnessPrimitiveChanged=True,
        priorReturnedFluidSteps=4,priorContinuityAndStrictMissSteps=[1,2,3,4],
        originalExecuteFluidCodeObjectReused=True,numericalMathOrThresholdChanged=False,serialOrMeshQualificationRepeated=False,newCompilerOrMesherExecuted=False,
        originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,originalPrimeNormalExitZeroClaimed=False,
        oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
        historicalNormalCaptureRuntimeZeroClaimed=False,fullCycleAdmitted=False,physicalAccuracyQualified=False,scientificAssessmentPending=True)
    pc.recovery.save(target,result);print(json.dumps(dict(actualFluidReceipt=binding(target),actualNormalFluentExit=0,originalPrimeExits=[1,3221225786],fullCycleAdmitted=False)))


if __name__=='__main__':main()
