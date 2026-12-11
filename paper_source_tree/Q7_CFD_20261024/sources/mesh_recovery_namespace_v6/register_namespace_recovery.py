"""Fresh refined serial/16 qualification using closed compiler-qualified bytes.

Dry by default. No compile, interruption, old geometry/map copy or fluid call.
V2's exact recipe is reused privately; only serial compilation becomes a copy.
"""
from pathlib import Path
import argparse,json
import namespace_recovery as pc
from namespace_recovery import recovery,legacy,encoding_compat,binding,require

def admission(a):
    m,_=pc.pre_admission(a,__file__,'authorized-q7-namespace-recovery-registration-v6')
    require(a.get('rootAuthorizedMeshOnly') is True and a.get('steps')==100 and a.get('dtS')==.0001,'Only fresh100-step mesh-only qualification admitted')
    return m

def run(a,path):
    owners=[];m,absence=pc.pre_admission(a,__file__,'authorized-q7-namespace-recovery-registration-v6')
    def owner_factory(r):
        Base=legacy.owner_class(r)
        class PrecompiledOwner(Base):
            def __init__(self,p,compiler,rank):super().__init__(p,compiler,rank);owners.append(self)
            def __enter__(self):
                value=super().__enter__()
                self.record('actual_V6_private_namespace_capture_recovery_admission',dict(rootAdmission=binding(path),sourceReadiness=binding(pc.READY),
                    originalPrimeReceipt=a['primeReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
                    originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,normalPrimeExitZeroClaimed=False,
                    currentPrimeAbsence=absence,oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
                    priorV5NamespaceFailure=a['priorV5NamespaceFailure'],originalV5Readiness=binding(pc.v5.READY),namespaceOnlyProceduralRepair=True,
                    oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
                    captureCandidate=binding(pc.CANDIDATE),serialCaptureCompileExecutedNow=False,historicalNormalCaptureRuntimeZeroClaimed=False))
                return value
        return PrecompiledOwner
    encoding_compat.install()
    run_recipe=pc.build_recipe(admission,owner_factory)
    run_recipe(a)
    require(len(owners)==2 and [o.rank for o in owners]==[1,16],'Actual fresh serial then16-rank ownership required')
    closed=[]
    for o in owners:
        witness=o.out/'actual_owner_exit.json';value=recovery.read(witness)
        require(value.get('normalNativeClosurePassed') is True and value.get('success') is True and value.get('actualLauncherExitCode')==0 and
                value.get('actualRetainedPopenWaitReturned') is True and value.get('ownershipReleased') is True and
                value.get('allFreshHostSolversConfirmedAbsent') is True,'New actual successful normal Fluent0 remains mandatory')
        closed.append(binding(witness))
    serial=owners[0];copyproof=serial.out/'actual_precompiled_capture_copy.json';copyvalue=pc.verified(binding(copyproof))
    require(copyvalue.get('actualCompilerExecutedNow') is False and copyvalue.get('oldGeometryOrMappingCopied') is False,'Do not relabel old compile or geometry')
    raw=owners[-1].out/'actual_refined_preparation_receipt.json';value=recovery.read(raw)
    require(value['actualPrimeReceipt']==a['primeReceipt'] and value['actualSerialOwner']==closed[0],'Actual V2 recipe/serial provenance differs')
    result=dict(schema='actual-namespace-recovery-independent-Fluent-preparation-v6',source=binding(__file__),sourceReadiness=binding(pc.READY),
        originalV2Readiness=binding(recovery.V2/'SOURCE_READY.json'),originalV3Readiness=binding(recovery.READY),exactReusedRecipeSource=binding(legacy.__file__),
        rootAdmission=binding(path),oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
        priorV5NamespaceFailure=a['priorV5NamespaceFailure'],originalV5Readiness=binding(pc.v5.READY),namespaceOnlyProceduralRepair=True,
        oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
        originalPrimeReceipt=a['primeReceipt'],originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,originalPrimeNormalExitZeroClaimed=False,
        actualSerialOwnerExit=closed[0],actualParallelOwnerExit=closed[1],actualV2RecipePreparation=binding(raw),actualSerialCaptureReuse=binding(copyproof),
        serialCaptureCompiledNow=False,historicalNormalCaptureRuntimeZeroClaimed=False,historicalIntentionalCaptureEngineExitCode=1,
        actualNewGeometryCapturedAndRegistered=True,actualPreview=value['actualPreview'],actualFinalRegistration=value['actualFinalRegistration'],
        actualInitializedCaseData=value['actualInitializedCaseData'],independentFluentImportQualityMaterialAndMotionGatesPassed=True,
        fluidStepsExecuted=0,CFDAllowed=False,proceduralRecoveryIsNotScientificPass=True,geometryOrThresholdChanged=False,
        explicitMissingCodecAliasSource=binding(encoding_compat.__file__))
    target=owners[-1].out/'actual_namespace_recovery_preparation_receipt.json';recovery.save(target,result)
    print(json.dumps(dict(namespaceRecoveryPreparation=binding(target),actualNewNormalFluentExits=[0,0],originalPrimeExits=[1,3221225786],historicalCaptureEngineExit=1,CFDAllowed=False)))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--admission',type=Path);a=p.parse_args()
    pc.verify_ready()
    if not a.prepare:print(json.dumps(dict(sourceReady=True,engineLaunched=False,source=binding(__file__),compileExecuted=False)));return
    require(a.admission is not None,'Fresh root V6 admission required');run(pc.read(a.admission),a.admission)
if __name__=='__main__':main()
