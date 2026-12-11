"""Independent Fluent qualification of the preserved completed Prime export.

Exact V2 serial/16rank recipe; only the mesher procedural admission differs.
Original nonzero Prime outcomes and V2 source paths are never altered.
"""
from pathlib import Path
import argparse,json,sys,types
import mesh_export_recovery as recovery
import encoding_compat
from mesh_export_recovery import binding,require,legacy

def admission(a):
    m,absence=recovery.pre_admission(a,__file__,'authorized-q7-recovered-mesh-registration-v3')
    require(a.get('rootAuthorizedMeshOnly') is True and a.get('steps')==100 and a.get('dtS')==.0001,'Only actual independent100-step mesh qualification admitted')
    return m

def run(a,admission_path):
    owners=[];m,absence=recovery.pre_admission(a,__file__,'authorized-q7-recovered-mesh-registration-v3')
    def owner_factory(r):
        Base=legacy.owner_class(r)
        class RecoveryOwner(Base):
            def __init__(self,p,compiler,rank):super().__init__(p,compiler,rank);owners.append(self)
            def __enter__(self):
                value=super().__enter__()
                self.record('actual_V3_completed_export_recovery_admission',dict(rootAdmission=binding(admission_path),
                    originalPrimeReceipt=a['primeReceipt'],meshExportRecoveryAudit=a['meshExportRecoveryAudit'],
                    V3sourceReadiness=binding(recovery.READY),actualOriginalPrimeExitCode=3221225786,
                    actualOriginalPrimeCommandExitCode=1,normalPrimeExitZeroClaimed=False,
                    currentPrimeAbsence=absence,onlyIndependentFluentQualification=True))
                return value
        return RecoveryOwner
    # Preserve the exact reviewed executable recipe and actual owner lifecycle.
    # Only its admission and owner metadata namespace are replaced. No source,
    # SDK, geometry, physical settings, parser or threshold is patched.
    encoding_compat.install()
    recipe=types.ModuleType('q7_recovered_mesh_recipe_helpers');recipe.__dict__.update(legacy.run.__globals__)
    namespace=recipe.__dict__;namespace.update(__name__='q7_recovered_mesh_recipe_helpers',admission=admission,owner_class=owner_factory,run_cli=encoding_compat.run_cli)
    require(namespace['__name__'] not in sys.modules,'Owned V3 helper namespace already exists');sys.modules[namespace['__name__']]=recipe
    run_recipe=types.FunctionType(legacy.run.__code__,namespace,legacy.run.__name__,legacy.run.__defaults__,legacy.run.__closure__)
    run_recipe(a)
    require(len(owners)==2 and [o.rank for o in owners]==[1,16],'Actual serial then16rank ownership sequence required')
    actual=[]
    for o in owners:
        path=o.out/'actual_owner_exit.json';end=recovery.read(path)
        require(end.get('normalNativeClosurePassed') is True and end.get('success') is True and end.get('actualLauncherExitCode')==0 and end.get('actualRetainedPopenWaitReturned') is True,'Independent Fluent actual normal exit0 required')
        actual.append(binding(path))
    raw=owners[-1].out/'actual_refined_preparation_receipt.json'
    value=recovery.read(raw);require(value['actualPrimeReceipt']==a['primeReceipt'],'Generated recipe must preserve the genuine Prime receipt')
    result=dict(schema='actual-recovered-mesh-independent-Fluent-preparation-v3',source=binding(__file__),sourceReadiness=binding(recovery.READY),
        originalV2Readiness=binding(recovery.V2/'SOURCE_READY.json'),exactReusedRecipeSource=binding(legacy.__file__),
        rootAdmission=binding(admission_path),meshExportRecoveryAudit=a['meshExportRecoveryAudit'],originalPrimeReceipt=a['primeReceipt'],
        originalPrimeParentExitCode=1,originalPrimeServerExitCode=3221225786,originalPrimeNormalExitZeroClaimed=False,
        actualSerialOwnerExit=actual[0],actualParallelOwnerExit=actual[1],actualV2RecipePreparation=binding(raw),
        actualPreview=value['actualPreview'],actualFinalRegistration=value['actualFinalRegistration'],actualInitializedCaseData=value['actualInitializedCaseData'],
        independentFluentImportQualityMaterialAndMotionGatesPassed=True,fluidStepsExecuted=0,CFDAllowed=False,
        proceduralRecoveryIsNotScientificPass=True,geometryOrThresholdChanged=False,explicitMissingCodecAliasSource=binding(encoding_compat.__file__))
    target=owners[-1].out/'actual_recovered_mesh_preparation_receipt.json';recovery.save(target,result)
    print(json.dumps(dict(recoveryPreparation=binding(target),actualNormalFluentExits=[0,0],originalPrimeExits=[1,3221225786],CFDAllowed=False)))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--admission',type=Path);a=p.parse_args()
    recovery.verify_ready()
    if not a.prepare:print(json.dumps(dict(sourceReady=True,engineLaunched=False,source=binding(__file__))));return
    require(a.admission is not None,'New explicit source-bound recovery admission required');run(recovery.read(a.admission),a.admission)
if __name__=='__main__':main()
