"""Verify a FUTURE actual Fluent compile/probe receipt; never launches Fluent.

Receipt fields follow the previously executed compile_matched_udf.py contract.
The receipt/source/header/probe/library hashes must concern this new packet.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,csv,hashlib,json
import numpy as np
OUT=Path(__file__).resolve().parent
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compile-run',type=Path,required=True);a=p.parse_args()
 run=a.compile_run.resolve();receipt=json.loads((run/'execution_receipt.json').read_text(encoding='utf-8-sig'))
 assert receipt['actualExitCode']==0 and not receipt.get('timedOut',False)
 assert receipt['probeMarkerObserved'] and not receipt['journalErrorObserved']
 assert receipt['caseLoaded'] is False and receipt['gridMotionExecuted'] is False and receipt['flowIterationsPerformed'] is False
 assert receipt['sourceSha256']==sha(OUT/'recorded_surface_grid_motion_elastic12_v1.c')
 assert receipt['tableSha256']==sha(OUT/'recorded_surface_table.h')
 assert len(receipt['compiledLibraries'])==2
 for relative,digest in receipt['compiledLibraries'].items():
  path=(run/relative).resolve();assert path.is_relative_to(run) and sha(path)==digest
 target=run/'actual_current_Fluent_arithmetic_verification.json';assert not target.exists(),'Preserve existing verification'
 t=np.load(OUT/'recorded/times_s.npy',mmap_mode='r');xyz=np.load(OUT/'recorded/positions_world_m.npy',mmap_mode='r')
 maximum=0.;intervals=set();sides=set();seen_times=set();offsets=set();count=0
 with (run/'udf_interpolation_probe.csv').open(newline='',encoding='utf8') as f:
  for r in csv.DictReader(f):
   time=float(r['time_s']);side=int(r['side']);i=int(r['span_cell']);j=int(r['chord_cell']);u=float(r['u']);v=float(r['v']);off=float(r['normal_offset_m'])
   assert 0<=time<=.48 and side in [0,1] and 0<=i<20 and 0<=j<8
   k=max(0,min(int(np.searchsorted(t,time,side='right'))-1,len(t)-2));alpha=(time-t[k])/(t[k+1]-t[k])
   grid=(1-alpha)*xyz[k,side]+alpha*xyz[k+1,side]
   p00,p10,p01,p11=grid[i,j],grid[i+1,j],grid[i,j+1],grid[i+1,j+1]
   expected=(1-u)*(1-v)*p00+u*(1-v)*p10+(1-u)*v*p01+u*v*p11
   ds=(1-v)*(p10-p00)+v*(p11-p01);dc=(1-u)*(p01-p00)+u*(p11-p10);normal=np.cross(ds,dc);normal/=np.linalg.norm(normal);expected+=off*normal
   actual=np.array([float(r[k]) for k in ['x_m','y_m','z_m']]);assert np.isfinite(actual).all()
   maximum=max(maximum,float(np.max(np.abs(actual-expected))));intervals.add(int(r['interval']));sides.add(side);seen_times.add(time);offsets.add(off);count+=1
 checks={'actualNewFluentCompileExitZero':True,'bothHostAndNodeLibrariesSourceBound':True,'all7680Intervals':intervals==set(range(7680)),'all15361KnotAndMidpointTimes':len(seen_times)==15361,'bothWings':sides=={0,1},'all153610ProbeRows':count==153610,'declaredTestNormalOffsets':offsets=={0.,.0005,-.0005},'positionTolerance1e12M':maximum<=1e-12}
 result={'schema':'future-actual-Fluent-current-elastic12-arithmetic-verification-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'compileRun':str(run),'executionReceiptSha256':sha(run/'execution_receipt.json'),'csvSha256':sha(run/'udf_interpolation_probe.csv'),'packetExportManifestSha256':sha(OUT/'export_manifest.json'),'checks':checks,'allChecksPassed':all(checks.values()),'probeRows':count,'maximumPositionComponentErrorM':maximum,'actualFluentNodeMotionVerified':False,'actualFluidGridVelocityVerified':False,'CFDFlowIterations':0,'physicalValidation':False}
 target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(result,indent=2));return 0 if all(checks.values()) else 1
if __name__=='__main__':raise SystemExit(main())
