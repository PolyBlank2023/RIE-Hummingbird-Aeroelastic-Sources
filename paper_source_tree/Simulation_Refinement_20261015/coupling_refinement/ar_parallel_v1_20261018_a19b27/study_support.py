"""Source-only batch policy; frozen AR numerics and reviewed pair helpers retained."""
from pathlib import Path
import importlib.util,json,os,sys,uuid,math
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent;AR=CPL/'ar_f_v1_20261018';PAIR=CPL/'two_prefix_v1_20261018'
sys.dont_write_bytecode=True
sys.path.insert(0,str(PAIR));import owner_support as pair
sys.path.insert(0,str(AR));import ar_support as ar
load,write,sha,utc=pair.load,pair.write,pair.sha,pair.utc
SCHEMA='one-owner-ar-frequency-batch-v1';CHILD_SCHEMA='delegated-full-ar-frequency-case-v1'
LOCKS=tuple(dict.fromkeys((*pair.LOCKS,ROOT/'.native_ar_batch.lock')))
BACKEND_WALL_S=21600.;PARENT_WALL_S=22500.;BARRIER_S=180.;LIVE_D_GIB=16.
OUTPUT_FILES=('run_manifest.json','case.json','resolved_config.json','metrics.json','worker_ownership.json','history.csv','accepted_quarters.csv','sensitivity_assessment.json','coupling_residuals_vs_time.csv','raw_outputs/accepted_frames.jsonl.gz','raw_outputs/all_trial_evidence.jsonl.gz')
PHYSICAL_GROUPS={'forceWorldN','momentAboutCgWorldNm','meshesWorldM','cgWorldM','wings','actualNativeForceAssemblyParts','liveStructuralStates','loadTransfer','elasticMotionInput/elasticMeshWorldM','elasticMotionInput/elasticRateWorldMps','experimentalTemporalDiagnostics/actualMovementReturnValuesPteraMps','experimentalTemporalDiagnostics/actualGammaDerivativeNumeratorM2ps','elasticVelocityEvidence/actualPerPointReturn'}

def binding(p):
    p=Path(p).resolve();return {'path':str(p),**pair.baseline.frozen.binding(p)}
def verify(values):pair.baseline.frozen.verify_bindings(values)
def rows():return load(AR/'study.json')['caseMatrix']
def source_bindings(include_readiness=True):
    values=pair.bindings();values.update(ar.source_bindings())
    ready=load(AR/'source_readiness.json');verify(ready['sourceBindings']);values.update(ready['sourceBindings'])
    values[str(AR/'source_readiness.json')]=binding(AR/'source_readiness.json')
    for p in [*ROOT.glob('*.py'),ROOT/'README.md',ROOT/'policy.json']:
        values[str(p.resolve())]=binding(p)
    if include_readiness and (ROOT/'source_readiness.json').exists():
        ready=load(ROOT/'source_readiness.json');verify(ready['sourceBindings']);values.update(ready['sourceBindings']);values[str(ROOT/'source_readiness.json')]=binding(ROOT/'source_readiness.json')
    verify(values);return values

def require_sources(recorded,required):
    if not recorded or not required or not set(required).issubset(recorded):raise ValueError('Complete current source closure required; empty/truncated bindings forbidden')
    for p,b in required.items():
        if recorded[p].get('sha256')!=b['sha256'] or recorded[p].get('bytes')!=b['bytes']:raise ValueError('Recorded source closure differs from current protected input')
    verify(recorded)

def actual_terminal(t):
    if not(t.get('schema')=='actual-retained-command-terminal-v1' and t.get('exit_code')==0 and t.get('session_id') is None and isinstance(t.get('originalRetainedSession'),int) and t['originalRetainedSession']>0 and isinstance(t.get('chunk_id'),str) and t['chunk_id'] and t.get('observedUtc')):raise ValueError('Genuine structurally complete root retained-tool terminal0 required')

def native_absence(closure,own):
    name=own.get('containerName','')
    if not(name.startswith('v5-coupling-guard-') and own.get('createdByThisFreshBackend') is True and own.get('nativeClosed') is True and own.get('actualDockerClientExitCode')==0 and own.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is True and closure.get('proven') is True and closure.get('ownership',{}).get('containerName')==name and closure.get('ownership',{}).get('nativeClosed') is True and closure.get('ownership',{}).get('actualDockerClientExitCode')==0 and closure.get('freshContainerAbsence',{}).get('confirmedAbsent') is True):raise ValueError('Actual native identity, exit0 and observed container absence required')
    return name

