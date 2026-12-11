"""Future bounded fluid control after actual V6 serial+16 preparation closure.

The physical setup and100-step fluid body are the unchanged original V2 code.
This distinct wrapper preserves compiler reuse, prior failures and Prime1.
"""
from pathlib import Path
import argparse,ast,copy,json
import namespace_recovery as pc
from namespace_recovery import recovery,legacy,encoding_compat,binding,require
import refined_fluid_runner as original
import refined_runtime as runtime
import runner as r

def inherited_admission():
    tree=ast.parse(Path(original.__file__).read_text());node=copy.deepcopy(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='admission'))
    changes={'schema':0,'prime':0}
    class Transform(ast.NodeTransformer):
        def visit_Constant(self,n):
            if n.value=='authorized-q7-refined-fluid-startup-diagnostic-v2':
                changes['schema']+=1;return ast.copy_location(ast.Constant(value='authorized-q7-namespace-recovery-fluid-v6'),n)
            return n
        def visit_Expr(self,n):
            if isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='require' and len(n.value.args)==2 and isinstance(n.value.args[1],ast.Constant) and n.value.args[1].value=='Actual normal retained Prime exit0 required':
                changes['prime']+=1;return ast.copy_location(ast.parse("recovery.check_recovery(a['meshExportRecoveryAudit'],p['actualPrimeReceipt'],live=False)").body[0],n)
            return self.generic_visit(n)
    node=Transform().visit(node);require(changes=={'schema':1,'prime':1},'Only the existing procedural Prime gate/schema may differ')
    namespace=dict(original.admission.__globals__);namespace.update(recovery=recovery,__file__=__file__)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(__file__),'exec'),namespace)
    return namespace['admission'],changes

