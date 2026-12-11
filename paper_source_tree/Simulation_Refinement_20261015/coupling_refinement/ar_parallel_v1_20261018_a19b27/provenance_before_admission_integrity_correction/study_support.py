"""Source-only batch policy; frozen AR numerics and reviewed pair helpers retained."""
from pathlib import Path
import importlib.util,json,os,sys,uuid
ROOT=Path(__file__).resolve().parent;CPL=ROOT.parent;AR=CPL/'ar_f_v1_20261018';PAIR=CPL/'two_prefix_v1_20261018'
sys.dont_write_bytecode=True
sys.path.insert(0,str(PAIR));import owner_support as pair
sys.path.insert(0,str(AR));import ar_support as ar
load,write,sha,utc=pair.load,pair.write,pair.sha,pair.utc
SCHEMA='one-owner-ar-frequency-batch-v1';CHILD_SCHEMA='delegated-full-ar-frequency-case-v1'
LOCKS=tuple(dict.fromkeys((*pair.LOCKS,ROOT/'.native_ar_batch.lock')))
BACKEND_WALL_S=21600.;PARENT_WALL_S=22500.;BARRIER_S=180.;LIVE_D_GIB=16.
OUTPUT_FILES=('run_manifest.json','case.json','resolved_config.json','metrics.json','worker_ownership.json','history.csv','accepted_quarters.csv','sensitivity_assessment.json','coupling_residuals_vs_time.csv','raw_outputs/accepted_frames.jsonl.gz','raw_outputs/all_trial_evidence.jsonl.gz')

def binding(p):
    p=Path(p).resolve();return {'path':str(p),**pair.baseline.frozen.binding(p)}
def verify(values):pair.baseline.frozen.verify_bindings(values)
def rows():return load(AR/'study.json')['caseMatrix']
def source_bindings():
    values=pair.bindings();values.update(ar.source_bindings())
    ready=load(AR/'source_readiness.json');verify(ready['sourceBindings']);values.update(ready['sourceBindings'])
    values[str(AR/'source_readiness.json')]=binding(AR/'source_readiness.json')
    for p in [*ROOT.glob('*.py'),ROOT/'README.md',ROOT/'policy.json']:
        values[str(p.resolve())]=binding(p)
    if (ROOT/'source_readiness.json').exists():
        ready=load(ROOT/'source_readiness.json');verify(ready['sourceBindings']);values.update(ready['sourceBindings']);values[str(ROOT/'source_readiness.json')]=binding(ROOT/'source_readiness.json')
    verify(values);return values

def prefix_proof(path):
    """Read genuine CLOSED evidence, never execute its analyzer or resume a process."""
    p=Path(path).resolve()
    if p.parent!=PAIR/'runs' or not p.name.startswith('pair_'):raise ValueError('Use the actual closed reviewed two-prefix campaign')
    parent=load(p/'execution_receipt.json');terminal=load(p/'actual_retained_tool_terminal.json');assessment=load(p/'pair_assessment.json')
    if not(parent.get('schema')==pair.SCHEMA and parent.get('status')=='completed' and parent.get('actualDriverExitCode')==0 and parent.get('ownershipReleased') is True and parent.get('endedUtc') and terminal.get('exit_code')==0 and terminal.get('session_id') is None):raise ValueError('Actual closed parent tool terminal0 and ownership are required')
    verify(parent['sourceBindings'])
    if not(assessment.get('bothPassed') is True and assessment.get('bothNumericComparisonsPassed') is True and assessment.get('backendCallOverlapObserved') is True and assessment.get('backendCallWindowOverlapS',0)>0 and assessment.get('parentReceiptSha256')==sha(p/'execution_receipt.json') and assessment.get('actualParentTerminalSha256')==sha(p/'actual_retained_tool_terminal.json')):raise ValueError('Actual source-bound positive-overlap/numeric two-prefix assessment missing')
    spec=importlib.util.spec_from_file_location('read_only_pair_evidence_reader',PAIR/'analyze_pair.py');reader=importlib.util.module_from_spec(spec);spec.loader.exec_module(reader)
    if len(assessment.get('children',[]))!=2:raise ValueError('Exactly two completed prefix proofs required')
    bindings={str(p/n):binding(p/n) for n in ('execution_receipt.json','actual_retained_tool_terminal.json','pair_assessment.json','parent_ticket.json','child_registration.json')}
    for row in assessment['children']:
        campaign=Path(row['campaign']).resolve();reader.verify_child(campaign,parent,p)
        a=load(campaign/'parallel_prefix_assessment.json')
        if not(row.get('passed') is True and row.get('frames')==33 and row.get('quarters')==129 and row.get('assessmentSha256')==sha(campaign/'parallel_prefix_assessment.json') and a.get('admitFutureTemporal320Parallel12') is True and a.get('comparedAcceptedFrames')==33 and a.get('comparedNativeQuarters')==129 and a.get('absoluteTolerance')==1e-12 and a.get('relativeTolerance')==1e-10):raise ValueError('Closed immutable numerical prefix comparisons absent')
        for n in ('execution_receipt.json','actual_subprocess_exit.json','parallel_prefix_assessment.json'):bindings[str(campaign/n)]=binding(campaign/n)
    return {'campaign':str(p),'actualBoth32PrefixesPassed':True,'limitedScope':'32 intervals only; no mature-wake/general/full-case concurrency equivalence'},bindings

