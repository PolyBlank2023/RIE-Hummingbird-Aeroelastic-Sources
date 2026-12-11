"""Future bounded fluid after actual V8 whole serial+16 qualification closure."""
from pathlib import Path
import argparse,ast,copy,json
import routes_recovery as pc
from routes_recovery import recovery,legacy,encoding_compat,binding,require
import refined_fluid_runner as original
runtime=pc.private_runtime()
import runner as r
SCHEMA='authorized-q7-post-initialization-routes-fluid-v8'


def inherited_admission():
    tree=ast.parse(Path(original.__file__).read_text());node=copy.deepcopy(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='admission'))
    changes={'schema':0,'prime':0}
    class Transform(ast.NodeTransformer):
        def visit_Constant(self,n):
            if n.value=='authorized-q7-refined-fluid-startup-diagnostic-v2':
                changes['schema']+=1;return ast.copy_location(ast.Constant(value=SCHEMA),n)
            return n
        def visit_Expr(self,n):
            if isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='require' and len(n.value.args)==2 and isinstance(n.value.args[1],ast.Constant) and n.value.args[1].value=='Actual normal retained Prime exit0 required':
                changes['prime']+=1;return ast.copy_location(ast.parse("recovery.check_recovery(a['meshExportRecoveryAudit'],p['actualPrimeReceipt'],live=False)").body[0],n)
            return self.generic_visit(n)
    node=Transform().visit(node);require(changes=={'schema':1,'prime':1}, 'Only existing procedural Prime gate/schema may differ')
    namespace=dict(original.admission.__globals__,recovery=recovery,__file__=__file__)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(__file__),'exec'),namespace)
    return namespace['admission'],changes


