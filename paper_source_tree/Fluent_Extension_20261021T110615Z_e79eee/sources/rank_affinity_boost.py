"""CPU placement only for fresh, identity-checked current campaign MPI ranks."""
import argparse,ctypes as c,json,subprocess,uuid
from ctypes import wintypes as w
from datetime import datetime
from parallel_capacity import K,snapshot,identity,live_owners,read,byte_lock
from owned_fluent import ROOT,save,bind,utc

def topology():
    f=K.GetSystemCpuSetInformation;f.argtypes=[c.c_void_p,w.ULONG,c.POINTER(w.ULONG),w.HANDLE,w.ULONG];f.restype=w.BOOL
    n=w.ULONG();f(None,0,c.byref(n),None,0);assert n.value>0
    buf=c.create_string_buffer(n.value);assert f(buf,n,c.byref(n),None,0)
    raw=buf.raw[:n.value];i=0;result=[]
    while i<len(raw):
        size=int.from_bytes(raw[i:i+4],'little');kind=int.from_bytes(raw[i+4:i+8],'little');assert 8<=size<=len(raw)-i
        if kind==0:
            z=raw[i:i+size];result.append(dict(group=int.from_bytes(z[12:14],'little'),cpu=z[14],efficiencyClass=z[18]))
        i+=size
    return result

def apply_current(apply=True):
    handles=[];operations=[];before=[]
    record=dict(schema='current-campaign-rank-CPU-isolation-v1',startedUtc=utc(),applyRequested=apply,source=bind(__file__),solverRPC=False,processCountChanged=False,priorityChanged=False,physicalSettingsChanged=False,observedSpeedup=None)
    try:
        topo=topology();record['cpuSets']=topo
        classes={x['cpu']:x['efficiencyClass']for x in topo if x['group']==0}
        assert set(classes)==set(range(24))and all(classes[i]>classes[6]for i in (0,10,12,22))
        live,uncertain=live_owners();assert not uncertain
        owners=sorted(live,key=lambda x:x['owner']['startedUtc']);assert owners
        root_alive=any(x['owner']['label']=='r070_f20'for x in owners)
        root_cpus=[0,10,12,22];full=(1<<24)-1;reserved=sum(1<<x for x in root_cpus)
        shared=full^reserved if root_alive else full
        cmd="Get-CimInstance Win32_Process | Where-Object Name -eq 'fl_mpi2610.exe' | Select-Object -ExpandProperty ProcessId | ConvertTo-Json -Compress"
        p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],capture_output=True,text=True,check=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
        pids=json.loads(p.stdout);pids=pids if isinstance(pids,list)else[pids]
        opened=[]
        for pid in pids:
            h,d=snapshot(pid,change=apply)
            if h:opened.append((h,d));handles.append(h)
        for index,item in enumerate(owners):
            owner=item['owner'];start=datetime.fromisoformat(owner['startedUtc']).timestamp()
            end=min(start+30,datetime.fromisoformat(owners[index+1]['owner']['startedUtc']).timestamp())if index+1<len(owners)else start+30
            cortex=identity(owner['actualCortexPid']);assert cortex and cortex['live']and cortex['image'].lower().endswith('cx2610.exe')and 0<=cortex['creationUnix']-start<30
            ranks=sorted([(h,d)for h,d in opened if d['live']and start<=d['creationUnix']<end],key=lambda x:x[1]['rawCreationFILETIME'])
            assert len(ranks)==4,('Unique four-rank birth interval required',owner['label'],len(ranks))
            for rank,(h,d)in enumerate(ranks):
                assert d['image'].lower().endswith(r'\3ddp_node\fl_mpi2610.exe')
                wanted=(1<<root_cpus[rank])if owner['label']=='r070_f20'else shared
                before.append(dict(case=owner['label'],handleIndex=handles.index(h),identity=d,wantedMask=wanted))
        assert len(before)==4*len(owners)and len({x['identity']['pid']for x in before})==len(before)
        record.update(rootCaseStillLive=root_alive,reservedRootCPUs=root_cpus if root_alive else[],otherRankAllowedMask=shared,currentRankCount=len(before),before=before)
        if apply:
            for row in before:
                h=handles[row['handleIndex']];old=row['identity'];now=identity(old['pid'])
                assert now and now['live']and now['rawCreationFILETIME']==old['rawCreationFILETIME']and now['image']==old['image']
                if old['mask']==row['wantedMask']:continue
                assert K.SetProcessAffinityMask(h,row['wantedMask']),c.get_last_error()
                operation=dict(case=row['case'],pid=old['pid'],rawCreationFILETIME=old['rawCreationFILETIME'],beforeMask=old['mask'],afterMask=row['wantedMask']);operations.append(operation)
                actual=identity(old['pid']);assert actual['mask']==row['wantedMask']
        record.update(success=True,operations=operations,completedUtc=utc())
    except BaseException as error:
        # Optional placement cannot invalidate an actual CFD recording.
        rollback=[]
        for op in reversed(operations):
            row=next(x for x in before if x['identity']['pid']==op['pid']);now=identity(op['pid'])
            if now and now['live']and now['rawCreationFILETIME']==op['rawCreationFILETIME']:
                rollback.append(dict(pid=op['pid'],restored=bool(K.SetProcessAffinityMask(handles[row['handleIndex']],op['beforeMask']))))
        record.update(success=False,errorType=type(error).__name__,error=str(error),operations=operations,rollback=rollback,completedUtc=utc())
    finally:
        for h in handles:K.CloseHandle(h)
    target=ROOT/'analysis'/('rank_CPU_isolation_'+utc().replace(':','').replace('.','')+'_'+uuid.uuid4().hex[:6]+'.json');save(target,record)
    return dict(receipt=bind(target),success=record['success'],changedRanks=len(operations),currentRankCount=record.get('currentRankCount'),observedSpeedup=None)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');a=p.parse_args()
    with byte_lock(ROOT/'admission.lock'):result=apply_current(a.apply)
    print(json.dumps(result))
