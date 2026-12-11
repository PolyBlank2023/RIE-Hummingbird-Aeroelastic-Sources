"""Phase 1 record contracts; these do not implement coupled trial/restart."""

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path

from .frames import Vec3, NamedTransform, vector


SCHEMA_VERSION = "v5-scientific-contract-1"


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def geometry_implementation_hashes():
    root = Path(__file__).resolve().parent
    names = ("frames.py", "geometry.py", "kinematics.py", "actuation.py", "structural.py",
             "simulation_inputs.py", "pipeline.py", "scientific_contract.py")
    return {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in names}


@dataclass(frozen=True)
class StepIdentity:
    step: int
    timestamp_s: float
    interval_start_s: float
    interval_end_s: float
    phase_rad: float
    configuration_sha256: str
    stage: str
    accepted: bool = True

    def __post_init__(self):
        if type(self.step) is not int or self.step < 0 or type(self.accepted) is not bool:
            raise ValueError("Step identity needs a nonnegative integer and explicit acceptance state.")
        times = (self.timestamp_s, self.interval_start_s, self.interval_end_s, self.phase_rad)
        if not all(math.isfinite(v) for v in times):
            raise ValueError("Step clock and phase must be finite.")
        if not 0 <= self.interval_start_s <= self.timestamp_s <= self.interval_end_s:
            raise ValueError("Geometry timestamp must lie in its declared nonnegative interval.")
        if self.stage not in {"geometry-preview", "load-evaluation", "accepted-coupled-state", "trial"}:
            raise ValueError("Unknown scientific evaluation stage.")
        if self.stage == "trial" and self.accepted:
            raise ValueError("A trial is not an accepted physical step.")
        if self.stage == "accepted-coupled-state" and not self.accepted:
            raise ValueError("An accepted coupled state cannot have a rejected identity.")
        if len(self.configuration_sha256) != 64 or any(c not in "0123456789abcdef" for c in self.configuration_sha256):
            raise ValueError("Step identity requires a SHA-256 configuration fingerprint.")

    def public(self):
        return {"schema": SCHEMA_VERSION, **asdict(self), "isRestartCheckpoint": False}


@dataclass(frozen=True)
class Wrench:
    force: Vec3
    moment: Vec3
    reference_point: Vec3
    frame: str

    def __post_init__(self):
        for name in ("force", "moment", "reference_point"):
            object.__setattr__(self, name, vector(getattr(self, name)))
        if not self.frame:
            raise ValueError("A wrench requires a named frame.")

    def transformed(self, transform: NamedTransform, target_point: Vec3):
        if self.frame != transform.source.value:
            raise ValueError("Wrench and transform source frames disagree.")
        force = transform.polar(self.force)
        moment = transform.axial(self.moment)
        target_point = vector(target_point)
        arm = tuple(a-b for a, b in zip(transform.point(self.reference_point), target_point))
        cross = (arm[1]*force[2]-arm[2]*force[1], arm[2]*force[0]-arm[0]*force[2], arm[0]*force[1]-arm[1]*force[0])
        return Wrench(force, tuple(a+b for a, b in zip(moment, cross)), target_point, transform.target.value)


def normal_load_field():
    return {"schema": SCHEMA_VERSION, "kind": "normal_load_density", "units": "Pa",
            "definition": "native panel force dot native oriented panel normal / panel area",
            "normalConvention": "Ptera panel winding; not a chosen lift direction",
            "location": "panel", "derived": True, "isPressureJump": False,
            "isAbsolutePressure": False, "isPressureCoefficient": False,
            "geometryTime": "same native load-evaluation snapshot",
            "legacyFieldName": "signedPteraNormalPressurePa"}


def geometry_landmarks(frame):
    """Marker identity is derived from the recorded mesh, never re-animated."""
    result = {}
    for side in ("left", "right"):
        grid = frame["render"][f"{side}WingPointsWorldM"]
        result[side] = {"U0": grid[0][0], "L0": grid[0][-1], "U3": grid[-1][0], "L3": grid[-1][-1]}
    return result
