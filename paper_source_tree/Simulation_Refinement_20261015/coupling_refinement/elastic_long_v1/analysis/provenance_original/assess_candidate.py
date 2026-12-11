"""Read only a genuinely closed fresh velocity candidate and a closed baseline.

No solvers, raw frame archives, smoothing, phase fitting or result relabeling.
Spectral observations are descriptive; short completion is not stability.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CPL = ROOT.parent
BASELINE = CPL/'family_ops_v1/runs/f_810927821fe14190/n640_bdb7f0300b034c00'
CANONICAL = CPL/'family_ops_v1/analysis/analyze_closed_family.py'
CANONICAL_SHA = '3efc2a1da10661e6de8d137e82587bd1353bb842878bde08103bd64a4a0e543e'
POLICY_SHA = '2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f'
AXES = ('Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm')
GROUPS = ('total','left','right')

def require(ok, message):
    if not ok: raise ValueError(message)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def binding(path):
    p=Path(path).resolve()
    return {'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size}

def verify_sources(bindings):
    require(isinstance(bindings,dict) and bindings,'Source bindings missing.')
    for path,b in bindings.items():
        p=Path(path)
        require(p.is_file() and p.stat().st_size==b['bytes'] and sha(p)==b['sha256'],
                'Bound source changed: '+path)

def load_table(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream)
        header=reader.fieldnames
        require(header and len(set(header))==len(header),'Invalid numeric CSV header.')
        data=np.asarray([[float(row[k]) for k in header] for row in reader],dtype=float)
    require(data.ndim==2 and data.shape[1]==len(header) and np.isfinite(data).all(),
            'Numeric CSV has missing/nonfinite values.')
    return {k:data[:,i] for i,k in enumerate(header)}

def closed_case(path):
    """Must be an actual closed owned campaign before any history is opened."""
    path=Path(path).resolve()
    require(path.is_relative_to(ROOT/'runs'),'Candidate output escaped its independent runtime.')
    campaign=path.parent
    terminal=read(campaign/'actual_retained_tool_terminal.json')
    receipt=read(campaign/'execution_receipt.json')
    require(terminal.get('exit_code')==0 and terminal.get('session_id') is None,
            'Actual retained candidate command has not exited zero.')
    require(receipt.get('schema')=='elastic-velocity-owned-experiment-v1'
            and receipt.get('status')=='completed' and receipt.get('actualDriverExitCode')==0
            and receipt.get('ownershipReleased') is True and receipt.get('endedUtc'),
            'Candidate campaign is not closed with released ownership.')
    entries=receipt.get('cases',[])
    require(Path(receipt.get('output','')).resolve()==campaign and len(entries)==1
            and Path(entries[0]['result']['output']).resolve()==path
            and entries[0]['result'].get('status')=='completed',
            'Requested case is not the actual sole completed child of this campaign.')
    stage=receipt.get('stage')
    require(stage in ('prefix','gate'),'Unknown candidate campaign stage.')
    m=read(path/'run_manifest.json')
    require(m.get('schema')=='native-elastic-velocity-coupled-v1'
            and m.get('status')=='completed' and m.get('failure') is None and m.get('endedUtc'),
            'Fresh native candidate case did not complete.')
    require(m.get('numericalCouplingPolicySha256')==POLICY_SHA,'Coupling policy changed.')
    metrics=m['metrics']
    count=32 if stage=='prefix' else 1920
    four=[0] if stage=='prefix' else [0,320]
    rate=[1,2] if stage=='prefix' else [1,2,1280,1281]
    require(receipt.get('requestedExecutedIntervals')==count
            and metrics.get('acceptedPhysicalIntervals')==count
            and metrics.get('acceptedRecordedFrames')==count+1
            and metrics.get('acceptedRecordedNativeQuarterRows')==4*count+1
            and metrics.get('completeRequestedExecutedHorizon') is True,
            'Actual stage counts/horizon disagree with its admitted request.')
    require(metrics.get('successfulFourQuarterReplayProbeIndices')==four
            and m.get('fourQuarterCheckpointReplayIndicesRequested')==four
            and metrics.get('successfulElasticRateReplayEndpoints')==rate
            and m.get('elasticRateReplayEndpointsRequested')==rate,
            'Recorded checkpoint/repeated-elastic-rate proof indices are incomplete.')
    w=m.get('workerOwnership',{})
    require(w.get('createdByThisFreshBackend') is True and w.get('nativeClosed') is True
            and w.get('actualDockerClientExitCode')==0
            and w.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is True,
            'Fresh owned native worker closure is unconfirmed.')
    verify_sources(m['sourceBindings'])
    verify_sources(receipt['sourceBindings'])
    for name in ('history.csv','accepted_quarters.csv','resolved_config.json'):
        value=m['outputs'][name]; p=path/name
        require(p.stat().st_size==value['bytes'] and sha(p)==value['sha256'],
                'Recorded small output binding changed: '+name)
    for name,value in m['outputs'].items():
        if name.startswith('raw_outputs/'):
            p=(path/name).resolve()
            require(p.is_relative_to(path) and p.is_file() and p.stat().st_size==value['bytes'],
                    'Preserved raw recording is missing/size changed.')
    return m,receipt,terminal

def cycles_of(values,n,fs,writer,identity,shared):
    require(len(values)%n==0,'Complete sample windows required.')
    results=[]
    for index in range(len(values)//n):
        window=values[index*n:(index+1)*n]
        f,c,p=shared.resolved_spectrum(window,fs)
        bands=shared.spectral_bands(f,p,fs/2)
        for lo,hi in ((4000.,8000.),(8000.,8500.),(8250.,8350.),(23000.,25000.)):
            bands[f'band_{lo:g}_{hi:g}_closed_rms']=(
                float(np.sqrt(p[(f>=lo)&(f<=hi)].sum())) if fs/2>=hi else None)
        bands.update(cycle=index+1,signedSampleMean=float(np.mean(window)))
        results.append(bands)
        writer.writerows([*identity,index+1,n,fs,float(fi),float(ci.real),float(ci.imag),float(pi)]
                         for fi,ci,pi in zip(f,c,p))
    return results

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case',type=Path)
    args=ap.parse_args(argv)
    require(sha(CANONICAL)==CANONICAL_SHA,'Canonical spectral statistics changed.')
    spec=importlib.util.spec_from_file_location('canonical_velocity_candidate_statistics',CANONICAL)
    shared=importlib.util.module_from_spec(spec); spec.loader.exec_module(shared)
    case=args.case.resolve()
    m,receipt,terminal=closed_case(case)
    cfg=m['resolvedConfig']; metrics=m['metrics']
    n=cfg['steps_per_cycle']; h=cfg['resolved_native_dt_s']; count=metrics['acceptedPhysicalIntervals']
    require(n==640 and math.isclose(h,1/16000,rel_tol=0,abs_tol=1e-18),
            'This comparison is only for the declared640 native experiment.')
    require(count==metrics['requestedExecutedIntervals'] and metrics['acceptedRecordedFrames']==count+1,
            'Candidate accepted counts are incomplete.')
    hist=load_table(case/'history.csv'); q=load_table(case/'accepted_quarters.csv')
    require(len(hist['step'])==count+1 and np.array_equal(hist['step'],np.arange(count+1)),
            'Accepted aerodynamic history skipped/repeated an endpoint.')
    require(np.max(np.abs(hist['time_s']-np.arange(count+1)*h))<1e-12,'Aerodynamic clock mismatch.')
    require(np.max(np.abs(hist['phase_rad']-hist['time_s']*2*np.pi*25))<1e-9,'Phase clock mismatch.')
    require(np.array_equal(hist['coupling_iterations'][1:],metrics['acceptedEndpointCouplingIterations']),
            'Accepted iteration counts differ from actual metrics.')
    require(np.all((hist['linear_backward_error']>=0)&(hist['linear_backward_error']<=1e-10)),
            'Existing native linear backward-error guard failed.')
    require(len(q['native_step'])==4*count+1 and np.array_equal(q['native_step'],np.arange(4*count+1)),
            'Accepted quarter history requires cold row0 then exactly four final-trial rows per interval.')
    require(np.max(np.abs(q['time_s']-np.arange(4*count+1)*(h/4)))<1e-12,'Native quarter clock mismatch.')
    require(np.max(np.abs(q['time_s'][::4]-hist['time_s']))<1e-12,'Quarter/endpoint correspondence failed.')
    wrenches={g:np.column_stack([hist[a if g=='total' else g+'_'+a] for a in AXES]) for g in GROUPS}
    sum_error=np.max(np.abs(wrenches['total']-wrenches['left']-wrenches['right']),axis=0)
    require(np.all(sum_error<1e-11),'Six signed total loads differ from actual left+right.')
    baseline_terminal=read(BASELINE.parent/'actual_retained_tool_terminal.json')
    baseline_receipt=read(BASELINE.parent/'execution_receipt.json')
    require(baseline_terminal.get('exit_code')==0 and baseline_terminal.get('session_id') is None
            and baseline_receipt.get('status')=='completed' and baseline_receipt.get('ownershipReleased') is True,
            'Compared historical family closure is missing.')
    baseline_manifest=read(BASELINE/'run_manifest.json')
    require(baseline_manifest['status']=='completed' and baseline_manifest['failure'] is None,
            'Compared baseline must remain the actual completed historical case.')
    value=baseline_manifest['outputs']['history.csv']; p=BASELINE/'history.csv'
    require(p.stat().st_size==value['bytes'] and sha(p)==value['sha256'],'Baseline compact history changed.')
    base=load_table(p)
    varying={'cycle_count','num_intervals','num_frames','resolved_duration_s','resolved_native_steps'}
    differences={k:{'baseline':baseline_manifest['resolvedConfig'].get(k),'candidate':cfg.get(k)}
                 for k in set(cfg)|set(baseline_manifest['resolvedConfig'])
                 if cfg.get(k)!=baseline_manifest['resolvedConfig'].get(k)}
    require(all(k in varying for k in differences),'Unexplained physical/time configuration change: '+str(differences))
    output=case/'analysis_candidate'; output.mkdir(exist_ok=False)
    cycles=count//n
    result={'schema':'closed-elastic-velocity-candidate-descriptive-analysis-v1',
            'case':str(case),'completeRecordedIntervals':count,'completeCycles':cycles,
            'partialCycleIntervals':count%n,'source':binding(__file__),
            'smallInputBindings':{name:binding(case/name) for name in
                ('history.csv','accepted_quarters.csv','run_manifest.json','resolved_config.json')},
            'baselineHistory':binding(p),'configurationDifferences':differences,
            'sixSignedSumMaximumError':dict(zip(AXES,sum_error.tolist())),
            'spectra':{},'rawArchivesRead':0,'nativeFSIStabilityEstablished':False,
            'fullCoupledSecondOrderEstablished':False,'physicalValidationEstablished':False,
            'newAcceptanceThresholdAdded':False,
            'meaning':'Completion, coupled residual screens and descriptive spectra are distinct. No short gate proves stability.'}
    stats=shared.statistics()
    result['signedCycleComparisons']=[]
    for cycle in range(1,cycles+1):
        indices=slice((cycle-1)*n,cycle*n+1)
        time=hist['time_s'][indices]
        row={'cycle':cycle,'groups':{}}
        for g in GROUPS:
            row['groups'][g]={}
            for j,a in enumerate(AXES):
                native=wrenches[g][indices,j]
                previous=base[a if g=='total' else g+'_'+a][indices]
                row['groups'][g][a]={
                    'unit':'N' if j<3 else 'N m',
                    'candidateSignedMean':float(stats.exact_linear_mean(native,time)),
                    'baselineSignedMean':float(stats.exact_linear_mean(previous,time)),
                    'unshiftedWaveformRmsDifference':float(stats.exact_linear_rms(native-previous,time)),
                    'baselineWaveformRms':float(stats.exact_linear_rms(previous,time)),
                    'newAcceptanceThresholdAdded':False}
        result['signedCycleComparisons'].append(row)
    with gzip.open(output/'all_signed_spectra.csv.gz','wt',newline='',encoding='utf-8') as stream:
        writer=csv.writer(stream)
        writer.writerow(['branch','group','channel','cycle','samples','sample_rate_hz','frequency_hz',
                         'coefficient_real','coefficient_imag','one_sided_power'])
        for g in GROUPS:
            for j,a in enumerate(AXES):
                for branch,values in [('candidate',wrenches[g][:cycles*n,j]),
                    ('baseline',base[a if g=='total' else g+'_'+a][:cycles*n])]:
                    result['spectra'][f'{branch}/{g}/{a}']=cycles_of(values,n,1/h,writer,(branch,g,a),shared)
        for side in ('left','right'):
            for suffix in ('tip_z_m','tip_velocity_z_mps','tip_acceleration_z_mps2'):
                # Phase-zero windows use actualcold/acceptedquarter0 and exclude final repeatedendpoint.
                result['spectra'][f'candidateQuarter/{side}/{suffix}']=cycles_of(
                    q[side+'_'+suffix][:4*cycles*n],4*n,4/h,writer,('candidateQuarter',side,suffix),shared)
    np.savez_compressed(output/'accepted_compact_histories.npz',**{'aero_'+k:v for k,v in hist.items()},
                        **{'quarter_'+k:v for k,v in q.items()})
    if cycles:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig,axes=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
        start=(cycles-1)*n; end=cycles*n
        axes[0,0].plot(hist['time_s'][start:end+1],1000*base['Fz_N'][start:end+1],label='Previous coupling',color='#516579')
        axes[0,0].plot(hist['time_s'][start:end+1],1000*hist['Fz_N'][start:end+1],label='Elastic-velocity candidate',color='#d65f2d')
        axes[0,0].set(xlabel='Recorded time (s)',ylabel='Signed total Fz (mN)',title=f'Actual cycle {cycles}; no phase fitting')
        for branch,col in [('baseline','#516579'),('candidate','#d65f2d')]:
            rows=result['spectra'][f'{branch}/left/Fx_N']
            axes[0,1].plot(np.arange(1,cycles+1),[1000*r['band_4000_8000_closed_rms'] for r in rows],'-o',color=col,label=branch)
        axes[0,1].set(xlabel='Complete cycle',ylabel='Left Fx 4–8 kHz RMS (mN)',title='Descriptive high-frequency response')
        for suffix,ax,scale,unit in [('tip_velocity_z_mps',axes[1,0],1000,'mm/s'),
                                     ('tip_acceleration_z_mps2',axes[1,1],1,'m/s²')]:
            values=q['left_'+suffix][4*start:4*end]
            f,c,power=shared.resolved_spectrum(values,4/h)
            ax.semilogy(f/1000,np.maximum(scale*np.sqrt(power),1e-15),color='#d65f2d')
            ax.axvline(8,color='#516579',linestyle='--',linewidth=1,label='Aero Nyquist')
            ax.set(xlabel='Frequency (kHz)',ylabel='Signed tip bin RMS ('+unit+')',xlim=(0,32),title='Actual accepted native quarter samples')
        for ax in axes.flat:
            ax.grid(alpha=.2); ax.legend(fontsize=8)
        fig.savefig(output/'candidate_native_observations.png',dpi=170)
        fig.savefig(output/'candidate_native_observations.pdf')
        plt.close(fig)
    (output/'assessment.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(output),'completeCycles':cycles,'acceptedIntervals':count,
                      'nativeFSIStabilityEstablished':False,'newAcceptanceThresholdAdded':False}))
    return 0

if __name__=='__main__': raise SystemExit(main())
