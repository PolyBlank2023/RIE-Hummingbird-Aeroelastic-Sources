"""One geometry/time definition for preview, reference and native experiments."""

from dataclasses import dataclass, replace
import math

from .geometry import WingCase, load_v2_case


def finite_number(payload, name, default, low, high):
    raw = payload.get(name, default)
    if isinstance(raw, bool):
        raise ValueError(f"{name} must be a number, not a boolean.")
    try:
        value = float(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{name} must be numeric.") from exc
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be finite and in [{low}, {high}].")
    return value


def integer(payload, name, default, low, high):
    value = finite_number(payload, name, default, low, high)
    if not value.is_integer():
        raise ValueError(f"{name} must be an integer.")
    return int(value)


@dataclass(frozen=True)
class SimulationSettings:
    case: WingCase
    phase_steps: int
    cycles: int
    span_panels: int
    chord_panels: int
    membrane_flexibility: float
    stiffness_scale: float
    cg_below_wing_m: float

    @property
    def dt_s(self):
        return 1 / (self.case.flapping_rate_hz * self.phase_steps)


def simulation_settings(request):
    source = load_v2_case(str(request.get("case") or "baseline_70mm_debug"))
    case = replace(source,
        flapping_rate_hz=finite_number(request, "frequencyHz", source.flapping_rate_hz, 1, 120),
        flapping_angle_deg=finite_number(request, "flapAmplitudeDeg", source.flapping_angle_deg, 0, 85),
        twist_angle_deg=finite_number(request, "twistAmplitudeDeg", source.twist_angle_deg, 0, 55),
        twist_phase_deg=finite_number(request, "twistPhaseDeg", source.twist_phase_deg, -180, 180))
    settings = SimulationSettings(case,
        integer(request, "phaseSteps", 32, 12, 120), integer(request, "cycles", 1, 1, 64),
        integer(request, "spanPanels", 6, 2, 30), integer(request, "chordPanels", 4, 2, 12),
        finite_number(request, "membraneFlexibility", .35, .05, 1),
        finite_number(request, "stiffnessScale", 5, .1, 50),
        finite_number(request, "cgBelowWingM", .025, 0, .2))
    if 2*settings.span_panels*settings.chord_panels*(settings.phase_steps*settings.cycles+1) > 75000:
        raise ValueError("Interactive budget exceeded: panels across both wings times frames must be <= 75000.")
    return settings


def shape_record(settings):
    return {"initialCamberScale": settings.membrane_flexibility,
            "stiffnessScale": settings.stiffness_scale,
            "phaseStepsPerCycle": settings.phase_steps, "dtS": settings.dt_s,
            "spanPanels": settings.span_panels, "chordPanels": settings.chord_panels,
            "initialCamberIsNotElasticResponse": True}
