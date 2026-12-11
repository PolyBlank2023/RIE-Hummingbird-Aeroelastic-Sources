"""Dry by default. Source-prepared full AR control, then explicit maximum-two-case batch."""
import argparse,json,os,subprocess,sys,time,traceback,uuid
from pathlib import Path
import study_support as s

def child(ticket_path,slot):
    ticket=s.load(ticket_path);deadline=time.monotonic()+s.BARRIER_S
    registration=Path(ticket['output'])/'child_registration.json'
    while not registration.exists():
        if time.monotonic()>deadline:raise TimeoutError('No retained child registration; no engine')
        time.sleep(.1)
    reg=s.load(registration);row=s.ticket_validate(ticket,slot,os.environ.get('RIE_AR_BATCH_TOKEN'),reg[slot]['retainedPopenPid'])
    s.parent_owned(ticket);s.verify(ticket['sourceBindings'])
    environment=row['environment'];campaign=Path(row['campaign']);case=Path(row['case'])
    if any(os.environ.get(k)!=v for k,v in environment.items()):raise ValueError('Private child environment changed')
    lease=s.load(Path(environment['NUMBA_CACHE_DIR']).parent/'lease.json')
    if lease.get('identity')!=ticket['identity']+':'+slot or lease.get('output')!=str(case) or lease.get('staleCacheReused') is not False or lease.get('sourceBindings')!=ticket['sourceBindings']:raise ValueError('Fresh cache lease/source mismatch')
    pool=s.pair.baseline.actual_pool_before_aero();backend=s.backend();backend.validate_generated_output_paths(case)
    s.write(campaign/'child_ready.json',{'slot':slot,'actualChildPid':os.getpid(),'actualParentPid':os.getppid(),'ticketSha256':s.sha(ticket_path),'actualPreAeroPool':pool,'engineLaunched':False})
    gate=Path(ticket['output'])/'release_start.json'
    while not gate.exists():
        s.parent_owned(ticket)
        if time.monotonic()>deadline:raise TimeoutError('No-engine barrier expired')
        time.sleep(.1)
    release=s.load(gate)
    if release.get('identity')!=ticket['identity'] or release.get('ticketSha256')!=s.sha(ticket_path):raise ValueError('Wrong fresh parent release')
    receipt={'schema':s.CHILD_SCHEMA,'identity':ticket['identity']+':'+slot,'status':'running','startedUtc':s.utc(),'case':str(case),'studyCase':row['studyCase'],'sourceBindings':ticket['sourceBindings'],'actualPreAeroPool':pool,'actualDriverExitCode':None,'ownershipReleased':False,'parentTicketSha256':s.sha(ticket_path)}
    s.write(campaign/'execution_receipt.json',receipt);code=1
    try:
        s.parent_owned(ticket)
        result=backend.run(case,steps_per_cycle=640,cycles=3,interval_limit=None,policy_path=s.CPL/'v3/coupling_policy.json',wall_budget_s=21600.,study_case=row['studyCase'])
        receipt['result']=result;s.verify(ticket['sourceBindings'])
        if result.get('status')!='completed':raise RuntimeError('Full three-cycle case failed; preserve and stop')
        receipt['status']='completed';code=0
    except BaseException as error:receipt.update(status='failed',failure={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()})
    finally:
        try:closure=s.pair.native_closure(case)
        except BaseException as error:closure={'proven':False,'error':str(error)}
        if not closure['proven']:receipt['status']='failed';code=1
        receipt.update(endedUtc=s.utc(),actualDriverExitCode=code,ownershipReleased=closure['proven'],nativeClosure=closure,globalLocksReleasedByChild=False)
        s.write(campaign/'execution_receipt.json',receipt)
    return code

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--launch',action='store_true');p.add_argument('--stage',choices=('control','cases'),default='control');p.add_argument('--case',action='append',default=[]);p.add_argument('--prefix-proof',type=Path);p.add_argument('--control-campaign',type=Path);p.add_argument('--completed-batch',type=Path,action='append',default=[]);p.add_argument('--child-ticket',type=Path);p.add_argument('--slot');a=p.parse_args(argv)
    if a.child_ticket:
        if a.launch or not a.slot:raise ValueError('Private child accepts only ticket/slot')
        return child(a.child_ticket,a.slot)
    selected=s.selected_rows(a.stage,a.case,a.completed_batch);sources=s.source_bindings()
    baseline=s.ar.baseline_closed();prefix=None;control=None;missing=[]
    if a.prefix_proof:prefix,extra=s.prefix_proof(a.prefix_proof);sources.update(extra)
    else:missing.append('Actual closed source-bound two-prefix numeric/overlap proof and genuine root terminal')
    if a.stage=='cases':
        if a.control_campaign:
            control=s.control_registry(a.control_campaign)
            for name in ('execution_receipt.json','actual_retained_tool_terminal.json'):sources[str(a.control_campaign.resolve()/name)]=s.binding(a.control_campaign.resolve()/name)
        else:missing.append('Fresh single full3cycle control, unchanged all-field/quarter assessment and genuine closed batch root terminal')
    locks=[str(x) for x in (*s.LOCKS,*s.pair.baseline.FOREIGN_LOCKS) if x.exists()]
    resources=s.ar.resources();plan={'schema':s.SCHEMA,'stage':a.stage,'selectedCases':selected,'sourceBindings':sources,'baseline':baseline,'prefixProof':prefix,'control':control,'missingActualAdmissionEvidence':missing,'existingOwnershipLocks':locks,'resources':resources,'fullCaseConcurrentEquivalenceEstablished':False,'allNineCasesFitClaimed':False,'automaticFollowingStage':False,'nativeLaunched':False}
    if not a.launch:print(json.dumps(plan,indent=2));return 0
    if missing:raise ValueError('Missing actual evidence: '+json.dumps(missing))
    ready=s.load(s.ROOT/'source_readiness.json');s.verify(ready['sourceBindings'])
    if not ready.get('sourceMockChecksPassed') or ready.get('nativeLaunched') is not False:raise ValueError('Reviewed source-only readiness required')
    if Path(sys.executable).resolve()!=s.pair.PYTHON.resolve() or locks:raise RuntimeError('Exact fresh interpreter and no existing ownership required')
    identity='arb12_'+uuid.uuid4().hex;output=s.ROOT/'runs'/('batch_'+uuid.uuid4().hex[:12]);output.mkdir(parents=True,exist_ok=False)
    receipt={**plan,'identity':identity,'output':str(output),'parentPid':os.getpid(),'startedUtc':s.utc(),'status':'admitting','actualDriverExitCode':None,'ownershipReleased':False,'cases':[]}
    s.write(output/'execution_receipt.json',receipt);owned=[];workers=[];streams=[];attempts=0;safe=True;code=1;started=time.monotonic()
    try:
        owned=s.acquire(identity);receipt['resourceAdmission']=s.resource_admission(len(selected));inventory=s.pair.inventory();s.pair.reject_foreign(inventory,{os.getpid(),os.getppid()});receipt['inventoryBeforeChildren']=inventory
        if (os.cpu_count() or 0)<24:raise RuntimeError('Reviewed pool12 concurrency requires24 logical CPUs')
        allowed={}
        for i,row in enumerate(selected):
            slot=str(i);campaign=s.AR/'runs'/('ap12_'+uuid.uuid4().hex[:12]);case=campaign/('c_'+uuid.uuid4().hex[:12]);campaign.mkdir(parents=True,exist_ok=False)
            environment=s.pair.baseline.fresh_environment(identity+':'+slot,case,sources)
            allowed[slot]={'token':uuid.uuid4().hex,'campaign':str(campaign),'case':str(case),'studyCase':row,'environment':environment}
        ticket={'schema':s.SCHEMA,'identity':identity,'output':str(output),'parentPid':os.getpid(),'stage':a.stage,'sourceBindings':sources,'allowlist':allowed,'controlCase':control['case'] if control else None,'prefixProof':prefix};s.ticket_validate(ticket)
        ticket_path=output/'parent_ticket.json';s.write(ticket_path,ticket);registration={}
        for slot,row in allowed.items():
            out=(Path(row['campaign'])/'case.stdout.log').open('w',encoding='utf-8');err=(Path(row['campaign'])/'case.stderr.log').open('w',encoding='utf-8');streams.extend([out,err])
            env={**os.environ,**row['environment'],'RIE_AR_BATCH_TOKEN':row['token']};command=[str(s.pair.PYTHON),'-B',str(Path(__file__).resolve()),'--child-ticket',str(ticket_path),'--slot',slot]
            attempts+=1;proc=subprocess.Popen(command,env=env,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));workers.append((slot,proc,row));registration[slot]={'retainedPopenPid':proc.pid,'command':command,'startedUtc':s.utc()}
        s.write(output/'child_registration.json',registration);receipt['retainedChildren']=registration;s.write(output/'execution_receipt.json',receipt);deadline=time.monotonic()+s.BARRIER_S
        while not all((Path(row['campaign'])/'child_ready.json').exists() for _,_,row in workers):
            if any(proc.poll() is not None for _,proc,_ in workers):raise RuntimeError('Child exited before no-engine barrier')
            if time.monotonic()>deadline:raise TimeoutError('No-engine preparation deadline exceeded')
            time.sleep(.25)
        s.parent_owned(ticket);receipt['resourceAtBarrier']=s.resource_admission(len(selected));inventory=s.pair.inventory();s.pair.reject_foreign(inventory,{os.getpid(),os.getppid(),*(proc.pid for _,proc,_ in workers)});receipt['inventoryBeforeRelease']=inventory
        s.write(output/'release_start.json',{'identity':identity,'ticketSha256':s.sha(ticket_path),'releasedUtc':s.utc(),'allReady':True});receipt.update(status='running',nativeLaunched=True);s.write(output/'execution_receipt.json',receipt)
        print(json.dumps({'phase':'full_ar_batch_started','output':str(output),'cases':[row['studyCase']['name'] for _,_,row in workers]}),flush=True)
        while any(proc.poll() is None for _,proc,_ in workers):
            s.pair.live_d_guard()
            if time.monotonic()-started>s.PARENT_WALL_S:raise TimeoutError('22500s parent execution guard exceeded')
            if any(proc.poll() not in (None,0) for _,proc,_ in workers):raise RuntimeError('One child failed; stop only remaining owned child and preserve both')
            time.sleep(.5)
        for slot,proc,row in workers:
            actual=proc.wait(timeout=1);closure=s.pair.native_closure(row['case']);child_receipt=s.load(Path(row['campaign'])/'execution_receipt.json')
            observation={'schema':'actual-retained-ar-subprocess-observation-v1','provenance':'Actual fresh parent Popen.wait, not unified-tool terminal','parentIdentity':identity,'slot':slot,'retainedPid':proc.pid,'exit_code':actual,'nativeClosure':closure,'case':row['case'],'observedUtc':s.utc()};s.write(Path(row['campaign'])/'actual_subprocess_exit.json',observation)
            if actual!=0 or not closure['proven'] or child_receipt.get('status')!='completed' or child_receipt.get('actualDriverExitCode')!=0:raise RuntimeError('Actual child/native/fullcase closure failed')
            assessment=s.analyze(Path(row['case']),s.ar.BASELINE if row['studyCase']['control'] else Path(control['case']),row['studyCase']['control'])
            if not assessment.get('admitNextCase'):raise RuntimeError('Fresh control equivalence failed; changed cases remain forbidden')
            item={'studyCase':row['studyCase'],'campaign':row['campaign'],'case':row['case'],'status':'completed','actualPopenExitCode':actual,'nativeClosure':closure,'outputBindings':{str(Path(row['case'])/n):s.binding(Path(row['case'])/n) for n in s.OUTPUT_FILES},'childExecutionReceiptBinding':s.binding(Path(row['campaign'])/'execution_receipt.json'),'actualSubprocessExitBinding':s.binding(Path(row['campaign'])/'actual_subprocess_exit.json')};receipt['cases'].append(item);s.write(output/'execution_receipt.json',receipt)
        names=[r['nativeClosure']['ownership']['containerName'] for r in receipt['cases']]
        if len(set(names))!=len(workers):raise RuntimeError('Native container identities aliased')
        receipt['actualDistinctContainerNames']=names;s.verify(sources);receipt['status']='completed';code=0
    except BaseException as error:receipt.update(status='failed',failure={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()})
    finally:
        if attempts!=len(workers):safe=False;receipt['unprovenLaunchClosure']={'attempts':attempts,'retainedHandles':len(workers),'requiredAction':'Fresh actual process/container inventory; never kill an unowned PID'}
        cleanup=[]
        for slot,proc,row in workers:
            try:r=s.pair.cleanup_child(proc,row['case'],receipt['startedUtc'],(output/'release_start.json').exists());cleanup.append({'slot':slot,**r});safe &= r['closureProven']
            except BaseException as error:safe=False;cleanup.append({'slot':slot,'closureProven':False,'error':str(error)})
            path=Path(row['campaign'])/'actual_subprocess_exit.json'
            if proc.poll() is not None and not path.exists():s.write(path,{'schema':'actual-retained-ar-subprocess-observation-v1','provenance':'Actual fresh parent Popen.wait during failure cleanup','parentIdentity':identity,'slot':slot,'retainedPid':proc.pid,'exit_code':proc.wait(timeout=1),'case':row['case'],'failureCleanupObservation':True,'observedUtc':s.utc()})
        receipt['ownedCleanup']=cleanup
        try:s.verify(sources)
        except BaseException as error:safe=False;receipt['sourceClosureError']=str(error)
        if safe:s.pair.baseline.release(owned,identity)
        else:receipt.update(status='failed',retainedOwnershipLocks=list(map(str,owned)));code=1
        for stream in streams:stream.close()
        receipt.update(endedUtc=s.utc(),actualDriverExitCode=code,ownershipReleased=bool(safe),resourcesAtExit=s.ar.resources(),automaticFollowingStage=False);s.write(output/'execution_receipt.json',receipt)
    print(json.dumps({'output':str(output),'status':receipt['status'],'actualDriverExitCode':code,'ownershipReleased':safe,'automaticFollowingStage':False}),flush=True);return code
if __name__=='__main__':raise SystemExit(main())