def closed_batch(path):
    p=Path(path).resolve()
    if p.parent!=ROOT/'runs' or not p.name.startswith('batch_'):raise ValueError('Use an explicit completed batch from this new wrapper')
    r=load(p/'execution_receipt.json');t=load(p/'actual_retained_tool_terminal.json')
    if not(r.get('schema')==SCHEMA and r.get('status')=='completed' and r.get('actualDriverExitCode')==0 and r.get('ownershipReleased') is True and r.get('endedUtc') and t.get('exit_code')==0 and t.get('session_id') is None):raise ValueError('Completed batch requires genuine actual parent terminal0/released ownership')
    verify(r['sourceBindings'])
    for item in r['cases']:
        for key in ('childExecutionReceiptBinding','actualSubprocessExitBinding'):
            b=item[key];verify({b['path']:{'sha256':b['sha256'],'bytes':b['bytes']}})
        verify(item['outputBindings']);c=Path(item['case']);m=load(c/'run_manifest.json');a=load(c/'sensitivity_assessment.json');o=load(c/'worker_ownership.json')
        actual=load(Path(item['campaign'])/'actual_subprocess_exit.json');child=load(Path(item['campaign'])/'execution_receipt.json')
        if not(actual.get('parentIdentity')==r['identity'] and actual.get('case')==str(c) and actual.get('exit_code')==0 and actual.get('nativeClosure',{}).get('proven') is True and child.get('status')=='completed' and child.get('actualDriverExitCode')==0 and child.get('ownershipReleased') is True and child.get('parentTicketSha256')==sha(p/'parent_ticket.json')):raise ValueError('Genuine source-bound retained child/native exit evidence required')
        if not(item.get('status')=='completed' and item.get('actualPopenExitCode')==0 and m.get('status')=='completed' and m.get('studyCase')==item['studyCase'] and m['metrics'].get('acceptedPhysicalIntervals')==1920 and m['metrics'].get('acceptedRecordedFrames')==1921 and m['metrics'].get('acceptedRecordedNativeQuarterRows')==7681 and a.get('admitNextCase') is True and o.get('nativeClosed') is True and o.get('actualDockerClientExitCode')==0):raise ValueError('Registry case is not an actual complete closed assessed three-cycle case')
    return r

def control_registry(path):
    p=Path(path).resolve();r=closed_batch(p)
    if r.get('stage')!='control' or len(r['cases'])!=1:raise ValueError('Fresh single full-control batch required')
    item=r['cases'][0];a=load(Path(item['case'])/'sensitivity_assessment.json')
    if not(item['studyCase']==next(x for x in rows() if x['control']) and a.get('control') is True and Path(a.get('reference','')).resolve()==ar.BASELINE and a['comparison'].get('comparedAcceptedFrames')==1921 and a['comparison'].get('allFieldsWithinFrozenSourceEquivalence') is True and a['comparison'].get('sourceEquivalenceRequired') is True and a['comparison'].get('absoluteTolerance')==1e-12 and a['comparison'].get('relativeTolerance')==1e-10 and a['telemetryComparison'].get('allQuarterAndEndpointTelemetryWithinFrozenSourceEquivalence') is True and a.get('interfaceStoppingCriteriaUnchanged') is True):raise ValueError('Actual fresh control all-field/quarter equivalence has not passed')
    return {'batch':str(p),'case':item['case'],'freshFullThreeCycleControlPassed':True,'assessmentSha256':sha(Path(item['case'])/'sensitivity_assessment.json')}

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
