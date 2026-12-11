"""Improve derived plot labels from the preserved closed-timeout analysis only."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def render(folder):
    folder=Path(folder).resolve()
    report=json.loads((folder/'timeout_recording_assessment.json').read_text())
    if report['recordingCompleted'] or report['actualCommandExitCode']!=1 or report['threeCycleGatePassed']:
        raise ValueError('Require the preserved incomplete timeout analysis.')
    data=np.load(folder/'all_accepted_history_arrays.npz',allow_pickle=False)
    columns={str(name):data['all_columns'][:,i] for i,name in enumerate(data['header'])}
    with (folder/'actual_progress_runtime.csv').open(newline='') as stream:progress=list(csv.DictReader(stream))
    old=report['historicalComparison']['historicalCompleteCycleBands']
    new=report['nativeCompleteCycleBands']['total']['Fz_N']
    fig,axes=plt.subplots(2,2,figsize=(11,7),constrained_layout=True)
    axes[0,0].plot(columns['time_s'],1000*columns['Fz_N'],lw=.8,color='#2364AA')
    axes[0,0].set(xlabel='Native time (s)',ylabel='Signed total $F_z$ (mN)')
    for side,color in [('left','#2364AA'),('right','#D66B32')]:
        axes[0,1].plot(columns['time_s'],1000*columns[side+'_max_beam_z_m'],lw=.8,label=side,color=color)
    axes[0,1].set(xlabel='Native time (s)',ylabel='Recorded max. absolute beam Z (mm)');axes[0,1].legend()
    axes[1,0].semilogy([x['cycle'] for x in old],[1000*x['3000to3500RmsN'] for x in old],':o',label='Historical failed held-load candidate',color='#B6A08A')
    axes[1,0].semilogy([x['cycle'] for x in new],[1000*x['legacy3000to3500HzHalfOpenRms'] for x in new],'-o',label='New candidate: cycles 1–2 only',color='#2364AA')
    axes[1,0].set(xlabel='Complete cycle only',ylabel='3–3.5 kHz $F_z$ RMS (mN)');axes[1,0].legend(fontsize=7)
    axes[1,1].plot([int(x['accepted_intervals']) for x in progress],[float(x['elapsed_wall_s'])/60 for x in progress],'-o',ms=3,color='#168A80')
    axes[1,1].axhline(60,color='#D66B32',ls='--',label='Original 3600 s host guard')
    axes[1,1].set(xlabel='Accepted intervals',ylabel='Actual elapsed wall time (min)');axes[1,1].legend(fontsize=8)
    for ax in axes.flat:ax.grid(alpha=.2)
    fig.suptitle('Closed host timeout: 933/960 intervals — third cycle incomplete',fontsize=12)
    fig.savefig(folder/'closed_timeout_observations_v2.png',dpi=180)
    fig.savefig(folder/'closed_timeout_observations_v2.pdf');plt.close(fig)
    return folder/'closed_timeout_observations_v2.png'


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path)
    print(render(p.parse_args().folder))
