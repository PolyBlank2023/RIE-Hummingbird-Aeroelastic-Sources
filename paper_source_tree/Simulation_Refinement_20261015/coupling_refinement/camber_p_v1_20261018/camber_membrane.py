"""Versioned prescribed-camber-envelope sensitivity only; no native runs on import.

The three functions below are exact source copies apart from explicit exponent
plumbing. They do not replace SHARPy, its beam-Z solution, or elastic-rate mapping.
Original frozen donor files remain read-only. See source_copy_receipt.json.
"""
from __future__ import annotations
import math
from dataclasses import replace
from v5_app.geometry import WingCase, WingMesh, Vec3, boundary_at_span
from v5_app.structural import RootBoundary, StructuralState, StructuralResult, robot_phase_point

def membrane_bulge(case: WingCase, span_fraction: float, chord_fraction: float, exponent: float) -> float:
    if not math.isfinite(chord_fraction) or not 0 <= chord_fraction <= 1:
        raise ValueError("Chord fraction must lie in [0, 1].")
    upper, lower = boundary_at_span(case, span_fraction)
    span_shape = max(0.0, 4.0 * span_fraction * (1.0 - span_fraction)) ** exponent
    chord_shape = max(0.0, 4.0 * chord_fraction * (1.0 - chord_fraction)) ** exponent
    # Saved V2 DAT initial-bulge law; the stored peak is an output, not a gain.
    return 0.25 * (upper-lower) * math.tan(math.radians(case.camber_angle_deg)) * span_shape * chord_shape

def neutral_wing_mesh(
    case: WingCase,
    side: str,
    rows: int = 13,
    columns: int = 7,
    *, exponent: float,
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
            point = (chord_m, span_m, membrane_bulge(case, span_fraction, chord_fraction, exponent))
            section.append(point)
        grid.append(tuple(section))
        u_edge.append(section[0])
        l_edge.append(section[-1])
    return WingMesh(side, f"{side}_wing", rows, columns, tuple(grid), tuple(u_edge), tuple(l_edge))

class CamberMembraneAdapter:
    """Deterministic constrained membrane used only for preflight stages."""

    name = "reference-membrane-preflight"
    mission_qualified = False

    def __init__(self, rows: int = 13, columns: int = 7, *, exponent: float) -> None:
        if type(exponent) is not float or exponent not in (0.75, 0.85, 0.95):
            raise ValueError("Explicit predeclared exponent0.75/0.85/0.95 required")
        self.exponent = exponent
        self.rows = rows
        self.columns = columns

    def solve(
        self,
        case: WingCase,
        side: str,
        root: RootBoundary,
        phase_rad: float,
        previous: StructuralState | None,
        *,
        beam_delta_z_m: tuple[float, ...] | None = None,
        membrane_flexibility: float = 1.0,
        leading_edge_lock: float = 1.0,
    ) -> StructuralResult:
        if side != root.side:
            raise ValueError("Structural and endpoint sides must agree.")
        if not 0 < membrane_flexibility <= 1 or not 0 <= leading_edge_lock <= 1:
            raise ValueError("Membrane flexibility and leading-edge lock are invalid.")
        if beam_delta_z_m is not None:
            if len(beam_delta_z_m) < 2 or not all(math.isfinite(v) for v in beam_delta_z_m):
                raise ValueError("Beam projection requires at least two finite displacements.")
            if abs(beam_delta_z_m[0]) > 1e-12:
                raise ValueError("Clamped beam root must not displace constrained U0/L0.")
        neutral = neutral_wing_mesh(case, side, self.rows, self.columns, exponent=self.exponent)
        solved_rows: list[tuple[Vec3, ...]] = []
        maximum = 0.0
        for row_index, row in enumerate(neutral.points):
            span_fraction = row_index / (neutral.rows - 1)
            root_decay = (1.0 - span_fraction) ** 1.45
            solved_section: list[Vec3] = []
            for column_index, point in enumerate(row):
                chord_fraction = column_index / (neutral.columns - 1)
                boundary_weight = chord_fraction**1.25 * root_decay
                beam_z = 0.0
                if beam_delta_z_m is not None:
                    coordinate = span_fraction*(len(beam_delta_z_m)-1)
                    start = min(int(coordinate), len(beam_delta_z_m)-2)
                    fraction = coordinate-start
                    beam_z = (beam_delta_z_m[start]*(1-fraction)+beam_delta_z_m[start+1]*fraction)
                # V2 sharpy_runner: soft_chord projects beam Z displacement onto
                # the membrane while keeping the prescribed U boundary rigid.
                soft_chord = chord_fraction*(1-leading_edge_lock*(1-chord_fraction)**2)
                displaced = (
                    point[0] + root.endpoint_delta_m[0] * boundary_weight,
                    point[1] + root.endpoint_delta_m[1] * boundary_weight,
                    membrane_flexibility*point[2] + root.endpoint_delta_m[2]*boundary_weight + beam_z*soft_chord,
                )
                solved = robot_phase_point(case, side, displaced, span_fraction, chord_fraction, phase_rad)
                solved_section.append(solved)
                maximum = max(maximum, math.dist(point, displaced))
            solved_rows.append(tuple(solved_section))
        mesh = WingMesh(
            side,
            f"{side}_wing",
            neutral.rows,
            neutral.columns,
            tuple(solved_rows),
            tuple(row[0] for row in solved_rows),
            tuple(row[-1] for row in solved_rows),
        )
        state = StructuralState(
            phase_rad=phase_rad,
            mesh=mesh,
            pressure_pa=None,
            history_token=f"reference:{side}:{phase_rad:.9f}",
        )
        # Recorder markers are the actual solved mesh endpoints, not unflapped commands.
        u0, l0 = mesh.points[0][0], mesh.points[0][-1]
        neutral_l0 = robot_phase_point(case, side, root.neutral_l0_wing_m, 0, 1, phase_rad)
        solved_root = replace(root, u0_wing_m=u0, l0_wing_m=l0,
                              neutral_l0_wing_m=neutral_l0,
                              root_vector_m=tuple(b-a for a, b in zip(u0, l0)),
                              endpoint_delta_m=tuple(b-a for a, b in zip(neutral_l0, l0)),
                              length_preserved=math.isclose(math.dist(u0, l0), case.root_chord_m, abs_tol=1e-12))
        return StructuralResult(
            side=side,
            backend=self.name,
            mission_qualified=False,
            phase_rad=phase_rad,
            mesh=mesh,
            root=solved_root,
            maximum_deformation_m=maximum,
            state=state,
            warnings=(
                "Reference membrane is a geometry-stage model, not a SHARPy deformation solution.",
                "V2 right material twist with explicit robot mirror convention; vertical membrane, fore-aft sweep, fixed U0.",
            ),
        )
