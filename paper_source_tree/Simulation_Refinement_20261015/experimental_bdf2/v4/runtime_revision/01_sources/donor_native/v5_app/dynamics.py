"""Six-degree-of-freedom Newton-Euler rigid-body dynamics."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from .frames import Mat3, Vec3


def add(left: Vec3, right: Vec3) -> Vec3:
    return tuple(left[index] + right[index] for index in range(3))  # type: ignore[return-value]


def scale(value: Vec3, factor: float) -> Vec3:
    return tuple(component * factor for component in value)  # type: ignore[return-value]


def dot(left: Vec3, right: Vec3) -> float:
    return sum(left[index] * right[index] for index in range(3))


def cross(left: Vec3, right: Vec3) -> Vec3:
    return (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )


@dataclass(frozen=True)
class RigidBodyParameters:
    mass_kg: float
    inertia_body_kg_m2: Vec3
    gravity_mps2: float = 9.80665

    def validate(self) -> None:
        if not math.isfinite(self.mass_kg) or self.mass_kg <= 0.0:
            raise ValueError("Vehicle mass must be positive and finite.")
        if any(not math.isfinite(value) or value <= 0.0 for value in self.inertia_body_kg_m2):
            raise ValueError("All principal moments of inertia must be positive and finite.")


@dataclass(frozen=True)
class RigidBodyState:
    time_s: float = 0.0
    position_world_m: Vec3 = (0.0, 0.0, 0.0)
    velocity_world_mps: Vec3 = (0.0, 0.0, 0.0)
    acceleration_world_mps2: Vec3 = (0.0, 0.0, 0.0)
    quaternion_body_to_world: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0)
    angular_velocity_body_radps: Vec3 = (0.0, 0.0, 0.0)
    angular_acceleration_body_radps2: Vec3 = (0.0, 0.0, 0.0)

    def public(self) -> dict[str, Any]:
        return {
            "timeS": self.time_s,
            "positionWorldM": self.position_world_m,
            "velocityWorldMps": self.velocity_world_mps,
            "accelerationWorldMps2": self.acceleration_world_mps2,
            "quaternionBodyToWorld": self.quaternion_body_to_world,
            "attitudeDeg": quaternion_to_euler_deg(self.quaternion_body_to_world),
            "angularVelocityBodyRadps": self.angular_velocity_body_radps,
            "angularAccelerationBodyRadps2": self.angular_acceleration_body_radps2,
        }


def normalize_quaternion(value: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    magnitude = math.sqrt(sum(component * component for component in value))
    if magnitude <= 1.0e-15:
        return (1.0, 0.0, 0.0, 0.0)
    return tuple(component / magnitude for component in value)  # type: ignore[return-value]


def quaternion_matrix(quaternion: tuple[float, float, float, float]) -> Mat3:
    w, x, y, z = normalize_quaternion(quaternion)
    return (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)),
        (2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)),
        (2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)),
    )


def rotate(matrix: Mat3, value: Vec3) -> Vec3:
    return tuple(sum(matrix[row][column] * value[column] for column in range(3)) for row in range(3))  # type: ignore[return-value]


def quaternion_to_euler_deg(quaternion: tuple[float, float, float, float]) -> Vec3:
    w, x, y, z = normalize_quaternion(quaternion)
    roll = math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    pitch = math.asin(max(-1.0, min(1.0, 2.0 * (w * y - z * x))))
    yaw = math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))
    return tuple(math.degrees(value) for value in (roll, pitch, yaw))  # type: ignore[return-value]


def integrate_newton_euler(
    state: RigidBodyState,
    parameters: RigidBodyParameters,
    aerodynamic_force_body_n: Vec3,
    aerodynamic_moment_body_nm: Vec3,
    dt_s: float,
    environmental_force_world_n: Vec3 = (0.0, 0.0, 0.0),
) -> RigidBodyState:
    parameters.validate()
    dt = float(dt_s)
    if not math.isfinite(dt) or dt <= 0.0:
        raise ValueError("Dynamics time step must be positive and finite.")
    body_to_world = quaternion_matrix(state.quaternion_body_to_world)
    force_world = add(rotate(body_to_world, aerodynamic_force_body_n), environmental_force_world_n)
    gravity = (0.0, 0.0, -parameters.mass_kg * parameters.gravity_mps2)
    acceleration = scale(add(force_world, gravity), 1.0 / parameters.mass_kg)
    velocity = add(state.velocity_world_mps, scale(acceleration, dt))
    position = add(state.position_world_m, scale(add(state.velocity_world_mps, velocity), 0.5 * dt))

    inertia = parameters.inertia_body_kg_m2
    omega = state.angular_velocity_body_radps
    inertia_omega = tuple(inertia[index] * omega[index] for index in range(3))
    gyroscopic = cross(omega, inertia_omega)  # type: ignore[arg-type]
    angular_acceleration = tuple(
        (aerodynamic_moment_body_nm[index] - gyroscopic[index]) / inertia[index]
        for index in range(3)
    )
    angular_velocity = add(omega, scale(angular_acceleration, dt))  # type: ignore[arg-type]
    w, x, y, z = state.quaternion_body_to_world
    p, q, r = angular_velocity
    qdot = (
        -0.5 * (x * p + y * q + z * r),
        0.5 * (w * p + y * r - z * q),
        0.5 * (w * q + z * p - x * r),
        0.5 * (w * r + x * q - y * p),
    )
    quaternion = normalize_quaternion(tuple(state.quaternion_body_to_world[index] + qdot[index] * dt for index in range(4)))
    return RigidBodyState(
        time_s=state.time_s + dt,
        position_world_m=position,
        velocity_world_mps=velocity,
        acceleration_world_mps2=acceleration,  # type: ignore[arg-type]
        quaternion_body_to_world=quaternion,
        angular_velocity_body_radps=angular_velocity,
        angular_acceleration_body_radps2=angular_acceleration,  # type: ignore[arg-type]
    )

