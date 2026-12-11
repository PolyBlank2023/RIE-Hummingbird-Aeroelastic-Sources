"""Revision-owned fixed-wing configuration; stdlib only, no native imports."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import math
from pathlib import Path

REVISION_ROOT = Path(__file__).resolve().parents[4]
DONOR_COPY = REVISION_ROOT / '01_sources/donor_native'
SCHEMA = 'rineng-experimental-bdf2-native-v4-short-cache'

@dataclass(frozen=True)
class FixedWingConfig:
    schema: str = SCHEMA
    case_dat: str = str(DONOR_COPY / 'fixtures/v2/Curve_Example_105_SpanOnly/case.dat')
    frequency_hz: float = 17.7692887539152
    flap_amplitude_deg: float = 80.0
    twist_amplitude_deg: float = 24.0
    twist_phase_deg: float = 90.0
    membrane_flexibility: float = .35
    stiffness_scale: float = 4.285714285714286
    effective_beam_thickness_m: float = .001
    user_film_material: str = 'polyimide'
    user_film_thickness_m: float = .000025
    native_dt_s: float = .001
    steps_per_cycle: int | None = None
    duration_s: float = .4
    cycle_count: int | None = None
    span_panels: int = 20
    chord_panels: int = 8
    beam_elements: int = 10
    structural_substeps: int = 4
    wake_horizon_s: float = .064
    wake_periods: int | None = None
    wake_marker_velocity_world_mps: tuple = (0., 0., -2.)
    physical_ambient_world_mps: tuple = (0., 0., 0.)
    quaternion_body_to_world: tuple = (0.9999730788935091,0.,0.007337675942416837,0.)
    rig_origin_to_reference_body_m: tuple = (.000214783241965195,-4.389516310731578e-05,0.)
    position_world_m: tuple = (0.,0.,.2)
    shared_root_x_mm: float = 0.
    shared_root_y_mm: float = 0.
    rig_mount_height_m: float = .025
    gravity_mps2: float = 9.80665
    method_branch: str = 'experimental_bdf2_native_pair_all_ring_influences_v3'
    geometry_branch: str = 'live_effective_beam_z'
    storage_branch: str = 'bounded_adjacent_native'
    implementation_branch: str = 'fixed_port'
    diagnostics_stride: int = 20
    wake_output_stride: int = 1
    wall_budget_s: float = 600.

    @classmethod
    def from_dict(cls, values):
        result = cls(**values)
        result.resolved()
        return result

    def resolved(self):
        if self.schema != SCHEMA:
            raise ValueError('Unsupported revision schema; no legacy cache migration fallback.')
        positive = ('frequency_hz','native_dt_s','duration_s','effective_beam_thickness_m',
                    'stiffness_scale','wake_horizon_s','wall_budget_s')
        if any(not math.isfinite(getattr(self,n)) or getattr(self,n)<=0 for n in positive):
            raise ValueError('Finite positive geometry/time/effective beam inputs required.')
        for n in ('span_panels','chord_panels','beam_elements','structural_substeps','diagnostics_stride','wake_output_stride'):
            if type(getattr(self,n)) is not int or getattr(self,n)<1:
                raise ValueError('Positive integer '+n+' required.')
        if self.structural_substeps != 4:
            raise ValueError('Port preserves four actual structural substeps; new coupling policy needs a new tested branch.')
        if not 0 <= self.flap_amplitude_deg <= 85:
            raise ValueError('Requested flap amplitude outside tested donor envelope. C4=90deg is blocked, never reduced to85.')
        if not 0 <= self.twist_amplitude_deg <= 55 or not 0 < self.membrane_flexibility <= 1:
            raise ValueError('Unsupported prescribed feathering/camber parameter.')
        if self.method_branch != 'experimental_bdf2_native_pair_all_ring_influences_v3':
            raise ValueError('Only exact donor all-ring branch currently executable. Independent-wing ablation is not yet implemented.')
        if self.geometry_branch not in ('live_effective_beam_z','prescribed_rigid_comparison'):
            raise ValueError('Explicit supported geometry branch required.')
        if self.storage_branch not in ('bounded_adjacent_native','donor_eager_native'):
            raise ValueError('Explicit storage branch required.')
        if self.implementation_branch not in ('fixed_port','donor_fixed_oracle'):
            raise ValueError('Explicit source implementation branch required.')
        if self.implementation_branch=='donor_fixed_oracle' and self.storage_branch!='donor_eager_native':
            raise ValueError('Unmodified donor oracle uses original eager native adapter.')
        for n in ('wake_marker_velocity_world_mps','physical_ambient_world_mps','rig_origin_to_reference_body_m','position_world_m'):
            v=getattr(self,n)
            if len(v)!=3 or any(not math.isfinite(x) for x in v):raise ValueError('Finite SI vector required: '+n)
        q=self.quaternion_body_to_world
        if len(q)!=4 or any(not math.isfinite(x) for x in q) or abs(sum(x*x for x in q)-1)>1e-8:
            raise ValueError('Normalized fixed fixture quaternion required.')
        if any(not math.isfinite(x) for x in (self.shared_root_x_mm,self.shared_root_y_mm,self.gravity_mps2)):
            raise ValueError('Finite root/gravity parameters required.')
        if abs(self.shared_root_x_mm)>4 or abs(self.shared_root_y_mm)>4:
            raise ValueError('Root command beyond4mm donor envelope; no silent clipping permitted by runner.')
        dt=self.native_dt_s
        if self.steps_per_cycle is not None:
            if type(self.steps_per_cycle) is not int or self.steps_per_cycle<4:raise ValueError('Integer integration intervals per cycle required.')
            dt=1/(self.frequency_hz*self.steps_per_cycle)
        end=self.duration_s
        if self.cycle_count is not None:
            if type(self.cycle_count) is not int or self.cycle_count<1:raise ValueError('Positive integer cycle_count required.')
            end=self.cycle_count/self.frequency_hz
        count=end/dt
        if not math.isclose(count,round(count),abs_tol=1e-8,rel_tol=0):
            raise ValueError('Duration must be an exact integer number of native intervals. Use cycle_count with steps_per_cycle.')
        horizon=self.wake_horizon_s
        if self.wake_periods is not None:
            if type(self.wake_periods) is not int or self.wake_periods<1:raise ValueError('Positive integer wake_periods required.')
            horizon=self.wake_periods/self.frequency_hz
        rows=horizon/dt
        if not math.isclose(rows,round(rows),abs_tol=1e-8,rel_tol=0):
            raise ValueError('Physical wake horizon must be an exact integer native interval count. Set wake_periods for per-cycle dt studies.')
        if round(rows)<1:raise ValueError('At least one retained native wake row required.')
        path=Path(self.case_dat).resolve()
        if path.name!='case.dat' or not path.is_relative_to(REVISION_ROOT):
            raise ValueError('Case DAT must be named case.dat inside revision workspace; original paths are read-only.')
        return {**asdict(self),'case_dat':str(path),'resolved_native_dt_s':dt,
                'resolved_structural_dt_s':dt/4,'resolved_duration_s':end,
                'num_intervals':round(count),'num_frames':round(count)+1,
                'max_wake_rows':round(rows),'resolved_wake_horizon_s':round(rows)*dt,
                'structural_model':'empirical-effective-uniform-beam; retained Z interface',
                'film_hardware_facts_consumed_by_constitutive_law':False,
                'saved_rods_consumed_by_constitutive_law':False,
                'vehicle_fixed':True,'free_body_integration':False,'controller_enabled':False,
                'potential_flow_with_imposed_marker_transport':True,
                'temporal_algorithm_branch':'experimental-causal-bdf2-local-aero-derivatives-runtime-v3',
                'temporal_startup':'native zero movement at n0; backward first-order movement at n1; Gamma first-order at n0/n1',
                'full_coupled_second_order_qualified':False,
                'runtime_implementation_branch':'short-D-fresh-per-run-cache-v4'}

