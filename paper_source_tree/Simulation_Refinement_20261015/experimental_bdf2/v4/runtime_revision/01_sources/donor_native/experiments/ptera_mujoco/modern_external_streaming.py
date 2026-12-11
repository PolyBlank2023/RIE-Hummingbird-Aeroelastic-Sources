"""Explicit streaming recorder policy for the isolated modern external solver.

Physics and upstream wake history are the same as modern_external_bridge.
Only diagnostics and returned recording allocation have configurable strides.
The original adapter stays intact for source-bound earlier experiments.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import time

import numpy as np

import modern_external_bridge as original
from modern_external_bridge import MeshFrame
from v5_app.frames import PTERA_INERTIAL_TO_WORLD
from v5_app.scientific_contract import normal_load_field


class _StreamingSolver(original._ExternalSolver):
    def __init__(self, problem, callback, diagnostic_stride):
        self.diagnostic_stride = diagnostic_stride
        super().__init__(problem, callback)

    def _calculate_vortex_strengths(self):
        matrix = self._currentGridWingWingInfluences__E
        rhs = -self._currentStackWakeWingInfluences__E-self._currentStackFreestreamWingInfluences__E
        sampled = self._current_step % self.diagnostic_stride == 0
        self.numerical_diagnostics = {
            "step": self._current_step, "linearSolveCompleted": False,
            "conditionDiagnosticSampled": sampled,
            "conditionDiagnosticStride": self.diagnostic_stride,
            "influenceConditionNumber2": None, "precisionRisk": None,
            "precisionRiskPolicy": "Sampled condition number > 1/sqrt(machine epsilon); every-frame finite and backward-error checks; no load clipping",
            "maxAbsWakeNormalVelocityMps": float(np.max(np.abs(self._currentStackWakeWingInfluences__E))),
            "maxAbsMotionAmbientNormalVelocityMps": float(np.max(np.abs(self._currentStackFreestreamWingInfluences__E))),
        }
        if not np.isfinite(matrix).all() or not np.isfinite(rhs).all():
            raise FloatingPointError("Nonfinite UVLM influence matrix or boundary-condition velocity.")
        if sampled:
            condition = float(np.linalg.cond(matrix))
            self.numerical_diagnostics.update(
                influenceConditionNumber2=condition if math.isfinite(condition) else None,
                precisionRisk=not math.isfinite(condition) or condition > 1/math.sqrt(np.finfo(float).eps))
        # Call the unchanged upstream dimensional solve directly, avoiding the
        # original adapter's every-frame SVD diagnostic.
        original.UnsteadyRingVortexLatticeMethodSolver._calculate_vortex_strengths(self)
        gamma = self._current_bound_vortex_strengths
        if not np.isfinite(gamma).all():
            raise FloatingPointError("Nonfinite UVLM circulation.")
        scale = max(float(np.max(np.abs(gamma))), 1.0)
        residual = float(np.max(np.abs(matrix @ (gamma/scale)-rhs/scale)))
        denominator = float(np.linalg.norm(matrix, ord=np.inf)*np.max(np.abs(gamma/scale))+np.max(np.abs(rhs/scale)))
        self.numerical_diagnostics.update(linearSolveCompleted=True,
            relativeLinearResidual=residual/denominator if denominator else 0.0,
            maxAbsCirculationM2ps=float(np.max(np.abs(gamma))))


def _snapshot(solver, frame, step, include_wake):
    wings, wake_offset, panel_offset = {}, 0, 0
    for wing in solver.current_airplanes[0].wings:
        loads, force, moment = [], np.zeros(3), np.zeros(3)
        for panel in wing.panels.flat:
            f = np.array(PTERA_INERTIAL_TO_WORLD.polar(panel.forces_GP1))
            m = np.array(PTERA_INERTIAL_TO_WORLD.axial(panel.moments_GP1_CgP1))-np.cross(frame.cg_world_m, f)
            if not np.isfinite(np.r_[f, m]).all():
                raise FloatingPointError("Ptera returned a nonfinite panel wrench.")
            pressure = float(np.dot(panel.forces_GP1, panel.unitNormal_GP1)/panel.area)
            s = panel.local_spanwise_position
            if wing.name == "left":
                s = wing.num_spanwise_panels-1-s
            center = original._world_array(np.mean([panel.Frpp_GP1_CgP1, panel.Flpp_GP1_CgP1,
                                                    panel.Blpp_GP1_CgP1, panel.Brpp_GP1_CgP1], axis=0))
            loads.append({"spanIndex": int(s), "chordIndex": int(panel.local_chordwise_position),
                          "centerWorldM": center.tolist(), "areaM2": float(panel.area),
                          "forceWorldN": f.tolist(), "momentAboutCgWorldNm": m.tolist(),
                          "signedPteraNormalPressurePa": pressure})
            force += f
            moment += m
        rows = min(step, solver._max_wake_rows) if solver._max_wake_rows else step
        count = rows*wing.num_spanwise_panels
        wake_slice = slice(wake_offset, wake_offset+count)
        wake = {"rows": rows, "geometryExported": include_wake,
                "recordingPolicy": "Internal native wake always retained; geometry export is explicitly sampled"}
        if include_wake:
            corners = np.stack([getattr(solver, f"listStack{corner}wrvp_GP1_CgP1")[step][wake_slice]
                                for corner in ("Fr", "Fl", "Bl", "Br")], axis=1)
            wake.update(verticesWorldM=original._world_array(corners).tolist(),
                        circulationPteraOrientationM2ps=solver._list_wake_vortex_strengths[step][wake_slice].tolist(),
                        ageS=solver._current_wake_vortex_ages[wake_slice].tolist())
        force2 = float(force @ force)
        central = np.cross(force, moment)/force2 if force2 > 1e-20 else None
        residual = moment-np.cross(central, force) if central is not None else moment
        wings[wing.name] = {
            "forceWorldN": force.tolist(), "momentAboutCgWorldNm": moment.tolist(),
            "centralAxisPointWorldM": (np.array(frame.cg_world_m)+central).tolist() if central is not None else None,
            "residualCoupleWorldNm": residual.tolist(),
            "centerOfPressurePolicy": "central axis nearest CG; residual couple retained, not a surface CoP",
            "panels": loads,
            "boundCirculationM2ps": solver._current_bound_vortex_strengths[panel_offset:panel_offset+wing.num_panels].tolist(),
            "wake": wake,
        }
        panel_offset += wing.num_panels
        wake_offset += count
    return {"step": step, "timestampS": frame.timestamp_s, "unwrappedPhaseRad": frame.phase_rad,
            "numericalDiagnostics": dict(solver.numerical_diagnostics), "missionQualified": False, "wings": wings,
            "forceWorldN": np.sum([w["forceWorldN"] for w in wings.values()], axis=0).tolist(),
            "momentAboutCgWorldNm": np.sum([w["momentAboutCgWorldNm"] for w in wings.values()], axis=0).tolist(),
            "meshesWorldM": {"left": frame.left_world_m.tolist(), "right": frame.right_world_m.tolist()},
            "cgWorldM": frame.cg_world_m, "panelFieldDefinition": normal_load_field(),
            "wakeHistory": "cold-start at initial frame only; continuous per-step shedding thereafter",
            "crossWingInteraction": True, "aerodynamicSolver": "Pinned Ptera 5.1.0 UVLM external inertial meshes",
            "couplingPolicy": "Causal explicit per-step callback before wake shedding; not upstream strong free-flight classes"}


class ModernExternalPteraStreamingSession(original.ModernExternalPteraSession):
    def __init__(self, *, retain_snapshots=False, diagnostics_stride=20, wake_output_stride=None, **kwargs):
        super().__init__(**kwargs)
        if not isinstance(diagnostics_stride, int) or diagnostics_stride < 1:
            raise ValueError("Diagnostic stride must be a positive integer.")
        if wake_output_stride is not None and (not isinstance(wake_output_stride, int) or wake_output_stride < 1):
            raise ValueError("Wake output stride must be a positive integer or None.")
        if not isinstance(retain_snapshots, bool):
            raise ValueError("Snapshot retention must be explicitly boolean.")
        self.retain_snapshots = retain_snapshots
        self.diagnostics_stride = diagnostics_stride
        self.wake_output_stride = wake_output_stride

    def run(self, initial: MeshFrame, next_geometry, on_frame=None):
        if self.used:
            raise RuntimeError("This persistent session has already run; restarting would discard its wake.")
        self.used = True
        problem = original._ExternalProblem(original.build_problem(initial, self.op), self.dt, self.steps, self.wake_limit)
        frames, snapshots = [initial], []
        started = last_step_started = time.perf_counter()

        def after_loads(solver, step):
            nonlocal last_step_started
            include_wake = self.wake_output_stride is not None and step % self.wake_output_stride == 0
            snapshot = _snapshot(solver, frames[step], step, include_wake)
            now = time.perf_counter()
            snapshot.update(elapsedWallS=now-started, elapsedAeroStepWallS=now-last_step_started,
                            snapshotRetainedByAdapter=self.retain_snapshots, wakeOutputStride=self.wake_output_stride)
            if self.retain_snapshots:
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
            problem.items.append(original.build_problem(geometry, self.op))
            last_step_started = time.perf_counter()

        self.solver = _StreamingSolver(problem, after_loads, self.diagnostics_stride)
        self.solver.run(prescribed_wake=self.prescribed, calculate_streamlines=False, show_progress=False)
        return snapshots


def provenance():
    result = original.provenance()
    result.update(recordingAdapter="Explicit streaming diagnostics variant",
                  streamingAdapterSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  recordingPhysicsPolicy="No dimensional load, geometry, native dt, wake truncation or shedding changes")
    return result
