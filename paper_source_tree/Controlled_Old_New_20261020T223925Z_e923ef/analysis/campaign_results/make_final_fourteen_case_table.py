"""Create a compact appendix table only from the final genuinely closed14-case analysis."""
from pathlib import Path
import argparse,json,hashlib
HERE=Path(__file__).resolve().parent
GROUPS=[('Current input comparisons', [('baseline', 'Current control'), ('ambient_legacy_mx45', 'Ambient $(-0.45,0,0)$ m/s'), ('zero_elastic', 'Zero elastic fields'), ('bulge_scale_1', 'Initial-bulge scale $\\mu_g:0.35\\to1$'), ('uniform_chord80', 'Uniform chord feathering'), ('fixture_ry90', 'Physical fixture $R_y(90^\\circ)$'), ('uniform_chord_ry90_80', 'Uniform feathering + fixture rotation')]), ('Numerical diagnostics', [('grid_12x6', 'Aerodynamic lattice $12\\times6$'), ('baseline20', 'Current control, 20 intervals'), ('baseline160', 'Current control, 160 intervals'), ('fixture_ry90_160', 'Fixture rotation, 160 intervals'), ('uniform_chord160', 'Uniform feathering, 160 intervals')]), ('Separate vector / compound diagnostics', [('fixture_covariant80', 'Covariant geometry + wake rotation'), ('legacy_geometry80', 'Prescribed legacy geometry')])]
def bind(p):
 p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def main(analysis,out):
 a=json.loads(Path(analysis).read_text());assert a['schema']=='independent-closed-controlled-factor-analysis-v4'
 assert a['completeCycle4Cases']==14 and len(a['caseResults'])==14 and a['physicalValidationEstablished']is False
 for b in a['resultBindings']:assert bind(b['path'])['sha256']==b['sha256']
 rows={r['case']:r for r in a['caseResults']};assert set(rows)=={k for title,g in GROUPS for k,label in g}
 out=Path(out).resolve();assert out.is_relative_to(HERE)and not out.exists();out.mkdir(parents=True)
 title=r'\caption{Controlled current-engine aerodynamic replays over the common fourth cycle, $0.12$--$0.16$ s. Means are signed pair $F_{z,\mathrm W}$; all six signed force/moment components per wing are retained in the supporting data. Structural inputs are prescribed without changed-load feedback; no fresh SHARPy solve occurs in these 14 replays.}'
 lines=[r'\begin{table}[!htbp]',r'\centering',r'\small',title,r'\label{tab:controlled_old_new}',r'\begin{tabular}{p{0.44\linewidth}rrp{0.24\linewidth}}',r'\toprule',r'Case / changed input & Intervals/cycle & Mean (mN) & Control / comparison \\',r'\midrule']
 controls={'baseline':'Reference','baseline20':'Temporal baseline','baseline160':'Temporal baseline','fixture_covariant80':'Rotated vector check','legacy_geometry80':'Compound bridge'}
 for gi,(title,group)in enumerate(GROUPS):
  if gi:lines.append(r'\addlinespace[2pt]')
  lines.append(r'\multicolumn{4}{l}{\textit{'+title+r'}}\\')
  for key,label in group:
   r=rows[key]
   if key in controls:comparison=controls[key]
   elif key=='uniform_chord_ry90_80':
    assert r['baseline']=='fixture_ry90';comparison=r'$\Delta$ vs fixture: '+format(r['conditional_delta_mN'],'+.3f')
   elif key.endswith('160'):
    assert r['baseline']=='baseline160';comparison=r'$\Delta$ vs control160: '+format(r['conditional_delta_mN'],'+.3f')
   else:
    assert r['baseline']=='baseline';comparison=r'$\Delta$ vs control80: '+format(r['conditional_delta_mN'],'+.3f')
   lines.append(label+' & '+str(r['steps_per_cycle'])+' & '+format(r['signed_mean_mN'],'.3f')+' & '+comparison+r' \\')
 lines.extend([r'\bottomrule',r'\end{tabular}',r'\par\smallskip',r'\begin{minipage}{0.96\linewidth}\footnotesize',r'$\Delta$ values are in mN. The fixture test changes WORLD vertical projection and orientation relative to the fixed imposed wake. The co-rotated vector diagnostic and compound geometry bridge are separate from the single-input comparisons. Zero-elastic and legacy cases use zero elastic fields; other cases reuse declared mappings of recorded current q/qdot. No convergence, experimental confidence interval or physical-accuracy claim follows from four-cycle completion.',r'\end{minipage}',r'\end{table}'])
 q=out/'controlled_old_new_table.tex';q.write_text('\n'.join(lines)+'\n')
 m=dict(schema='actual-fourteen-case-appendix-table-v1',analysis=bind(analysis),source=bind(__file__),table=bind(q),rowCount=14,comparisonGroups=[x[0]for x in GROUPS],newSolverInvoked=False,physicalValidationEstablished=False,visualQAPendingActualManuscriptBuild=True)
 (out/'table_manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps(m))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--analysis',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();main(a.analysis,a.out)