def expected_case(row):
    values=load(ar.frozen.V4/'03_cases/configs/bdf2_time_320_12cycles_bounded.json')
    values.update(steps_per_cycle=640,cycle_count=3,case_dat=row['caseDat'],frequency_hz=row['frequencyHz']);return values

def assessment_fields(a,control):
    groups=a.get('comparison',{}).get('allPhysicalNumericFields',{})
    if set(groups)!=PHYSICAL_GROUPS or a['comparison'].get('sourceEquivalenceRequired') is not control:raise ValueError('Complete thirteen physical comparison families required')
    for value in groups.values():
        if not(value.get('scalarComparisons',0)>0 and all(isinstance(value.get(k),(int,float)) and math.isfinite(value[k]) and value[k]>=0 for k in ('maximumAbsDifference','rmsDifference')) and (not control or value.get('withinFrozenSourceEquivalence') is True)):raise ValueError('Incomplete/nonfinite physical comparison family')
    telemetry=a.get('telemetryComparison',{}).get('fields',{})
    if set(telemetry)!={'history.csv','accepted_quarters.csv'}:raise ValueError('Both complete endpoint and quarter telemetry comparisons required')
    for name in telemetry:
        with (ar.BASELINE/name).open(encoding='utf-8-sig') as f:columns=set(f.readline().strip().split(','))
        if set(telemetry[name])!=columns or any(not isinstance(v.get('maxAbsDifference'),(int,float)) or not math.isfinite(v['maxAbsDifference']) or v['maxAbsDifference']<0 or (control and v.get('withinFrozenSourceEquivalence') is not True) for v in telemetry[name].values()):raise ValueError('Complete finite current endpoint/quarter comparison columns required')

