"""Describe only a completed native 320-step child while its family may be active.

This separate stage reader never reads a root execution receipt, another child,
or raw native archive. It cannot award a full-family or refinement result.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
CPL = HERE.parent
OPS = CPL/'family_ops_v1'
SHARED_PATH = OPS/'analysis/analyze_closed_family.py'
SHARED_SHA = '3efc2a1da10661e6de8d137e82587bd1353bb842878bde08103bd64a4a0e543e'
import hashlib
if hashlib.sha256(SHARED_PATH.read_bytes()).hexdigest() != SHARED_SHA:
    raise ValueError('Pinned shared scalar/spectral helper changed.')
sys.path.insert(0,str(SHARED_PATH.parent))
import analyze_closed_family as shared
read, write, sha, binding, require = shared.read, shared.write, shared.sha, shared.binding, shared.require
verify_sources, _verify_small_output, _resolved_from_case = shared.verify_sources, shared._verify_small_output, shared._resolved_from_case
summarize_signed_history = shared.summarize_signed_history
NUMERICAL_RUNTIME = CPL/'v3'
CASE_SCHEMA, POLICY_SHA = shared.CASE_SCHEMA, shared.POLICY_SHA
AXES, GROUPS = shared.AXES, shared.GROUPS

SOURCE_160_PATH=HERE/'analyze_closed_stage.py'
SOURCE_160_SHA='3d2d78888e62941f0ac941f5d03950a5c543255c59fbcdf5ea2b085abfa9bdb6'
require(sha(SOURCE_160_PATH) == SOURCE_160_SHA, 'Executed160 source changed;320 adaptation provenance is invalid.')

def validate_stage_metadata(manifest):
    require(manifest.get('schema') == CASE_SCHEMA and manifest.get('status') == 'completed'
            and manifest.get('failure') is None and bool(manifest.get('endedUtc'))
            and manifest.get('explicitLimitedPrefix') is False,
            'Only a completed full native child can be assessed as a closed stage.')
    cfg=manifest.get('resolvedConfig',{}); metrics=manifest.get('metrics',{})
    require(cfg.get('steps_per_cycle') == 320 and cfg.get('cycle_count') == 12
            and cfg.get('num_intervals') == 3840 and cfg.get('num_frames') == 3841
            and metrics.get('acceptedPhysicalIntervals') == 3840 and metrics.get('acceptedRecordedFrames') == 3841
            and metrics.get('completeRequestedExecutedHorizon') is True
            and metrics.get('completeFullResearchHorizon') is True,
            'Native stage is not the full320-step12-cycle recording.')
    own=manifest.get('workerOwnership',{})
    require(own.get('nativeClosed') is True and own.get('actualDockerClientExitCode') == 0
            and own.get('ownedContainerFinalCheck',{}).get('confirmedAbsent') is True,
            'Completed child native worker closure/actualzeroexit/absence is unconfirmed.')


def load_closed_stage(directory, stats, criteria):
    """Strict explicit loader for actual new manifest, metrics and CSV schemas."""
    directory = Path(directory).resolve(strict=True)
    require(directory.is_relative_to(OPS/'runs') and directory.parent.parent == OPS/'runs',
            'Select one explicitly identified native child under the operational runs.')
    steps_per_cycle = 320
    manifest = read(directory / 'run_manifest.json')
    validate_stage_metadata(manifest)
    require(manifest.get('schema') == CASE_SCHEMA
            and manifest.get('status') == 'completed' and manifest.get('failure') is None
            and bool(manifest.get('endedUtc')),
            'Not a completed actual canonical-clock v3 coupled native recording.')
    require(manifest.get('explicitLimitedPrefix') is False, 'Limited proof prefixes are not full research cases.')
    require(manifest.get('numericalCouplingPolicySha256') == POLICY_SHA, 'Case used another coupling policy.')
    verify_sources(manifest['sourceBindings'])
    numerical_paths = [NUMERICAL_RUNTIME/'coupling_policy.json', NUMERICAL_RUNTIME/'coupled_backend.py',
                       OPS/'coupled_backend_ops.py', OPS/'host_copy_receipt.json']
    for component in ('structural_interface', 'transactional_aero', 'coupling_controller'):
        numerical_paths.extend(sorted((NUMERICAL_RUNTIME/component).glob('*.py')))
    require(all(str(p.resolve()) in manifest['sourceBindings'] for p in numerical_paths),
            'Case lacks explicit unchanged canonical numerical-source bindings.')
    names = ('resolved_config.json', 'case.json', 'metrics.json', 'history.csv', 'worker_ownership.json', 'initialize_request.json')
    files = {name: _verify_small_output(directory, manifest, name) for name in names}
    cfg, raw_case, metrics, ownership, initialize = [read(files[name]) for name in
        ('resolved_config.json', 'case.json', 'metrics.json', 'worker_ownership.json', 'initialize_request.json')]
    require(cfg == manifest['resolvedConfig'] == _resolved_from_case(raw_case),
            'Actual case/resolved configuration differs from its preserved source schema.')
    budget = shared.positive_budget(manifest.get('effectiveOperationalWallBudgetS'))
    require(cfg['wall_budget_s'] == manifest.get('originalConfigurationWallBudgetS') == 3600.
            and manifest.get('operationalWallBudgetOverrideS') == budget
            and manifest.get('operationalOverrideScope') == shared.OPERATIONAL_SCOPE
            and Path(manifest['numericalRuntimeRoot']).resolve() == NUMERICAL_RUNTIME,
            'Original configuration or explicit operational wall guard is inconsistent.')
    operational_guard = {'originalConfigurationWallBudgetS':3600., 'effectiveOperationalWallBudgetS':budget,
                         'scope':'Completed child manifest only; active root admission/overall exit not assessed.'}
    require(metrics == manifest['metrics'], 'Metrics file differs from the actual completed case manifest.')
    require(manifest.get('workerOwnership') == ownership and ownership.get('nativeClosed') is True
            and ownership.get('actualDockerClientExitCode') == 0
            and ownership.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True,
            'Fresh owned native worker closure/absence is unconfirmed.')
    require(ownership.get('containerName', '').startswith('v5-coupling-guard-'), 'Unexpected native worker identity.')
    intervals, frames = 12 * steps_per_cycle, 12 * steps_per_cycle + 1
    require(cfg['steps_per_cycle'] == steps_per_cycle and cfg['cycle_count'] == 12
            and cfg['num_intervals'] == intervals and cfg['num_frames'] == frames,
            'Case does not contain the full requested 12-cycle resolution.')
    require(cfg['structural_substeps'] == 4 and cfg['geometry_branch'] == 'live_effective_beam_z',
            'Wrong structural-quarter or live geometry method.')
    require(manifest['requestedFullResearchIntervals'] == manifest['requestedExecutedIntervals'] == intervals,
            'Executed interval horizon is a prefix or differs from configured research horizon.')
    require(metrics.get('explicitLimitedPrefix') is False and metrics.get('completeFullResearchHorizon') is True
            and metrics.get('completeRequestedExecutedHorizon') is True
            and metrics.get('acceptedPhysicalIntervals') == intervals
            and metrics.get('acceptedRecordedFrames') == frames,
            'Full accepted native horizon has not been established.')
    probe_indices = manifest['fourQuarterCheckpointReplayIndicesRequested']
    require(probe_indices == [0, 320] and metrics['successfulFourQuarterReplayProbeIndices'] == probe_indices,
            'Requested native four-quarter replay proofs did not complete.')
    for index in probe_indices:
        proof_path = _verify_small_output(directory, manifest, 'four_quarter_checkpoint_replay_%06d.json' % index)
        proof = read(proof_path)
        require(proof.get('completed') is True
                and len(proof.get('quarterComparisons', [])) == 4
                and all(q['allReturnedNumericalArraysAndClocksExactlyEqual'] for q in proof['quarterComparisons'])
                and proof.get('acceptedStartRestoreComparison', {}).get('allReturnedNumericalArraysAndClocksExactlyEqual') is True,
                'Recorded native checkpoint proof lacks exact returned-array/clock replay.')
    dt, frequency = cfg['resolved_native_dt_s'], cfg['frequency_hz']
    require(math.isclose(dt * frequency * steps_per_cycle, 1., rel_tol=0, abs_tol=1e-12)
            and math.isclose(cfg['resolved_structural_dt_s'], dt/4, rel_tol=0, abs_tol=1e-15)
            and math.isclose(cfg['max_wake_rows'] * dt, cfg['resolved_wake_horizon_s'], rel_tol=0, abs_tol=1e-12),
            'Recorded temporal/physical wake resolution is inconsistent.')
    for side in ('left', 'right'):
        require(initialize[side]['dtS'] == dt/4 and initialize[side]['numSteps'] == 4 * intervals
                and initialize[side]['elements'] == cfg['beam_elements']
                and initialize[side]['stiffnessScale'] == cfg['stiffness_scale']
                and initialize[side]['thicknessM'] == cfg['effective_beam_thickness_m'],
                'Native structural initialization differs from declared step/beam parameters.')
    transaction = metrics['aerodynamicTransactionDiagnostics']
    require(transaction.get('state') == 'accepted' and transaction.get('acceptedStep') == intervals
            and transaction.get('acceptedPointCaptureCount') == frames
            and transaction.get('acceptedGammaShiftCount') == frames,
            'Aerodynamic accepted clock/history capture did not commit exactly once per physical frame.')
    counts = metrics['acceptedEndpointCouplingIterations']
    require(len(counts) == intervals and all(type(v) is int and 2 <= v <= 40 for v in counts),
            'Accepted endpoints lack valid completed coupling iteration counts.')
    require(metrics['maximumAcceptedEndpointCouplingIterations'] == max(counts),
            'Maximum accepted coupling iteration count differs from its complete ledger.')
    with files['history.csv'].open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames
        rows = list(reader)
    required = ['step', 'time_s', 'phase_rad', *AXES]
    required += [side + '_' + axis for side in ('left', 'right') for axis in AXES]
    required += ['coupling_iterations', 'linear_backward_error']
    required += [side+'_'+name for side in ('left','right') for name in ('max_beam_z_m','max_acceleration_mps2')]
    require(header and set(required) <= set(header) and len(header) == len(set(header)), 'Unexpected v2 signed-load CSV schema.')
    require(len(rows) == frames, 'Full v2 CSV native frame count differs from completed metrics.')
    arrays = np.asarray([[float(row[name]) for name in header] for row in rows], dtype=float)
    require(np.isfinite(arrays).all(), 'Recorded native CSV contains nonfinite numeric values.')
    columns = {name: arrays[:, i] for i, name in enumerate(header)}
    require(np.array_equal(columns['step'], np.arange(frames)), 'CSV native physical steps skipped or repeated.')
    times = columns['time_s']
    require(np.all(np.diff(times) > 0) and np.max(np.abs(times - np.arange(frames)*dt)) <= 1e-10,
            'Native CSV clock differs from its full configured timestep.')
    require(np.max(np.abs(columns['phase_rad'] - times*2*np.pi*frequency)) <= 1e-9,
            'Recorded unwrapped phase differs from the actual physical clock.')
    require(math.isclose(times[-1], cfg['resolved_duration_s'], rel_tol=0, abs_tol=1e-10)
            and math.isclose(times[-1], metrics['acceptedDurationS'], rel_tol=0, abs_tol=1e-10),
            'Completed configuration/metrics/history clocks disagree.')
    require(np.array_equal(columns['coupling_iterations'][1:], counts)
            and columns['coupling_iterations'][0] == 0
            and np.all((columns['linear_backward_error'] >= 0) & (columns['linear_backward_error'] <= 1e-10)),
            'Accepted CSV iterations or existing native backward-error guard differ from metrics.')
    wrenches = {'total': np.column_stack([columns[axis] for axis in AXES])}
    wrenches.update({side: np.column_stack([columns[side + '_' + axis] for axis in AXES]) for side in ('left', 'right')})
    signed_sum_error = np.max(np.abs(wrenches['total'] - wrenches['left'] - wrenches['right']), axis=0)
    require(np.all(signed_sum_error <= 1e-11 + 1e-10*np.max(np.abs(wrenches['total']), axis=0)),
            'Native total six signed loads differ from independent wing sum.')
    summary = summarize_signed_history(times, wrenches, frequency, stats, criteria)
    for side in ('left','right'):
        require(np.all(columns[side+'_max_beam_z_m'] >= 0)
                and np.all(columns[side+'_max_acceleration_mps2'] >= 0),
                'Absolute native structural observations cannot be negative.')
    declared_raw = {name:value for name,value in manifest['outputs'].items() if name.startswith('raw_outputs/')}
    require(bool(declared_raw), 'Native archive preservation is undeclared in completed child manifest.')
    return {'directory': str(directory), 'manifest': manifest, 'metrics': metrics, 'config': cfg,
            'header': header, 'arrays': arrays, 'times': times, 'wrenches': wrenches,
            'summary': summary, 'inputBindings': {name: binding(path) for name, path in files.items()},
            'manifestBinding': binding(directory / 'run_manifest.json'),
            'operationalGuard': operational_guard,
            'declaredRawArchiveBindingsNotReread': declared_raw,
            'signedIndependentWingSumMaximumErrorByComponent': dict(zip(AXES, signed_sum_error.tolist())),
            'rawArchivesRead': 0, 'columns':columns}


def render_compact_plot(case, bands, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2,3,figsize=(12.3,6.5),layout='constrained')
    colors={'total':'#243649','left':'#2364AA','right':'#D66B32'}
    cycles=np.arange(1,13)
    n=320
    for group in GROUPS:
        axes[0,0].plot(case['summary']['phase']*360,
                       1000*case['summary']['waveforms'][group][:,2],
                       color=colors[group],lw=.9,label=group)
        means=[entry['groups'][group]['Fz_N']['signedMean']*1000 for entry in case['summary']['cycles']]
        axes[0,1].plot(cycles,means,'-o',ms=2.5,lw=.8,color=colors[group])
        hf=[entry['above500HzInclusiveRms']*1000 for entry in bands[group]['Fz_N']]
        axes[1,0].semilogy(cycles,hf,'-o',ms=2.5,lw=.8,color=colors[group])
    for cycle,color in ((3,'#2364AA'),(12,'#D66B32')):
        f,c,p=shared.resolved_spectrum(case['wrenches']['total'][(cycle-1)*n:cycle*n,2],
                                       1/case['config']['resolved_native_dt_s'])
        positive=p>0
        axes[0,2].semilogy(f[positive],1000*np.sqrt(p[positive]),color=color,lw=.8,label='cycle '+str(cycle))
    for side in ('left','right'):
        axes[1,1].plot(case['times'],1000*case['columns'][side+'_max_beam_z_m'],
                       color=colors[side],lw=.8,label=side)
        axes[1,2].plot(case['times'],case['columns'][side+'_max_acceleration_mps2'],
                       color=colors[side],lw=.8)
    labels=[('Final-cycle signed vertical force','Unshifted phase (deg)','Fz (mN)'),
            ('Signed cycle mean vertical force','Complete cycle','Mean Fz (mN)'),
            ('Total vertical-force spectrum','Resolved native frequency (Hz)','One-sided bin RMS (mN)'),
            ('Descriptive resolved high-frequency response','Complete cycle','500–4000 Hz Fz RMS (mN)'),
            ('Actual structural displacement','Native time (s)','Maximum absolute beam Z (mm)'),
            ('Actual structural acceleration','Native time (s)','Maximum absolute acceleration (m/s²)')]
    for ax,(title,xlabel,ylabel) in zip(axes.flat,labels):
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
        ax.grid(alpha=.2)
        ax.tick_params(labelsize=8)
        ax.title.set_fontsize(10)
        ax.xaxis.label.set_size(9); ax.yaxis.label.set_size(9)
    axes[0,0].legend(fontsize=8)
    axes[0,2].legend(fontsize=8)
    axes[1,1].legend(fontsize=8)
    axes[0,2].set_xlim(0,4000)
    fig.suptitle('Closed 320-interval/cycle stage: 12 native cycles; Nyquist 4000 Hz\n'
                 '3–3.5 kHz is resolved; spectral change is descriptive; no full-family/stability verdict',fontsize=12)
    fig.savefig(output/'closed_320_stage_observations.png',dpi=180)
    fig.savefig(output/'closed_320_stage_observations.pdf')
    plt.close(fig)


def analyze_closed_stage(directory):
    stats=shared.statistics()
    criteria=stats.criteria_from(shared.CRITERIA_PATH)
    case=load_closed_stage(directory,stats,criteria)
    closure=shared.verify_frozen_closure()
    require(.5/case['config']['resolved_native_dt_s'] == 4000., '320-step stage native Nyquist differs from4000Hz.')
    output=HERE/'outputs'/Path(case['directory']).name
    require(not output.exists(), 'Closed-stage derived analysis is append-only.')
    output.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(output/'all_closed_stage_history_arrays.npz',header=np.asarray(case['header']),
                        all_columns=case['arrays'],phase=case['summary']['phase'],
                        total_wrench=case['wrenches']['total'],left_wrench=case['wrenches']['left'],
                        right_wrench=case['wrenches']['right'],
                        **{group+'_final_waveform':case['summary']['waveforms'][group] for group in GROUPS})
    bands,growth=shared.write_spectra(case,output)
    require(all(row['legacy3000to3500HzHalfOpenRms'] is not None
                and row['diagnostic3000to3500HzClosedRms'] is not None
                and row['legacy3000to3500BandFullyResolved'] is True
                for group in GROUPS for axis in AXES for row in bands[group][axis]),
            'Actual4000Hz Nyquist must retain the fully resolved half-open and inclusive3–3.5kHz diagnostics.')
    counts=case['metrics']['acceptedEndpointCouplingIterations']
    unique,frequency=np.unique(counts,return_counts=True)
    observations={side:{'maximumAbsoluteBeamZM':float(np.max(case['columns'][side+'_max_beam_z_m'])),
                        'maximumAbsoluteAccelerationMps2':float(np.max(case['columns'][side+'_max_acceleration_mps2']))}
                  for side in ('left','right')}
    render_compact_plot(case,bands,output)
    report={'schema':'closed-single-320-stage-descriptive-analysis-1',
            'createdUtc':datetime.now(timezone.utc).isoformat(),'closedChild':case['directory'],
            'closedChildManifest':case['manifestBinding'],'analysisSource':binding(__file__),
            'resolutionAdaptationSource':binding(SOURCE_160_PATH),
            'sharedAnalysisSource':binding(SHARED_PATH),'frozenStatisticsSource':binding(shared.STATS_PATH),
            'frozenCriteria':binding(shared.CRITERIA_PATH),'sourceClosureVerifiedAtAssessment':closure,
            'inputBindings':case['inputBindings'],'sourceBindings':case['manifest']['sourceBindings'],
            'nativeFrames':3841,'acceptedPhysicalIntervals':3840,'completeCycles':12,
            'nativeDurationS':float(case['times'][-1]),'stepsPerCycle':320,'nativeNyquistHz':4000.,
            'nativeWorkerExitCode':0,'ownedWorkerConfirmedAbsent':True,
            'operationalGuardVerification':case['operationalGuard'],
            'cycles':case['summary']['cycles'],'finalThreeCycleIndices':[10,11,12],
            'finalThreeCycleSignedMeans':case['summary']['finalThreeCycleSignedMeans'],
            'signedIndependentWingSumMaximumErrorByComponent':case['signedIndependentWingSumMaximumErrorByComponent'],
            'structuralObservations':observations,
            'iterationObservations':{'minimum':min(counts),'maximum':max(counts),'mean':float(np.mean(counts)),
                                     'countsByTrialCount':{str(int(v)):int(n) for v,n in zip(unique,frequency)}},
            'descriptiveCycle3To12Growth':growth,
            'legacy3000to3500BandFullyResolved':True,
            'totalFzFinalCycleLegacy3000to3500HzHalfOpenRms':bands['total']['Fz_N'][-1]['legacy3000to3500HzHalfOpenRms'],
            'totalFzFinalCycleDiagnostic3000to3500HzClosedRms':bands['total']['Fz_N'][-1]['diagnostic3000to3500HzClosedRms'],'unresolvedFrequenciesAreNotZero':True,
            'scope':'One completed native child only; active parent/other children were not read or assessed.',
            'completedSingleResolutionRecording':True,'fullFamilyCompletionObserved':False,
            'temporalRefinementEstablished':False,'nativeFSIStabilityEstablished':False,
            'positiveNativeStructuralConvergenceEstablished':False,'physicalPI_CFRPWingQualified':False,
            'newStabilityThresholdAdded':False,'rawArchivesRead':0,'activeRecordingReads':0,
            'definitions':{'means':'Exact unchanged frozen piecewise-linear signed means; final three complete cycles10–12.',
                           'fft':'320 actual native samples per complete cycle, repeated endpoint excluded; signed normalized rFFT and exact one-sided Parseval power.',
                           'bands':'Disjoint500Hz bands to actual4000Hz Nyquist, included once; ≥500Hz growth descriptive only.',
                           'closure':'Completed child metrics and manifest, exact replay/clocks/source pins, and its native worker actualexit0/confirmedabsence. No parentterminal is inferred.'},
            'derivedOutputs':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in output.iterdir() if p.is_file()}}
    write(output/'closed_stage_assessment.json',report)
    return {'output':str(output),'completedSingleResolutionRecording':True,
            'fullFamilyCompletionObserved':False,'nativeFSIStabilityEstablished':False,
            'nativeNyquistHz':4000.,'finalThreeCycleSignedMeans':report['finalThreeCycleSignedMeans'],
            'structuralObservations':observations,'iterationObservations':report['iterationObservations'],
            'totalFzAbove500HzDescriptiveGrowth':growth['total']['Fz_N']['above500HzInclusive'],
            'totalFzInclusive3000to3500HzDescriptiveGrowth':growth['total']['Fz_N']['diagnostic3000to3500HzClosed']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('closed_child',type=Path)
    print(json.dumps(analyze_closed_stage(parser.parse_args().closed_child),indent=2))

