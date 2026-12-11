"""Read-only CPU and memory measurement of identity-checked current ranks."""
import ctypes as c,json,time
from ctypes import wintypes as w
from parallel_capacity import K,snapshot,ft,live_owners
from owned_fluent import ROOT,save,resources,utc

def process_seconds(h):
    a,b,k,u=[w.FILETIME()for _ in range(4)]
    assert K.GetProcessTimes(h,c.byref(a),c.byref(b),c.byref(k),c.byref(u))
    return (ft(k)+ft(u))/1e7

def machine():
    i,k,u=[w.FILETIME()for _ in range(3)]
    assert K.GetSystemTimes(c.byref(i),c.byref(k),c.byref(u))
    return ft(i),ft(k),ft(u)

def main():
    receipts=sorted((ROOT/'analysis').glob('rank_CPU_isolation_*.json'))
    placement=json.loads(receipts[-1].read_text())
    assert placement['success']and placement['currentRankCount']==16
    handles=[];before=[];started=utc()
    try:
        for row in placement['before']:
            old=row['identity'];h,d=snapshot(old['pid']);assert h and d['live']and d['rawCreationFILETIME']==old['rawCreationFILETIME']
            handles.append(h);before.append((row['case'],d,process_seconds(h)))
        t0=time.perf_counter();m0=machine();time.sleep(15);elapsed=time.perf_counter()-t0;m1=machine()
        rows=[]
        for h,(case,d,p0)in zip(handles,before):
            assert K.WaitForSingleObject(h,0)==258
            rows.append(dict(case=case,pid=d['pid'],rawCreationFILETIME=d['rawCreationFILETIME'],CPUSecondsDuringWindow=process_seconds(h)-p0,allowedCPUMask=d['mask']))
        core_equivalents=sum(r['CPUSecondsDuringWindow']for r in rows)/elapsed
        delta=[a-b for a,b in zip(m1,m0)];whole=100*(1-delta[0]/(delta[1]+delta[2]))
        live,uncertain=live_owners();assert not uncertain
        result=dict(schema='actual-CPU-resource-boost-measurement-v1',startedUtc=started,finishedUtc=utc(),measurementSeconds=elapsed,logicalCores=24,actualRankCount=len(rows),actualLiveCases=[x['owner']['label']for x in live],rankCPUCoreEquivalents=core_equivalents,rankPercentOf24Cores=100*core_equivalents/24,wholeMachineCPUPercent=whole,resources=resources(),ranks=rows,oldRankCount=12,configuredRankIncreasePercent=100*(len(rows)/12-1),observedTimeToSolutionSpeedup=None,CFDPhysicsOrCriteriaChanged=False)
        p=ROOT/'analysis/resource_boost_actual_measurement.json';assert not p.exists();save(p,result)
        print(json.dumps({k:v for k,v in result.items()if k!='ranks'}),flush=True)
    finally:
        for h in handles:K.CloseHandle(h)

if __name__=='__main__':main()
