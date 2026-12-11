"""Analyze only a closed component sequence; no solver execution or data replacement."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from common import load,sha,utc,write

def spectra(values, samples_per_cycle, sample_rate):
    values=np.asarray(values,float)
    out=[]
    for i in range(len(values)//samples_per_cycle):
        v=values[i*samples_per_cycle:(i+1)*samples_per_cycle]
        c=np.fft.rfft(v);freq=np.fft.rfftfreq(len(v),1/sample_rate)
        weights=np.full(len(c),2.);weights[0]=1.
        if len(v)%2==0:weights[-1]=1.
        power=weights*np.abs(c)**2/len(v)**2
        rms_mask=lambda mask:float(np.sqrt(power[mask].sum()))
        nonzero=freq>500
        peak=int(np.argmax(np.where(nonzero,power,-1)))
        out.append(dict(cycle=i+1,mean=float(v.mean()),rms3to3p5kHz=rms_mask((freq>=3000)&(freq<=3500)),
            rmsAbove500Hz=rms_mask(freq>500),peakAbove500Hz=float(freq[peak]),
            disjoint500HzBands=[dict(lowerExclusiveHz=float(a),upperInclusiveHz=float(min(a+500,sample_rate/2)),
                rms=rms_mask((freq>a)&(freq<=min(a+500,sample_rate/2)))) for a in np.arange(500,sample_rate/2,500)],
            fullResolvedNyquistHz=sample_rate/2))
    return out

def run(sequence):
    sequence=Path(sequence).resolve();receipt=load(sequence/'execution_receipt.json')
    if receipt['status'] in ('initializing','admitting','running') or not receipt.get('endedUtc') or not receipt.get('ownershipReleased'):
        raise ValueError('Wait for the actual closed sequence and released fresh ownership')
    out=sequence/'analysis_v2';out.mkdir(exist_ok=False)
    report=dict(schema='closed-component-analysis-v1',createdUtc=utc(),sequenceReceiptSha256=sha(sequence/'execution_receipt.json'),
        actualDriverExitCode=receipt['actualDriverExitCode'],components={},causalityEstablished=False,
        spectralMeaning='Descriptive complete-cycle FFT RMS, no smoothing/filtering/time shifting; FFT includes native samples without repeated cycle endpoint.',
        originalAcceptanceThresholdsChanged=False,physicalMaterialQualified=False)
    aero=sequence/'aero_only_320'
    am=load(aero/'run_manifest.json')
    with (aero/'history.csv').open(encoding='utf-8') as f:rows=list(csv.DictReader(f))
    at=np.asarray([float(r['time_s']) for r in rows]);af=np.asarray([float(r['total_Fz_N']) for r in rows])
    abands=spectra(af[:-1] if am['status']=='completed' else af,320,8000)
    report['components']['aero_only']=dict(status=am['status'],frames=len(rows),durationS=float(at[-1]) if len(at) else 0,
        cycleBands=abands,manifestSha256=sha(aero/'run_manifest.json'),historySha256=sha(aero/'history.csv'),
        structuralEngineLaunched=am['structuralEngineLaunched'])
    structural={}
    for folder in sequence.glob('structure_*'):
        if not folder.is_dir() or not (folder/'run_manifest.json').exists():continue
        sm=load(folder/'run_manifest.json');times=[];z=[];acc=[];guards=[]
        archive=folder/'native_structure_states.jsonl.gz'
        if archive.exists():
            with gzip.open(archive,'rt',encoding='utf-8') as f:
                for line in f:
                    record=json.loads(line);states=record['states']
                    times.append(states['left']['timestampS'])
                    z.append([states[s]['nodesAM'][-1][2]-states[s]['referenceNodesAM'][-1][2] for s in ('left','right')])
                    acc.append([states[s]['accelerationAMps2'][-1][2] for s in ('left','right')])
                    guards.append(all(states[s]['structuralGuard']['finiteArraysPassed'] and not states[s]['structuralGuard']['nativeFailureMarkerObserved'] for s in ('left','right')))
        # Structural samples occur at quarter endpoints h_s..T. Complete-cycle
        # windows have the same phase offset for every cycle; no fitted shift.
        z=np.asarray(z,dtype=float).reshape(-1,2);acc=np.asarray(acc,dtype=float).reshape(-1,2);times=np.asarray(times)
        b=spectra(z[:,0] if len(z) else [],1280,32000)
        report['components'][folder.name]=dict(status=sm['status'],mode=sm['mode'],nativeQuarterSteps=len(times),
            nativeFailureDiagnosticAbsentForAcceptedSteps=bool(guards) and all(guards),positiveNativeConvergenceEstablished=False,
            structuralStateArchivePresent=archive.exists(),failure=sm.get('failure'),
            checkpointProbesPassed=sm['checkpointProbesPassed'],leftTipDisplacementCycleBands=b,
            maximumAbsTipDisplacementM=float(np.abs(z).max()) if z.size else None,
            maximumAbsTipAccelerationMps2=float(np.abs(acc).max()) if acc.size else None,
            manifestSha256=sha(folder/'run_manifest.json'))
        structural[folder.name]=(times,z,acc)
    old=Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/analysis/failed_bdf2_320_20261015_v2/diagnosis.json')
    previous=load(old);oldbands=previous['completeCycleBands']
    report['preservedCoupledFailure']=dict(diagnosisSha256=sha(old),path=str(old),lastRecordedTimeS=previous['lastRecordedTimeS'],
        completeCycleBands=oldbands,comparisonMeaning='Separate failed closed-loop run, same BDF2 time/panel/beam settings; component geometry feedback intentionally removed.')
    report['sourceBindings']={str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in [Path(__file__),sequence/'execution_receipt.json',old]}
    write(out/'component_diagnosis.json',report)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
    axes[0,0].plot(at,1000*af,color='#2364AA',lw=.7);axes[0,0].set(xlabel='Time (s)',ylabel='Signed vertical force (mN)',title='(a) Prescribed-geometry native aerodynamics')
    axes[0,1].semilogy([b['cycle'] for b in abands],[1000*b['rms3to3p5kHz'] for b in abands],'-o',color='#2364AA',label='Aerodynamics without beam feedback')
    axes[0,1].semilogy([b['cycle'] for b in oldbands],[1000*b['3000to3500RmsN'] for b in oldbands],'-o',color='#D66B32',label='Preserved failed coupled candidate')
    axes[0,1].set(xlabel='Complete cycle',ylabel='3–3.5 kHz force RMS (mN)',title='(b) High-frequency growth');axes[0,1].legend(fontsize=8)
    for name,(times,z,acc) in structural.items():
        if not len(times):continue
        label='Zero aerodynamic load' if 'zero' in name else 'Fresh prescribed aerodynamic load'
        axes[1,0].plot(times,1000*z[:,0],lw=.7,label=label)
        b=report['components'][name]['leftTipDisplacementCycleBands']
        axes[1,1].semilogy([x['cycle'] for x in b],[1e6*x['rmsAbove500Hz'] for x in b],'-o',label=label)
    axes[1,0].set(xlabel='Time (s)',ylabel='Left beam tip displacement in A-frame Z (mm)',title='(c) Independent structural response')
    axes[1,1].set(xlabel='Complete cycle',ylabel='Above-500 Hz tip RMS (µm)',title='(d) Structural high-frequency response')
    if structural:axes[1,0].legend(fontsize=8);axes[1,1].legend(fontsize=8)
    for ax in axes.flat:ax.grid(alpha=.2)
    fig.suptitle('Component isolation at the failed case’s time resolution — diagnostic evidence',fontsize=13)
    fig.savefig(out/'component_isolation.png',dpi=180);fig.savefig(out/'component_isolation.pdf');plt.close(fig)
    print(json.dumps(dict(output=str(out),components={k:dict(status=v['status']) for k,v in report['components'].items()})))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('sequence',type=Path);args=p.parse_args();run(args.sequence)