def admission(a):
    encoding_compat.install();pc.pre_admission(a,__file__,SCHEMA)
    wrapper=pc.verified(a['postInitializationRoutesPreparationReceipt'])
    require(wrapper.get('schema')=='actual-post-initialization-routes-independent-Fluent-preparation-v8'
        and wrapper.get('sourceReadiness')==binding(pc.READY) and wrapper.get('source')==binding(pc.HERE/'register_routes_recovery.py'), 'Actual V8 preparation/source required')
    require(wrapper.get('actualV2RecipePreparation')==a['preparationReceipt'] and wrapper.get('actualParallelOwnerExit')==a['preparationOwnerExit'], 'V8 exact V2 preparation/owner chain differs')
    require(wrapper.get('meshExportRecoveryAudit')==a['meshExportRecoveryAudit'] and wrapper.get('originalPrimeReceipt')==a['primeReceipt']
        and wrapper.get('oldExecutionLossProof')==a['oldExecutionLossProof'], 'Different recovered mesh/loss provenance')
    require(wrapper.get('serialCaptureCompiledNow') is False and wrapper.get('historicalNormalCaptureRuntimeZeroClaimed') is False
        and wrapper.get('actualNewGeometryCapturedAndRegistered') is True and wrapper.get('earlierSerialEvidenceReused') is False
        and wrapper.get('exactWholeV2RecipeReused') is True and wrapper.get('otherPhysicalFunctionsAndOriginalRuntimeBodiesUnchanged') is True, 'Wholly fresh qualification/capture reuse provenance required')
    require(wrapper.get('independentFluentImportQualityMaterialAndMotionGatesPassed') is True and wrapper.get('fluidStepsExecuted')==0
        and wrapper.get('CFDAllowed') is False, 'Actual independent mesh gates missing')
    require(wrapper.get('originalPrimeParentExitCode')==1 and wrapper.get('originalPrimeServerExitCode')==3221225786
        and wrapper.get('originalPrimeNormalExitZeroClaimed') is False, 'Original Prime failure concealed')
    for wrapper_key,admission_key in (('priorV5NamespaceFailure','priorV5NamespaceFailure'),('priorV6SettingsFailure','priorV6SettingsFailure'),
            ('priorV1InactiveSolidFailure','priorV1InactiveSolidFailure'),('actualVerifiedSettingsDiagnostic','actualSettingsDiagnostic'),
            ('actualDiagnosticCommandExit','actualSettingsDiagnosticCommandExit'),('readbackCompatibilityContract','readbackCompatibilityContract'),
            ('retainedEarlierSuccessfulSerialOwner','retainedSuccessfulSerialOwner')):
        require(wrapper.get(wrapper_key)==a[admission_key], 'V8 diagnostic/prior outcome provenance differs: '+wrapper_key)
    replay=pc.verified(wrapper['actualPrivateBaselineReplay'])
    require(replay.get('source')==binding(pc.v7.__file__) and replay.get('sourceReadiness')==binding(pc.v7.READY)
        and replay.get('actualVerifiedDiagnostic')==a['actualSettingsDiagnostic'] and replay.get('originalStrictSettingsGatePassed') is True
        and replay.get('rawAfterExactlyEqualsProfileReference') is True and replay.get('rawSolidStateInvented') is False, 'Actual V8 private baseline replay required')
    for key in ('priorV7MembershipFailure','priorV7SerialOwner','priorV7ParallelOwner','actualV7MembershipDiagnosis','independentV7MembershipFailureAssessment'):
        require(wrapper.get(key)==a[key], 'Exact V7 failure/assessment provenance required: '+key)
    require(wrapper.get('privateRuntimeOverrideNames')==['register16','restore_T0','save_T0']
        and wrapper.get('postSaveRoutesRefreshedAndProved') is True and wrapper.get('V7BaselineCaptureFunctionReused') is True
        and wrapper.get('originalRuntimePreviewFunctionUnchanged') is True and wrapper.get('originalRuntimeRestoreFunctionObjectInvoked') is True,
        'Explicit private runtime seam and original scientific function provenance required')
    underlying=pc.verified(a['preparationReceipt']);proofs=wrapper['actualPostSaveRouteProofs'];require(len(proofs)==2, 'Both pre-preview/final-save fresh route proofs required')
    pc.check_post_save_receipt(proofs[0],underlying['actualInitialRegistration'],underlying['actualPrePreviewInitializedCaseData'])
    pc.check_post_save_receipt(proofs[1],underlying['actualFinalRegistration'],underlying['actualInitializedCaseData'])
    reuse=pc.verified(wrapper['actualSerialCaptureReuse'])
    require(reuse.get('candidate')==binding(pc.CANDIDATE) and reuse.get('sourceReadiness')==binding(pc.v4.READY)
        and reuse.get('actualCompilerExecutedNow') is False, 'Actual serial capture reuse proof required')
    for pair in reuse['copies']:
        require(binding(pair['original']['path'])==pair['original'] and binding(pair['actualCopy']['path'])==pair['actualCopy']
            and pair['original']['sha256']==pair['actualCopy']['sha256'], 'Copied capture bytes changed')
    function,_=inherited_admission();prepared,baseline=function(a)
    require(prepared['actualSerialOwner']==wrapper['actualSerialOwnerExit'], 'Actual new serial normal0 linkage differs')
    return prepared,baseline


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run',action='store_true');parser.add_argument('--admission',type=Path);args=parser.parse_args()
    pc.verify_ready();profile=r.planned_profile(100);_,delta=inherited_admission()
    if not args.run:print(json.dumps(dict(sourceReady=True,engineLaunched=False,boundedAdmissionDeltas=delta,source=binding(__file__))));return
    require(args.admission is not None, 'Fresh separate V8 bounded-fluid admission required');a=pc.read(args.admission);prepared,baseline=admission(a)
    r.assert_no_native_overlap();require(not legacy.host_inventory(), 'Another engine prevents fluid admission')
    mods={k:r.load('q7v8fluid_'+k,b) for k,b in profile['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    e=prepared['serialEvidence'];serial={k:Path(e[k]['path']) for k in ('assignment','capture','complete','case','context')};serial['output']=Path(e['registrationOutput'])
    template=prepared['actualOriginalPhysicalTemplate'];helpers=encoding_compat.helpers(legacy)
    with r.Owner(profile,compiler) as o:
        o.record('actual_V8_bounded_fluid_admission',dict(rootAdmission=binding(args.admission),sourceReadiness=binding(pc.READY),
            oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
            priorV5NamespaceFailure=a['priorV5NamespaceFailure'],priorV6SettingsFailure=a['priorV6SettingsFailure'],priorV1InactiveSolidFailure=a['priorV1InactiveSolidFailure'],
            actualVerifiedSettingsDiagnostic=a['actualSettingsDiagnostic'],actualDiagnosticCommandExit=a['actualSettingsDiagnosticCommandExit'],
            oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
            actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            originalPrimeServerExitCode=3221225786,originalPrimeParentExitCode=1,baselineAssessment=baseline))
        initial=runtime.restore_T0(o,r,mods,prepared['actualInitializedCaseData'],serial,template,helpers,'fresh_owner_initial16')
        own=runtime.save_T0(o,r,mods,'own_refined_fluid_true_T0');preview=runtime.preview(o,r,mods,initial,'fresh_owner_full_requested_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,helpers,'fresh_owner_post_preview16')
        r.save(o.out/'actual_refined_fluid_start_receipt.json',dict(actualPreview=preview,actualRestoredTrueT0Pair=own,actualFinalFresh64Routes=final['manifest'],
            actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            baselineAssessment=baseline,noClockOnlyReset=True,old378NodeMapperUsed=False,fluidStepsExecuted=0,actualClockS=0,actualCompletedSteps=0))
        original.execute_fluid(o,profile,mods,final);pc.verify_ready();r.source_preflight()
    owner=o.out/'actual_owner_exit.json';original.closed_owner(binding(owner),16)
    target=o.out/'actual_post_initialization_routes_fluid_end_receipt.json'
    recovery.save(target,dict(schema='actual-post-initialization-routes-bounded-fluid-result-v8',source=binding(__file__),sourceReadiness=binding(pc.READY),
        underlyingActualFluidReceipt=binding(o.out/'actual_refined_fluid_end_receipt.json'),actualNormalFluentOwnerExit=binding(owner),
        originalV2FluidSource=binding(original.__file__),meshExportRecoveryAudit=a['meshExportRecoveryAudit'],actualV8Preparation=a['postInitializationRoutesPreparationReceipt'],
        oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
        priorV5NamespaceFailure=a['priorV5NamespaceFailure'],priorV6SettingsFailure=a['priorV6SettingsFailure'],priorV1InactiveSolidFailure=a['priorV1InactiveSolidFailure'],
        actualVerifiedSettingsDiagnostic=a['actualSettingsDiagnostic'],actualDiagnosticCommandExit=a['actualSettingsDiagnosticCommandExit'],
        oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
        originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,originalPrimeNormalExitZeroClaimed=False,
        historicalNormalCaptureRuntimeZeroClaimed=False,serialCaptureCompiledNow=False,fullCycleAdmitted=False,
        physicalAccuracyQualified=False,scientificAssessmentPending=True))
    print(json.dumps(dict(actualFluidReceipt=binding(target),actualNormalFluentExit=0,originalPrimeExits=[1,3221225786],historicalCaptureEngineExit=1,fullCycleAdmitted=False)))


if __name__=='__main__':main()
