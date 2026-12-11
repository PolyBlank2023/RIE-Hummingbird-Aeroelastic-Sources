from __future__ import annotations
from typing import Any
import math

def _membrane_bulge_span_envelope(span_fraction: float) -> float:
    xi = max(0.0, min(1.0, float(span_fraction)))
    return max(0.0, 4.0 * xi * (1.0 - xi)) ** 0.85

def _membrane_bulge_height_ratio(
    assembly_camber_angle_deg: float, span_fraction: float = 0.0
) -> float:
    """Return maximum interior bulge rise divided by local chord.

    All membrane boundaries, including the chamber/root member, are pinned at
    zero displacement. The broad first membrane mode distributes protrusion
    across the interior and reaches its maximum near mid-span and mid-chord.
    """
    angle = math.radians(max(0.0, min(45.0, assembly_camber_angle_deg)))
    return 0.25 * math.tan(angle) * _membrane_bulge_span_envelope(span_fraction)

def _membrane_bulge_label(assembly_camber_angle_deg: float) -> str:
    return f"membrane-dome-{assembly_camber_angle_deg:.1f}deg"

def _make_membrane_bulge_airfoil(
    ps: Any,
    assembly_camber_angle_deg: float,
    span_fraction: float = 0.0,
    n_points_per_side: int = 80,
) -> Any:
    """Create a thin custom PteraSoftware airfoil around the membrane mean line."""
    count = max(20, int(n_points_per_side))
    height_ratio = _membrane_bulge_height_ratio(
        assembly_camber_angle_deg, span_fraction
    )
    x_values = [
        0.5 * (1.0 - math.cos(math.pi * index / (count - 1)))
        for index in range(count)
    ]

    def mean_line(x_value: float) -> float:
        return 4.0 * height_ratio * x_value * (1.0 - x_value)

    def half_thickness(x_value: float) -> float:
        return 0.003 * math.sin(math.pi * x_value)

    upper = [
        [x_value, mean_line(x_value) + half_thickness(x_value)]
        for x_value in reversed(x_values)
    ]
    lower = [
        [x_value, mean_line(x_value) - half_thickness(x_value)]
        for x_value in x_values[1:]
    ]
    return ps.geometry.airfoil.Airfoil(
        name=f"{_membrane_bulge_label(assembly_camber_angle_deg)}-{span_fraction:.3f}",
        outline_A_lp=upper + lower,
        resample=True,
        n_points_per_side=count,
    )

def _serialize_official_wing_grid(
    wing: Any,
    *,
    coordinate_scale: float,
    x_shift: float,
) -> list[list[list[float]]]:
    panels = getattr(wing, "panels", None)
    if panels is None or getattr(panels, "ndim", 0) != 2:
        return []

    num_chordwise, num_spanwise = panels.shape
    grid: list[list[list[float] | None]] = [
        [None for _ in range(num_chordwise + 1)]
        for _ in range(num_spanwise + 1)
    ]

    for chord_index in range(num_chordwise):
        for span_index in range(num_spanwise):
            panel = panels[chord_index, span_index]
            grid[span_index][chord_index] = _transform_solver_vector(
                panel.Flpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )
            grid[span_index + 1][chord_index] = _transform_solver_vector(
                panel.Frpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )
            grid[span_index + 1][chord_index + 1] = _transform_solver_vector(
                panel.Brpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )
            grid[span_index][chord_index + 1] = _transform_solver_vector(
                panel.Blpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )

    completed_grid = [
        [
            vertex if vertex is not None else [0.0, 0.0, 0.0]
            for vertex in row
        ]
        for row in grid
    ]

    def mean_span_radius(row: list[list[float]]) -> float:
        return sum(math.hypot(vertex[1], vertex[2]) for vertex in row) / max(len(row), 1)

    if completed_grid and mean_span_radius(completed_grid[0]) > mean_span_radius(completed_grid[-1]):
        completed_grid.reverse()

    return completed_grid

def _transform_solver_vector(
    vector: Any,
    coordinate_scale: float,
    x_shift: float,
) -> list[float]:
    # Ptera measures chord from leading edge (raw x=0) to trailing edge
    # (raw x=chord). Wing Designer stores the U-edge at positive chord x and
    # the L-edge at negative chord x, so the chord axis must be reflected.
    return [
        x_shift - float(vector[0]) / coordinate_scale,
        float(vector[1]) / coordinate_scale,
        float(vector[2]) / coordinate_scale,
    ]
