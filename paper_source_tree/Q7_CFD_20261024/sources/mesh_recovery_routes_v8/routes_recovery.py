"""Private post-save fresh route proof; exact whole V2 recipe and V7 baseline."""
from pathlib import Path
import builtins,sys,types
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
Q=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'mesh_recovery_baseline_v7'))
import baseline_recovery as v7
import refined_runtime as original_runtime
recovery,legacy,encoding_compat=v7.recovery,v7.legacy,v7.encoding_compat
binding,require,read,verified=v7.binding,v7.require,v7.read,v7.verified
v6,v5,v4,diag=v7.v6,v7.v5,v7.v4,v7.diag
copy_serial_capture=v7.copy_serial_capture
CANDIDATE=v7.CANDIDATE
READY=HERE/'SOURCE_READY.json'
PRIVATE_MODULE_NAME='q7_exact_v2_whole_recipe_post_save_routes_v8'
FAILURE=Q/'analysis/actual_V7_T0_membership_gate_failure_20261025.json'
SERIAL_OWNER=Q/'runs/p_6710110b5283/actual_owner_exit.json'
PARALLEL_OWNER=Q/'runs/p_acd7bfa4a24a/actual_owner_exit.json'
DIAGNOSIS=Q/'analysis/v7_geometry_capture_mismatch_20261025_v1/DIAGNOSIS.json'
ASSESSMENT=Q/'analysis/independent_v7_membership_failure_20261025T103517Z_ed47803c/ACTUAL_FAILURE_ASSESSMENT_v2.json'


def validate_failure():
    f=verified(binding(FAILURE));s=verified(binding(SERIAL_OWNER));p=verified(binding(PARALLEL_OWNER));a=verified(binding(ASSESSMENT))
    require(f.get('schema')=='actual-root-V7-T0-membership-gate-failure-v1' and f.get('actualTerminalToolResult',{}).get('exit_code')==1
        and f.get('actualRootCommandExitCode')==1 and f.get('actualParallelOwnerSuccess') is False and f.get('meshQualificationComplete') is False
        and f.get('fluidExecuted') is False and f.get('gateWeakened') is False, 'Actual V7 failure remains failed/incomplete')
    for o,rank,success in ((s,1,True),(p,16,False)):
        require(o.get('success') is success and o.get('processorCount')==rank and o.get('normalNativeClosurePassed') is True
            and o.get('actualLauncherExitCode')==0 and o.get('actualRetainedPopenWaitReturned') is True and o.get('ownershipReleased') is True
            and o.get('allFreshHostSolversConfirmedAbsent') is True and o.get('actualOtherHostSolversAfterClosure')==[], 'Prior actual owner outcome/normal0 differs')
    require(a.get('assessmentComplete') is True and a.get('passedEvidenceConsistencyChecks') is True and a.get('actualQualificationPassed') is False
        and a.get('actualFailureWitness')==binding(FAILURE), 'Independent failed-V7 assessment required')
    d=verified(binding(DIAGNOSIS));require(d.get('initialKeysExactlyEqualBindings') is True and d.get('globalUniqueVertexSetsExactlyEqual') is True
        and d.get('globalFaceFingerprintSetsExactlyEqual') is True and d.get('initialRankLocalKeys')==2911 and d.get('freshRankLocalKeys')==2882
        and d.get('missingKeys')==298 and d.get('extraKeys')==269 and d.get('repairExecuted') is False, 'Exact saved rank redistribution diagnosis required')
    for b in d['inputBindings']+[d['keyAndMembershipDeltas']]:require(binding(b['path'])==b, 'Saved actual diagnosis input/delta changed')


def verify_ready():
    v7.verify_ready();ready=read(READY)
    require(ready.get('schema')=='q7-post-initialization-routes-source-readiness-v8' and ready.get('sourceFixtureChecksPassed') is True
        and ready.get('engineLaunched') is False, 'Frozen source-only V8 required')
    for b in ready['sourceBindings']+ready['immutableDependencies']:require(binding(b['path'])==b, 'V8 source/evidence changed')
    validate_failure();return ready


