"""Unshifted same-clock signed-load comparison of closed Q7 controls."""
from pathlib import Path
import csv,json,hashlib,argparse,math
import numpy as np

def bind(p):
    p=Path(p).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def load(p):
    before=bind(p);rows=[json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines()]
    assert before==bind(p)
    tt=np.array([x['timeS'] for x in rows]);assert len(tt)>1 and np.all(np.diff(tt)>0) and np.isfinite(tt).all()
    values={}
    for wing in ['left','right','pair']:
        for kind in ['forces','moments']:
            for part,ip in [('pressure',0),('viscous',1),('total',2)]:
                for axis,ia in zip('xyz',range(3)):
                    name=f'{wing}_{kind}_{part}_{axis}'
                    a=np.array([x['signedLoads'][kind][wing][ip][ia] for x in rows]);assert np.isfinite(a).all()
                    values[name]=a
    return before,tt,values,rows
def compare(a,b,out):
    assert not out.exists();ba,ta,va,ra=load(a);bb,tb,vb,rb=load(b)
    assert len(ta)==len(tb) and np.max(np.abs(ta-tb))<=1e-12,'Only same-clock comparison accepted'
    assert ta[0]==0 and abs(ta[-1]-.01)<1e-12
    span=float(ta[-1]-ta[0]);out.mkdir()
    results=[]
    for k in va:
        x=va[k];y=vb[k];diff=y-x
        avg=lambda z:float(np.trapz(z,ta)/span)
        rms=math.sqrt(max(0,avg(x*x)))
        results.append(dict(channel=k,unit='N' if '_forces_' in k else 'N m',
          referenceMean=avg(x),candidateMean=avg(y),meanDifference=avg(diff),
          referenceRms=rms,differenceRms=math.sqrt(max(0,avg(diff*diff))),
          differenceRmsOverReferenceRms=(math.sqrt(max(0,avg(diff*diff)))/rms if rms>1e-12 else None),
          maxAbsoluteDifference=float(np.max(np.abs(diff))),referenceNearCancellation=rms<=1e-12))
    with (out/'signed_load_differences.csv').open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    summary=dict(schema='actual-unshifted-closed-q7-control-comparison-v1',referenceHistory=ba,candidateHistory=bb,
       source=bind(__file__),windowS=[float(ta[0]),float(ta[-1])],sampleCount=len(ta),phaseShiftFitted=False,
       channels=results,referenceStrictPassedSteps=sum(x.get('strictResidualAndMarkerPassed',False) for x in ra[1:]),
       candidateStrictPassedSteps=sum(x.get('strictResidualAndMarkerPassed',False) for x in rb[1:]),
       physicalAccuracyEstablished=False,gridIndependenceEstablished=False,
       interpretation='Conditional startup differences from actual recorded controls. Means are time-weighted over the same full window; no experimental confidence interval or settled-cycle claim.')
    (out/'comparison.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(dict(output=str(out),pairLift=next(x for x in results if x['channel']=='pair_forces_total_z'))))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--reference',type=Path,required=True);p.add_argument('--candidate',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();compare(a.reference,a.candidate,a.output)
