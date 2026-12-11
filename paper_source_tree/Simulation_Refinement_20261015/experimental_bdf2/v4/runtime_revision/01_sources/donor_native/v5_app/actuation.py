"""Independent, length-preserving constrained-L0 wing actuation."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from .frames import Vec3, wing_material_to_body
from .geometry import WingCase


@dataclass(frozen=True)
class L0Command:
    longitudinal_mm: float = 0.0
    lateral_mm: float = 0.0

    def __post_init__(self) -> None:
        if not all(math.isfinite(float(value)) for value in (self.longitudinal_mm, self.lateral_mm)):
            raise ValueError("L0 endpoint commands must be finite millimeters.")

    def bounded(self, limit_mm: float = 4.0) -> "L0Command":
        if not math.isfinite(limit_mm) or limit_mm <= 0:
            raise ValueError("L0 travel limit must be positive and finite.")
        return L0Command(
            max(-limit_mm, min(limit_mm, float(self.longitudinal_mm))),
            max(-limit_mm, min(limit_mm, float(self.lateral_mm))),
        )


@dataclass(frozen=True)
class RootBoundary:
    side: str
    u0_wing_m: Vec3
    l0_wing_m: Vec3
    neutral_l0_wing_m: Vec3
    root_vector_m: Vec3
    endpoint_delta_m: Vec3
    root_pitch_deg: float
    root_yaw_deg: float
    command_scale: float
    length_preserved: bool

    def public(self) -> dict[str, Any]:
        return {
            "side": self.side,
            "u0WingM": self.u0_wing_m,
            "l0WingM": self.l0_wing_m,
            "neutralL0WingM": self.neutral_l0_wing_m,
            "rootVectorM": self.root_vector_m,
            "endpointDeltaM": self.endpoint_delta_m,
            "rootPitchDeg": self.root_pitch_deg,
            "rootYawDeg": self.root_yaw_deg,
            "commandScale": self.command_scale,
            "lengthPreserved": self.length_preserved,
        }


def constrained_l0(
    case: WingCase,
    side: str,
    command: L0Command,
    sweep_deg: float,
) -> RootBoundary:
    """Resolve a body-fixed command into the current wing plane.

    U0 remains fixed. The root chord points from U0 toward L0 along negative
    wing X in the V2 convention. The positive square-root magnitude is assigned
    a negative X sign exactly once here.
    """

    if side not in {"left", "right"}:
        raise ValueError("Wing side must be 'left' or 'right'.")
    if not math.isfinite(sweep_deg):
        raise ValueError("Sweep must be finite degrees.")
    bounded = command.bounded()
    sweep = math.radians(float(sweep_deg))
    longitudinal = bounded.longitudinal_mm / 1000.0
    lateral = bounded.lateral_mm / 1000.0
    # Command X/Y are body fore-aft/lateral, not material span/normal. Pull
    # them back through exactly the rigid placement used by both solvers.
    placement = wing_material_to_body(side, 0.0, sweep, case.root_upper_m, 0, 0)
    _, tangential, normal = placement.inverse().polar((longitudinal, lateral, 0.0))
    root_chord = case.root_upper_m - case.root_lower_m
    if root_chord <= 0.0:
        raise ValueError("V2 U0 must lie above L0 in chord coordinates.")
    transverse = math.hypot(tangential, normal)
    maximum = 0.98 * root_chord
    scale = min(1.0, maximum / transverse) if transverse > 0.0 else 1.0
    tangential *= scale
    normal *= scale
    chordwise = -math.sqrt(max(root_chord * root_chord - tangential * tangential - normal * normal, 0.0))
    root_vector = (chordwise, tangential, normal)
    u0 = (case.root_upper_m, 0.0, 0.0)
    neutral_l0 = (case.root_lower_m, 0.0, 0.0)
    l0 = tuple(u0[index] + root_vector[index] for index in range(3))
    delta = tuple(l0[index] - neutral_l0[index] for index in range(3))
    pitch = -math.degrees(math.atan2(normal, math.hypot(chordwise, tangential)))
    yaw = math.degrees(math.atan2(tangential, -chordwise))
    measured = math.sqrt(sum(value * value for value in root_vector))
    return RootBoundary(
        side=side,
        u0_wing_m=u0,
        l0_wing_m=l0,  # type: ignore[arg-type]
        neutral_l0_wing_m=neutral_l0,
        root_vector_m=root_vector,
        endpoint_delta_m=delta,  # type: ignore[arg-type]
        root_pitch_deg=pitch,
        root_yaw_deg=yaw,
        command_scale=scale,
        length_preserved=math.isclose(measured, root_chord, rel_tol=1.0e-10, abs_tol=1.0e-12),
    )