def pre_admission(a,driver,schema):
    verify_ready()
    for key,path in (('postInitializationRoutesSourceReadiness',READY),('priorV7MembershipFailure',FAILURE),('priorV7SerialOwner',SERIAL_OWNER),
            ('priorV7ParallelOwner',PARALLEL_OWNER),('actualV7MembershipDiagnosis',DIAGNOSIS),('independentV7MembershipFailureAssessment',ASSESSMENT)):
        require(a.get(key)==binding(path), 'Exact V8 source/prior failure diagnosis required: '+key)
    review=verified(a['postInitializationRoutesIndependentReview'])
    require(review.get('schema')=='q7-post-initialization-routes-source-review-v8' and review.get('passed') is True
        and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False, 'Independent V8 source review required')
    require(all(a.get(key) is True for key in ('postInitializationRouteRefreshRequired','originalKeyMembershipAnd1e12GatesRetained','refreshRoutesAfterEveryT0Save')),
        'Fresh routes after every T0 save with original full gates required')
    return v7.pre_admission(a,driver,schema)


def private_runtime():
    """Fresh module/owner-local context; original modules and functions untouched."""
    module=types.ModuleType('q7_private_post_save_runtime_v8');module.__dict__.update(vars(original_runtime))
    module.__name__='q7_private_post_save_runtime_v8'
    contexts={}
    def track(o,serial,helper,registration):
        contexts[id(o)]=dict(owner=o,serial=serial,helper=helper,registration=registration)
        return registration
    def register16(o,r,helper,serial,label):
        return track(o,serial,helper,original_runtime.register16(o,r,helper,serial,label))
    def restore_T0(o,r,mods,pair,serial,template,helper,label):
        # The original restore includes fresh registration, configure(False),
        # zero-clock, full current key/member/1e-12 geometry and quality checks.
        return track(o,serial,helper,original_runtime.restore_T0(o,r,mods,pair,serial,template,helper,label))
    def zero(o,r,reader):
        steps=reader.completed_time_steps(o.session)
        require(type(steps) is int and steps==0
            and abs(float(o.session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14
            and o.session.settings.solution.run_calculation.iterating() is False, 'Actual idle zero-step/zero-clock T0 required around route refresh')
        legacy.physical.settings_match(o,r,reader,.0001)
    def save_T0(o,r,mods,name):
        require(id(o) in contexts and contexts[id(o)]['owner'] is o, 'Owned current registration context required before T0 save')
        context=contexts[id(o)];reader=mods['settingsReader'];zero(o,r,reader)
        pair=original_runtime.save_T0(o,r,mods,name)
        old=context['registration'];prior=dict(old);prior_manifest=prior['manifest']
        label=name+'_post_save_routes'
        fresh=original_runtime.register16(o,r,context['helper'],context['serial'],label)
        # Loading runtime libraries requires original hook/physics readback.
        # No reinitialization; all writes precede the final full geometry proof.
        legacy.physical.configure(o,r,mods,fresh['context']['actualAllWallClassification'],o.refinedPhysicalTemplate,
            initialize=False,label=label+'_matched')
        zero(o,r,reader)
        positions=original_runtime.np.load(o.p['recordedPositions']['path'],mmap_mode='r')
        times=original_runtime.np.load(o.p['recordedTimes']['path'],mmap_mode='r')
        proof=r.capture_geometry(o,mods['smoke'],original_runtime.np,positions,times,0,fresh['bindings'],fresh['members'],fresh['routes'],label+'_final_T0_geometry')
        context['helper'].mesh_quality(o,label+'_final_T0_quality');zero(o,r,reader)
        require(proof.get('completeCurrentRankLocalNodeAndThreadCoverage') is True and proof.get('strict1e12PositionGatePassed') is True
            and proof.get('maximumPositionErrorM')<=1e-12, 'Original full fresh key/member/1e-12 geometry gate required')
        # Replace only this fresh owner's mutable registration container; the
        # original pre-refresh manifest/files remain preserved and bound.
        old.clear();old.update(fresh);context['registration']=old
        receipt=dict(schema='actual-v8-post-save-fresh-route-proof-v1',source=binding(__file__),sourceReadiness=binding(READY),
            originalRuntimeSource=binding(original_runtime.__file__),priorRegistration=prior_manifest,actualFreshRegistration=fresh['manifest'],
            actualTrueT0Pair=pair,actualFinalFreshGeometry=proof,actualClockS=0,actualCompletedSteps=0,
            actualFinalFreshQuality=binding(o.out/(label+'_final_T0_quality.json')),
            configureInitializeFalse=True,initializationCallsExecutedHere=0,fluidStepsExecutedHere=0,meshMotionStepsExecutedHere=0,
            originalFullMaterialUnionAnd64RoutesRequired=True,originalKeyMembershipAnd1e12GatePassed=True,priorManifestPreserved=True)
        target=o.out/(name+'_actual_post_save_routes_receipt.json');r.save(target,receipt)
        o.record('actual_V8_post_save_route_refresh',dict(receipt=binding(target),priorRegistration=prior_manifest,actualFreshRegistration=fresh['manifest']))
        return pair
    module.register16=register16;module.restore_T0=restore_T0;module.save_T0=save_T0
    return module


def check_post_save_receipt(bound,registration,pair):
    value=verified(bound)
    require(value.get('schema')=='actual-v8-post-save-fresh-route-proof-v1' and value.get('source')==binding(__file__)
        and value.get('sourceReadiness')==binding(READY) and value.get('originalRuntimeSource')==binding(original_runtime.__file__)
        and value.get('actualFreshRegistration')==registration and value.get('actualTrueT0Pair')==pair, 'Exact V8 post-save route/trueT0 provenance required')
    for key in ('originalFullMaterialUnionAnd64RoutesRequired','originalKeyMembershipAnd1e12GatePassed','priorManifestPreserved','configureInitializeFalse'):
        require(value.get(key) is True, 'Original post-save full gate missing: '+key)
    require(value.get('actualClockS')==0 and value.get('actualCompletedSteps')==0
        and all(value.get(key)==0 for key in ('initializationCallsExecutedHere','fluidStepsExecutedHere','meshMotionStepsExecutedHere')), 'Route refresh must remain actual zeroT0/no steps')
    verified(value['priorRegistration']);manifest=verified(registration)
    require(manifest.get('schema')=='refined-material-sixteen-rank-routes-v1' and len(manifest['outputs'])==64
        and manifest['coverage']['completeSerialBoundaryUnionVerified'] is True
        and manifest['coverage']['completeNewMaterialBoundaryProof']['completeNewMaterialCoverage'] is True, 'Fresh complete material union/64routes required')
    for b in manifest['outputs']+manifest['inputBindings']+manifest['sourceBindings']:
        require(binding(b['path'])==b, 'Fresh route input/source/output changed')
    proof=value['actualFinalFreshGeometry']
    require(proof.get('completeCurrentRankLocalNodeAndThreadCoverage') is True and proof.get('strict1e12PositionGatePassed') is True
        and proof.get('maximumPositionErrorM')<=1e-12 and proof.get('timeS')==0 and len(proof['captures'])==32, 'Original full fresh geometry proof required')
    for b in proof['captures']:require(binding(b['path'])==b, 'Fresh final geometry capture changed')
    quality=verified(value['actualFinalFreshQuality'])
    require(quality.get('minimumVolumeM3',0)>0 and quality.get('minimumQuality',0)>=.01, 'Unchanged final quality/volume floors required')
    return value


def build_recipe(admission_function,owner_factory):
    constructor=types.FunctionType(v7.build_recipe.__code__,dict(v7.build_recipe.__globals__,PRIVATE_MODULE_NAME=PRIVATE_MODULE_NAME),
        v7.build_recipe.__name__,v7.build_recipe.__defaults__,v7.build_recipe.__closure__)
    initial=constructor(admission_function,owner_factory);namespace=initial.__globals__;runtime=private_runtime()
    original_builtins=namespace['__builtins__'];values=dict(original_builtins if isinstance(original_builtins,dict) else vars(original_builtins))
    original_import=values['__import__']
    def scoped_import(name,globals=None,locals=None,fromlist=(),level=0):
        if name=='refined_runtime' and level==0 and not fromlist:return runtime
        return original_import(name,globals,locals,fromlist,level)
    values['__import__']=scoped_import;namespace['__builtins__']=values
    # FunctionType caches its builtins pointer at construction: recreate only
    # after installing the private builtins copy, retaining exact code/defaults.
    function=types.FunctionType(initial.__code__,namespace,initial.__name__,initial.__defaults__,initial.__closure__)
    require(function.__code__ is legacy.run.__code__ and function.__globals__ is sys.modules[PRIVATE_MODULE_NAME].__dict__, 'Exact whole V2 code/private module identity required')
    return function
