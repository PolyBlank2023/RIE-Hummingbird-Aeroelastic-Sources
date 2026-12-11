"""Configure four actual sixteen-rank wall/shadow callbacks; no preview or flow.

Dynamic/numerical settings follow the actual closed C4 setup. Source motion,
physical loading and time step remain unchanged. All IDs/names are actual inputs.
"""
from pathlib import Path
import hashlib
import json

def configure(session,record,runtime,zones,*,case_name='configured_parallel16_t0.cas.h5'):
    runtime=Path(runtime).resolve()
    if Path.cwd().resolve()!=runtime:raise ValueError('Require actual retained session CWD')
    if abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))>1e-14:raise ValueError('Actual T0 required')
    if len(zones)!=4 or any(sum(r['side']==s for r in zones)!=2 for s in (0,1)):raise ValueError('Four actual physical wall/shadow routes required')
    info=session.fields.field_info.get_surfaces_info()
    if any(r['name'] not in info or int(info[r['name']]['zone_id'])!=r['zoneId'] or info[r['name']]['zone_type']!='wall' for r in zones):
        raise ValueError('Actual wing surfaces differ from selected physical boundary')
    session.settings.setup.general.solver.time='transient'
    if session.settings.setup.general.solver.time.get_state()!='transient':raise ValueError('Actual transient solver readback failed')
    dm=session.settings.setup.dynamic_mesh
    dm.enabled=True
    dm.methods.smoothing.enabled=True
    proven=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/console_20261019T175321Z_fb4f5b46/0020_actual_parallel4_dynamic_motion_setup.json')
    original_smoothing=json.loads(proven.read_text(encoding='utf-8-sig'))['value']['methods']['smoothing']
    dm.methods.smoothing.set_state(original_smoothing)
    if dm.methods.smoothing.get_state()!=original_smoothing:raise ValueError('Proven diffusion smoothing settings did not read back exactly')
    record('actual16_restored_proven_diffusion_smoothing',dict(actual=dm.methods.smoothing.get_state(),source=str(proven),sha256=hashlib.sha256(proven.read_bytes()).hexdigest()))
    dm.methods.remeshing.enabled=False
    dm.methods.layering.enabled=False
    for row in zones:
        keys=[k for k,v in dm.dynamic_zones.get_state().items() if v['zone']==row['name']]
        if not keys:
            dm.dynamic_zones.create(zone=row['name'])
            keys=[k for k,v in dm.dynamic_zones.get_state().items() if v['zone']==row['name']]
        if len(keys)!=1:raise ValueError('Ambiguous actual dynamic wall')
        entry=dm.dynamic_zones[keys[0]]
        entry.type='user-defined'
        hook=('hb_baffle_left_parallel16_v1' if row['side']==0 else 'hb_baffle_right_parallel16_v1')+'::motion16'
        if hook not in entry.motion.motion_def.allowed_values():raise ValueError('Actual loaded C16 callback absent')
        entry.motion.motion_def=hook
        entry.motion.relative_motion.enabled=False
        entry.motion.exclude_motion_bc=False
    fluids=session.settings.setup.cell_zone_conditions.fluid.get_object_names()
    if len(fluids)!=1:raise ValueError('Require the sole actual fluid volume')
    keys=[k for k,v in dm.dynamic_zones.get_state().items() if v['zone']==fluids[0]]
    if not keys:
        dm.dynamic_zones.create(zone=fluids[0])
        keys=[k for k,v in dm.dynamic_zones.get_state().items() if v['zone']==fluids[0]]
    if len(keys)!=1:raise ValueError('Ambiguous actual deforming fluid')
    dm.dynamic_zones[keys[0]].type='deforming'
    methods=session.settings.solution.methods
    methods.p_v_coupling.flow_scheme='PISO'
    methods.transient_formulation='unsteady-2nd-order'
    methods.spatial_discretization.discretization_scheme['mom']='second-order-upwind'
    methods.spatial_discretization.discretization_scheme['pressure']='second-order'
    params=session.settings.solution.run_calculation.parameters
    params.time_step_size=.00025
    params.max_iter_per_time_step=300
    for name in ('continuity','x-velocity','y-velocity','z-velocity'):
        eq=session.settings.solution.monitor.residual.equations[name]
        eq.monitor=True;eq.check_convergence=True;eq.absolute_criteria=1e-5
    session.settings.solution.initialization.reference_frame='absolute'
    record('actual16_dynamic_motion_setup',dm.get_state())
    record('actual16_numerical_setup',dict(methods=methods.get_state(),runParameters=params.get_state(),
        residualCriteria=session.settings.solution.monitor.residual.equations.get_state(),
        loadBalancing=session.settings.parallel.load_balance.get_state(),partition=session.settings.parallel.partition.get_state(),
        sourceSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),previewOrFlowExecuted=False))
    if Path(case_name).name!=case_name or not case_name.endswith('.cas.h5'):raise ValueError('Require a fresh case filename within the owned runtime')
    case=runtime/case_name
    if case.exists():raise FileExistsError('Preserve prior configured T0')
    record('actual16_save_configured_T0_case',session.settings.file.write_case(file_name=str(case)))
    return dict(case=str(case),actualWingZones=zones,previewOrFlowExecuted=False)
