"""Source-only helpers for the already owned Fluent session; never launches Fluent.

Load definitions with exec(...); root calls functions only after actual preview,
T0 reload/capture, initialization, motion and physics gates. No UDF/mesh edits.
"""
from pathlib import Path
import datetime, json, math

SOURCE_ENDPOINT_STEP_S = 0.0000625
AXES = {'x':[1,0,0], 'y':[0,1,0], 'z':[0,0,1]}
CG_WORLD_M = [0,0,0.2]

def _save(path, value):
    path = Path(path)
    if path.exists():
        raise FileExistsError('Preserve actual output: '+str(path))
    path.write_text(json.dumps(value,indent=2,default=str)+'\n',encoding='utf-8')

def _utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def _zones(walls_by_wing):
    if set(walls_by_wing) != {'left','right'}:
        raise ValueError('Explicit actual left/right wall AND shadow names required')
    if any(len(walls_by_wing[wing]) != 2 for wing in walls_by_wing):
        raise ValueError('This pilot expects actual two-sided wall/shadow pair per wing')
    values = [name for wing in ('left','right') for name in walls_by_wing[wing]]
    if len(set(values)) != 4 or not all(isinstance(name,str) and name for name in values):
        raise ValueError('Four distinct actual wall/shadow names required; do not invent IDs')
    return values

def setup_total_history(session, walls_by_wing, output_directory, prefix):
    """12 L/R dimensional TOTAL force/moment monitors; no decomposition claim.

    Generated261: force_child60440; moment_child60705;
    monitor.report_files62491; report_type FORCE/MOMENT explicit.
    """
    _zones(walls_by_wing)
    out = Path(output_directory)
    out.mkdir(parents=True,exist_ok=False)
    definitions = session.settings.solution.report_definitions
    names, observed = [], []
    for wing in ('left','right'):
        for axis, vector in AXES.items():
            for kind in ('force','moment'):
                name = f'{prefix}_{wing}_{kind}_{axis}'
                collection = getattr(definitions,kind)
                if name in collection.get_object_names():
                    raise ValueError('Fresh report names required: '+name)
                collection.create(name=name)
                report = collection[name]
                report.report_type = kind
                report.zones = list(walls_by_wing[wing])
                report.per_selection = False
                report.average_over = 1
                report.retain_instantaneous_values = True
                if kind == 'force':
                    report.force_vector = vector
                    report.report_output_type = 'Lift Force'
                else:
                    report.mom_axis = vector
                    report.mom_center = CG_WORLD_M
                    report.report_output_type = 'Moment'
                # Runtime allowed-value query avoids inventing a reference-frame enum.
                frames = report.reference_frame.allowed_values()
                if 'global' not in frames:
                    raise ValueError('Actual global reference frame unavailable: '+str(frames))
                report.reference_frame = 'global'
                names.append(name)
                observed.append({'name':name,'actualState':report.get_state()})
    files = session.settings.solution.monitor.report_files
    file_name = prefix+'_total_history'
    if file_name in files.get_object_names():
        raise ValueError('Fresh report-file object name required')
    files.create(name=file_name)
    report_file = files[file_name]
    if 'time-step' not in report_file.frequency_of.allowed_values():
        raise ValueError('Actual per-time-step report frequency unavailable')
    report_file.file_name = str(out/'total_force_moment_history.out')
    report_file.report_defs = names
    report_file.frequency_of = 'time-step'
    report_file.frequency = 1
    report_file.active = True
    report_file.write_instantaneous_values = True
    # Keep actual inner-iteration residuals in transcript and native residual history.
    session.settings.solution.monitor.residual.options.print = True
    _save(out/'actual_total_monitor_setup.json',{
        'observedUtc':_utc(),'wallsByWing':walls_by_wing,'momentCenterWorldM':CG_WORLD_M,
        'units':{'force':'N','moment':'N m'},'reports':observed,
        'reportFile':report_file.get_state(),'pressureViscousDecomposition':False,
        'runtimeAdmissionOrNumericalQualificationGranted':False})
    return out

