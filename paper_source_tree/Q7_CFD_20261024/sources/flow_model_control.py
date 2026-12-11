"""Explicit SST/Intermittency sensitivity assumptions for a fresh owned T0.

No solver launch or import-time action. Runtime readback is mandatory. These are
unmeasured numerical background levels, not experimental turbulence estimates.
"""
import math
from active_residuals import canonical

REFERENCE_SPEED=3.99872821776
REFERENCE_CHORD=.0151
INTENSITY_FRACTION=.01
LENGTH_SCALE=.07*REFERENCE_CHORD
K_BACKGROUND=1.5*(INTENSITY_FRACTION*REFERENCE_SPEED)**2
OMEGA_BACKGROUND=math.sqrt(K_BACKGROUND)/(.09**.25*LENGTH_SCALE)
GAMMA_BACKGROUND=1.

def probe(session):
    v=session.settings.setup.models.viscous
    return dict(model=v.model.get_state(),allowedModels=v.model.allowed_values(),
                actualViscous=v.get_state(),initialDefaults=session.settings.solution.initialization.defaults.get_state())

def configure(session,kind):
    if kind not in ('sst','sst-intermittency'):raise ValueError('Explicit reviewed model required')
    if abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))>1e-14 or int(session.scheme.eval("(rpgetvar 'time-step)"))!=0:
        raise ValueError('Require fresh actual T0, never change a running calculation')
    s=session.settings;before=probe(session);v=s.setup.models.viscous
    assert 'k-omega' in v.model.allowed_values();v.model='k-omega'
    assert 'sst' in v.k_omega_model.allowed_values();v.k_omega_model='sst'
    module='gamma-transport-eqn' if kind=='sst-intermittency' else 'none'
    assert module in v.transition_module.allowed_values();v.transition_module=module
    assert v.model.get_state()=='k-omega' and v.k_omega_model.get_state()=='sst' and v.transition_module.get_state()==module
    outlet=s.setup.boundary_conditions.pressure_outlet
    names=outlet.get_object_names();assert names,'Actual pressure-open domain expected'
    boundary_records={}
    for name in names:
        t=outlet[name].turbulence
        specification='Intermittency, K and Omega' if module!='none' else 'K and Omega'
        assert specification in t.turbulence_specification.allowed_values()
        t.turbulence_specification=specification
        t.backflow_turbulent_kinetic_energy.option='value';t.backflow_turbulent_kinetic_energy.value=K_BACKGROUND
        t.backflow_specific_dissipation_rate.option='value';t.backflow_specific_dissipation_rate.value=OMEGA_BACKGROUND
        if module!='none':t.backflow_intermittency.option='value';t.backflow_intermittency.value=GAMMA_BACKGROUND
        actual=t.get_state()
        assert abs(actual['backflow_turbulent_kinetic_energy']['value']-K_BACKGROUND)<1e-14
        assert abs(actual['backflow_specific_dissipation_rate']['value']-OMEGA_BACKGROUND)<1e-10
        if module!='none':assert actual['backflow_intermittency']['value']==1.
        boundary_records[name]=actual
    init=s.solution.initialization;original_defaults=init.defaults.get_state()
    groups=[(('k','turb-kinetic-energy','turbulent-kinetic-energy'),K_BACKGROUND),
            (('omega','specific-diss-rate','specific-dissipation-rate'),OMEGA_BACKGROUND)]
    if module!='none':groups.append((('intermit','intermittency'),GAMMA_BACKGROUND))
    changed=[]
    for aliases,value in groups:
        keys=[key for key in original_defaults if key in aliases];assert len(keys)==1,(aliases,original_defaults)
        init.defaults[keys[0]]=value;changed+=keys
    actual_defaults=init.defaults.get_state()
    assert all(actual_defaults[key]==value for key,value in original_defaults.items() if key not in changed)
    for aliases,value in groups:
        keys=[key for key in actual_defaults if key in aliases];assert len(keys)==1
        assert math.isclose(float(actual_defaults[keys[0]]),value,rel_tol=1e-12,abs_tol=1e-14),('Initial transport value readback differs',keys[0],actual_defaults[keys[0]],value)
    active=[]
    for name in s.solution.monitor.residual.equations.get_object_names():
        eq=s.solution.monitor.residual.equations[name]
        if eq.is_active():
            eq.monitor=True;eq.check_convergence=True;eq.absolute_criteria=1e-5;active.append(name)
    expected={'continuity','x-velocity','y-velocity','z-velocity','k','omega'}
    if module!='none':expected.add('intermittency')
    assert set(canonical(active))==expected,(active,expected)
    schemes=s.solution.methods.spatial_discretization.discretization_scheme
    scheme_state=schemes.get_state();new_equations=[]
    for key in scheme_state:
        if key in ('k','omega','intermit','intermittency'):
            schemes[key]='second-order-upwind';new_equations.append(key)
    assert {'k','omega'}<=set(new_equations)
    if module!='none':assert set(new_equations)&{'intermit','intermittency'}
    init.reference_frame='absolute';init.standard_initialize()
    assert abs(float(session.scheme.eval("(rpgetvar 'flow-time)")))<1e-14
    return dict(model=kind,before=before,actualViscous=v.get_state(),activeResidualEquations=active,
       allActiveResidualCriteria=s.solution.monitor.residual.equations.get_state(),
       initialDefaults=actual_defaults,pressureOutletTurbulence=boundary_records,
       numericalAssumptions=dict(referenceWingRmsSpeedMS=REFERENCE_SPEED,meanChordM=REFERENCE_CHORD,
          referenceIntensityFraction=INTENSITY_FRACTION,lengthScaleM=LENGTH_SCALE,
          backgroundK_M2S2=K_BACKGROUND,backgroundOmega_S1=OMEGA_BACKGROUND,backgroundGamma=GAMMA_BACKGROUND,
          measuredAmbientTurbulence=False,quiescentMeanFlowPreserved=True),
       interpretation='Conditional flow-model sensitivity. No experimental turbulence calibration, resolved boundary-layer independence or physical validation is established.')