def admission(a):
    encoding_compat.install();pc.pre_admission(a,__file__,'authorized-q7-namespace-recovery-fluid-v6')
    wrapper=pc.verified(a['namespacePreparationReceipt'])
    require(wrapper.get('schema')=='actual-namespace-recovery-independent-Fluent-preparation-v6' and wrapper.get('sourceReadiness')==binding(pc.READY) and
            wrapper.get('source')==binding(pc.HERE/'register_namespace_recovery.py'),'Actual V6 preparation wrapper/source required')
    require(wrapper.get('actualV2RecipePreparation')==a['preparationReceipt'] and wrapper.get('actualParallelOwnerExit')==a['preparationOwnerExit'],'V6→exact V2 preparation/owner chain differs')
    require(wrapper.get('meshExportRecoveryAudit')==a['meshExportRecoveryAudit'] and wrapper.get('originalPrimeReceipt')==a['primeReceipt'],'Different actual recovered mesh')
    require(wrapper.get('oldExecutionLossProof')==a['oldExecutionLossProof'] and wrapper.get('serialCaptureCompiledNow') is False and
            wrapper.get('historicalNormalCaptureRuntimeZeroClaimed') is False and wrapper.get('actualNewGeometryCapturedAndRegistered') is True,'Capture reuse/new-registration provenance missing')
    require(wrapper.get('independentFluentImportQualityMaterialAndMotionGatesPassed') is True and wrapper.get('fluidStepsExecuted')==0 and wrapper.get('CFDAllowed') is False,'Actual independent mesh gates missing')
    require(wrapper.get('originalPrimeParentExitCode')==1 and wrapper.get('originalPrimeServerExitCode')==3221225786 and wrapper.get('originalPrimeNormalExitZeroClaimed') is False,'Original Prime failure concealed')
    require(wrapper.get('priorV5NamespaceFailure')==a['priorV5NamespaceFailure'] and wrapper.get('namespaceOnlyProceduralRepair') is True and
            wrapper.get('originalV5Readiness')==binding(pc.v5.READY),'Actual V6 namespace failure provenance differs')
    reuse=pc.verified(wrapper['actualSerialCaptureReuse']);require(reuse.get('candidate')==binding(pc.CANDIDATE) and reuse.get('sourceReadiness')==binding(pc.v4.READY) and reuse.get('actualCompilerExecutedNow') is False,'Actual serial reuse proof missing')
    for pair in reuse['copies']:
        require(binding(pair['original']['path'])==pair['original'] and binding(pair['actualCopy']['path'])==pair['actualCopy'] and pair['original']['sha256']==pair['actualCopy']['sha256'],'Copied capture bytes changed')
    function,_=inherited_admission();prepared,baseline=function(a)
    require(prepared['actualSerialOwner']==wrapper['actualSerialOwnerExit'],'Actual new serial normal0 chain differs')
    return prepared,baseline

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--admission',type=Path);args=p.parse_args()
    pc.verify_ready();profile=r.planned_profile(100);_,delta=inherited_admission()
    if not args.run:print(json.dumps(dict(sourceReady=True,engineLaunched=False,boundedAdmissionDeltas=delta,source=binding(__file__))));return
    require(args.admission is not None,'Fresh explicit V6 fluid admission required');a=pc.read(args.admission);prepared,baseline=admission(a)
    r.assert_no_native_overlap();require(not legacy.host_inventory(),'Another engine prevents fluid admission')
    mods={k:r.load('q7v6fluid_'+k,b) for k,b in profile['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    e=prepared['serialEvidence'];serial={k:Path(e[k]['path']) for k in ('assignment','capture','complete','case','context')};serial['output']=Path(e['registrationOutput'])
    template=prepared['actualOriginalPhysicalTemplate'];helpers=encoding_compat.helpers(legacy)
    with r.Owner(profile,compiler) as o:
        o.record('actual_V6_private_namespace_fluid_admission',dict(rootAdmission=binding(args.admission),sourceReadiness=binding(pc.READY),
            oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
            priorV5NamespaceFailure=a['priorV5NamespaceFailure'],originalV5Readiness=binding(pc.v5.READY),namespaceOnlyProceduralRepair=True,
            oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
            actualPrecompiledPreparation=a['namespacePreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            originalPrimeServerExitCode=3221225786,originalPrimeParentExitCode=1,baselineAssessment=baseline))
        initial=runtime.restore_T0(o,r,mods,prepared['actualInitializedCaseData'],serial,template,helpers,'fresh_owner_initial16')
        own=runtime.save_T0(o,r,mods,'own_refined_fluid_true_T0');preview=runtime.preview(o,r,mods,initial,'fresh_owner_full_requested_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,helpers,'fresh_owner_post_preview16')
        r.save(o.out/'actual_refined_fluid_start_receipt.json',dict(actualPreview=preview,actualRestoredTrueT0Pair=own,actualFinalFresh64Routes=final['manifest'],
            actualPrecompiledPreparation=a['namespacePreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            baselineAssessment=baseline,noClockOnlyReset=True,old378NodeMapperUsed=False,fluidStepsExecuted=0,actualClockS=0,actualCompletedSteps=0))
        original.execute_fluid(o,profile,mods,final);pc.verify_ready();r.source_preflight()
    owner=o.out/'actual_owner_exit.json';original.closed_owner(binding(owner),16)
    target=o.out/'actual_namespace_recovery_fluid_end_receipt.json'
    recovery.save(target,dict(schema='actual-namespace-recovery-bounded-fluid-result-v6',source=binding(__file__),sourceReadiness=binding(pc.READY),
        underlyingActualFluidReceipt=binding(o.out/'actual_refined_fluid_end_receipt.json'),actualNormalFluentOwnerExit=binding(owner),
        originalV2FluidSource=binding(original.__file__),meshExportRecoveryAudit=a['meshExportRecoveryAudit'],actualPrecompiledPreparation=a['namespacePreparationReceipt'],
        oldExecutionLossProof=a['oldExecutionLossProof'],rootCurrentOwnershipClearance=a['rootCurrentOwnershipClearance'],
        priorV5NamespaceFailure=a['priorV5NamespaceFailure'],originalV5Readiness=binding(pc.v5.READY),namespaceOnlyProceduralRepair=True,
        oldActualToolExitCode=None,oldActualOwnerExitCode=None,oldNormalClosureClaimed=False,oldAttemptIncomplete=True,
        originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,
        originalPrimeNormalExitZeroClaimed=False,historicalNormalCaptureRuntimeZeroClaimed=False,serialCaptureCompiledNow=False,
        fullCycleAdmitted=False,physicalAccuracyQualified=False,scientificAssessmentPending=True))
    print(json.dumps(dict(actualFluidReceipt=binding(target),actualNormalFluentExit=0,originalPrimeExits=[1,3221225786],historicalCaptureEngineExit=1,scientificAssessmentPending=True)))
if __name__=='__main__':main()