def capture_six_decomposed_reports(session, walls_by_wing, output_directory, step_label):
    """Six native commands retain per-zone pressure/viscous/total XYZ F/M.

    Sum actual left parent+shadow rows once and right rows once offline; their
    sum is the pair. Never add those sums to the already combined native net.
    Generated261 report_2.forces79084; momentum_center is the exact API keyword.
    """
    zones = _zones(walls_by_wing)
    out = Path(output_directory)/str(step_label)
    out.mkdir(parents=True,exist_ok=False)
    time = float(session.scheme.eval("(rpgetvar 'flow-time)"))
    actual = []
    for kind in ('forces','moments'):
        for axis, vector in AXES.items():
            filename = out/f'{kind}_{axis}.txt'
            kwargs = {'option':kind,'wall_zones':zones,'write_to_file':True,
                      'file_name':str(filename),'append_data':False}
            if kind == 'forces':
                kwargs['direction_vector'] = vector
            else:
                kwargs['momentum_center'] = CG_WORLD_M
                kwargs['momentum_axis'] = vector
            result = session.settings.results.report.forces(**kwargs)
            if not filename.is_file() or filename.stat().st_size == 0:
                raise RuntimeError('Native force/moment report not saved: '+str(filename))
            actual.append({'kind':kind,'axis':axis,'arguments':kwargs,'actualReturn':result,
                           'actualFileBytes':filename.stat().st_size})
    _save(out/'actual_report_receipt.json',{'observedUtc':_utc(),'flowTimeS':time,
           'wallsByWing':walls_by_wing,'momentCenterWorldM':CG_WORLD_M,'reports':actual,
           'scope':'Actual native report files; parsing, finite checks and conservation/accuracy assessment still required'})
    return out

def run_bounded_pilot(session, walls_by_wing, output_directory, steps, max_iter_per_step, step_s=None):
    """Run an explicitly admitted short pilot in the current owned session.

    No models, materials, motion, UDFs, convergence criteria, pressure coupling,
    discretization or residual scaling are changed. Max iterations is a CAP,
    never proof of inner convergence. Root selects/records actual configuration.
    """
    _zones(walls_by_wing)
    if type(steps) is not int or not 1 <= steps <= 64:
        raise ValueError('This helper is a bounded1..64-step pilot, not a full production launcher')
    if type(max_iter_per_step) is not int or max_iter_per_step < 1:
        raise ValueError('Explicit positive inner iteration cap required')
    if step_s is None or isinstance(step_s,bool) or not math.isfinite(float(step_s)) or float(step_s)<=0:
        raise ValueError('Root must explicitly supply the prospectively declared CFD time step')
    dt = float(step_s)
    out = Path(output_directory)
    out.mkdir(parents=True,exist_ok=False)
    time0 = float(session.scheme.eval("(rpgetvar 'flow-time)"))
    if not math.isfinite(time0) or time0 < 0 or time0+steps*dt > .48+1e-12:
        raise ValueError('Pilot outside finite recorded clock; no wrap or extrapolation')
    solver_state = session.settings.setup.general.solver.get_state()
    if solver_state.get('time') != 'transient':
        raise ValueError('Root must prospectively select and record actual unsteady solver settings')
    parameters = session.settings.solution.run_calculation.parameters
    controls = session.settings.solution.run_calculation.transient_controls
    if controls.type.get_state() != 'Fixed' or controls.method.get_state() != 'User-Specified':
        raise ValueError('Root must select explicit fixed user-specified time stepping')
    controls.duration_specification_method = 'incremental-time-steps'
    parameters.time_step_size = dt
    residual_options = session.settings.solution.monitor.residual.options
    residual_options.n_save = max(int(residual_options.n_save.get_state()),steps*max_iter_per_step+16)
    _save(out/'actual_pilot_start.json',{'observedUtc':_utc(),'time0S':time0,
        'CFDTimeStepS':dt,'sourceEndpointTimeStepS':SOURCE_ENDPOINT_STEP_S,
        'requestedSteps':steps,'maxIterPerStepCap':max_iter_per_step,
        'solver':solver_state,'methods':session.settings.solution.methods.get_state(),
        'transientControls':controls.get_state(),'parameters':parameters.get_state(),
        'qualification':'Unqualified short transient pilot; no numerical/physical accuracy claim'})
    capture_six_decomposed_reports(session,walls_by_wing,out,'initial')
    times = []
    for step in range(1,steps+1):
        # Exact installed261 command; optional duration arguments remain inactive.
        session.settings.solution.run_calculation.dual_time_iterate(time_step_count=1,
                                                                   max_iter_per_step=max_iter_per_step)
        observed = float(session.scheme.eval("(rpgetvar 'flow-time)"))
        expected = time0+step*dt
        if not math.isfinite(observed) or abs(observed-expected)>1e-12:
            raise RuntimeError('Actual transient clock differs from requested recorded clock')
        times.append(observed)
        capture_six_decomposed_reports(session,walls_by_wing,out,f'step_{step:04d}')
    session.settings.solution.monitor.residual.write(file_name=str(out/'actual_inner_residual_history.out'))
    session.settings.mesh.check()
    session.settings.mesh.quality()
    session.settings.file.write(file_type='case-data',file_name=str(out/'actual_pilot_end.cas.h5'))
    _save(out/'actual_pilot_completed.json',{'observedUtc':_utc(),'actualTimesS':times,
        'actualStepsReturned':len(times),'nativeCallsReturned':True,'innerConvergenceAssessed':False,
        'conservationAssessed':False,'numericalOrPhysicalQualification':False})
    return out
