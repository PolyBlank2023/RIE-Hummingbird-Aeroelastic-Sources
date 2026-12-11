"""Plot actual closed conditional aerodynamic results only. No solver or synthetic fields."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,csv,hashlib,json,os,textwrap
ROOT=Path(__file__).resolve().parent
BLUE='#2166ac';ORANGE='#e67e22';INK='#172b3a'
def bind(p):
 p=Path(p);return dict(path=str(p.resolve()),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def loadcsv(p):
 with Path(p).open(newline='',encoding='utf-8')as f:return list(csv.DictReader(f))
def main(analysis_path,waveform_case,output_prefix):
 analysis_path=Path(analysis_path);summary=json.loads(analysis_path.read_text(encoding='utf-8'))
 assert summary['schema']=='independent-closed-controlled-factor-analysis-v1'
 assert summary['closedCampaignStatus']in('completed','completed_with_failures')
 assert summary['completeCycle4Cases']>=2 and summary['fixedRecordedStructure']is True
 assert summary['physicalValidationEstablished']is False and summary['conditionalEffectsAdditive']is False
 for row in summary['resultBindings']:
  assert bind(row['path'])['sha256']==row['sha256']
 table=loadcsv(analysis_path.parent/'cycle4_conditional_effects.csv');waves=loadcsv(analysis_path.parent/'cycle4_actual_waveforms.csv')
 bycase={r['case']:r for r in table};assert waveform_case in bycase
 selected=bycase[waveform_case];base=selected['baseline'];assert base in bycase and waveform_case!=base
 rows=[r for r in table if r['case']!=r['baseline']];assert rows
 prefix=Path(output_prefix).resolve();assert prefix.is_relative_to(ROOT)
 paths=[prefix.with_suffix('.pdf'),prefix.with_suffix('.png'),prefix.with_suffix('.manifest.json')]
 assert not any(p.exists()for p in paths),'Use a fresh output prefix; preserve old artwork'
 prefix.parent.mkdir(parents=True,exist_ok=True)
 os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'mpl_cache'));os.environ.setdefault('OMP_NUM_THREADS','1');os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.lines import Line2D
 plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9.5,'axes.labelsize':10,'axes.titlesize':10.5,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#607385','axes.labelcolor':INK,'text.color':INK})
 fig=plt.figure(figsize=(6.5,max(6.4,4.2+.38*len(rows))),facecolor='white')
 grid=fig.add_gridspec(2,1,height_ratios=[max(1.4,.34*len(rows)),2.25],hspace=.42,left=.36,right=.97,top=.89,bottom=.13)
 ax=fig.add_subplot(grid[0]);wave=fig.add_subplot(grid[1])
 fig.suptitle('Conditional aerodynamic factor comparisons',fontsize=12,fontweight='bold',x=.53,y=.977)
 fig.text(.53,.944,'Recorded structural response held fixed; no new SHARPy solve',ha='center',fontsize=9.5,color=INK)
 labels=[]
 for i,row in enumerate(rows):
  delta=float(row['conditional_delta_mN']);numerical=row['temporal_resolution_differs']=='True'or row['aerodynamic_grid_differs']=='True'
  color=ORANGE if numerical else BLUE;marker='s'if numerical else'o'
  ax.plot([0,delta],[i,i],color=color,alpha=.48,lw=1.8)
  ax.scatter([delta],[i],s=32,marker=marker,facecolor='white'if numerical else color,edgecolor=color,zorder=3)
  labels.append('\n'.join(textwrap.wrap(row['case'],27))+f"\n{row['steps_per_cycle']} intervals/cycle; {row['span_panels']} x {row['chord_panels']} panels/wing")
 ax.set_yticks(range(len(rows)),labels);ax.invert_yaxis();ax.axvline(0,color='#536b80',lw=.9);ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True)
 ax.set_xlabel('Signed mean-lift difference from designated control (mN)')
 ax.set_title('(a) Complete cycle 4: conditional changes',loc='left',pad=10,fontweight='bold')
 ax.legend(handles=[Line2D([0],[0],marker='o',color=BLUE,lw=0,label='Input-factor diagnostic'),Line2D([0],[0],marker='s',mfc='white',color=ORANGE,lw=0,label='Different time/grid resolution')],loc='best',frameon=False,fontsize=9.5)
 for case,color,label in [(base,BLUE,'Control: '+base),(waveform_case,ORANGE,'Changed: '+waveform_case)]:
  a=[r for r in waves if r['case']==case];assert len(a)>=2
  wave.plot([float(r['cycle4_phase_deg'])for r in a],[float(r['signed_pair_lift_mN'])for r in a],color=color,lw=1.3,label=label)
 wave.axhline(0,color='#8999a8',lw=.7);wave.set_xlim(0,360);wave.set_xticks([0,90,180,270,360]);wave.grid(alpha=.18);wave.set_xlabel('Cycle-4 phase (deg)');wave.set_ylabel('Signed pair lift (mN)');wave.set_title('(b) Recorded force traces on the original clocks',loc='left',pad=9,fontweight='bold');wave.legend(loc='best',frameon=False,fontsize=9.5)
 fig.text(.035,.066,'Window: 0.12-0.16 s. Each effect is conditional on its designated control; effects are not additive.\nTime/grid changes are numerical diagnostics. No physical-validation or convergence claim.',ha='left',va='top',fontsize=9,color='#41556a')
 fig.savefig(paths[0],bbox_inches=None);fig.savefig(paths[1],dpi=300,bbox_inches=None);plt.close(fig)
 manifest=dict(schema='actual-closed-OAT-scientific-figure-v1',createdUtc=datetime.now(timezone.utc).isoformat(),analysis=bind(analysis_path),source=bind(__file__),inputTable=bind(analysis_path.parent/'cycle4_conditional_effects.csv'),inputWaveforms=bind(analysis_path.parent/'cycle4_actual_waveforms.csv'),outputs=[bind(paths[0]),bind(paths[1])],waveformCase=waveform_case,waveformControl=base,selectedWaveformRule='Explicit CLI case; all completed conditional mean comparisons remain displayed and archived.',failedOrNoFullCycle4Cases=summary['failedOrNoFullCycle4Cases'],scope='Actual conditional native aerodynamic replays with fixed recorded structural response; no fabricated wing/flow fields, no full FSI and no exact historical reproduction.',nativeOrCFDInvoked=False,conditionalEffectsAdded=False,physicalValidationEstablished=False,visualQAPending=True)
 paths[2].write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'figure':str(paths[1]),'pdf':str(paths[0]),'manifest':bind(paths[2]),'visualQAPending':True}))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--analysis',required=True,type=Path);p.add_argument('--waveform-case',required=True);p.add_argument('--output-prefix',required=True,type=Path);a=p.parse_args();main(a.analysis,a.waveform_case,a.output_prefix)
