"""V2-derived wing geometry and membrane mesh generation."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import math
from pathlib import Path
from typing import Any

from .frames import Vec3


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = PROJECT_ROOT / "fixtures" / "v2"


@dataclass(frozen=True)
class ControlPoint:
    name: str
    span_m: float
    chord_m: float


@dataclass(frozen=True)
class WingCase:
    name: str
    source_path: Path
    control_points: dict[str, ControlPoint]
    semi_span_m: float
    root_chord_m: float
    tip_chord_m: float
    wing_gap_m: float
    flapping_angle_deg: float
    flapping_rate_hz: float
    twist_angle_deg: float
    twist_phase_deg: float
    stroke_plane_angle_deg: float
    camber_angle_deg: float
    membrane_peak_m: float
    boundary_mode: str = "straight"
    source_sha256: str = ""

    @property
    def upper(self) -> tuple[ControlPoint, ...]:
        return tuple(self.control_points[f"U{index}"] for index in range(4))

    @property
    def lower(self) -> tuple[ControlPoint, ...]:
        return tuple(self.control_points[f"L{index}"] for index in range(4))

    @property
    def root_upper_m(self) -> float:
        return self.control_points["U0"].chord_m

    @property
    def root_lower_m(self) -> float:
        return self.control_points["L0"].chord_m


@dataclass(frozen=True)
class WingMesh:
    side: str
    frame: str
    rows: int
    columns: int
    points: tuple[tuple[Vec3, ...], ...]
    u_edge: tuple[Vec3, ...]
    l_edge: tuple[Vec3, ...]

    def public(self) -> dict[str, Any]:
        return {
            "side": self.side,
            "frame": self.frame,
            "rows": self.rows,
            "columns": self.columns,
            "points": self.points,
            "uEdge": self.u_edge,
            "lEdge": self.l_edge,
        }


def _number(values: dict[str, str], key: str, default: float = 0.0) -> float:
    try:
        value = float(values.get(key, default))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid numeric fixture value {key!r}.") from exc
    if not math.isfinite(value):
        raise ValueError(f"Fixture value {key!r} must be finite.")
    return value


def load_v2_case(name: str = "baseline_70mm_debug") -> WingCase:
    source = (FIXTURE_ROOT / name / "case.dat").resolve()
    try:
        source.relative_to(FIXTURE_ROOT.resolve())
    except ValueError as exc:
        raise ValueError("Case name escaped the V5 fixture root.") from exc
    if not source.is_file():
        raise FileNotFoundError(f"V5 fixture {name!r} was not found.")

    section = ""
    sections: dict[str, dict[str, str]] = {}
    points: dict[str, ControlPoint] = {}
    source_bytes = source.read_bytes()
    for raw_line in source_bytes.decode("utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            sections.setdefault(section, {})
            continue
        columns = raw_line.split("\t")
        if section == "CONTROL_POINTS" and columns[0] in {f"{edge}{index}" for edge in "UL" for index in range(4)}:
            if columns[0] in points:
                raise ValueError(f"Duplicate V2 control point {columns[0]}.")
            points[columns[0]] = ControlPoint(columns[0], float(columns[1]), float(columns[2]))
        elif len(columns) >= 2:
            sections.setdefault(section, {})[columns[0]] = columns[1]

    expected = {f"{edge}{index}" for edge in "UL" for index in range(4)}
    if set(points) != expected:
        raise ValueError(f"V2 fixture {name!r} does not contain exactly U0-U3 and L0-L3.")
    geometry = sections.get("GEOMETRY", {})
    motion = sections.get("MOTION_SETTINGS", {})
    case = WingCase(
        name=name,
        source_path=source,
        control_points=points,
        semi_span_m=_number(geometry, "semi_span_m"),
        root_chord_m=_number(geometry, "root_chord_m"),
        tip_chord_m=_number(geometry, "tip_chord_m"),
        wing_gap_m=_number(motion, "wing_gap_m", 0.03),
        flapping_angle_deg=_number(motion, "flapping_angle_deg"),
        flapping_rate_hz=_number(motion, "flapping_rate_hz"),
        twist_angle_deg=_number(motion, "twist_angle_deg"),
        twist_phase_deg=_number(motion, "twist_phase_deg", 90.0),
        stroke_plane_angle_deg=_number(motion, "udf_stroke_plane_angle_deg", -60.0),
        camber_angle_deg=_number(motion, "camber_angle_deg"),
        membrane_peak_m=_number(motion, "membrane_initial_peak_m"),
        boundary_mode=sections.get("CASE", {}).get("boundary_mode", ""),
        source_sha256=hashlib.sha256(source_bytes).hexdigest(),
    )
    validate_case(case)
    return case


def validate_case(case: WingCase) -> None:
    if case.boundary_mode not in {"straight", "curve"}:
        raise ValueError("V2 boundary mode must be explicitly straight or curve.")
    for value in (case.semi_span_m, case.root_chord_m, case.tip_chord_m, case.flapping_rate_hz):
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Wing lengths and frequency must be positive and finite.")
    for edge in (case.upper, case.lower):
        if any(not math.isfinite(v) for p in edge for v in (p.span_m, p.chord_m)):
            raise ValueError("Control points must be finite.")
        if any(b.span_m <= a.span_m for a, b in zip(edge, edge[1:])):
            raise ValueError("V5 requires strictly increasing span control points.")
        if not math.isclose(edge[0].span_m, 0.0, abs_tol=1e-12) or not math.isclose(edge[-1].span_m, case.semi_span_m, abs_tol=1e-12):
            raise ValueError("Control-point root and tip disagree with the declared span.")
    if not math.isclose(case.root_upper_m - case.root_lower_m, case.root_chord_m, abs_tol=1e-12):
        raise ValueError("Root chord disagrees with U0/L0.")
    if not math.isclose(case.upper[-1].chord_m - case.lower[-1].chord_m, case.tip_chord_m, abs_tol=1e-12):
        raise ValueError("Tip chord disagrees with U3/L3.")
    for index in range(141):
        upper, lower = boundary_at_span(case, index / 140)
        if upper <= lower:
            raise ValueError("U and L boundaries cross or have zero chord.")


def interpolate_edge(points: tuple[ControlPoint, ...], span_m: float) -> float:
    value = min(max(float(span_m), points[0].span_m), points[-1].span_m)
    for start, end in zip(points, points[1:]):
        if value <= end.span_m:
            width = max(end.span_m - start.span_m, 1.0e-12)
            fraction = (value - start.span_m) / width
            return start.chord_m + fraction * (end.chord_m - start.chord_m)
    return points[-1].chord_m


@lru_cache(maxsize=64)
def sampled_edge(points: tuple[ControlPoint, ...], mode: str) -> tuple[ControlPoint, ...]:
    """Reproduce V2 app.py cubicBezier(..., 140) / 48-point straight segments."""
    sampled: list[ControlPoint] = []
    if mode == "curve":
        for i in range(140):
            t = i / 139
            weights = ((1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3)
            sampled.append(ControlPoint(
                str(i), sum(w*p.span_m for w, p in zip(weights, points)),
                sum(w*p.chord_m for w, p in zip(weights, points)),
            ))
    elif mode == "straight":
        for segment, (start, end) in enumerate(zip(points, points[1:])):
            for i in range(48):
                if segment and i == 0:
                    continue
                t = i / 47
                sampled.append(ControlPoint(str(len(sampled)), start.span_m + t*(end.span_m-start.span_m), start.chord_m + t*(end.chord_m-start.chord_m)))
    else:
        raise ValueError(f"Unknown boundary mode {mode!r}.")
    return tuple(sampled)


def boundary_at_span(case: WingCase, span_fraction: float) -> tuple[float, float]:
    if not math.isfinite(span_fraction) or not 0 <= span_fraction <= 1:
        raise ValueError("Span fraction must lie in [0, 1].")
    x = span_fraction * case.semi_span_m
    return tuple(interpolate_edge(sampled_edge(edge, case.boundary_mode), x) for edge in (case.upper, case.lower))


def planform_area(case: WingCase) -> float:
    polygon = sampled_edge(case.upper, case.boundary_mode) + tuple(reversed(sampled_edge(case.lower, case.boundary_mode)))
    return abs(sum(a.span_m*b.chord_m-b.span_m*a.chord_m for a, b in zip(polygon, polygon[1:]+polygon[:1]))) / 2


def membrane_bulge(case: WingCase, span_fraction: float, chord_fraction: float) -> float:
    if not math.isfinite(chord_fraction) or not 0 <= chord_fraction <= 1:
        raise ValueError("Chord fraction must lie in [0, 1].")
    upper, lower = boundary_at_span(case, span_fraction)
    span_shape = max(0.0, 4.0 * span_fraction * (1.0 - span_fraction)) ** 0.85
    chord_shape = max(0.0, 4.0 * chord_fraction * (1.0 - chord_fraction)) ** 0.85
    # Saved V2 DAT initial-bulge law; the stored peak is an output, not a gain.
    return 0.25 * (upper-lower) * math.tan(math.radians(case.camber_angle_deg)) * span_shape * chord_shape


def neutral_wing_mesh(
    case: WingCase,
    side: str,
    rows: int = 13,
    columns: int = 7,
) -> WingMesh:
    if side not in {"left", "right"}:
        raise ValueError("Wing side must be 'left' or 'right'.")
    if rows < 2 or columns < 2:
        raise ValueError("Wing mesh requires at least two span and chord stations.")
    grid: list[tuple[Vec3, ...]] = []
    u_edge: list[Vec3] = []
    l_edge: list[Vec3] = []
    for row in range(rows):
        span_fraction = row / (rows - 1)
        span_m = span_fraction * case.semi_span_m
        upper, lower = boundary_at_span(case, span_fraction)
        section: list[Vec3] = []
        for column in range(columns):
            chord_fraction = column / (columns - 1)
            chord_m = upper + chord_fraction * (lower - upper)
            point = (chord_m, span_m, membrane_bulge(case, span_fraction, chord_fraction))
            section.append(point)
        grid.append(tuple(section))
        u_edge.append(section[0])
        l_edge.append(section[-1])
    return WingMesh(side, f"{side}_wing", rows, columns, tuple(grid), tuple(u_edge), tuple(l_edge))


def case_summary(case: WingCase) -> dict[str, Any]:
    return {
        "name": case.name,
        "boundaryMode": case.boundary_mode,
        "sourceSha256": case.source_sha256,
        "halfWingAreaM2": planform_area(case),
        "geometryReference": "V2 app.py:2301-2341,2372-2388,4727-4735; saved DAT initial bulge",
        "provenance": str(case.source_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "semiSpanM": case.semi_span_m,
        "rootChordM": case.root_chord_m,
        "tipChordM": case.tip_chord_m,
        "wingGapM": case.wing_gap_m,
        "motion": {
            "flappingAngleDeg": case.flapping_angle_deg,
            "flappingRateHz": case.flapping_rate_hz,
            "twistAngleDeg": case.twist_angle_deg,
            "twistPhaseDeg": case.twist_phase_deg,
            "strokePlaneAngleDeg": case.stroke_plane_angle_deg,
            "camberAngleDeg": case.camber_angle_deg,
        },
        "controlPoints": {
            name: {"spanM": point.span_m, "chordM": point.chord_m}
            for name, point in case.control_points.items()
        },
    }
