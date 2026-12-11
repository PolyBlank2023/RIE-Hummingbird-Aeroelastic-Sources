"""Private optional-wall acquisition omission, exact guards and V9 capture retained."""
from pathlib import Path
import copy,json,sys,types
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
Q=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'fluid_capture_freshness_v9'))
import fresh_capture as capture9
import freshness_fluid_runner as producer9
pc8,producer8=capture9.pc8,capture9.producer8
v5,v6,v7,v4=capture9.v5,capture9.v6,capture9.v7,capture9.v4
recovery,legacy,encoding_compat=capture9.recovery,capture9.legacy,capture9.encoding_compat
binding,read,verified,require=capture9.binding,capture9.read,capture9.verified,capture9.require
original=producer9.original
ORIGINAL_PHYSICAL=original.physical
ORIGINAL_WALL=original.wall_fields
READY=HERE/'SOURCE_READY.json'
FAILURE=Q/'analysis/actual_V9_reference_values_guard_failure_20261025.json'
FAILED_OWNER=Q/'runs/p_e7c9ab536b36/actual_owner_exit.json'
PARTIAL_HISTORY=Q/'runs/p_e7c9ab536b36/pilot_history.jsonl'
ASSESSMENT=Q/'analysis/independent_v9_reference_guard_failure_20261025_v1/ACTUAL_FAILURE_ASSESSMENT.json'
SOURCE_TRACE=Q/'analysis/independent_v9_checkpoint_reference_source_trace_20261025_v1/SOURCE_TRACE.json'
PRIVATE_GLOBAL_SUBSTITUTIONS=['r','wall_fields','physical']
CHECKPOINTS=[20,40,60,80,100]
private_runner=capture9.private_runner


def save(path,value):
    with Path(path).open('x',encoding='utf-8') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


def validate_prior_failure():
    f=verified(binding(FAILURE));o=verified(binding(FAILED_OWNER));a=verified(binding(ASSESSMENT));trace=verified(binding(SOURCE_TRACE))
    require(f.get('schema')=='actual-v9-bounded-fluid-reference-values-failure-v1' and f.get('actualRetainedToolSession')==89750
        and f.get('actualRootCommandExitCode')==1 and f.get('ownerSuccess') is False and f.get('actualNativeLauncherExitCode')==0
        and f.get('returnedFluidSteps')==20 and f.get('complete100StepResult') is False and f.get('failingActualReferenceGetterSnapshotAvailable') is False
        and f.get('exactChangedReferenceLeafRecovered') is False and f.get('nativeScalarGetterCausalityProven') is False
        and f.get('partialDataAdmittedToClosedPlotsOrManuscript') is False,'Actual failed89750 remains incomplete with unknown changed reference leaf/cause')
    require(o.get('success') is False and o.get('processorCount')==16 and o.get('normalNativeClosurePassed') is True
        and o.get('actualLauncherExitCode')==0 and o.get('actualRetainedPopenWaitReturned') is True and o.get('ownershipReleased') is True
        and o.get('allFreshHostSolversConfirmedAbsent') is True and o.get('actualOtherHostSolversAfterClosure')==[], 'Preserve failed V9 false/natural0 owner closure')
    require(a.get('assessmentComplete') is True and a.get('passedEvidenceConsistencyChecks') is True and a.get('actualCompleteFluidControl') is False
        and a.get('partialHistoryNotAdmitted') is True and a.get('actualChangedReferenceLeaves') is None
        and a.get('solverAutoDiagnosticReferenceChangeProven') is False and a.get('trueScientificSettingsDriftProven') is False
        and a.get('actualRootFailureReceipt')==binding(FAILURE) and a.get('actualOwner')==binding(FAILED_OWNER)
        and a.get('actualHistory')==binding(PARTIAL_HISTORY),'Independent failed V9 assessment/provenance required; no partial statistics')
    require(trace.get('engineLaunched') is not True,'Only source-only checkpoint trace is admitted')


def verify_ready():
    capture9.verify_ready();ready=read(READY)
    require(ready.get('schema')=='q7-wall-diagnostic-isolation-source-readiness-v10' and ready.get('sourceFixtureChecksPassed') is True
        and ready.get('engineLaunched') is False and ready.get('actualFluidRetryExecuted') is False,'Frozen source-only V10 required')
    for b in ready['sourceBindings']+ready['immutableDependencies']:require(binding(b['path'])==b,'V10 source/dependency changed')
    validate_prior_failure();return ready


