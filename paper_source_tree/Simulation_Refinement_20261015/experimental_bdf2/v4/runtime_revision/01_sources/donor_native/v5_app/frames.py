"""Authoritative V5 physics coordinate contract.

The V2 simulator frame is the canonical neutral wing frame. A wing point is
``(chord, outward span, membrane normal)``. Positive chord points from the L
edge toward the rigid U edge, so U-to-L is negative chord. Positive membrane
normal is positive material Z. Useful aerodynamic support is projected from
the full native solver force in world coordinates, never a static mesh normal.

The numerical matrices are right handed. Physical +X/nose registration is
unresolved: +X forward with +Y right and +Z up would be left handed. Do not
infer a physical nose from this numeric basis. The right wing's outward span is
body +Y; the left wing's outward span is body -Y. Ptera's inertial geometry
uses the explicit chord reflection. The native SHARPy worker instead builds
its beam along +A.Y with its origin at U0: it has no chord reflection.

Improper transforms are allowed only as named mirror adapters. Polar vectors
(positions, forces) and axial vectors (moments) are transformed differently.
The Three.js viewer consumes world coordinates unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import Iterable


Vec3 = tuple[float, float, float]
Mat3 = tuple[Vec3, Vec3, Vec3]


class Frame(str, Enum):
    WORLD = "world"
    BODY = "body"
    RIGHT_WING = "right_wing"
    LEFT_WING = "left_wing"
    PTERA_RIGHT = "ptera_right"
    PTERA_LEFT = "ptera_left"
    PTERA_INERTIAL = "ptera_inertial"
    SHARPY_RIGHT = "sharpy_right"
    SHARPY_LEFT = "sharpy_left"
    VIEWER = "viewer"


IDENTITY: Mat3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
CHORD_REFLECTION: Mat3 = ((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
LEFT_WING_MIRROR: Mat3 = ((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))
# User mechanism: L->U points up, outward right span stays +Y. The proper
# basis completion sends material +Z to body -X; this is Ry(-90), not a view fix.
VERTICAL_MEMBRANE_MOUNT: Mat3 = ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
CONTRACT_VERSION = "v5-coordinate-contract-4"


def vector(values: Iterable[float]) -> Vec3:
    result = tuple(float(value) for value in values)
    if len(result) != 3 or not all(math.isfinite(value) for value in result):
        raise ValueError("A finite three-component vector is required.")
    return result  # type: ignore[return-value]


def mat_vec(matrix: Mat3, values: Iterable[float]) -> Vec3:
    candidate = vector(values)
    return tuple(sum(row[index] * candidate[index] for index in range(3)) for row in matrix)  # type: ignore[return-value]


def determinant(matrix: Mat3) -> float:
    a, b, c = matrix
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )


def transpose(matrix: Mat3) -> Mat3:
    return tuple(tuple(matrix[column][row] for column in range(3)) for row in range(3))  # type: ignore[return-value]


def mat_mul(left: Mat3, right: Mat3) -> Mat3:
    right_t = transpose(right)
    return tuple(
        tuple(sum(left[row][k] * right_t[column][k] for k in range(3)) for column in range(3))
        for row in range(3)
    )  # type: ignore[return-value]


def rotation_x(angle_rad: float) -> Mat3:
    cosine, sine = math.cos(angle_rad), math.sin(angle_rad)
    return ((1.0, 0.0, 0.0), (0.0, cosine, -sine), (0.0, sine, cosine))


def rotation_y(angle_rad: float) -> Mat3:
    cosine, sine = math.cos(angle_rad), math.sin(angle_rad)
    return ((cosine, 0.0, sine), (0.0, 1.0, 0.0), (-sine, 0.0, cosine))


def rotation_z(angle_rad: float) -> Mat3:
    cosine, sine = math.cos(angle_rad), math.sin(angle_rad)
    return ((cosine, -sine, 0.0), (sine, cosine, 0.0), (0.0, 0.0, 1.0))


@dataclass(frozen=True)
class NamedTransform:
    name: str
    source: Frame
    target: Frame
    matrix: Mat3
    translation: Vec3 = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        if len(self.matrix) != 3 or any(len(row) != 3 for row in self.matrix):
            raise ValueError("Transform matrix must be 3 by 3.")
        rows = tuple(vector(row) for row in self.matrix)
        vector(self.translation)
        gram = mat_mul(rows, transpose(rows))
        if any(abs(gram[i][j] - IDENTITY[i][j]) > 1e-10 for i in range(3) for j in range(3)):
            raise ValueError("Coordinate transforms must be orthogonal; units are scaled separately.")

    @property
    def handedness(self) -> str:
        return "rotation" if determinant(self.matrix) > 0.0 else "reflection"

    def point(self, value: Iterable[float]) -> Vec3:
        rotated = mat_vec(self.matrix, value)
        return tuple(rotated[index] + self.translation[index] for index in range(3))  # type: ignore[return-value]

    def polar(self, value: Iterable[float]) -> Vec3:
        return mat_vec(self.matrix, value)

    def axial(self, value: Iterable[float]) -> Vec3:
        # Moments and angular velocity are pseudovectors under reflections.
        sign = 1.0 if determinant(self.matrix) > 0.0 else -1.0
        transformed = mat_vec(self.matrix, value)
        return tuple(sign * component for component in transformed)  # type: ignore[return-value]

    def inverse(self) -> "NamedTransform":
        matrix = transpose(self.matrix)
        offset = mat_vec(matrix, tuple(-value for value in self.translation))
        return NamedTransform(f"inverse({self.name})", self.target, self.source, matrix, offset)


PTERA_TO_RIGHT_WING = NamedTransform(
    "ptera_raw_to_v2_right_wing", Frame.PTERA_RIGHT, Frame.RIGHT_WING, CHORD_REFLECTION
)
PTERA_TO_LEFT_WING = NamedTransform(
    "ptera_raw_to_v2_left_wing", Frame.PTERA_LEFT, Frame.LEFT_WING, CHORD_REFLECTION
)
RIGHT_WING_TO_BODY = NamedTransform(
    "right_vertical_membrane_to_body", Frame.RIGHT_WING, Frame.BODY, VERTICAL_MEMBRANE_MOUNT
)
LEFT_WING_TO_BODY = NamedTransform(
    "left_vertical_membrane_to_body", Frame.LEFT_WING, Frame.BODY,
    mat_mul(VERTICAL_MEMBRANE_MOUNT, LEFT_WING_MIRROR)
)
BODY_SYMMETRY_MIRROR = NamedTransform(
    "body_lateral_symmetry", Frame.BODY, Frame.BODY, LEFT_WING_MIRROR
)
WORLD_TO_VIEWER = NamedTransform(
    "world_to_threejs_no_physics_rotation", Frame.WORLD, Frame.VIEWER, IDENTITY
)
PTERA_INERTIAL_TO_WORLD = NamedTransform(
    "ptera_inertial_geometry_to_v2_world", Frame.PTERA_INERTIAL, Frame.WORLD, CHORD_REFLECTION
)
WORLD_TO_PTERA_INERTIAL = PTERA_INERTIAL_TO_WORLD.inverse()


def stroke_rotation(stroke_rad: float, flap_rad: float) -> Mat3:
    """V2 sharpy_runner.py:115: Ry(s) Rx(phi) Ry(-s), column vectors."""
    if not all(math.isfinite(v) for v in (stroke_rad, flap_rad)):
        raise ValueError("Stroke and flap angles must be finite radians.")
    return mat_mul(rotation_y(stroke_rad), mat_mul(rotation_x(flap_rad), rotation_y(-stroke_rad)))


def ptera_geometry_to_simulator(stroke_rad: float = 0.0, x_shift_m: float = 0.0) -> NamedTransform:
    """V2 aero_service.py:3210. Raw Ptera geometry, not Ptera wind axes."""
    if not math.isfinite(stroke_rad):
        raise ValueError("Stroke angle must be finite radians.")
    return NamedTransform("ptera_geometry_to_v2_simulator", Frame.PTERA_RIGHT, Frame.BODY,
                          mat_mul(CHORD_REFLECTION, rotation_y(-stroke_rad)), (x_shift_m, 0., 0.))


def wing_point_to_body(side: str, point: Iterable[float], gap_m: float, cg_below_wing_m: float,
                       root_upper_m: float = 0.0) -> Vec3:
    """Place a mirrored wing parameter grid about the body center of mass."""
    x, y, z = vector(point)
    if not all(math.isfinite(v) for v in (gap_m, cg_below_wing_m, root_upper_m)) or gap_m < 0:
        raise ValueError("Finite placement and nonnegative wing gap are required.")
    mounted = wing_to_body(side).polar((x-root_upper_m, y, z))
    sign = 1 if side == "right" else -1
    return (mounted[0], mounted[1]+sign*gap_m/2, mounted[2]+cg_below_wing_m)


def wing_material_to_body(side: str, stroke_rad: float, flap_rad: float,
                          root_upper_m: float, gap_m: float, cg_below_wing_m: float) -> NamedTransform:
    """Rigid material-frame placement; excludes prescribed membrane twist.

    Robot runs use zero material stroke inclination before the vertical mount.
    This is the same fixed-U0 operation as kinematics.robot_phase_point. Mirrors are
    explicit, so force and moment conversion use polar and axial respectively.
    """
    material = wing_to_body(side)
    sign = 1 if side == "right" else -1
    mirror = IDENTITY if side == "right" else LEFT_WING_MIRROR
    matrix = mat_mul(VERTICAL_MEMBRANE_MOUNT,
                     mat_mul(stroke_rotation(stroke_rad, sign*flap_rad), mirror))
    pivot = (root_upper_m, 0., 0.)
    moved = mat_vec(matrix, pivot)
    offset = (-moved[0], sign*gap_m/2-moved[1], cg_below_wing_m-moved[2])
    return NamedTransform(f"{side}_material_to_body_at_stroke", material.source, Frame.BODY, matrix, offset)


def solver_to_wing(side: str, backend: str) -> NamedTransform:
    key = (side.strip().lower(), backend.strip().lower())
    if key[1] == "sharpy":
        raise ValueError("Native SHARPy A has a U0 origin; use sharpy_a_to_body with explicit hinge placement.")
    transforms = {
        ("right", "ptera"): PTERA_TO_RIGHT_WING,
        ("left", "ptera"): PTERA_TO_LEFT_WING,
    }
    try:
        return transforms[key]
    except KeyError as exc:
        raise ValueError(f"Unsupported solver frame {backend!r} for side {side!r}.") from exc


def wing_to_body(side: str) -> NamedTransform:
    if side.strip().lower() == "right":
        return RIGHT_WING_TO_BODY
    if side.strip().lower() == "left":
        return LEFT_WING_TO_BODY
    raise ValueError("Wing side must be 'left' or 'right'.")


def sharpy_a_to_body(side: str, stroke_rad: float, flap_rad: float,
                     root_upper_m: float, gap_m: float, cg_below_wing_m: float) -> NamedTransform:
    """Place the native worker's root-centred +Y beam in body coordinates.

    Source: sharpy_worker.BeamState generates nodes (0, span, 0). Its A frame
    is not V2's raw aero grid. Left placement includes a model reflection, not
    a SHARPy quaternion: moments must use the axial-vector mapping.
    """
    for value in (root_upper_m, gap_m, cg_below_wing_m):
        if not math.isfinite(value):
            raise ValueError("SHARPy hinge placement must be finite.")
    if gap_m < 0:
        raise ValueError("Wing gap must be nonnegative.")
    material = wing_material_to_body(side, stroke_rad, flap_rad, root_upper_m, gap_m, cg_below_wing_m)
    source = Frame.SHARPY_RIGHT if side == "right" else Frame.SHARPY_LEFT
    return NamedTransform(f"sharpy_{side}_root_A_to_body", source, Frame.BODY, material.matrix,
                          material.point((root_upper_m, 0., 0.)))


def transform_record(transform: NamedTransform) -> dict[str, object]:
    return {"name": transform.name, "source": transform.source.value, "target": transform.target.value,
            "matrix": transform.matrix, "translationM": transform.translation,
            "determinant": determinant(transform.matrix), "kind": transform.handedness}


def contract_report() -> dict[str, object]:
    transforms = (
        PTERA_TO_RIGHT_WING,
        PTERA_TO_LEFT_WING,
        PTERA_INERTIAL_TO_WORLD,
        RIGHT_WING_TO_BODY,
        LEFT_WING_TO_BODY,
        BODY_SYMMETRY_MIRROR,
        WORLD_TO_VIEWER,
    )
    return {
        "version": CONTRACT_VERSION,
        "world": {"x": "numeric longitudinal; forward sign unregistered", "y": "numeric right-wing side", "z": "up"},
        "body": {"x": "numeric longitudinal; forward sign unregistered", "y": "numeric right-wing side", "z": "up"},
        "physicalRegistration": {"status": "pending-owner-landmarks", "approved": False,
                                 "numericalHandedness": "right-handed",
                                 "warning": "Forward-right-up is left-handed. Physical +X/nose is not established; no rotation has been guessed.",
                                 "proposedBodyConvention": "Forward-Left-Up, after physical landmark review"},
        "attitude": {"quaternionOrder": "w,x,y,z", "matrix": "R_WB", "vectors": "column", "direction": "body to world"},
        "wing": {"x": "chord L to rigid U", "y": "outward span", "z": "positive material membrane normal at neutral"},
        "gravityWorld": [0.0, 0.0, -1.0],
        "usefulLiftWorld": [0.0, 0.0, 1.0],
        "usefulLiftEvidence": "support target only; aerodynamic sign not yet qualified",
        "viewerPolicy": "identity coordinates; camera changes only",
        "robotMount": {"matrix": VERTICAL_MEMBRANE_MOUNT,
                       "evidence": "User: membrane vertical; wingtip sweeps forward/backward; V2 U0-L0 is negative material X",
                       "neutralChordUToLBody": [0, 0, -1],
                       "flapAxisBody": [0, 0, 1],
                       "positivePhase": "Inherited right +phi / left -phi about material X maps both tips toward body -X",
                       "sourceStrokePolicy": "V2 legacy inclination retained as provenance; V2_Pure separates aerodynamic Rx from the UDF angle",
                       "twistPolicy": "V2 right-wing material law applied to each independent wing before body-Y reflection; no extra left x-z sign",
                       "validation": "mechanism convention, not aerodynamic qualification"},
        "sharpy": {"A": "native numerical beam frame; origin U0, beam +Y, no chord reflection",
                   "B": "native element material frame; crv2rotation(psi) maps B components to A",
                   "placement": "sharpy_a_to_body(side, stroke, flap, U0.x, gap, cg offset)",
                   "leftPolicy": "named mirrored model placement; axial rule for moments, not an attitude rotation",
                   "evidence": "v5_app/sharpy_worker.py: BeamState; v5_app/kinematics.py: robot_phase_point"},
        "transforms": [transform_record(item) for item in transforms],
    }
