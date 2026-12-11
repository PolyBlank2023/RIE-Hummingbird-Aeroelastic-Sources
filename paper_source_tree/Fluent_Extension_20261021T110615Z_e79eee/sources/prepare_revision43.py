"""Create a protected Rev43 working copy only after the actual nine-case release.

Run the PDF skill operation marker immediately before invoking this helper.
This stages real findings and complete LaTeX sources; compilation, visual
review, reviewer bindings and activation remain separate explicit operations.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse, csv, hashlib, json, re, shutil, uuid
from owned_fluent import ROOT, bind, save, utc

BASE=Path('D:/A_paper_revision_RIE/Rev42_FIGURE_CLARITY_20261021T014505Z_a86d3e')

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def put(root,name,text):
    path=root/'07_manuscript/revision'/name
    path.write_text(text,encoding='utf-8')
def verified(b):
    a=bind(b['path']);assert (a['bytes'],a['sha256'])==(b['bytes'],b['sha256'])

def main(marker_receipt):
    pub=ROOT/'analysis/publication';publication=read(pub/'publication_manifest.json')
    assessment=read(ROOT/'analysis/final_grid_assessment.json')
    assert assessment['allNineActualComparisonsAvailable']
    assert publication['newCFDConfigurations']==8 and publication['reusedExactBaselinePrefix']==1
    assert publication['assessment']==bind(ROOT/'analysis/final_grid_assessment.json')
    marker=read(marker_receipt)
    assert marker['actualExitCode']==0 and marker['operationKind']=='edit'and marker['expectedOutputCount']==4
    backup=read(ROOT/'manuscript_backup/backup_manifest.json')
    assert Path(backup['sourceRoot'])==BASE and backup['backupCompletedBeforeNewManuscriptEdits']
    protected={};deliveries={};backups=[]
    for item in backup['files']:
        source=Path(item['source']);rel=source.relative_to(BASE)
        for p in (source,Path(item['backup'])):
            b=bind(p);assert (b['bytes'],b['sha256'])==(item['bytes'],item['sha256'])
        backups.append(bind(item['backup']))
        if rel.parts[0]in ('06_figures','07_manuscript'):protected[str(rel)]=bind(source)
        else:deliveries[str(rel)]=bind(source)
    assert len(protected)==223
    root=BASE.parent/('Rev43_FLUENT_NINE_CASE_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:6])
    root.mkdir()
    for top in ('06_figures','07_manuscript'):shutil.copytree(BASE/top,root/top)
    for top in ('build_evidence','reviewer_evidence','analysis'): (root/top).mkdir()
    for p in (BASE/'build_evidence').glob('*.py'):shutil.copy2(p,root/'build_evidence'/p.name)
    for directory in ('figure_clarity','figure_callout_audit'):
        if (BASE/'analysis'/directory).is_dir():
            shutil.copytree(BASE/'analysis'/directory,root/'analysis'/directory,ignore=shutil.ignore_patterns('__pycache__','.pytest_cache','matplotlib_cache','cache'))
    for p in (BASE/'reviewer_evidence').iterdir():
        if p.is_file():shutil.copy2(p,root/'reviewer_evidence'/p.name)
    destination=root/'analysis/fluent_grid_extension';shutil.copytree(pub,destination)
    source_dir=destination/'campaign_source_archive';source_dir.mkdir()
    for p in (ROOT/'sources').glob('*.py'):shutil.copy2(p,source_dir/p.name)
    shutil.copy2(ROOT/'sources/reproduce_compact_grid.py',destination/'reproduce_compact_grid.py')
    assets=root/'06_figures/extended_fluent_grid';assets.mkdir()
    for ext in ('pdf','png','svg'):
        for name in ('nine_case_lift_comparison','nan_uvlm_fluent_extended','nine_case_recorded_cycle3_waveforms'):
            shutil.copy2(pub/(name+'.'+ext),assets/(name+'.'+ext))
    prep=dict(schema='Rev43-backup-before-edits-v1',root=str(root),sourceRoot=str(BASE),backupRoot=str(ROOT/'manuscript_backup/Rev42'),backupCompletedBeforeWorkingEdits=True,pdfOperationMarkerSucceeded=True,pdfOperationMarker=bind(marker_receipt),protectedSourceFiles=protected,protectedDeliveryFiles=deliveries,backupFiles=backups,actualGridAssessment=bind(ROOT/'analysis/final_grid_assessment.json'),actualPublicationManifest=bind(pub/'publication_manifest.json'),previousFiguresMustRemainUnchanged=True)
    save(root/'build_evidence/PREPARATION_Rev43.json',prep)
    cases=assessment['cases'];lookup={c['case']:c for c in cases}
    native=read(ROOT/'analysis/native_grid_reference.json');refs={c['case']:c for c in native['references']}
    total=sum(c['completedFluidSteps']for c in cases)
    missed=total-sum(c['allStepStrictPass']for c in cases)
    nr=publication['nativeRangeMilliN'];fr=publication['fluentRangeMilliN'];ratio=publication['ratioRange']
    all_c3=sum(c['thirdCycleFluidEndpoints']for c in cases);miss_c3=all_c3-sum(c['thirdCycleStrictPass']for c in cases)
    p20,p25,p30=[lookup[f'r070_f{f}']for f in (20,25,30)]
    shutil.copy2(pub/'ar_frequency_startup_table.tex',root/'07_manuscript/revision/ar_frequency_startup_table.tex')
    put(root,'ar_frequency_startup_results.tex',rf'''\paragraph*{{Fixed-area span--frequency comparison.}}\label{{sec:ar_frequency_startup}}
The nine registered native cases span $R=60$, 70 and 80 mm at 20, 25 and 30 Hz, at fixed half-wing area and taper. Each recording contains three cycles, 1,920 aerodynamic intervals, 1,921 surface endpoints and 7,681 structural-quarter samples. Table~\ref{{tab:ar_frequency_startup}} and Figure~\ref{{fig:ar_frequency_startup}} compare signed pair lift over cycle 3, $[2/f,3/f]$, with one-way Fluent replay of the same recorded motion (Section~\ref{{sec:ansys}}). The native means range from {nr[0]:.2f} to {nr[1]:.2f} mN, and Fluent means from {fr[0]:.2f} to {fr[1]:.2f} mN. Fluent/UVLM mean ratios span {100*ratio[0]:.1f}--{100*ratio[1]:.1f}\%. These are model differences rather than errors against measured truth. The cases have different physical durations and retain startup transients; they do not establish settled performance, an optimum or physical accuracy.

\providecommand{{\ARStudyAssetRoot}}{{../06_figures/verification/ar_frequency_startup_native_v1}}
\input{{revision/ar_frequency_startup_table.tex}}
\begin{{figure}}[htbp]\centering
\includegraphics[width=\linewidth]{{../06_figures/extended_fluent_grid/nine_case_lift_comparison.pdf}}
\caption{{Nine-case cycle-3 comparison using each case's actual recorded motion. (a) Signed mean pair lift: solid circles denote native UVLM and dashed hollow squares denote one-way Fluent. Colour identifies half-span. (b) Ratio of the numerical means; it is not a validated accuracy measure. Lines connect recorded cases without fitting or extrapolation. The unchanged residual screen is reported in Table~\ref{{tab:ar_frequency_startup}}.}}\label{{fig:ar_frequency_startup}}
\end{{figure}}
''')
    # Three-way comparison uses C3 consistently. The historical late-12-cycle
    # baseline is explicitly retained in the note and its original figure.
    nan=Path(pub/'data/nan_wing63_published_fitted_mean_displayed_sd.csv')
    with nan.open(newline='')as f:nan_rows={int(r['frequency_hz']):r for r in csv.DictReader(f)}
    lines=[r'\begin{table}[!htbp]\centering\small',r'\caption{Published Nan reference and current cycle-3 numerical means for nominal 70 mm half-span wings. A dash denotes no corresponding retained frequency record; nominal dimensions do not establish matched experimental validation.}\label{tab:three_way_lift}',r'\begin{tabular}{rrrr}\toprule',r'$f$ (Hz) & Nan wing 63 (mN) & Native UVLM (mN) & ANSYS Fluent (mN)\\\midrule']
    for f in (20,24,25,30):
        ref=nan_rows.get(f);n=('$'+f"{float(ref['pair_mean_lift_mN_vector']):.2f}\\pm{float(ref['displayed_SD_mN_vector']):.2f}"+'$')if ref else'---'
        c=lookup.get(f'r070_f{f}');u=f"{c['nativeMeanMilliN']:.2f}"if c else'---';v=f"{c['fluentMeanMilliN']:.2f}"if c else'---'
        lines.append(f'{f} & {n} & {u} & {v}'+r'\\')
    lines += [r'\bottomrule\end{tabular}',r'\vspace{3pt}',r'\parbox{.98\linewidth}{\footnotesize Nan values are published fitted means $\pm$ displayed source SD, not 95\% CIs; the measurement protocol averages approximately 3 s. Current numerical entries use startup cycle 3, $[2/f,3/f]$, with the same recorded motion in both solvers. The 25 Hz Fluent value uses the verified prefix of its twelve-cycle record. The original late-window means, 57.685 mN native and 13.989 mN Fluent over 0.36--0.48 s, remain unchanged in Figure~\ref{fig:current_fluent_force}. Residual-screen counts are in Table~\ref{tab:ar_frequency_startup}. Nan motion, materials and averaging remain unmatched; no Nan value is inferred at 25 or 30 Hz.}',r'\end{table}']
    put(root,'three_way_lift_table.tex','\n'.join(lines)+'\n')
    p=root/'07_manuscript/revision/benchmark_recheck_followup.tex';text=p.read_text()
    matches=[line for line in text.splitlines()if line.startswith(r"Table~\ref{tab:three_way_lift} compares Nan's published reference")]
    assert len(matches)==1
    first=matches[0]
    text=text.replace(first,rf'''Table~\ref{{tab:three_way_lift}} compares Nan's published reference with current PteraSoftware--SHARPy UVLM and ANSYS Fluent outputs at their retained frequencies. At 20 Hz, Nan's fitted mean is 35.15 mN (displayed SD 0.16 mN), compared with third-cycle means of {p20['nativeMeanMilliN']:.2f} mN in native UVLM and {p20['fluentMeanMilliN']:.2f} mN in Fluent. The 25 and 30 Hz numerical cases extend the comparison, while Nan's closest recovered upper point remains 53.21 mN at 24 Hz. No experimental value is extrapolated. Differences between these unmatched experiments and model outputs are not validated prediction errors.''',1)
    assert text.count(r'\input{revision/three_way_lift_table.tex}')==1
    text=text.replace('Figure~\\ref{fig:nan_native_evidence} distinguishes the measured wing-56 means from the wing-63 fitted references and the native third-cycle results.','Figure~\\ref{fig:nan_native_evidence} distinguishes the wing-56 measured means, wing-63 fitted references and the two solvers\' third-cycle results.')
    text=text.replace('../06_figures/benchmark/nan_reference_with_displayed_sd.pdf','../06_figures/extended_fluent_grid/nan_uvlm_fluent_extended.pdf')
    caption=r"""\caption{External-reference and current numerical comparisons. (a) Nan's 90 mm wing-56 measured means; numerical SDs were not recovered. (b) Nan's 70 mm wing-63 fitted responses with displayed SD bars, and native/Fluent 70 mm startup means over cycle 3, $[2/f,3/f]$. Bars are source SDs, not 95\% CIs. Hollow numerical markers and distinct line styles preserve overlapping data without shifting their frequencies. Panels use different scales and unmatched experimental conditions.}\label{fig:nan_native_evidence}"""
    text,n=re.subn(r'\\caption\{Retained external-reference comparison\..*?\}\\label\{fig:nan_native_evidence\}',lambda m:caption,text,flags=re.S)
    assert n==1
    p.write_text(text,encoding='utf-8')
    # Keep every original long-baseline result and figure; add the grid findings.
    p=root/'07_manuscript/revision/fluent_limits_conclusion.tex';text=p.read_text()
    text=text.replace('Exploratory one-way Fluent illustration','Exploratory one-way Fluent comparisons',1)
    text=text.replace('The completed illustration uses the elastic-rate Native-F5 motion:','The retained twelve-cycle illustration uses the elastic-rate Native-F5 motion:',1)
    methods=rf'''The fixed-area extension replays the nine native cases in Table~\ref{{tab:ar_frequency_startup}}. Eight are new fluid calculations; the 70 mm, 25 Hz case reuses only the identical-motion first-three-cycle prefix of the retained baseline. Each replay starts from quiescent flow and retains the same 145,303-cell topology, fluid properties, boundary conditions and numerical schemes. Wing nodes follow the actual 1,921 recorded surface endpoints by piecewise-linear interpolation; no cycle is repeated or time-warped. The 250 $\mu$s fluid step gives 600, 480 or 400 steps over three cycles at 20, 25 or 30 Hz. The first 64 steps allow at most 300 inner iterations and the remainder 100, preserving the baseline protocol. The unchanged residual target is $10^{{-5}}$ for continuity and all three momentum components. Initial geometry and full-motion mesh checks are detailed in Supplementary Section~\ref{{app:fluent_grid_details}}.

'''
    needle=r'\paragraph*{Computed illustration and numerical limits.}'
    assert needle in text;text=text.replace(needle,methods+needle,1)
    grid=rf'''The nine cycle-3 comparisons in Figure~\ref{{fig:ar_frequency_startup}} and Table~\ref{{tab:ar_frequency_startup}} broaden the design study beyond this baseline. The comparison dataset retains all {total:,} expected fluid steps, but {missed:,} miss the combined residual/convergence-marker screen; {miss_c3:,} of {all_c3:,} cycle-3 endpoints miss it. Computational completion is therefore distinct from convergence. Supplementary Figure~\ref{{fig:fluent_grid_waveforms}} retains the nine unfiltered waveform comparisons, with per-case convergence and cycle means. Three cycles do not establish periodic settling, and a fixed numerical setup across different geometries is not a mesh-, time- or domain-independence study.

'''
    text=text.replace(r'\input{revision/fluent_study_coverage.tex}',grid+r'\input{revision/fluent_study_coverage.tex}',1)
    text=text.replace("Table~\\ref{tab:three_way_lift} places this current pair alongside Nan's published reference without substituting the older Fluent summaries.","Table~\\ref{tab:three_way_lift} separately compares the common third-cycle numerical windows with Nan's published reference; its 25 Hz note preserves this original late-window result.")
    old="Table~\\ref{tab:three_way_lift} compares Nan's published wing-63 reference with current UVLM and Fluent results. At 25 Hz, the matched-motion numerical means are 57.685 and 13.989 mN; Nan's closest recovered fitted point is 53.21 mN at 24 Hz."
    new=rf"The nine-case one-way Fluent extension compares startup cycle-3 responses using each native case's recorded motion. Table~\ref{{tab:three_way_lift}} places the 70 mm cases beside Nan's published wing-63 references, including the 20 Hz numerical means of {p20['nativeMeanMilliN']:.2f} and {p20['fluentMeanMilliN']:.2f} mN against its 35.15 mN fitted reference. The original 25 Hz late-window means remain 57.685 and 13.989 mN."
    assert old in text;text=text.replace(old,new,1);p.write_text(text,encoding='utf-8')
    # Coverage table: preserve short tests and the older raw branches distinctly.
    p=root/'07_manuscript/revision/fluent_study_coverage.tex';text=p.read_text()
    text=text.replace('Table~\\ref{tab:fluent_study_coverage} distinguishes the completed force comparison from the additional numerical and motion-transfer studies. The latter provide evidence about implementation and sensitivity, but their shorter windows do not supply further settled wing-design comparisons.','Table~\\ref{tab:fluent_study_coverage} distinguishes the nine-case startup comparison, the twelve-cycle baseline and the shorter numerical/motion-transfer studies. The extension supplies additional design configurations, while the shorter diagnostics retain their original limited scope.')
    row=rf'Current nine-case span--frequency grid & Three cycles per case; 0--0.10/0.12/0.15 s & Eight new CFD configurations plus one verified baseline prefix; {missed:,}/{total:,} strict residual-screen misses. Conditional startup means, not settled performance.\\[3pt]'+'\n'
    text=text.replace('Current recorded-motion baseline &',row+'Current recorded-motion baseline &',1)
    old='The additional native studies in Figures~\\ref{fig:controlled_old_new} and~\\ref{fig:ar_frequency_startup} therefore broaden the present design comparison without implying that an equivalent Fluent sweep has been completed.'
    new='The fixed-area comparison in Figure~\\ref{fig:ar_frequency_startup} now includes both native and Fluent outputs. The separate controlled-input native study in Figure~\\ref{fig:controlled_old_new} has no corresponding Fluent sweep; historical summaries are not substituted for either current dataset.'
    assert old in text;text=text.replace(old,new);p.write_text(text,encoding='utf-8')
    # Abstract retains the original twelve-cycle comparison and new evidence scope.
    old="Nan et al.'s published fitted reference gives 53.21 mN at 24 Hz; the current 25 Hz UVLM and one-way Fluent means are 57.69 and 13.99 mN."
    new="A nine-case fixed-area study compares native and one-way Fluent startup responses using the same recorded motion; Nan et al.'s published data provide unmatched experimental context. The retained 25 Hz twelve-cycle comparison gives 57.69 mN in UVLM and 13.99 mN in Fluent."
    for name in ('hummingbird_mav_manuscript_revision.tex','hummingbird_mav_manuscript_revision_cas_sc.tex'):
        p=root/'07_manuscript'/name;text=p.read_text();assert old in text;p.write_text(text.replace(old,new,1),encoding='utf-8')
    # Added last in S3 so all earlier supplementary figure numbers remain stable.
    s3=rf'''\section{{Nine-case recorded-motion Fluent extension}}\label{{app:fluent_grid_details}}
The extension uses the fixed-area native cases in main-text Table~\ref{{tab:ar_frequency_startup}}: $R=60$, 70 and 80 mm at 20, 25 and 30 Hz. Each source recording actually completed three cycles and supplies 1,921 accepted surface endpoints, distinct from its 7,681 structural-quarter telemetry samples. The latter are not represented as additional stored surface coordinates. Recorded positions remain in their absolute WORLD frame with the original body reference $(0,0,0.2)$ m. No force is transferred from native UVLM to Fluent.

For 60 and 80 mm wings, private copies of the initialized fluid mesh are deformed to the actual recorded initial wing coordinates. A thin-plate-spline volume displacement holds the complete outer pressure boundary fixed. Only the node-coordinate dataset changes; cell/face topology, materials, solver settings and original sources remain unchanged. Each current run captures and verifies its own wall/shadow identities before replay. The full three-cycle mesh-only motion is checked for positive volumes and minimum orthogonal quality at least 0.01; the private initial case is then reloaded, wall identities rechecked, and the flow initialized from rest. This initial volume-mesh construction is separate from the native beam/surface deformation model.

All fluid runs use four MPI processes, laminar incompressible air, PISO, second-order unsteady and spatial schemes, smoothing without remeshing, $\Delta t=250$ $\mu$s and the original $10^{{-5}}$ residual target. The first 64 fluid steps use a maximum allowance of 300 inner iterations; subsequent steps use 100. A strict residual-screen pass requires all four final printed residuals to meet the target and the corresponding explicit convergence marker. Unconverged finite steps are retained and counted rather than relabelled. Completion additionally requires every expected clock and signed load to be finite, positive-volume full-motion checks, and normal solver and driver exits. These operational conditions do not establish physical accuracy or numerical independence.

The 70 mm, 25 Hz native motion is bitwise identical to the first three cycles of the retained twelve-cycle record. Its existing CFD prefix is reused once, rather than published as a new calculation. Thus the extension comprises eight new CFD configurations plus one verified prefix. The original 0.36--0.48 s baseline comparison and its residual accounting remain unchanged.

Cycle-3 means use a piecewise-linear trapezoidal integral over exactly $[2/f,3/f]$. At 30 Hz the lower bound lies between fluid clocks, so interpolation is used only for this integration boundary. Figure~\ref{{fig:fluent_grid_waveforms}} and the accompanying waveform CSV retain genuine recorded samples on their actual clocks without phase alignment, signal filtering or invented intermediate fields. The pressure/viscous ledger retains left, right and pair signed forces and moments, with each wetted wall/shadow side included once. All {total:,} expected fluid steps are present; {missed:,} miss the strict residual screen. Cycle means and adjacent-cycle changes are descriptive startup diagnostics, not independent experimental repeats or uncertainty bounds.

\begin{{table}}[!htbp]\centering\small
\caption{{Additional startup diagnostics for the nine current Fluent configurations. All lift quantities are signed pair values in mN. Screen counts cover the full three-cycle fluid record. C2--C3 change uses the magnitude of the mean difference divided by $\max(|\overline L_2|,0.1\ \mathrm{{mN}})$; it is not a convergence or accuracy certificate.}}\label{{tab:fluent_grid_cycle_diagnostics}}
\begin{{tabular}}{{rrrrrrrr}}\toprule
$R$ (mm) & $f$ (Hz) & UVLM C3 peak & CFD C1 & CFD C2 & CFD C3 & C2--C3 (\%) & Screen\\\midrule
'''
    for c in cases:
        s3+=f"{c['semiSpanMm']} & {c['frequencyHz']:g} & {refs[c['case']]['signedFzMax_mN']:.2f} & "+' & '.join(f'{v:.3f}'for v in c['cycleMeansMilliN'])+f" & {100*c['lastCycleMeanRelativeChange']:.2f} & {c['allStepStrictPass']}/{c['completedFluidSteps']}"+r'\\'+'\n'
    s3+=r'''\bottomrule\end{tabular}
\end{table}
\begin{figure}[!htbp]\centering
\includegraphics[width=\linewidth]{../06_figures/extended_fluent_grid/nine_case_recorded_cycle3_waveforms.pdf}
\caption{Nine current fixed-area cycle-3 lift waveforms. Rows identify half-span and columns frequency. Solid blue is native UVLM; dashed orange is one-way Fluent. Each panel reports the strict CFD-screen count over fluid endpoints in $(2/f,3/f]$. The phase axis is calculated from each actual recorded clock, with no fitted phase shift. Different physical cycle durations and incomplete residual convergence limit cross-case interpretation.}\label{fig:fluent_grid_waveforms}
\end{figure}
'''
    put(root,'fluent_grid_details.tex',s3)
    p=root/'07_manuscript/hummingbird_supplement_s3.tex';text=p.read_text();needle=r'\input{revision/comparison_diagnostics_supplement.tex}';assert needle in text;text=text.replace(needle,needle+'\n'+r'\input{revision/fluent_grid_details.tex}',1);p.write_text(text,encoding='utf-8')
    for rel,b in protected.items():
        if Path(rel).parts[0]=='06_figures':assert bind(root/rel)['sha256']==b['sha256']
    save(ROOT/'analysis/manuscript_target.json',dict(root=str(root),revision='Rev43',preparedUtc=utc(),sourceRoot=str(BASE),preparation=bind(root/'build_evidence/PREPARATION_Rev43.json'),actualResultsIntegrated=True,compiled=False,visualReviewPending=True,reviewerUpdatePending=True,activated=False))
    print(json.dumps(dict(event='Rev43_actual_grid_sources_prepared',root=str(root),newCFDConfigurations=8,reusedPrefix=1,wholeRecordStrictMisses=missed,totalFluidSteps=total,compilationAndVisualReviewPending=True)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--pdf-marker-receipt',required=True);main(p.parse_args().pdf_marker_receipt)