def pre_admission(a,driver,schema):
    verify_ready()
    for key,path in [('wallDiagnosticIsolationSourceReadiness',READY),('priorActualV9ReferenceFailure',FAILURE),('priorV9FailedFluidOwner',FAILED_OWNER),
                     ('priorV9PartialFluidHistory',PARTIAL_HISTORY),('independentV9ReferenceFailureAssessment',ASSESSMENT),('independentV9CheckpointReferenceSourceTrace',SOURCE_TRACE)]:
        require(a.get(key)==binding(path),'Exact V10 source/failed V9 provenance required: '+key)
    review=verified(a['wallDiagnosticIsolationIndependentReview'])
    require(review.get('schema')=='q7-wall-diagnostic-isolation-source-review-v10' and review.get('passed') is True
        and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False,'Independent frozen V10 review required')
    require(all(a.get(k) is True for k in ['optionalNativeWallDiagnosticsOmitted','omittedWallAdapterMakesNoScalarAPICalls',
        'referenceSnapshotsRequiredBeforeAndAfterOptionalWallAdapter','exactOriginalReferenceEqualityRetained','noReferenceValuesResetOrExclusion',
        'failedTwentyStepsAreNotNumericalControl','omittedDiagnosticChangesOnlyDataAcquisition'])
        and a.get('wallScalarGettersCauseProven') is False and a.get('actualFailedReferenceLeafKnown') is False
        and a.get('privateExecuteFluidGlobalSubstitutions')==PRIVATE_GLOBAL_SUBSTITUTIONS,'Explicit omission-only scope, unknown cause and every private substitution required')
    return capture9.pre_admission(a,driver,schema)