def prefix_proof(path):
    """Read genuine CLOSED evidence, never execute its analyzer or resume a process."""
    p=Path(path).resolve()
    if p.parent!=PAIR/'runs' or not p.name.startswith('pair_'):raise ValueError('Use the actual closed reviewed two-prefix campaign')
    parent=load(p/'execution_receipt.json');terminal=load(p/'actual_retained_tool_terminal.json');assessment=load(p/'pair_assessment.json')
    if not(parent.get('schema')==pair.SCHEMA and parent.get('status')=='completed' and parent.get('actualDriverExitCode')==0 and parent.get('ownershipReleased') is True and parent.get('endedUtc')):raise ValueError('Actual closed parent tool terminal0 and ownership are required')
    actual_terminal(terminal);require_sources(parent['sourceBindings'],pair.bindings())
    ticket=load(p/'parent_ticket.json');registration=load(p/'child_registration.json');pair.isolation_ticket(ticket)
    if not(ticket.get('schema')==pair.SCHEMA and ticket.get('identity')==parent['identity'] and ticket.get('parentPid')==parent['parentPid'] and Path(ticket['output']).resolve()==p and ticket['sourceBindings']==parent['sourceBindings'] and set(registration)=={'a','b'}):raise ValueError('Exact two-slot parent ticket/registration required')
    expected={Path(v['campaign']).resolve():slot for slot,v in ticket['allowlist'].items()}
    if len(expected)!=2 or len({Path(v['case']).resolve() for v in ticket['allowlist'].values()})!=2:raise ValueError('Distinct both-ticket prefix cases required')
    observed=parent.get('children',[])
    if len(observed)!=2 or {x.get('slot') for x in observed}!={'a','b'}:raise ValueError('Actual observations must cover both exact prefix slots')
    if not(assessment.get('bothPassed') is True and assessment.get('bothNumericComparisonsPassed') is True and assessment.get('backendCallOverlapObserved') is True and assessment.get('backendCallWindowOverlapS',0)>0 and assessment.get('parentReceiptSha256')==sha(p/'execution_receipt.json') and assessment.get('actualParentTerminalSha256')==sha(p/'actual_retained_tool_terminal.json')):raise ValueError('Actual source-bound positive-overlap/numeric two-prefix assessment missing')
    children=assessment.get('children',[])
    if len(children)!=2 or {Path(x['campaign']).resolve() for x in children}!=set(expected):raise ValueError('Prefix assessment must cover both distinct exact ticket campaigns')
    spec=importlib.util.spec_from_file_location('read_only_pair_evidence_reader',PAIR/'analyze_pair.py');reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
    bindings={str(p/n):binding(p/n) for n in ('execution_receipt.json','actual_retained_tool_terminal.json','pair_assessment.json','parent_ticket.json','child_registration.json')}
    names=[]
    for row in children:
        campaign=Path(row['campaign']).resolve();reader.verify_child(campaign,parent,p)
        slot=expected[campaign];allowed=ticket['allowlist'][slot];actual=load(campaign/'actual_subprocess_exit.json');child=load(campaign/'execution_receipt.json');case=Path(allowed['case']).resolve()
        if campaign.parent!=pair.baseline.EV/'runs' or not campaign.name.startswith('p12_') or case.parent!=campaign or actual.get('slot')!=slot or actual.get('retainedPid')!=registration[slot]['retainedPopenPid'] or actual.get('case')!=str(case) or actual!=next(x for x in observed if x['slot']==slot) or child['sourceBindings']!=parent['sourceBindings']:raise ValueError('Prefix actual slot/case/Popen/source linkage mismatch')
        own=load(case/'worker_ownership.json');names.append(native_absence(actual['nativeClosure'],own))
        a=load(campaign/'parallel_prefix_assessment.json')
        if not(row.get('passed') is True and row.get('frames')==33 and row.get('quarters')==129 and row.get('assessmentSha256')==sha(campaign/'parallel_prefix_assessment.json') and a.get('admitFutureTemporal320Parallel12') is True and a.get('comparedAcceptedFrames')==33 and a.get('comparedNativeQuarters')==129 and a.get('absoluteTolerance')==1e-12 and a.get('relativeTolerance')==1e-10):raise ValueError('Closed immutable numerical prefix comparisons absent')
        adapter=a.get('evidenceLayerAdapter',{})
        if not(a.get('campaignReceiptSha256')==sha(campaign/'execution_receipt.json') and a.get('actualTerminalSha256')==sha(campaign/'actual_subprocess_exit.json') and adapter.get('actualParentToolTerminalSha256')==sha(p/'actual_retained_tool_terminal.json') and adapter.get('actualChildExitSha256')==sha(campaign/'actual_subprocess_exit.json') and adapter.get('immutableAnalyzerSha256')==sha(CPL/'parallel12_v1_20261018/analyze_prefix.py') and a.get('allRecordedNumericPhysicalFields') and a.get('endpointAndQuarterFields') and all(v.get('passed') is True for field in ('allRecordedNumericPhysicalFields','endpointAndQuarterFields') for v in a[field].values())):raise ValueError('Prefix numeric assessment/actual parent-child terminal provenance incomplete')
        for n in ('execution_receipt.json','actual_subprocess_exit.json','parallel_prefix_assessment.json'):bindings[str(campaign/n)]=binding(campaign/n)
        bindings[str(case/'worker_ownership.json')]=binding(case/'worker_ownership.json')
    if len(set(names))!=2:raise ValueError('Two actual distinct prefix native container identities required')
    return {'campaign':str(p),'actualBoth32PrefixesPassed':True,'limitedScope':'32 intervals only; no mature-wake/general/full-case concurrency equivalence'},bindings

