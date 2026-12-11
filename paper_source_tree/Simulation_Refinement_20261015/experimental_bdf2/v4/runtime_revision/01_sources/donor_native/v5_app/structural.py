"""Structural adapter boundary and V5 geometry-stage membrane solver.

The reference membrane adapter exists to verify geometry, signs, independent
L0 actuation, recording, and the browser. It is deliberately not mission
qualified. A full mission must select the SHARPy adapter after that adapter can
return independent deformed left/right grids with persistent structural state.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import importlib.util
import math
from typing import Any, Protocol

from .actuation import RootBoundary
from .frames import Vec3
from .geometry import WingCase, WingMesh, neutral_wing_mesh
from .kinematics import robot_phase_point


@dataclass(frozen=True)
class StructuralState:
    phase_rad: float
    mesh: WingMesh
    pressure_pa: tuple[tuple[float, ...], ...] | None = None
    history_token: str | None = None


@dataclass(frozen=True)
class StructuralResult:
    side: str
    backend: str
    mission_qualified: bool
    phase_rad: float
    mesh: WingMesh
    root: RootBoundary
    maximum_deformation_m: float
    state: StructuralState
    warnings: tuple[str, ...] = ()

    def public(self) -> dict[str, Any]:
        return {
            "side": self.side,
            "backend": self.backend,
            "missionQualified": self.mission_qualified,
            "phaseRad": self.phase_rad,
            "mesh": self.mesh.public(),
            "root": self.root.public(),
            "maximumDeformationM": self.maximum_deformation_m,
            "historyToken": self.state.history_token,
            "warnings": self.warnings,
        }


class StructuralAdapter(Protocol):
    name: str
    mission_qualified: bool

    def solve(
        self,
        case: WingCase,
        side: str,
        root: RootBoundary,
        phase_rad: float,
        previous: StructuralState | None,
    ) -> StructuralResult: ...


class ReferenceMembraneAdapter:
    """Deterministic constrained membrane used only for preflight stages."""

    name = "reference-membrane-preflight"
    mission_qualified = False

    def __init__(self, rows: int = 13, columns: int = 7) -> None:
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
        neutral = neutral_wing_mesh(case, side, self.rows, self.columns)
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


class SharpyStructuralAdapter:
    """Strict full-SHARPy adapter placeholder; never silently falls back."""

    name = "sharpy-independent-wing"
    mission_qualified = False

    @property
    def available(self) -> bool:
        from .sharpy_bridge import image_available
        return image_available()

    def solve(
        self,
        case: WingCase,
        side: str,
        root: RootBoundary,
        phase_rad: float,
        previous: StructuralState | None,
    ) -> StructuralResult:
        _ = case, side, root, phase_rad, previous
        if not self.available:
            raise RuntimeError(
                "SHARPy is not installed in the isolated V5 environment. Mission solving remains blocked."
            )
        raise RuntimeError(
            "The V5 SHARPy restart-state bridge is not implemented yet; refusing to substitute the reference membrane."
        )


def structural_capabilities() -> dict[str, Any]:
    sharpy = SharpyStructuralAdapter()
    return {
        "reference": {"available": True, "missionQualified": False},
        "sharpy": {
            "available": sharpy.available,
            "missionQualified": sharpy.mission_qualified,
            "requires": "calibrated independent deformation, complete moving-frame coupling and convergence",
            "fixedRigBridgeImplemented": True,
            "history": "native per-wing beam state persists in one isolated container; mission coupling unqualified",
            "prescribedFlapInertiaImplemented": True,
            "inProcessCheckpointImplemented": True,
            "loadFeedback": "geometry-Jacobian transpose for retained beam Z; prescribed reactions recorded",
        },
    }
