"""Analyze the genuine matching three-cycle prefix; no new CFD result invented."""
from pathlib import Path
import csv,json,math
import numpy as np
from owned_fluent import ROOT,bind,save,utc
BASE=Path('D:/A_paper_revision_RIE/RINENG_Rev27_Fluent_Comparison_20261019T173652Z_7fb574/simulation_evidence/cfd_actual12')
SOURCE=BASE/'normalized/actual_mixedcap_signed_world_loads.csv'
RES=BASE/'residuals/completed_timestep_last_residuals.csv'
def main():
 prefix=ROOT/'motion/r070_f25/baseline25_prefix_comparison.json';check=json.loads(prefix.read_text())
 assert all(check[k]for k in ('positionsBitwiseEqual','timesBitwiseEqual','signedPairFzBitwiseEqual'))
 for k in ('positionsMaxAbsDifferenceM','timesMaxAbsDifferenceS','signedPairFzMaxAbsDifferenceN'):assert check[k]==0
 out=ROOT/'analysis/r070_f25_reused_prefix';out.mkdir()
 with SOURCE.open(newline='')as f:rows=list(csv.DictReader(f))
 rows=[r for r in rows if int(r['absolute_step'])<=480]
 steps=sorted({int(r['absolute_step'])for r in rows});assert steps==list(range(481))and len(rows)==481*9
 times={int(r['absolute_step']):float(r['actual_time_s'])for r in rows};assert all(abs(times[i]-i*.00025)<1e-12 for i in steps)
 for r in rows:assert all(math.isfinite(float(r[k]))for k in ('Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm'))
 target=out/'actual_signed_loads_prefix.csv'
 with target.open('x',newline='')as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 selected=[r for r in rows if r['wing_or_pair']=='pair'and r['part']=='total'];tt=np.array([float(r['actual_time_s'])for r in selected]);yy=np.array([float(r['Fz_N'])for r in selected]);a=.08;b=.12;xx=np.r_[a,tt[(tt>a)&(tt<b)],b];mean=float(np.trapezoid(np.interp(xx,tt,yy),xx)/(b-a))*1000
 with RES.open(newline='')as f:rs=[r for r in csv.DictReader(f)if int(r['time_step'])<=480]
 assert len(rs)==480 and [int(r['time_step'])for r in rs]==list(range(1,481))
 for r in rs:assert all(math.isfinite(float(r[k]))for k in ('continuity','x_velocity','y_velocity','z_velocity'))
 rtarget=out/'actual_residuals_prefix.csv'
 with rtarget.open('x',newline='')as f:w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
 def truth(x):return str(x).lower()in ('true','1')
 summary=dict(schema='actual-baseline-three-cycle-prefix-reuse-v1',case='r070_f25',createdUtc=utc(),newCFDRun=False,reusedExistingCurrentCFD=True,completed=True,actualFluidSteps=480,recordedCycles=3,actualFinalTimeS=float(tt[-1]),comparisonWindowS=[a,b],signedThirdCycleMeanLiftMilliN=mean,residualTarget=1e-5,residualTargetMetSteps=sum(truth(r['last_residuals_met_target'])for r in rs),strictResidualAndMarkerPassSteps=sum(truth(r['strict_both_passed'])for r in rs),originalFullTwelveCycleResultUnchanged=True,sourceLoads=bind(SOURCE),sourceResiduals=bind(RES),exactMotionIdentity=bind(prefix),loads=bind(target),residuals=bind(rtarget),physicalAccuracyEstablished=False,gridTimeDomainIndependenceEstablished=False)
 save(out/'summary.json',summary);save(ROOT/'analysis/r070_f25_latest.json',dict(output=str(out),summary=bind(out/'summary.json')));print(json.dumps(summary))
if __name__=='__main__':main()
