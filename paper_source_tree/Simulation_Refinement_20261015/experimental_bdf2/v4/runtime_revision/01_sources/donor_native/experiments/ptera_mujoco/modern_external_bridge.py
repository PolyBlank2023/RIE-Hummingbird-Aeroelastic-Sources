"""Modern upstream persistent external-mesh adapter, isolated from legacy solvers.

The pinned upstream 5.1.0 exposes a per-step update hook before wake shedding.
This module uses it without replacing UVLM loads or resetting the wake. Each wing
has its own supplied mesh and loads; their induced velocities interact in the
same influence matrix. Geometry is supplied in inertial world coordinates, so
Ptera's finite-difference motion includes body and wing motion exactly once.

Ptera's internal coefficient bookkeeping requires positive reference speed.
We provide an explicit normalization speed, but override the physical ambient
velocity independently, including exactly zero air speed. No wind coefficients
are exported: forces/moments below are the raw dimensional solver outputs.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib
import math
import platform
from pathlib import Path
import sys
import time
from typing import Any, Callable

import numpy as np

from v5_app.frames import PTERA_INERTIAL_TO_WORLD, WORLD_TO_PTERA_INERTIAL, Vec3, vector
from v5_app.scientific_contract import normal_load_field


VENDOR_ROOT = Path(__file__).resolve().parent / "upstream"
UPSTREAM_COMMIT = "9a186a1247fa46d8158a0faf6ceebe647a712c6b"


def _import_isolated_ptera():
    candidate = sys.modules.get("pterasoftware")
    if candidate is not None and not Path(candidate.__file__).resolve().is_relative_to(VENDOR_ROOT):
        raise RuntimeError("Legacy/non-pinned PteraSoftware is already imported; use the isolated probe process.")
    if str(VENDOR_ROOT) not in sys.path:
        sys.path.insert(0, str(VENDOR_ROOT))
    package = importlib.import_module("pterasoftware")
    if not Path(package.__file__).resolve().is_relative_to(VENDOR_ROOT):
        raise RuntimeError("PteraSoftware did not resolve inside experiments/ptera_mujoco/upstream.")
    return package


ps = _import_isolated_ptera()
from pterasoftware import _core, _panel, problems  # noqa: E402
from pterasoftware.geometry.airfoil import Airfoil  # noqa: E402
from pterasoftware.geometry.airplane import Airplane  # noqa: E402
from pterasoftware.geometry.wing import Wing  # noqa: E402
from pterasoftware.geometry.wing_cross_section import WingCrossSection  # noqa: E402
from pterasoftware.operating_point import OperatingPoint  # noqa: E402
from pterasoftware.unsteady_ring_vortex_lattice_method import UnsteadyRingVortexLatticeMethodSolver  # noqa: E402


@dataclass(frozen=True)
class MeshFrame:
    timestamp_s: float
    phase_rad: float
    left_world_m: np.ndarray
    right_world_m: np.ndarray
    cg_world_m: Vec3 = (0.0, 0.0, 0.0)

    def __post_init__(self):
        if not math.isfinite(self.timestamp_s) or not math.isfinite(self.phase_rad):
            raise ValueError("Frame time and unwrapped phase must be finite.")
        object.__setattr__(self, "cg_world_m", vector(self.cg_world_m))
        for name in ("left_world_m", "right_world_m"):
            mesh = np.array(getattr(self, name), dtype=float, copy=True)
            if mesh.ndim != 3 or mesh.shape[2] != 3 or min(mesh.shape[:2]) < 2 or not np.isfinite(mesh).all():
                raise ValueError("Each wing requires a finite (span>=2, chord>=2, 3) mesh.")
            mesh.flags.writeable = False
            object.__setattr__(self, name, mesh)


class _InertialOperatingPoint(OperatingPoint):
    def __init__(self, ambient_raw: Vec3, rho: float, coefficient_reference_speed_mps: float):
        # The reference speed feeds only private coefficient normalization. The
        # solver's convection/boundary condition reads vInf_GP1__E below.
        super().__init__(rho=rho, vCg__E=coefficient_reference_speed_mps, alpha=0.0, beta=0.0)
        self._ambient = np.array(vector(ambient_raw))
        self._ambient.flags.writeable = False

    @property
    def vInf_GP1__E(self):
        return self._ambient


def _wing_shell(side: str, mesh: np.ndarray) -> Wing:
    # Only topology/reference lengths come from this shell. Every Panel corner
    # below is replaced by the externally supplied deformed geometry.
    span = float(np.linalg.norm(mesh[-1, 0] - mesh[0, 0]))
    root_chord = float(np.linalg.norm(mesh[0, -1] - mesh[0, 0]))
    tip_chord = float(np.linalg.norm(mesh[-1, -1] - mesh[-1, 0]))
    if min(span, root_chord, tip_chord) <= 1e-10:
        raise ValueError("Degenerate wing root, tip or span.")
    return Wing(name=side, symmetric=False, mirror_only=False,
                num_chordwise_panels=mesh.shape[1]-1, chordwise_spacing="uniform",
                wing_cross_sections=[
                    WingCrossSection(Airfoil(name="naca0012"), mesh.shape[0]-1,
                                     chord=root_chord, spanwise_spacing="uniform"),
                    WingCrossSection(Airfoil(name="naca0012"), None, chord=tip_chord,
                                     Lp_Wcsp_Lpp=(0, span, 0)),
                ])


def build_problem(frame: MeshFrame, operating_point: OperatingPoint) -> problems.SteadyProblem:
    meshes = (frame.left_world_m, frame.right_world_m)
    airplane = Airplane([_wing_shell(side, mesh) for side, mesh in zip(("left", "right"), meshes)],
                        name="Modern independently resolved external surfaces")
    for wing, world_mesh in zip(airplane.wings, meshes):
        raw = world_mesh @ np.asarray(WORLD_TO_PTERA_INERTIAL.matrix).T
        # Ptera ring winding always progresses toward raw +Y at neutral. Left
        # material grid is outward -Y, so reverse indexing, not its geometry.
        if wing.name == "left":
            raw = raw[::-1]
        panels = np.empty((raw.shape[1]-1, raw.shape[0]-1), dtype=object)
        for c in range(panels.shape[0]):
            for s in range(panels.shape[1]):
                panel = _panel.Panel(raw[s+1, c].copy(), raw[s, c].copy(),
                                     raw[s, c+1].copy(), raw[s+1, c+1].copy(),
                                     c == 0, c == panels.shape[0]-1)
                panel.is_left_edge = s == 0
                panel.is_right_edge = s == panels.shape[1]-1
                panel.local_chordwise_position = c
                panel.local_spanwise_position = s
                if panel.area <= 1e-14 or not np.isfinite(panel.unitNormal_G).all():
                    raise ValueError(f"Degenerate {wing.name} panel ({s}, {c}).")
                panels[c, s] = panel
        # Deliberate private integration point: Wing.panels is set-once by its
        # parametric mesher. Replacing that entire fresh grid is the external-
        # mesh adapter, before SteadyProblem computes immutable GP1 coordinates.
        wing._panels = panels
        wing._projected_area = None
        wing._wetted_area = None
        wing._average_panel_aspect_ratio = None
    return problems.SteadyProblem([airplane], operating_point)


class _ExternalProblem(_core.CoreUnsteadyProblem):
    def __init__(self, initial: problems.SteadyProblem, dt: float, steps: int, max_wake_rows: int | None):
        super().__init__(False, dt, steps, max_wake_rows, 0.0)
        self.items = [initial]

    @property
    def steady_problems(self):
        return tuple(self.items)


class _ExternalSolver(UnsteadyRingVortexLatticeMethodSolver):
    def __init__(self, problem: _ExternalProblem, callback):
        self.step_callback = callback
        self.initialized_steps = set()
        self.numerical_diagnostics = {}
        super().__init__(problem)

    def _calculate_vortex_strengths(self):
        matrix = self._currentGridWingWingInfluences__E
        rhs = -self._currentStackWakeWingInfluences__E - self._currentStackFreestreamWingInfluences__E
        self.numerical_diagnostics = {"step": self._current_step, "linearSolveCompleted": False}
        if not np.isfinite(matrix).all() or not np.isfinite(rhs).all():
            raise FloatingPointError("Nonfinite UVLM influence matrix or boundary-condition velocity.")
        condition = float(np.linalg.cond(matrix))
        self.numerical_diagnostics.update(
            influenceConditionNumber2=condition if math.isfinite(condition) else None,
            precisionRisk=not math.isfinite(condition) or condition > 1/math.sqrt(np.finfo(float).eps),
            precisionRiskPolicy="condition number > 1/sqrt(machine epsilon); diagnostic, not load clipping",
            maxAbsWakeNormalVelocityMps=float(np.max(np.abs(self._currentStackWakeWingInfluences__E))),
            maxAbsMotionAmbientNormalVelocityMps=float(np.max(np.abs(self._currentStackFreestreamWingInfluences__E))))
        super()._calculate_vortex_strengths()
        gamma = self._current_bound_vortex_strengths
        if not np.isfinite(gamma).all():
            raise FloatingPointError("Nonfinite UVLM circulation.")
        # Evaluate backward error with scaled circulation to avoid overflow on a
        # failed-physics but still finite trace. No modification of native loads.
        scale = max(float(np.max(np.abs(gamma))), 1.0)
        residual = float(np.max(np.abs(matrix @ (gamma/scale)-rhs/scale)))
        denominator = float(np.linalg.norm(matrix, ord=np.inf)*np.max(np.abs(gamma/scale)) + np.max(np.abs(rhs/scale)))
        self.numerical_diagnostics.update(linearSolveCompleted=True,
            relativeLinearResidual=residual/denominator if denominator else 0.0,
            maxAbsCirculationM2ps=float(np.max(np.abs(gamma))))

    def _get_steady_problem_at(self, step):
        return self.unsteady_problem.items[step]

    def _initialize_step_vortices(self, step):
        if step not in self.initialized_steps:
            self._initialize_panel_vortices_at(step)
            self.initialized_steps.add(step)

    def _update_next_step_hook(self, step):
        self.step_callback(self, step)
        if step < self.num_steps - 1:
            self._initialize_step_vortices(step + 1)

    def _finalize_loads(self):
        # No assumed period for commanded flight. The recorder computes explicit
        # time/phase-window means from dimensional frame loads instead.
        pass


def _world_array(values):
    return np.asarray(values) @ np.asarray(PTERA_INERTIAL_TO_WORLD.matrix).T


def _load_snapshot(solver: _ExternalSolver, frame: MeshFrame, step: int) -> dict[str, Any]:
    wings = {}
    wake_offset = 0
    panel_offset = 0
    for wing in solver.current_airplanes[0].wings:
        loads = []
        force = np.zeros(3)
        moment = np.zeros(3)
        for panel in wing.panels.flat:
            f = np.array(PTERA_INERTIAL_TO_WORLD.polar(panel.forces_GP1))
            m_origin = np.array(PTERA_INERTIAL_TO_WORLD.axial(panel.moments_GP1_CgP1))
            m_cg = m_origin - np.cross(frame.cg_world_m, f)
            if not np.isfinite(np.r_[f, m_cg]).all():
                raise FloatingPointError("Ptera returned a nonfinite panel wrench.")
            # Pressure is the solver force projected on its explicitly oriented
            # panel normal; tangential/unsteady terms remain in the full wrench.
            pressure = float(np.dot(panel.forces_GP1, panel.unitNormal_GP1)/panel.area)
            s = panel.local_spanwise_position
            if wing.name == "left":
                s = wing.num_spanwise_panels-1-s
            center = _world_array(np.mean([panel.Frpp_GP1_CgP1, panel.Flpp_GP1_CgP1,
                                           panel.Blpp_GP1_CgP1, panel.Brpp_GP1_CgP1], axis=0))
            loads.append({"spanIndex": int(s), "chordIndex": int(panel.local_chordwise_position),
                          "centerWorldM": center.tolist(), "areaM2": float(panel.area),
                          "forceWorldN": f.tolist(), "momentAboutCgWorldNm": m_cg.tolist(),
                          "signedPteraNormalPressurePa": pressure})
            force += f
            moment += m_cg
        rows = min(step, solver._max_wake_rows) if solver._max_wake_rows else step
        count = rows*wing.num_spanwise_panels
        wake_slice = slice(wake_offset, wake_offset+count)
        wake_corners = np.stack([getattr(solver, f"listStack{corner}wrvp_GP1_CgP1")[step][wake_slice]
                                 for corner in ("Fr", "Fl", "Bl", "Br")], axis=1)
        force2 = float(force @ force)
        # A general 3D wrench has a central axis plus a residual couple, not
        # necessarily a unique zero-moment point on the wing surface.
        central = np.cross(force, moment)/force2 if force2 > 1e-20 else None
        residual = moment-np.cross(central, force) if central is not None else moment
        wings[wing.name] = {
            "forceWorldN": force.tolist(), "momentAboutCgWorldNm": moment.tolist(),
            "centralAxisPointWorldM": (np.array(frame.cg_world_m)+central).tolist() if central is not None else None,
            "residualCoupleWorldNm": residual.tolist(),
            "centerOfPressurePolicy": "central axis nearest CG; residual couple retained, not a surface CoP",
            "panels": loads,
            "boundCirculationM2ps": solver._current_bound_vortex_strengths[panel_offset:panel_offset+wing.num_panels].tolist(),
            "wake": {"rows": rows, "verticesWorldM": _world_array(wake_corners).tolist(),
                     "circulationPteraOrientationM2ps": solver._list_wake_vortex_strengths[step][wake_slice].tolist(),
                     "ageS": solver._current_wake_vortex_ages[wake_slice].tolist()},
        }
        panel_offset += wing.num_panels
        wake_offset += count
    return {"step": step, "timestampS": frame.timestamp_s, "unwrappedPhaseRad": frame.phase_rad,
            "numericalDiagnostics": dict(solver.numerical_diagnostics),
            "missionQualified": False, "wings": wings,
            "forceWorldN": np.sum([w["forceWorldN"] for w in wings.values()], axis=0).tolist(),
            "momentAboutCgWorldNm": np.sum([w["momentAboutCgWorldNm"] for w in wings.values()], axis=0).tolist(),
            "meshesWorldM": {"left": frame.left_world_m.tolist(), "right": frame.right_world_m.tolist()},
            "cgWorldM": frame.cg_world_m, "panelFieldDefinition": normal_load_field(),
            "wakeHistory": "cold-start at initial frame only; continuous per-step shedding thereafter",
            "crossWingInteraction": True,
            "aerodynamicSolver": "Pinned Ptera 5.1.0 UVLM external inertial meshes",
            "couplingPolicy": "Causal explicit per-step callback before wake shedding; not upstream strong free-flight classes"}


class ModernExternalPteraSession:
    """One UVLM solve with causal next-geometry callbacks and no phase reset.

    The callback runs after loads and before shedding into the next geometry.
    A caller can advance its structural/controller/body states there. This is
    not a serialized restart API, and a session cannot be run a second time.
    """

    def __init__(self, *, dt_s: float, num_steps: int, ambient_world_mps: Vec3 = (0, 0, 0),
                 rho_kg_m3: float = 1.225, max_wake_rows: int | None = None,
                 prescribed_wake: bool = False, coefficient_reference_speed_mps: float = 1.0):
        if not math.isfinite(dt_s) or dt_s <= 0 or not isinstance(num_steps, int) or num_steps < 2:
            raise ValueError("A positive dt and at least two time steps are required.")
        if max_wake_rows is not None and (not isinstance(max_wake_rows, int) or max_wake_rows < 1):
            raise ValueError("Wake row limit must be positive or None.")
        self.dt = dt_s
        self.steps = num_steps
        self.wake_limit = max_wake_rows
        self.prescribed = prescribed_wake
        self.op = _InertialOperatingPoint(WORLD_TO_PTERA_INERTIAL.polar(ambient_world_mps),
                                         rho_kg_m3, coefficient_reference_speed_mps)
        self.used = False
        self.solver = None

    def run(self, initial: MeshFrame,
            next_geometry: Callable[[dict[str, Any]], MeshFrame],
            on_frame: Callable[[dict[str, Any]], None] | None = None) -> list[dict[str, Any]]:
        if self.used:
            raise RuntimeError("This persistent session has already run; restarting would discard its wake.")
        self.used = True
        problem = _ExternalProblem(build_problem(initial, self.op), self.dt, self.steps, self.wake_limit)
        frames = [initial]
        snapshots = []
        started = time.perf_counter()
        last_step_started = started

        def after_loads(solver, step):
            nonlocal last_step_started
            snapshot = _load_snapshot(solver, frames[step], step)
            now = time.perf_counter()
            snapshot["elapsedWallS"] = now-started
            snapshot["elapsedAeroStepWallS"] = now-last_step_started
            snapshots.append(snapshot)
            if on_frame:
                on_frame(snapshot)
            if step == self.steps-1:
                return
            geometry = next_geometry(snapshot)
            expected = initial.timestamp_s+(step+1)*self.dt
            if not math.isclose(geometry.timestamp_s, expected, rel_tol=0, abs_tol=1e-10):
                raise ValueError("Next geometry must use the persistent solver time step.")
            for side in ("left", "right"):
                if getattr(geometry, f"{side}_world_m").shape != getattr(initial, f"{side}_world_m").shape:
                    raise ValueError("Changing wing topology requires an explicit new solve, not a hidden wake reset.")
            frames.append(geometry)
            problem.items.append(build_problem(geometry, self.op))
            last_step_started = time.perf_counter()

        self.solver = _ExternalSolver(problem, after_loads)
        self.solver.run(prescribed_wake=self.prescribed, calculate_streamlines=False, show_progress=False)
        return snapshots


def provenance() -> dict[str, Any]:
    names = ("unsteady_ring_vortex_lattice_method.py", "_core.py", "_panel.py", "_functions.py")
    root = VENDOR_ROOT / "pterasoftware"
    integration_root = Path(__file__).resolve().parents[2] / "v5_app"
    integration_files = ("frames.py", "scientific_contract.py")
    return {"source": str(root), "sha256": {n: hashlib.sha256((root/n).read_bytes()).hexdigest() for n in names},
            "v5IntegrationSha256": {n: hashlib.sha256((integration_root/n).read_bytes()).hexdigest() for n in integration_files},
            "pythonVersion": platform.python_version(), "numpyVersion": np.__version__,
            "adapterSha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "upstreamCommit": UPSTREAM_COMMIT, "packageVersion": "5.1.0",
            "integration": "Private BDF2 v3 external-mesh source; native force assembly retained; fixed vehicle, no MuJoCo integration",
            "upstreamUnmodified": False, "upstreamBaseCommit": UPSTREAM_COMMIT,
            "temporalAlgorithmBranch": "experimental-causal-bdf2-local-aero-derivatives-runtime-v3",
            "missionQualified": False, "persistentWithinRun": True, "serializedRestart": False,
            "ambientVelocity": "explicit inertial vector, including exactly zero",
            "coefficientPolicy": "positive bookkeeping reference only; no normalized coefficients exported"}