def closed_batch(path):
    p=Path(path).resolve()
    if p.parent!=ROOT/'runs' or not p.name.startswith('batch_'):raise ValueError('Use an explicit completed batch from this new wrapper')
    r=load(p/'execution_receipt.json');t=load(p/'actual_retained_tool_terminal.json')
    if not(r.get('schema')==SCHEMA and r.get('status')=='completed' and r.get('actualDriverExitCode')==0 and r.get('ownershipReleased') is True and r.get('endedUtc') and r.get('stage') in ('control','cases') and Path(r['output']).resolve()==p):raise ValueError('Completed batch requires genuine actual parent terminal0/released ownership')
    actual_terminal(t);require_sources(r['sourceBindings'],source_bindings())
    ticket=load(p/'parent_ticket.json');reg=load(p/'child_registration.json');release=load(p/'release_start.json');ticket_validate(ticket)
    if not(ticket.get('identity')==r['identity'] and ticket.get('parentPid')==r['parentPid'] and Path(ticket['output']).resolve()==p and ticket.get('stage')==r['stage'] and ticket['sourceBindings']==r['sourceBindings'] and set(reg)==set(ticket['allowlist']) and r.get('retainedChildren')==reg and release.get('identity')==r['identity'] and release.get('ticketSha256')==sha(p/'parent_ticket.json') and release.get('allReady') is True):raise ValueError('Exact batch ticket/registration/release provenance required')
    expected={Path(v['campaign']).resolve():slot for slot,v in ticket['allowlist'].items()}
    if len(r.get('cases',[]))!=len(expected) or {Path(x['campaign']).resolve() for x in r['cases']}!=set(expected):raise ValueError('Completed cases must uniquely cover exact parent allowlist')
    if r['stage']=='control' and len(expected)!=1:raise ValueError('Fresh control must run alone')
    evidence={str(p/n):binding(p/n) for n in ('execution_receipt.json','actual_retained_tool_terminal.json','parent_ticket.json','child_registration.json','release_start.json')};names=[]
    for item in r['cases']:
        campaign=Path(item['campaign']).resolve();slot=expected[campaign];allowed=ticket['allowlist'][slot];c=Path(item['case']).resolve()
        if campaign.parent!=AR/'runs' or not campaign.name.startswith('ap12_') or not c.name.startswith('c_') or c.parent!=campaign or c!=Path(allowed['case']).resolve() or item['studyCase']!=allowed['studyCase']:raise ValueError('Canonical AR ap12_/case/matrix namespace required')
        required_outputs={str(c/n) for n in OUTPUT_FILES}
        if set(item.get('outputBindings',{}))!=required_outputs:raise ValueError('Exact complete output binding set required; empty/truncated/extra records forbidden')
        for key in ('childExecutionReceiptBinding','actualSubprocessExitBinding'):
            b=item[key];expected_path=campaign/('execution_receipt.json' if key=='childExecutionReceiptBinding' else 'actual_subprocess_exit.json')
            if Path(b['path']).resolve()!=expected_path:raise ValueError('Child receipt binding points outside exact retained campaign')
            verify({b['path']:{'sha256':b['sha256'],'bytes':b['bytes']}});evidence[str(expected_path)]=binding(expected_path)
        verify(item['outputBindings']);evidence.update(item['outputBindings']);m=load(c/'run_manifest.json');a=load(c/'sensitivity_assessment.json');o=load(c/'worker_ownership.json');metrics=load(c/'metrics.json')
        actual=load(Path(item['campaign'])/'actual_subprocess_exit.json');child=load(Path(item['campaign'])/'execution_receipt.json')
        ready=load(campaign/'child_ready.json');evidence[str(campaign/'child_ready.json')]=binding(campaign/'child_ready.json')
        pid=reg[slot]['retainedPopenPid'];driver=ready.get('actualChildPid');parent=ready.get('actualParentPid')
        command=[str(pair.PYTHON),'-B',str(ROOT/'run_batch.py'),'--child-ticket',str(p/'parent_ticket.json'),'--slot',slot]
        if reg[slot].get('command')!=command or not isinstance(pid,int) or pid<=0 or child.get('actualPreAeroPool',{}).get('actualNumbaPoolBeforeAeroKernelImport')!=12 or child.get('actualPreAeroPool',{}).get('aeroKernelImportedAtObservation') is not False:raise ValueError('Exact retained launch command and actual pre-aero pool observation required')
        if not(actual.get('schema')=='actual-retained-ar-subprocess-observation-v1' and actual.get('slot')==slot and actual.get('retainedPid')==pid and actual.get('parentIdentity')==r['identity'] and actual.get('case')==str(c) and actual.get('exit_code')==0 and child.get('schema')==CHILD_SCHEMA and child.get('identity')==r['identity']+':'+slot and child.get('driverPid')==driver and (driver==pid or parent==pid) and ready.get('slot')==slot and ready.get('engineLaunched') is False and ready.get('ticketSha256')==sha(p/'parent_ticket.json') and child.get('studyCase')==item['studyCase'] and child.get('case')==str(c) and child.get('status')=='completed' and child.get('actualDriverExitCode')==0 and child.get('ownershipReleased') is True and child.get('endedUtc') and child.get('parentTicketSha256')==sha(p/'parent_ticket.json')):raise ValueError('Genuine source-bound retained child/Popen registration lineage required')
        if child.get('sourceBindings')!=r['sourceBindings']:raise ValueError('Child source closure must equal exact current parent closure')
        require_sources(m.get('sourceBindings'),ar.source_bindings())
        if load(c/'case.json')!=expected_case(item['studyCase']) or load(c/'resolved_config.json')!=m.get('resolvedConfig') or m.get('explicitLimitedPrefix') is not False or m.get('requestedFullResearchIntervals')!=1920 or m.get('requestedExecutedIntervals')!=1920 or metrics.get('completeFullResearchHorizon') is not True:raise ValueError('Exact full three-cycle canonical inputs/resolved provenance required')
        assessment_fields(a,item['studyCase']['control'])
        names.append(native_absence(actual['nativeClosure'],o));native_absence(item.get('nativeClosure',{}),o);native_absence(child.get('nativeClosure',{}),o)
        if not(item.get('status')=='completed' and item.get('actualPopenExitCode')==0 and m.get('schema')=='native-fixed-area-ar-frequency-coupled-v1' and m.get('status')=='completed' and m.get('studyCase')==item['studyCase'] and all(metrics.get(k)==v and m['metrics'].get(k)==v for k,v in {'acceptedPhysicalIntervals':1920,'acceptedRecordedFrames':1921,'acceptedRecordedNativeQuarterRows':7681}.items()) and metrics.get('completeRequestedExecutedHorizon') is True and a.get('schema')=='closed-ar-frequency-startup-analysis-v1' and Path(a.get('case','')).resolve()==c and a.get('studyCase')==item['studyCase'] and a.get('control')==item['studyCase']['control'] and a.get('admitNextCase') is True and a.get('interfaceStoppingCriteriaUnchanged') is True and a.get('summary',{}).get('finiteRecordingPassed') is True and a.get('comparison',{}).get('comparedAcceptedFrames')==1921 and a['comparison'].get('absoluteTolerance')==1e-12 and a['comparison'].get('relativeTolerance')==1e-10 and a['comparison'].get('criteriaSha256')==sha(ar.CRITERIA)):raise ValueError('Actual complete assessed full-case identity/criteria/provenance required')
        expected_ref=ar.BASELINE if item['studyCase']['control'] else Path(ticket['controlCase']).resolve()
        if Path(a.get('reference','')).resolve()!=expected_ref:raise ValueError('Assessment reference differs from source-gated exact control')
    if len(set(names))!=len(expected):raise ValueError('Distinct actual native container identities required')
    r['_validatedEvidenceBindings']={**r['sourceBindings'],**evidence}
    return r

