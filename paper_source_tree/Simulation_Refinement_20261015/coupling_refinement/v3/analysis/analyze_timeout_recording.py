"""Describe a closed host-timeout recording without weakening completion gates."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_closed_family as shared

TIMEOUT_MESSAGE = 'Coupled experiment wall guard exceeded before new physical interval'
AXES, GROUPS = shared.AXES, shared.GROUPS
read, write, sha, binding, require = shared.read, shared.write, shared.sha, shared.binding, shared.require


def analyze_timeout_recording(campaign):
    campaign = Path(campaign).resolve(strict=True)
    require(campaign.is_relative_to(HERE.parent/'runs'), 'Identify the actual closed v3 failed campaign.')
    receipt, terminal = read(campaign/'execution_receipt.json'), read(campaign/'actual_retained_tool_terminal.json')
    require(receipt.get('schema') == shared.CAMPAIGN_SCHEMA and receipt.get('stage') == 'proof'
            and receipt.get('status') == 'failed' and receipt.get('actualDriverExitCode') == 1
            and receipt.get('ownershipReleased') is True and bool(receipt.get('endedUtc'))
            and terminal.get('exit_code') == 1 and terminal.get('session_id') is None,
            'Timeout diagnostic requires actual closed failed command and released ownership.')
    entry = next(x for x in receipt['cases'] if x['label'] == 'coupled320_three_cycles')
    directory = Path(entry['result']['output']).resolve(strict=True)
    require(directory.parent == campaign and directory.name == entry['caseIdentity'], 'Failed recording identity escaped actual campaign.')
    manifest = read(directory/'run_manifest.json')
    require(manifest.get('schema') == shared.CASE_SCHEMA and manifest.get('status') == 'failed', 'Not the actual failed canonical-clock recording.')
    failure = manifest['failure']
    require(failure.get('type') == 'TimeoutError' and failure.get('message') == TIMEOUT_MESSAGE
            and failure.get('attachedFailureEvidence') is None,
            'This diagnostic applies only to the exact observed host timeout, without native failure substitution.')
    shared.verify_sources(manifest['sourceBindings'])
    shared.verify_sources(receipt['sourceBindings'])
    files = {name: shared._verify_small_output(directory, manifest, name) for name in
             ('history.csv', 'metrics.json', 'resolved_config.json', 'case.json', 'worker_ownership.json', 'failure.json')}
    metrics, cfg, raw_cfg, own = [read(files[name]) for name in
                               ('metrics.json', 'resolved_config.json', 'case.json', 'worker_ownership.json')]
    require(cfg == manifest['resolvedConfig'] == shared._resolved_from_case(raw_cfg), 'Preserved source/resolved configuration differs.')
    require(cfg['steps_per_cycle'] == 320 and cfg['cycle_count'] == 3 and cfg['wall_budget_s'] == 3600.
            and cfg['num_intervals'] == 960 and metrics == manifest['metrics'], 'Unexpected configured screen/metrics.')
    require(metrics['completeRequestedExecutedHorizon'] is False and metrics['completeFullResearchHorizon'] is False
            and metrics['acceptedPhysicalIntervals'] == 933 and metrics['acceptedRecordedFrames'] == 934,
            'This specific failed recording must retain its actual incomplete horizon.')
    require(manifest['workerOwnership'] == own and own['nativeClosed'] is True and own['actualDockerClientExitCode'] == 0
            and own['ownedContainerFinalCheck']['confirmedAbsent'] is True, 'Actual failed-run native worker closure is unconfirmed.')
    with files['history.csv'].open(encoding='utf-8-sig', newline='') as stream:
        parser = csv.DictReader(stream); header = parser.fieldnames; rows = list(parser)
    require(len(rows) == 934 and header, 'Actual failed native row count differs.')
    arrays = np.asarray([[float(r[k]) for k in header] for r in rows])
    require(np.isfinite(arrays).all(), 'Accepted history includes nonfinite numeric values.')
    columns = {name: arrays[:, i] for i, name in enumerate(header)}
    times = columns['time_s'];dt = cfg['resolved_native_dt_s'];frequency = cfg['frequency_hz']
    require(np.array_equal(columns['step'], np.arange(934)) and np.max(np.abs(times-np.arange(934)*dt)) <= 1e-10
            and math.isclose(times[-1], metrics['acceptedDurationS'], rel_tol=0, abs_tol=1e-10)
            and np.max(np.abs(columns['phase_rad']-times*2*np.pi*frequency)) <= 1e-9,
            'Actual accepted step/time/phase ledger differs from native configured clocks.')
    counts = metrics['acceptedEndpointCouplingIterations']
    require(len(counts) == 933 and np.array_equal(columns['coupling_iterations'][1:], counts)
            and all(type(x) is int and 2 <= x <= 40 for x in counts)
            and np.all((columns['linear_backward_error'] >= 0) & (columns['linear_backward_error'] <= 1e-10)),
            'Accepted coupling/native linear-solve ledger is inconsistent.')
    wrenches = {'total': np.column_stack([columns[k] for k in AXES])}
    wrenches.update({side: np.column_stack([columns[side+'_'+k] for k in AXES]) for side in ('left', 'right')})
    require(np.max(np.abs(wrenches['total']-wrenches['left']-wrenches['right'])) < 1e-11, 'Actual signed independent wing sum differs.')
    complete_cycles = math.floor(times[-1]*frequency+1e-10)
    require(complete_cycles == 2, 'Only two complete cycles belong to this timeout spectrum.')
    last = failure['lastControllerResult']; diagnostics = last['diagnostics']; final_gate = diagnostics['iterations'][-1]
    require(last['iterations'] == counts[-1] == 4 and diagnostics['converged'] is True
            and final_gate['generalizedLoadGate']['passed'] and final_gate['actualFullMeshChangeGate']['passed'],
            'Last accepted controller result does not retain its actual residual gate.')
    qres = max(float(np.max(np.abs(np.asarray(last['Qnew'][s])-np.asarray(last['QguessUsed'][s])))) for s in ('left', 'right'))
    require(math.isclose(qres, final_gate['generalizedLoadGate']['maxAbsoluteResidual'], rel_tol=1e-12, abs_tol=1e-20),
            'Actual mapped last load residual differs from its recorded gate.')
    guard_path = HERE.parent.parent/'v1/structure_component/guard_utils.py'
    spec = importlib.util.spec_from_file_location('readonly_native_failure_marker_parser', guard_path)
    guard = importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
    native_logs = {}
    for name in ('initialization_native_fd_capture.log', 'left_native_fd_capture.log', 'right_native_fd_capture.log'):
        path = shared._verify_small_output(directory, manifest, 'native_diagnostics/'+name)
        native_logs[name] = {'binding': binding(path), 'explicitNativeFailureMarkers': guard.native_failure_markers(path.read_text(encoding='utf-8', errors='replace'))}
    require(not any(x['explicitNativeFailureMarkers'] for x in native_logs.values()), 'Explicit native failure was persisted; do not label solely a host timeout.')
    progress_path = campaign/(entry['caseIdentity']+'.stdout.log')
    progress = [json.loads(line) for line in progress_path.read_text(encoding='utf-8').splitlines() if line.strip().startswith('{')]
    progress = [p for p in progress if p.get('component') == 'same_time_coupled']
    pi = np.array([p['acceptedIntervals'] for p in progress]);pe = np.array([p['elapsedWallS'] for p in progress])
    require(len(progress) >= 6 and np.all(np.diff(pi) > 0) and np.all(np.diff(pe) > 0), 'Actual progress elapsed ledger is incomplete/nonmonotonic.')
    speeds = np.diff(pe)/np.diff(pi)
    recent = speeds[-5:]
    remaining = 960-933
    median = float(np.median(recent))
    forecast = {'basis': 'Actual last five20-interval progress differences, same resolution only; descriptive forecast, no runtime guarantee.',
        'recentSecondsPerInterval': recent.tolist(), 'medianRecentSecondsPerInterval': median,
        'remainingUnacceptedIntervals': remaining, 'additionalSameRateSeconds': remaining*median,
        'estimatedFreshThreeCycleWallSecondsAtSamePerformance': float(manifest['elapsedWallS'])+remaining*median,
        'nativeFinalizationAndNewProcessVariabilityNotGuaranteed': True}
    stats = shared.statistics()
    cycle_stats = []
    for cycle in (1, 2):
        start, end = (cycle-1)/frequency, cycle/frequency
        knots = np.r_[start, times[(times > start) & (times < end)], end]
        cycle_stats.append({'cycle': cycle, 'coldStartCycle': cycle == 1,
            'groups': {group: {name: {'signedMean': stats.exact_linear_mean(np.interp(knots, times, wrenches[group][:, j]), knots),
                'signedWaveformRms': stats.exact_linear_rms(np.interp(knots, times, wrenches[group][:, j]), knots)}
                for j, name in enumerate(AXES)} for group in GROUPS}})
    output = campaign/'analysis_timeout'
    require(not output.exists(), 'Timeout analysis output is append-only.')
    output.mkdir(exist_ok=False)
    np.savez_compressed(output/'all_accepted_history_arrays.npz', header=np.asarray(header), all_columns=arrays)
    bands = {group: {name: [] for name in AXES} for group in GROUPS}
    with (output/'two_complete_cycle_full_signed_fft.csv').open('x', newline='', encoding='utf-8') as stream:
        writer=csv.writer(stream);writer.writerow(['group','component','cycle','frequency_hz','normalized_fft_real','normalized_fft_imag','one_sided_power','nyquist_hz'])
        for group in GROUPS:
            for j, name in enumerate(AXES):
                for cycle in (1, 2):
                    f, c, p = shared.resolved_spectrum(wrenches[group][(cycle-1)*320:cycle*320, j], 1/dt)
                    writer.writerows([group,name,cycle,float(fi),float(ci.real),float(ci.imag),float(poi),.5/dt] for fi,ci,poi in zip(f,c,p))
                    bands[group][name].append({'cycle':cycle,**shared.spectral_bands(f,p,.5/dt)})
    old_path = shared.FRESH/'analysis/failed_bdf2_320_20261015_v2/diagnosis.json'
    old = read(old_path)
    comparison = {'historicalDerivedSummary': binding(old_path), 'historicalCompleteCycleBands': old['completeCycleBands'],
        'newCompleteCycles': [1,2], 'newVerticalForceBands': bands['total']['Fz_N'],
        'sameCompletedHorizonCompared': False, 'comparativeStabilityEstablished': False,
        'definition': 'Old failed held-load BDF2 summary is historical evidence only. Newthirdcycle is incomplete and excluded. No old raw archive is read or reused as a new result.'}
    structural = {side: {'maxRecordedAbsoluteBeamZM': float(np.max(columns[side+'_max_beam_z_m'])),
                         'maxRecordedAbsoluteAccelerationMps2': float(np.max(columns[side+'_max_acceleration_mps2'])),
                         'lastRecordedAbsoluteBeamZM': float(columns[side+'_max_beam_z_m'][-1]),
                         'lastRecordedAbsoluteAccelerationMps2': float(columns[side+'_max_acceleration_mps2'][-1])}
                  for side in ('left','right')}
    unique,number=np.unique(counts,return_counts=True)
    report = {'schema':'closed-incomplete-v3-host-timeout-descriptive-analysis-1',
        'createdUtc':datetime.now(timezone.utc).isoformat(),'campaign':str(campaign),'caseDirectory':str(directory),
        'analysisSource':binding(__file__),'formulaSource':binding(shared.__file__),'nativeErrorParserSource':binding(guard_path),
        'actualRetainedTerminal':binding(campaign/'actual_retained_tool_terminal.json'),'executionReceipt':binding(campaign/'execution_receipt.json'),
        'caseManifest':binding(directory/'run_manifest.json'),'inputBindings':{name:binding(path) for name,path in files.items()},
        'recordingCompleted':False,'actualCommandExitCode':1,'actualFailure':{'type':failure['type'],'message':failure['message']},
        'requestedIntervals':960,'acceptedIntervals':933,'acceptedFrames':934,'lastRecordedTimeS':float(times[-1]),
        'completeCyclesUsedForFFT':[1,2],'thirdPartialCycleExcludedFromFFT':True,
        'thirdPartialCycle':{'startS':2/frequency,'endS':float(times[-1]),'recordedIntervals':293,'requestedIntervals':320},
        'allAcceptedHistoryNumericColumnsFinite':True,'signedLastTotalWrench':dict(zip(AXES,wrenches['total'][-1].tolist())),
        'structuralObservations':structural,'completeCycleSignedStatistics':cycle_stats,'nativeCompleteCycleBands':bands,
        'lastAcceptedController':{'iterations':4,'intervalEndS':diagnostics['intervalEndS'],
            'actualQMaximumResidualN':qres,'finalGeneralizedLoadGate':final_gate['generalizedLoadGate'],
            'finalActualFullMeshChangeGate':final_gate['actualFullMeshChangeGate'],'convergedToDeclaredInterfaceGates':True},
        'iterationDistribution':{'minimum':min(counts),'maximum':max(counts),'mean':float(np.mean(counts)),
                                 'counts':{str(int(i)):int(n) for i,n in zip(unique,number)}},
        'nativeDiagnosticLogs':native_logs,'explicitNativeFailureMarkersObserved':False,
        'positiveNativeStructuralConvergenceEstablished':False,'runtimeForecast':forecast,'progressLog':binding(progress_path),
        'historicalComparison':comparison,'rawFrameArchivesRead':0,'historicalRawArchivesRead':0,
        'stabilityPassThresholdAdded':False,'nativeFSIStabilityEstablished':False,'fullTwelveCycleResearchCompleted':False,
        'threeCycleGatePassed':False,'temporalRefinementEstablished':False,'physicalValidationEstablished':False}
    with (output/'actual_progress_runtime.csv').open('x',newline='',encoding='utf-8') as stream:
        writer=csv.writer(stream);writer.writerow(['accepted_intervals','elapsed_wall_s','seconds_per_interval_since_previous_progress'])
        writer.writerows([int(i),float(e),None if j==0 else float(speeds[j-1])] for j,(i,e) in enumerate(zip(pi,pe)))
    _plots(times,wrenches,columns,bands,comparison,pi,pe,output)
    report['derivedOutputs']={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in output.iterdir() if p.is_file()}
    write(output/'timeout_recording_assessment.json',report)
    return {'output':str(output),'recordingCompleted':False,'acceptedIntervals':933,'completeCyclesUsedForFFT':[1,2],
            'structuralObservations':structural,'lastQMaximumResidualN':qres,'runtimeForecast':forecast,
            'completeFzBands':bands['total']['Fz_N'],'threeCycleGatePassed':False}


def _plots(times,wrenches,columns,bands,comparison,pi,pe,output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(11,7),constrained_layout=True)
    axes[0,0].plot(times,1000*wrenches['total'][:,2],lw=.8,color='#2364AA');axes[0,0].set(xlabel='Native time(s)',ylabel='Signed totalFz(mN)')
    for side,color in [('left','#2364AA'),('right','#D66B32')]:
        axes[0,1].plot(times,1000*columns[side+'_max_beam_z_m'],lw=.8,label=side,color=color)
    axes[0,1].set(xlabel='Native time(s)',ylabel='Recorded maxabsolute beamZ(mm)');axes[0,1].legend()
    old=comparison['historicalCompleteCycleBands'];new=bands['total']['Fz_N']
    axes[1,0].semilogy([x['cycle'] for x in old],[1000*x['3000to3500RmsN'] for x in old],':o',label='Historical failedheld-loadcandidate',color='#B6A08A')
    axes[1,0].semilogy([x['cycle'] for x in new],[1000*x['legacy3000to3500HzHalfOpenRms'] for x in new],'-o',label='Newincomplete recording:onlycycles1/2',color='#2364AA')
    axes[1,0].set(xlabel='Complete cycleonly',ylabel='3–3.5kHzFz RMS(mN)');axes[1,0].legend(fontsize=7)
    axes[1,1].plot(pi,pe/60,'-o',ms=3,color='#168A80');axes[1,1].axhline(60,color='#D66B32',ls='--',label='Original3600s hostguard')
    axes[1,1].set(xlabel='Accepted intervals',ylabel='Actual elapsed walltime(min)');axes[1,1].legend(fontsize=8)
    for ax in axes.flat:ax.grid(alpha=.2)
    fig.suptitle('Closedhosttimeout:933/960intervals — failedrecording; thirdcycleincomplete',fontsize=12)
    fig.savefig(output/'closed_timeout_observations.png',dpi=180);fig.savefig(output/'closed_timeout_observations.pdf');plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('campaign',type=Path)
    print(json.dumps(analyze_timeout_recording(parser.parse_args().campaign),indent=2))
