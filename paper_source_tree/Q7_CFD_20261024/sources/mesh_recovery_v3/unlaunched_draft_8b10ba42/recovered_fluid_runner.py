"""Separate bounded fluid control after genuine recovered-mesh Fluent gates.

Prime's command1/server3221225786 remain unchanged. Independent Fluent
preparation must import, check, register, preview, restoreT0 and close normally.
The V2 flow/physical/result bodies and every scientific threshold are unchanged.
"""
from pathlib import Path
import argparse,ast,copy,json,sys
import mesh_export_recovery as recovery
import encoding_compat
from mesh_export_recovery import binding,require,legacy
import refined_fluid_runner as original
import refined_runtime as runtime
import runner as r

def inherited_admission():
    """Exactly two AST deltas: V3 schema and the isolated procedural Prime gate.
    Every actual Fluent/source/material/motion/clock/closure check is retained.
    """
    tree=ast.parse(Path(original.__file__).read_text());node=copy.deepcopy(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='admission'))
    changes={'schema':0,'prime':0}
    class Transform(ast.NodeTransformer):
        def visit_Constant(self,n):
            if n.value=='authorized-q7-refined-fluid-startup-diagnostic-v2':
                changes['schema']+=1;return ast.copy_location(ast.Constant(value='authorized-q7-recovered-mesh-fluid-diagnostic-v3'),n)
            return n
        def visit_Expr(self,n):
            if isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='require' and len(n.value.args)==2 and isinstance(n.value.args[1],ast.Constant) and n.value.args[1].value=='Actual normal retained Prime exit0 required':
                changes['prime']+=1
                return ast.copy_location(ast.parse("recovery.check_recovery(a['meshExportRecoveryAudit'],p['actualPrimeReceipt'],live=False)").body[0],n)
            return self.generic_visit(n)
    node=Transform().visit(node);require(changes=={'schema':1,'prime':1},'V2 admission shape changed; no broad predicate rewrite permitted')
    namespace=dict(original.admission.__globals__);namespace.update(recovery=recovery,__file__=__file__)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(__file__),'exec'),namespace)
    return namespace['admission'],changes

def admission(a):
    encoding_compat.install()
    recovery.pre_admission(a,__file__,'authorized-q7-recovered-mesh-fluid-diagnostic-v3')
    prep=recovery.verify(a['recoveryPreparationReceipt'])
    require(prep.get('schema')=='actual-recovered-mesh-independent-Fluent-preparation-v3' and prep.get('sourceReadiness')==binding(recovery.READY),'Actual V3 recovered-mesh preparation required')
    require(prep.get('actualV2RecipePreparation')==a['preparationReceipt'] and prep.get('actualParallelOwnerExit')==a['preparationOwnerExit'],'Actual V3→V2 Fluent preparation chain differs')
    require(prep.get('meshExportRecoveryAudit')==a['meshExportRecoveryAudit'] and prep.get('originalPrimeReceipt')==a['primeReceipt'],'Different recovered export')
    require(prep.get('independentFluentImportQualityMaterialAndMotionGatesPassed') is True and prep.get('fluidStepsExecuted')==0 and prep.get('CFDAllowed') is False,'Independent Fluent preparation proof missing')
    require(prep.get('originalPrimeParentExitCode')==1 and prep.get('originalPrimeServerExitCode')==3221225786 and prep.get('originalPrimeNormalExitZeroClaimed') is False,'Original nonzero Prime outcome concealed')
    function,changes=inherited_admission();prepared,baseline=function(a)
    require(prepared['actualSerialOwner']==prep['actualSerialOwnerExit'],'Serial qualification chain mismatch')
    return prepared,baseline

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',action='store_true');p.add_argument('--admission',type=Path);args=p.parse_args()
    recovery.verify_ready();profile=r.planned_profile(100);_,delta=inherited_admission()
    if not args.run:print(json.dumps(dict(sourceReady=True,engineLaunched=False,boundedAdmissionDeltas=delta,source=binding(__file__))));return
    require(args.admission is not None,'Fresh explicit V3 fluid admission required');a=recovery.read(args.admission);prepared,baseline=admission(a)
    r.assert_no_native_overlap();require(not legacy.host_inventory(),'Another actual engine prevents admission')
    mods={k:r.load('q7recoveredfluid_'+k,b) for k,b in profile['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(profile['compilerRun'],profile['compilerSession'])
    e=prepared['serialEvidence'];serial={k:Path(e[k]['path']) for k in ('assignment','capture','complete','case','context')};serial['output']=Path(e['registrationOutput'])
    template=prepared['actualOriginalPhysicalTemplate']
    helpers=encoding_compat.helpers(legacy)
    with r.Owner(profile,compiler) as o:
        o.record('actual_recovered_mesh_fluid_admission',dict(rootAdmission=binding(args.admission),sourceReadiness=binding(recovery.READY),
            actualRecoveredPreparation=a['recoveryPreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            originalPrimeServerExitCode=3221225786,originalPrimeParentExitCode=1,baselineAssessment=baseline))
        initial=runtime.restore_T0(o,r,mods,prepared['actualInitializedCaseData'],serial,template,helpers,'fresh_owner_initial16')
        own=runtime.save_T0(o,r,mods,'own_refined_fluid_true_T0');preview=runtime.preview(o,r,mods,initial,'fresh_owner_full_requested_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,helpers,'fresh_owner_post_preview16')
        r.save(o.out/'actual_refined_fluid_start_receipt.json',dict(actualPreview=preview,actualRestoredTrueT0Pair=own,actualFinalFresh64Routes=final['manifest'],
            actualRecoveredPreparation=a['recoveryPreparationReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
            baselineAssessment=baseline,noClockOnlyReset=True,old378NodeMapperUsed=False,fluidStepsExecuted=0,actualClockS=0,actualCompletedSteps=0))
        original.execute_fluid(o,profile,mods,final);recovery.verify_ready();r.source_preflight()
    owner=o.out/'actual_owner_exit.json';original.closed_owner(binding(owner),16)
    target=o.out/'actual_recovered_mesh_fluid_end_receipt.json'
    recovery.save(target,dict(schema='actual-recovered-mesh-bounded-fluid-result-v3',source=binding(__file__),sourceReadiness=binding(recovery.READY),
        underlyingActualFluidReceipt=binding(o.out/'actual_refined_fluid_end_receipt.json'),actualNormalFluentOwnerExit=binding(owner),
        originalV2FluidSource=binding(original.__file__),meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
        actualRecoveredPreparation=a['recoveryPreparationReceipt'],originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,
        originalPrimeNormalExitZeroClaimed=False,fullCycleAdmitted=False,physicalAccuracyQualified=False,scientificAssessmentPending=True))
    print(json.dumps(dict(actualFluidReceipt=binding(target),actualNormalFluentExit=0,originalPrimeExits=[1,3221225786],scientificAssessmentPending=True)))
if __name__=='__main__':main()