def control_registry(path):
    p=Path(path).resolve();r=closed_batch(p)
    if r.get('stage')!='control' or len(r['cases'])!=1:raise ValueError('Fresh single full-control batch required')
    item=r['cases'][0];a=load(Path(item['case'])/'sensitivity_assessment.json')
    if not(item['studyCase']==next(x for x in rows() if x['control']) and a.get('control') is True and Path(a.get('reference','')).resolve()==ar.BASELINE and a['comparison'].get('comparedAcceptedFrames')==1921 and a['comparison'].get('allFieldsWithinFrozenSourceEquivalence') is True and a['comparison'].get('sourceEquivalenceRequired') is True and a['comparison'].get('absoluteTolerance')==1e-12 and a['comparison'].get('relativeTolerance')==1e-10 and a['telemetryComparison'].get('allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence') is True and a.get('interfaceStoppingCriteriaUnchanged') is True):raise ValueError('Actual fresh control all-field/quarter equivalence has not passed')
    return {'batch':str(p),'case':item['case'],'freshFullThreeCycleControlPassed':True,'assessmentSha256':sha(Path(item['case'])/'sensitivity_assessment.json'),'evidenceBindings':r['_validatedEvidenceBindings']}

def selected_rows(stage,names,completed=()):
    matrix={r['name']:r for r in rows()}
    done=set()
    for p in completed:
        for x in closed_batch(p)['cases']:
            if x['studyCase']['name'] in done:raise ValueError('Duplicate completed scientific case references')
            done.add(x['studyCase']['name'])
    if stage=='control':
        if names:raise ValueError('Control stage has exactly one fixed fresh control')
        return [matrix['r070_f25']]
    if not 1<=len(names)<=2 or len(set(names))!=len(names):raise ValueError('Explicit one or two independent cases only; no automatic whole matrix')
    if any(n not in matrix or matrix[n]['control'] or n in done for n in names):raise ValueError('Unknown/control/already-completed case cannot be selected for a changed-case batch')
    return [matrix[n] for n in names]

