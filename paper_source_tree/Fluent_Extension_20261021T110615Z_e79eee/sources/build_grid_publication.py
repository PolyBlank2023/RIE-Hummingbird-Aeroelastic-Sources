"""Build publication assets only from a released, complete actual nine-case assessment.

No solver is launched. No pending CFD case is assigned a value. Existing figure
assets and the historical twelve-cycle comparison are never overwritten.
"""
from pathlib import Path
import csv, hashlib, json, math, shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from owned_fluent import ROOT, bind, save, utc

NAN63 = Path('D:/A_paper_revision_RIE/Rev38_INTEGRATED_UNCERTAINTY_20261020T214933Z_2c9038/analysis/nan_reference/nan2017_fig13a_wing63_mean_displayed_sd.csv')
NAN56 = Path('D:/A_paper_revision_RIE/Nan_Comparison_Extension_20261017_230051Z_047fff/nan2017_fig14a_digitized_means.csv')
COLORS = {60:'#2563a8',70:'#008d83',80:'#db790b'}
NATIVE_COLOR, CFD_COLOR = '#2166ac', '#d26715'

def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def rows(p):
    with Path(p).open(newline='', encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def write_csv(p, data):
    assert data
    with Path(p).open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def integrate(t,y,a,b):
    q=np.r_[a,t[(t>a)&(t<b)],b]
    return float(np.trapezoid(np.interp(q,t,y),q)/(b-a))
def style(ax):
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',color='#dce3eb',lw=.55,zorder=0)
    ax.tick_params(labelsize=8.5)
def export(fig,out,name):
    for ext in ('pdf','svg','png'):
        target=out/(name+'.'+ext)
        assert not target.exists()
        fig.savefig(target,dpi=240,facecolor='white',bbox_inches='tight')
    plt.close(fig)
def summary_rows(case):
    loc=read(ROOT/'analysis'/(case+'_latest.json'));folder=Path(loc['output'])
    if case=='r070_f25':
        r=rows(folder/'actual_signed_loads_prefix.csv')
        return r,folder
    source=rows(folder/'signed_loads.csv');out=[]
    for r in source:
        for wing in ('left','right','pair'):
            for part in ('pressure','viscous','total'):
                d={'absolute_step':r['step'],'actual_time_s':r['time_s'],'wing_or_pair':wing,'part':part}
                for axis in ('x','y','z'):
                    d['F'+axis+'_N']=r[f'{wing}_forces_{part}_{axis}']
                    d['M'+axis+'_Nm']=r[f'{wing}_moments_{part}_{axis}']
                out.append(d)
    return out,folder

def main():
    released=ROOT/'analysis/final_grid_assessment.json'
    assert released.exists(),'All nine actual comparisons must be released before publication'
    assessment=read(released)
    assert assessment['allNineActualComparisonsAvailable'] and assessment['newCFDConfigurations']==8
    assert assessment['reusedExactBaselinePrefix']==1
    cases=assessment['cases'];assert len(cases)==9
    reference=read(ROOT/'analysis/native_grid_reference.json')
    native={r['case']:r for r in reference['references']}
    assert len(native)==9
    out=ROOT/'analysis/publication'
    out.mkdir(exist_ok=False)
    (out/'data').mkdir()
    shutil.copy2(released,out/'data/final_grid_assessment.json')
    shutil.copy2(ROOT/'analysis/final_grid_summary.csv',out/'data/final_grid_summary.csv')
    shutil.copy2(ROOT/'analysis/native_grid_reference.json',out/'data/native_grid_reference.json')
    shutil.copy2(ROOT/'analysis/native_C3_waveforms.csv',out/'data/native_C3_waveforms.csv')
    shutil.copy2(NAN63,out/'data/nan_wing63_published_fitted_mean_displayed_sd.csv')
    shutil.copy2(NAN56,out/'data/nan_wing56_published_means.csv')
    all_waves=[];decomp=[];curves={};sources=[bind(released),bind(NAN63),bind(NAN56),bind(ROOT/'analysis/native_grid_reference.json')]
    for c in cases:
        key=c['case'];ref=native[key]
        assert abs(c['nativeMeanMilliN']-ref['signedFzMean_mN'])<1e-8
        assert c['allExpectedClocksFiniteAndComplete']
        rr,folder=summary_rows(key)
        write_csv(out/'data'/(key+'_actual_signed_loads.csv'),rr)
        residual_name='actual_residuals_prefix.csv'if key=='r070_f25'else'actual_convergence.json'
        shutil.copy2(folder/residual_name,out/'data'/(key+'_'+residual_name))
        sources.append(bind(folder/residual_name))
        for part in ('pressure','viscous','total'):
            q=[r for r in rr if r['wing_or_pair']=='pair'and r['part']==part]
            tt=np.array([float(r['actual_time_s'])for r in q]);yy=np.array([float(r['Fz_N'])for r in q])
            a,b=c['comparisonWindowS'];mn=integrate(tt,yy,a,b)*1000
            decomp.append(dict(case=key,part=part,C3_signed_mean_mN=mn,window_start_s=a,window_end_s=b))
            if part=='total':
                assert abs(mn-c['fluentMeanMilliN'])<1e-8
                kept=[r for r in q if a-1e-12<=float(r['actual_time_s'])<=b+1e-12]
                curves[(key,'Fluent')]=(np.array([float(r['actual_time_s'])for r in kept]),np.array([float(r['Fz_N'])*1000 for r in kept]))
                for r in kept:
                    all_waves.append(dict(case=key,solver='Fluent',step=r['absolute_step'],actual_time_s=r['actual_time_s'],cycle3_phase_deg=360*(float(r['actual_time_s'])*c['frequencyHz']-2),signed_pair_Fz_N=r['Fz_N'],boundary_interpolated=False))
        hist=rows(ref['sourceHistory']['path']);q=hist[1280:1921]
        assert len(q)==641
        tt=np.array([float(r['time_s'])for r in q]);yy=np.array([float(r['Fz_N'])*1000 for r in q])
        curves[(key,'UVLM')]=(tt,yy)
        for r in q:
            all_waves.append(dict(case=key,solver='UVLM',step=r['step'],actual_time_s=r['time_s'],cycle3_phase_deg=360*(float(r['time_s'])*c['frequencyHz']-2),signed_pair_Fz_N=r['Fz_N'],boundary_interpolated=False))
    for c in cases:
        d={x['part']:x['C3_signed_mean_mN']for x in decomp if x['case']==c['case']}
        assert abs(d['total']-d['pressure']-d['viscous'])<2e-6
    write_csv(out/'data/C3_recorded_waveforms.csv',all_waves)
    write_csv(out/'data/C3_pressure_viscous_accounting.csv',decomp)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelsize':9.5,'axes.titlesize':10,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','lines.linewidth':1.6})

    # Main overview: distinguish source and half-span without shifting any point.
    fig,axes=plt.subplots(1,2,figsize=(7.35,3.1),layout='constrained',gridspec_kw={'width_ratios':[1.15,1]})
    for span in (60,70,80):
        group=sorted([c for c in cases if c['semiSpanMm']==span],key=lambda c:c['frequencyHz'])
        xx=[c['frequencyHz']for c in group]
        axes[0].plot(xx,[c['nativeMeanMilliN']for c in group],'-o',color=COLORS[span],ms=5,zorder=3)
        axes[0].plot(xx,[c['fluentMeanMilliN']for c in group],'--s',color=COLORS[span],mfc='white',ms=5,zorder=4)
        axes[1].plot(xx,[100*c['fluentOverNative']for c in group],'-o',color=COLORS[span],ms=5,zorder=3)
    axes[0].set_title('(a) Signed cycle-3 pair lift',loc='left',fontweight='bold',pad=10)
    axes[1].set_title('(b) Ratio of the numerical means',loc='left',fontweight='bold',pad=10)
    for ax in axes:
        style(ax);ax.set_xlabel('Flapping frequency (Hz)');ax.set_xticks([20,25,30]);ax.set_xlim(19,31)
    axes[0].set_ylabel('Mean lift (mN)');axes[0].axhline(0,color='#7c8794',lw=.6)
    axes[1].set_ylabel('Fluent / UVLM (%)')
    method=[Line2D([],[],color='#374151',ls='-',marker='o',ms=4,label='UVLM'),Line2D([],[],color='#374151',ls='--',marker='s',mfc='white',ms=4,label='Fluent')]
    axes[0].legend(handles=method,loc='upper left',frameon=False,fontsize=8)
    axes[1].legend(handles=[Line2D([],[],color=COLORS[r],marker='o',ms=4,label=f'R = {r} mm')for r in (60,70,80)],loc='best',frameon=False,fontsize=8)
    export(fig,out,'nine_case_lift_comparison')

    # Preserve the two external reference wings as distinct evidence.
    n63=rows(NAN63);n56=rows(NAN56)
    fig,axes=plt.subplots(1,2,figsize=(7.35,3.25),layout='constrained')
    axes[0].plot([float(r['frequency_hz'])for r in n56],[float(r['lift_mN'])for r in n56],'-s',color='#435469',mfc='white',ms=5,label='Nan wing 56: measured means')
    axes[1].errorbar([float(r['frequency_hz'])for r in n63],[float(r['pair_mean_lift_mN_vector'])for r in n63],yerr=[float(r['displayed_SD_mN_vector'])for r in n63],color='#475569',ls=':',marker='x',ms=5,capsize=2.8,elinewidth=1.1,label=r'Nan wing 63: fitted mean $\pm$ SD')
    group=sorted([c for c in cases if c['semiSpanMm']==70],key=lambda c:c['frequencyHz'])
    x=[c['frequencyHz']for c in group]
    axes[1].plot(x,[c['nativeMeanMilliN']for c in group],'-o',color=NATIVE_COLOR,mfc='white',mew=1.4,ms=6,label='UVLM, R = 70 mm: cycle 3')
    axes[1].plot(x,[c['fluentMeanMilliN']for c in group],'--s',color=CFD_COLOR,mfc='white',mew=1.3,ms=5,label='Fluent, R = 70 mm: cycle 3')
    for i,ax in enumerate(axes):
        style(ax);ax.set_xlabel('Flapping frequency (Hz)');ax.set_ylabel('Mean pair lift (mN)');ax.legend(loc='upper left',frameon=False,fontsize=7.1,handlelength=1.8)
        ax.set_ylim(bottom=0);ax.set_title(('(a) Wing 56: 90 mm half-span','(b) Nominal 70 mm comparison')[i],loc='left',fontweight='bold',pad=10)
    axes[0].set_xlim(10.8,26.4);axes[0].set_ylim(0,185)
    axes[1].set_xlim(10.8,31.2);axes[1].set_ylim(top=max(100,max(c['nativeMeanMilliN']for c in group)*1.1))
    export(fig,out,'nan_uvlm_fluent_extended')

    # Supplement: all genuine last-cycle samples; no phase alignment or filtering.
    fig,axes=plt.subplots(3,3,figsize=(7.35,7.65),layout='constrained')
    for ir,span in enumerate((60,70,80)):
        for jf,f in enumerate((20,25,30)):
            key=f'r{span:03d}_f{f}';c=next(x for x in cases if x['case']==key);ax=axes[ir,jf]
            for solver,col,ls in [('UVLM',NATIVE_COLOR,'-'),('Fluent',CFD_COLOR,'--')]:
                tt,yy=curves[(key,solver)];phase=(tt*f-2)*360
                ax.plot(phase,yy,color=col,ls=ls,lw=1.05,label=solver)
            style(ax);ax.axhline(0,color='#7c8794',lw=.55)
            ax.set_title(f'R = {span} mm, {f} Hz',loc='left',fontsize=9,fontweight='bold')
            ax.text(.03,.96,f"CFD screen: {c['thirdCycleStrictPass']}/{c['thirdCycleFluidEndpoints']}",transform=ax.transAxes,va='top',fontsize=7,color='#596575')
            ax.set_xlim(0,360);ax.set_xticks([0,90,180,270,360]);ax.tick_params(labelsize=7)
            if jf==0:ax.set_ylabel('Signed pair lift (mN)',fontsize=8)
            if ir==2:ax.set_xlabel('Cycle-3 phase (deg)',fontsize=8)
            if ir==0 and jf==0:ax.legend(frameon=False,loc='upper right',fontsize=7,bbox_to_anchor=(1,.87))
    export(fig,out,'nine_case_recorded_cycle3_waveforms')

    # Concise main table, retaining the input-planform icons from the prior paper.
    lines=[r'\providecommand{\ARStudyAssetRoot}{.}',r'\begin{table}[htbp]\centering\small',r'\caption{Fixed-area cycle-3 comparison for the nine recorded wing cases. Signed pair lift is averaged over $[2/f,3/f]$. CFD screen counts require all four final residuals $\leq10^{-5}$ and an explicit convergence marker; the denominator counts fluid-step endpoints in $(2/f,3/f]$. These startup responses do not establish settled performance or physical accuracy.}\label{tab:ar_frequency_startup}',r'\begin{tabular}{ccrrrr}\toprule',r'Wing ($R$, mm) & $AR$ & $f$ (Hz) & UVLM (mN) & Fluent (mN) & CFD screen\\\midrule']
    for c in cases:
        span=c['semiSpanMm'];ar=native[c['case']]['frozenGeometry']['aspect_ratio']
        icon=r'\shortstack{\includegraphics[width=19mm,height=7mm,keepaspectratio]{\ARStudyAssetRoot/icons/r'+f'{span:03d}'+r'_planform.pdf}\\'+str(span)+'}'
        lines.append(f"{icon} & {ar:.3f} & {c['frequencyHz']:g} & {c['nativeMeanMilliN']:.2f} & {c['fluentMeanMilliN']:.2f} & {c['thirdCycleStrictPass']}/{c['thirdCycleFluidEndpoints']}"+r'\\')
    lines += [r'\bottomrule\end{tabular}',r'\vspace{3pt}',r'\parbox{.98\linewidth}{\footnotesize Each case contains three native cycles and a corresponding Fluent replay. Fluid step: 250 $\mu$s; cycle-3 duration: 0.0500, 0.0400 or 0.0333 s at 20, 25 or 30 Hz. The 70 mm, 25 Hz CFD entry reuses the verified identical-motion startup prefix of the retained twelve-cycle record. Eight configurations are new fluid calculations; none is an additional physical experiment.}',r'\end{table}']
    (out/'ar_frequency_startup_table.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    baseline=next(c for c in cases if c['case']=='r070_f25')
    save(out/'data/data_manifest.json',dict(schema='portable-compact-grid-inputs-v1',files=[dict(name=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())for p in sorted((out/'data').iterdir())if p.is_file()],sourceAbsolutePathsPreservedInProvenance=True))
    stats=dict(schema='actual-nine-case-publication-assets-v1',createdUtc=utc(),assessment=bind(released),sources=sources,newCFDConfigurations=8,reusedExactBaselinePrefix=1,commonComparisonCycle=3,nativeRangeMilliN=[min(c['nativeMeanMilliN']for c in cases),max(c['nativeMeanMilliN']for c in cases)],fluentRangeMilliN=[min(c['fluentMeanMilliN']for c in cases),max(c['fluentMeanMilliN']for c in cases)],ratioRange=[min(c['fluentOverNative']for c in cases),max(c['fluentOverNative']for c in cases)],completedFluidSteps=sum(c['completedFluidSteps']for c in cases),strictPassedFluidSteps=sum(c['allStepStrictPass']for c in cases),casesWithAllThirdCycleStepsStrictlyPassed=[c['case']for c in cases if c['thirdCycleStrictPass']==c['thirdCycleFluidEndpoints']],allWaveformsUnfiltered=True,phaseAlignmentApplied=False,syntheticExperimentsOrConfidenceIntervals=False,physicalValidationEstablished=False,baseline25Cycle3MilliN=baseline['fluentMeanMilliN'],historical12CycleLateMeanUnchanged=True,outputs=[bind(p)for p in sorted(out.rglob('*'))if p.is_file()])
    save(out/'publication_manifest.json',stats)
    print(json.dumps(dict(publication=bind(out/'publication_manifest.json'),nativeRangeMilliN=stats['nativeRangeMilliN'],fluentRangeMilliN=stats['fluentRangeMilliN'],nineActualComparisons=True)))

if __name__=='__main__':main()