class ReferenceEvidence:
    """Owner-local independent reads; never intercept/reset any original getter."""
    def __init__(self,owner,runner,reader,profile):
        self.owner,self.runner,self.reader=owner,runner,reader
        require(profile['checkpointSteps']==CHECKPOINTS,'Exact original checkpoint wall-acquisition sites required')
        self.checkpoints=list(profile['checkpointSteps']);self.guards=[];self.omissions=[]
    def snapshot(self,path,kind,step=None):
        o=self.owner;value=dict(schema='actual-v10-reference-observation-v1',source=binding(__file__),kind=kind,declaredStep=step,
            expectedReferenceValues=copy.deepcopy(o.refinedPhysicalTemplate['referenceValues']),expectedHiddenFlags=copy.deepcopy(o.p['referenceHiddenFlags']),
            independentReadbackNotExactInterceptedOriginalGetter=True,valuesChangedOrReset=False,errors=[])
        getters=[('actualReferenceValues',lambda:o.session.settings.setup.reference_values.get_state()),
                 ('actualClockS',lambda:float(o.session.scheme.eval("(rpgetvar 'flow-time)"))),
                 ('actualCompletedSteps',lambda:self.reader.completed_time_steps(o.session)),
                 ('actualHiddenFlags',lambda:self.runner.hidden(o.session))]
        for key,getter in getters:
            try:value[key]=copy.deepcopy(getter())
            except Exception as error:value['errors'].append(dict(field=key,type=type(error).__name__,message=str(error)))
        save(path,value);return value,binding(path)
    def consistent(self,before,after,step=None):
        require(before['errors']==after['errors']==[],'Independent reference snapshot read failed')
        require(before['actualReferenceValues']==before['expectedReferenceValues']==after['expectedReferenceValues']==after['actualReferenceValues'],
            'Reference values changed or differed from exact original expected template; no reset/exclusion allowed')
        require(before['actualHiddenFlags']==before['expectedHiddenFlags']==after['actualHiddenFlags']==after['expectedHiddenFlags'], 'Hidden reconstruction guard changed')
        require(before['actualClockS']==after['actualClockS'] and before['actualCompletedSteps']==after['actualCompletedSteps'],'Guard/acquisition evidence collection changed clock/step')
        if step is not None:require(before['actualCompletedSteps']==step and abs(before['actualClockS']-step*.0001)<=1e-12,'Checkpoint evidence clock/step differs')
    def settings_match(self,o,r,reader,dt):
        require(o is self.owner and r is self.runner and reader is self.reader,'Private original guard must use its exact owner/runner/reader')
        folder=o.out/'reference_guard_observations'/f'guard_{len(self.guards):04d}';folder.mkdir(parents=True,exist_ok=False)
        before,bb=self.snapshot(folder/'before_original_guard.json','before_original_settings_match')
        self.guards.append(dict(beforeOriginalGuard=bb))
        # Execute the actual original function/body/defaults with its real owner.
        # Independent snapshots do not identify the exact getter value compared
        # inside that function and do not establish any native causal mechanism.
        try:result=ORIGINAL_PHYSICAL.settings_match(o,r,reader,dt)
        except BaseException as error:
            failure=dict(schema='actual-v10-original-reference-guard-failure-evidence-v1',beforeOriginalGuard=bb,
                originalGuardSource=binding(ORIGINAL_PHYSICAL.__file__),originalExceptionType=type(error).__name__,originalExceptionMessage=str(error),
                originalGuardExceptionRethrown=True,originalComparisonUnchanged=True,referenceResetOrExclusionPerformed=False)
            try:
                after,ab=self.snapshot(folder/'after_original_guard_failure.json','after_original_settings_match_failure');failure['afterOriginalGuardFailure']=ab
                save(folder/'original_guard_failure.json',failure);self.guards[-1]['originalFailure']=binding(folder/'original_guard_failure.json')
            except BaseException as evidence_error:
                failure['evidenceCollectionError']=dict(type=type(evidence_error).__name__,message=str(evidence_error))
                try:save(folder/'original_guard_evidence_error.json',failure)
                except BaseException:pass  # Never replace the original guard exception with a logging failure.
            raise
        after,ab=self.snapshot(folder/'after_original_guard.json','after_original_settings_match')
        self.guards[-1]['afterOriginalGuard']=ab
        self.consistent(before,after)
        return result
    def omitted_capture(self,session,folder,zones,step):
        require(session is self.owner.session and Path(folder).resolve()==self.owner.out.resolve(),'Exact owner-only optional wall site required')
        require(type(step) is int and step in self.checkpoints and step not in [x['step']for x in self.omissions],'Only original checkpoint sites once each')
        dest=self.owner.out/'wall_diagnostics_omitted'/f'step_{step:04d}';dest.mkdir(parents=True,exist_ok=False)
        before,bb=self.snapshot(dest/'pre_reference_snapshot.json','before_optional_wall_omission',step)
        value=dict(schema='actual-v10-optional-wall-diagnostics-omitted-v1',step=step,source=binding(__file__),originalWallDiagnosticSource=binding(ORIGINAL_WALL.__file__),
            zones=list(zones),optionalNativeWallDiagnosticsOmitted=True,omittedDiagnosticChangesOnlyDataAcquisition=True,
            reason='Isolate optional scalar acquisition from the narrowed unknown reference-drift interval; cause and missing failed leaf are unproven',
            fieldInfoCalls=0,fieldDataCalls=0,nativeScalarComputeCalls=0,setterCalls=0,nativeWallOrYplusResultsProduced=False,
            referenceResetOrExclusionPerformed=False,beforeReferenceSnapshot=bb,passed=False)
        target=dest/'omission_receipt.json';self.omissions.append(dict(step=step,receipt=None))
        # No session.fields/field_info/field_data/compute/setter access occurs.
        after,ab=self.snapshot(dest/'post_reference_snapshot.json','after_optional_wall_omission',step);value['afterReferenceSnapshot']=ab
        try:self.consistent(before,after,step)
        except BaseException as error:
            value.update(errorType=type(error).__name__,error=str(error));save(target,value);self.omissions[-1]['receipt']=binding(target);raise
        value['passed']=True;save(target,value);self.omissions[-1]['receipt']=binding(target);return value
    def finish(self):
        require([x['step']for x in self.omissions]==self.checkpoints,'Every original optional wall checkpoint must be explicitly omitted once')
        require(len(self.guards)==100+len(self.checkpoints) and all('afterOriginalGuard'in x and'originalFailure'not in x for x in self.guards),
            'Every original per-step and post-checkpoint strict guard must execute and pass')
        value=dict(schema='actual-v10-reference-observation-summary-v1',source=binding(__file__),originalGuardSource=binding(ORIGINAL_PHYSICAL.__file__),
            privateExecuteFluidGlobalSubstitutions=PRIVATE_GLOBAL_SUBSTITUTIONS,expectedCheckpointSteps=self.checkpoints,actualOmissions=self.omissions,
            originalGuardInvocationCount=len(self.guards),originalGuardEvidence=self.guards,allOriginalGuardsExecutedAndPassed=True,
            nativeWallOrYplusResultsProduced=False,referenceValuesResetOrExcluded=False,wallScalarGettersCauseProven=False)
        path=self.owner.out/'actual_v10_reference_snapshot_summary.json';save(path,value);return binding(path)


def execute_fluid_function(runner,owner,reader,profile):
    evidence=ReferenceEvidence(owner,runner,reader,profile)
    wall=types.ModuleType('q7_private_wall_collection_omitted_v10');wall.capture=evidence.omitted_capture
    physical=types.ModuleType('q7_private_original_physical_guard_with_evidence_v10');physical.__dict__.update(vars(ORIGINAL_PHYSICAL))
    physical.__name__='q7_private_original_physical_guard_with_evidence_v10';physical.settings_match=evidence.settings_match
    f=types.FunctionType(original.execute_fluid.__code__,dict(original.execute_fluid.__globals__,r=runner,wall_fields=wall,physical=physical),
        original.execute_fluid.__name__,original.execute_fluid.__defaults__,original.execute_fluid.__closure__)
    f.__kwdefaults__=original.execute_fluid.__kwdefaults__;f._v10_evidence=evidence
    require(f.__code__ is original.execute_fluid.__code__ and f.__defaults__ is original.execute_fluid.__defaults__
        and f.__closure__ is original.execute_fluid.__closure__,'Exact original numerical code/defaults/closure required')
    return f
