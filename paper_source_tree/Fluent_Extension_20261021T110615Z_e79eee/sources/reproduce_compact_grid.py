"""Reproduce the published nine-case C3 means from compact actual CSVs.

Python standard library only; no Fluent, native solver, invented loads, fitted
curves or experimental confidence intervals. By default this only reads data
and prints the independently recomputed means. Supply --data on another PC.
"""
from pathlib import Path
import argparse, bisect, csv, hashlib, json, math

def rows(path):
    with Path(path).open(newline='',encoding='utf-8-sig')as f:return list(csv.DictReader(f))
def interpolate(t,y,x):
    if x<t[0]and abs(x-t[0])<1e-12:return y[0]
    if x>t[-1]and abs(x-t[-1])<1e-12:return y[-1]
    i=bisect.bisect_left(t,x)
    if i<len(t)and t[i]==x:return y[i]
    assert 0<i<len(t),'Integration boundary outside genuine recorded clocks'
    return y[i-1]+(y[i]-y[i-1])*(x-t[i-1])/(t[i]-t[i-1])
def mean(t,y,a,b):
    assert all(math.isfinite(v)for v in t+y)and all(x<z for x,z in zip(t,t[1:]))
    inside=[(x,z)for x,z in zip(t,y)if a<x<b]
    q=[(a,interpolate(t,y,a))]+inside+[(b,interpolate(t,y,b))]
    return math.fsum((q[i+1][0]-q[i][0])*(q[i+1][1]+q[i][1])/2 for i in range(len(q)-1))/(b-a)
def truth(x):return str(x).lower()in ('true','1')

def main(data):
    manifest=json.loads((data/'data_manifest.json').read_text())
    for item in manifest['files']:
        p=data/item['name'];raw=p.read_bytes()
        assert len(raw)==item['bytes']and hashlib.sha256(raw).hexdigest()==item['sha256'],p.name
    expected=rows(data/'final_grid_summary.csv');native=rows(data/'native_C3_waveforms.csv')
    assert len(expected)==9 and len(native)==9*641
    result=[]
    for e in expected:
        case=e['case'];f=int(e['frequencyHz'].split('.')[0]);a,b=2/f,3/f
        n=[r for r in native if r['case']==case]
        assert len(n)==641 and [int(r['step'])for r in n]==list(range(1280,1921))
        nt=[float(r['time_s'])for r in n];ny=[float(r['Fz_N'])for r in n]
        # Tiny native endpoint representation differences are preserved. The
        # endpoints coincide with the requested bounds to floating precision.
        assert abs(nt[0]-a)<1e-14 and abs(nt[-1]-b)<1e-14
        native_mean=math.fsum((nt[i+1]-nt[i])*(ny[i+1]+ny[i])/2 for i in range(640))/(b-a)*1000
        fluid=rows(data/(case+'_actual_signed_loads.csv'));parts={}
        for part in ('pressure','viscous','total'):
            q=[r for r in fluid if r['wing_or_pair']=='pair'and r['part']==part]
            count=round(3/f/.00025)
            assert [int(r['absolute_step'])for r in q]==list(range(count+1))
            tt=[float(r['actual_time_s'])for r in q];yy=[float(r['Fz_N'])for r in q]
            assert all(abs(t-i*.00025)<1e-12 for i,t in enumerate(tt))
            parts[part]=mean(tt,yy,a,b)*1000
        assert abs(parts['pressure']+parts['viscous']-parts['total'])<2e-6
        assert abs(native_mean-float(e['nativeMeanMilliN']))<1e-8
        assert abs(parts['total']-float(e['fluentMeanMilliN']))<1e-8
        if case=='r070_f25':
            res=rows(data/(case+'_actual_residuals_prefix.csv'))
            late=[r for r in res if a+1e-12<float(r['flow_time_s'])<=b+1e-12]
            passed=sum(truth(r['strict_both_passed'])for r in late)
        else:
            res=json.loads((data/(case+'_actual_convergence.json')).read_text())['completedSteps']
            late=[r for r in res if a+1e-12<r['flowTimeS']<=b+1e-12]
            passed=sum(r['strictResidualAndExplicitMarkerPassed']for r in late)
        assert passed==int(e['thirdCycleStrictPass'])and len(late)==int(e['thirdCycleFluidEndpoints'])
        result.append(dict(case=case,nativeC3MeanMilliN=native_mean,fluentC3MeanMilliN=parts['total'],fluentPressureMeanMilliN=parts['pressure'],fluentViscousMeanMilliN=parts['viscous'],C3StrictResidualPass=f'{passed}/{len(late)}',sourceDataHashesVerified=True))
    print(json.dumps(dict(nineActualComparisonsReproduced=True,independentPhysicalValidationEstablished=False,independentExperimentalReplicatesAdded=False,cases=result),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=Path(__file__).resolve().parent/'data')
    main(p.parse_args().data)
