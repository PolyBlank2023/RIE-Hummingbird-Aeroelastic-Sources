"""V2 SHARPy-grid kinematics with an explicitly fixed U0 hinge in V5.

Source: V2 hummingbird_simulator/sharpy_runner.py:115-138, 688-709.
The legacy source rotates absolute chord coordinates about x=0. V5 instead
rotates about the saved U0 point, as required by the constrained-L0 mechanism.
The difference matters for the baseline case whose U0 chord coordinate is not
zero. No mesh, force, or moment is rotated in the renderer.
"""

from __future__ import annotations

import math
from dataclasses import replace

from .frames import Vec3, mat_vec, stroke_rotation
from .geometry import WingCase, boundary_at_span


def v2_phase_point(
    case: WingCase,
    side: str,
    point: Vec3,
    span_fraction: float,
    chord_fraction: float,
    phase_rad: float,
    *,
    fixed_u0: bool = True,
    _material_twist_sign: float | None = None,
) -> Vec3:
    """Return wing-parameter coordinates, with outward span positive per wing.

    ``fixed_u0=False`` is only for comparison with the legacy source pivot.
    V2's side-dependent twist is retained, not inferred from rendered symmetry.
    """
    if side not in {"left", "right"}:
        raise ValueError("Wing side must be left or right.")
    if not all(math.isfinite(v) for v in (*point, phase_rad, chord_fraction)):
        raise ValueError("Kinematics inputs must be finite.")
    if not 0 <= chord_fraction <= 1:
        raise ValueError("Chord fraction must lie in [0, 1].")
    sign = 1.0 if side == "right" else -1.0
    upper, _ = boundary_at_span(case, span_fraction)
    twist_sign = sign if _material_twist_sign is None else _material_twist_sign
    theta = (twist_sign * math.radians(case.twist_angle_deg) * span_fraction
             * (0.20 + 0.80 * chord_fraction)
             * math.sin(phase_rad + math.radians(case.twist_phase_deg)))
    dx = point[0] - upper
    twisted = (upper + dx*math.cos(theta) - point[2]*math.sin(theta),
               sign*point[1], dx*math.sin(theta) + point[2]*math.cos(theta))
    pivot_x = case.root_upper_m if fixed_u0 else 0.0
    rotation = stroke_rotation(math.radians(case.stroke_plane_angle_deg),
                               sign*math.radians(case.flapping_angle_deg)*math.sin(phase_rad))
    x, y, z = mat_vec(rotation, (twisted[0]-pivot_x, twisted[1], twisted[2]))
    return (x+pivot_x, sign*y, z)


def robot_phase_point(case: WingCase, side: str, point: Vec3, span_fraction: float,
                      chord_fraction: float, phase_rad: float) -> Vec3:
    """Material-X flap followed by the named vertical-membrane body mount.

    V2 right-wing material twist and signed flap amplitude/phase are retained.
    Reflection changes outward span, not the material x-z rotation. Applying
    V2's extra left twist sign before that reflection breaks point symmetry.
    This is an explicit robot symmetry correction, not a lift-sign adjustment.
    Its saved stroke inclination belongs to the legacy installation, not the
    user's clarified body-Z hinge. Never modify the source case or fixture.
    """
    return v2_phase_point(replace(case, stroke_plane_angle_deg=0.0), side, point,
                          span_fraction, chord_fraction, phase_rad, _material_twist_sign=1.0)


def source_phase_point(case: WingCase, side: str, point: Vec3, span_fraction: float,
                       chord_fraction: float, phase_rad: float, source_law: str) -> Vec3:
    """Isolated historical oracles, not selectable flight models or viewer fixes."""
    if source_law == "v2_legacy_inclined":
        return v2_phase_point(case, side, point, span_fraction, chord_fraction, phase_rad, fixed_u0=False)
    if source_law == "v2_pure_aero_x":
        return v2_phase_point(replace(case, stroke_plane_angle_deg=0.0), side, point,
                              span_fraction, chord_fraction, phase_rad,
                              fixed_u0=False, _material_twist_sign=1.0)
    raise ValueError("Unknown source law; V2 and V2_Pure are distinct references.")


def robot_motion_record(case: WingCase) -> dict:
    return {"convention": "vertical-membrane-fore-aft-v2",
            "sourceStrokePlaneAngleDeg": case.stroke_plane_angle_deg,
            "appliedMaterialStrokeInclinationDeg": 0.0,
            "sourceTwistPolicy": "V2 right material twist + body-Y reflection; left legacy sign corrected; hover unqualified",
            "frequencyHz": case.flapping_rate_hz, "periodS": 1/case.flapping_rate_hz,
            "twistAmplitudeDeg": case.twist_angle_deg, "twistPhaseDeg": case.twist_phase_deg,
            "flappingAngleDeg": case.flapping_angle_deg,
            "rootChordM": case.root_chord_m, "wingGapM": case.wing_gap_m,
            "semiSpanM": case.semi_span_m}