def resource_admission(count,observed=None):
    if count not in (1,2):raise ValueError('One or two case admission only')
    r=ar.resources() if observed is None else observed;p=load(AR/'study.json')['resources']
    floor={'availablePhysicalGiB':24. if count==2 else 20.,'commitHeadroomGiB':20. if count==2 else 18.,'DfreeGiB':50.}
    if any(r[k]<v for k,v in floor.items()):raise RuntimeError('Per-batch memory/commit/storage admission failed: '+json.dumps({'actual':r,'minimum':floor}))
    return {'observed':r,'minimum':floor,'selectedCases':count,'expectedSelectedCostPlusReserveGiB':count*p['forecastExpectedPerCaseGiB']+p['reserveGiB']+p['transientCacheAllowanceGiB'],'worstIterationSelectedCostPlusReserveGiB':count*p['forecastPerCaseGiB']+p['reserveGiB']+p['transientCacheAllowanceGiB'],'forecastIsNotPreallocationOrCompressionBound':True,'allNineCasesFitClaimed':False,'liveReserveGiB':16.}

def acquire(identity):
    owned=[]
    try:
        if any(p.exists() for p in pair.baseline.FOREIGN_LOCKS):raise RuntimeError('Foreign ownership exists')
        for p in LOCKS:
            with p.open('x',encoding='utf-8') as f:json.dump({'identity':identity,'pid':os.getpid(),'createdUtc':utc(),'purpose':'One fresh parent; maximum two independently delegated full AR cases'},f)
            owned.append(p)
        return owned
    except BaseException:pair.baseline.release(owned,identity);raise

def parent_owned(ticket):
    for p in LOCKS:
        r=load(p)
        if r.get('identity')!=ticket['identity'] or r.get('pid')!=ticket['parentPid']:raise RuntimeError('Parent no longer owns exact global leases')
    if any(p.exists() for p in pair.baseline.FOREIGN_LOCKS):raise RuntimeError('Foreign ownership appeared')

def ticket_validate(ticket,slot=None,token=None,retained_pid=None,pid=None,ppid=None):
    if ticket.get('schema')!=SCHEMA or ticket.get('stage') not in ('control','cases') or not 1<=len(ticket.get('allowlist',{}))<=2:raise ValueError('Exactly one or two allowlisted slots and declared stage required')
    entries=list(ticket['allowlist'].values())
    if ticket['stage']=='control' and (len(entries)!=1 or not entries[0]['studyCase']['control']):raise ValueError('Control must be alone')
    if ticket['stage']=='cases' and (any(r['studyCase']['control'] for r in entries) or not ticket.get('controlCase')):raise ValueError('Changed cases require prior actual control')
    for key in ('token','campaign','case'):
        if len({r[key] for r in entries})!=len(entries):raise ValueError('Case identity/path aliases')
    for key in ('TEMP','TMP','NUMBA_CACHE_DIR','MPLCONFIGDIR'):
        paths=[Path(r['environment'][key]).resolve() for r in entries]
        if len(set(paths))!=len(paths) or any(p.drive.lower()!='d:' for p in paths):raise ValueError('Fresh independent D cache paths required')
    expected={r['name']:r for r in rows()}
    for r in entries:
        c=Path(r['campaign']).resolve();case=Path(r['case']).resolve()
        if c.parent!=AR/'runs' or not c.name.startswith('ap12_') or case.parent!=c or r['studyCase']!=expected.get(r['studyCase']['name']):raise ValueError('Output/studyCase escaped exact original AR contract')
        env=r['environment']
        if env.get('NUMBA_NUM_THREADS')!='12' or any(env.get(k)!='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')):raise ValueError('Exact prospective pool12/BLAS1 environment required')
    if slot is not None:
        pid=os.getpid() if pid is None else pid;ppid=os.getppid() if ppid is None else ppid
        if slot not in ticket['allowlist']:raise ValueError('Unlisted child')
        r=ticket['allowlist'][slot]
        if token!=r['token'] or retained_pid is None or (pid!=retained_pid and ppid!=retained_pid):raise ValueError('Fresh retained Popen/token lineage required')
        return r
    return True

def backend():
    spec=importlib.util.spec_from_file_location('immutable_ar_full_case_backend',AR/'coupled_backend_ar.py');m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m

def analyze(case,reference,control):
    spec=importlib.util.spec_from_file_location('immutable_ar_closed_analyzer',AR/'analyze_study.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m.analyze(case,reference,control=control)
