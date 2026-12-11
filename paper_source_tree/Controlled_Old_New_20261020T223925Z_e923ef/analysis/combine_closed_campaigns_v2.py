"""Combine only genuine closed native aerodynamic batches; never run a solver."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,json

def bind(p):
 p=Path(p).resolve();return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def check(b):assert bind(b['path'])==b,b['path']
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--closed-receipt',action='append',type=Path,required=True);p.add_argument('--analysis',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--support',type=Path,action='append',default=[]);a=p.parse_args()
 assert not a.out.exists(),'Closed receipts are immutable; choose a fresh output'
 analyses=read(a.analysis);assert analyses['newSHARPySolveByAnalysis']is False and analyses['physicalValidationEstablished']is False
 expected={bind(x)['sha256']for x in a.closed_receipt};observed={x['sha256']for x in analyses['closedCampaigns']};assert expected==observed
 rows=[read(x)for x in a.closed_receipt];count=0;bindings={};cases=[];terminals=[]
 for path,r in zip(a.closed_receipt,rows):
  assert r['schema']=='controlled-old-new-closed-campaign-v1'and r['status']=='completed'
  assert r['parentActualExitCode']==0 and r['ownershipReleased']is True and r['fullyCoupledSHARPyRerun']is False
  check(r['terminal']);t=read(r['terminal']['path']);assert t['exit_code']==0 and t['session_id']is None
  count+=r['newNativeAerodynamicRunsCompleted'];cases.extend(r['cases']);terminals.append(r['terminal'])
  for b in [bind(path),r['terminal'],*r['resultBindings']]:check(b);bindings[b['path']]=b
 assert count==len(cases)==analyses['completeCycle4Cases']==analyses['newNativeAerodynamicRunsCompleted']
 assert len({x['label']for x in cases})==count and all(x['completed']for x in cases)
 for b in analyses['resultBindings']:check(b)
 b=bind(a.analysis);bindings[b['path']]=b
 out=dict(schema='controlled-old-new-closed-campaign-v1',createdUtc=datetime.now(timezone.utc).isoformat(),status='completed',parentActualExitCode=0,ownershipReleased=True,newNativeAerodynamicRunsCompleted=count,fullyCoupledSHARPyRerun=False,replayCampaignFullyCoupled=False,physicalValidationEstablished=False,terminal=terminals[0],terminals=terminals,parentActualExitCodeInterpretation='All individually retained native batch parent commands actually returned0; no single new combined native execution is implied.',resultBindings=list(bindings.values()),analyses=[b],closedCampaigns=[bind(x)for x in a.closed_receipt],cases=cases,allRequestedCasesCompleted=True,scope='Four separately retained native aerodynamic batches with prescribed structural inputs; separate coupled confirmation is bound independently.',originalHistoricalResultsModified=False,newCFDRun=False)
 out['analyses'].extend(bind(x) for x in a.support);out['boundSupportingEvidenceDoesNotIncreaseNativeCaseCount']=True;out['combinerSource']=bind(__file__)
 a.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8');print(json.dumps(bind(a.out)))
if __name__=='__main__':main()

