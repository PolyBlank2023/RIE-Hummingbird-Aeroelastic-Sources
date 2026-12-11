"""NEW declared constant inertial marker transport with native finite-core loads.

The caller supplies the marker velocity. It is an untuned transport sensitivity
assumption, not environmental wind, calibrated downwash, or weight balance.
Only the native wake-point update sees that vector. Physical ambient velocity,
the interacting circulation solve, signed six-component loads, shedding,
initial wake cores, age, truncation and history retain their native paths.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import time
from types import SimpleNamespace

import numpy as np

import modern_external_finite_material_core as finite
from modern_external_bridge import MeshFrame
from v5_app.frames import WORLD_TO_PTERA_INERTIAL, PTERA_INERTIAL_TO_WORLD

BOUND_CORE_POLICY = finite.BOUND_CORE_POLICY
BOUND_CORE_FRACTION = finite.BOUND_CORE_FRACTION
CORE_REFERENCE_POLICY = finite.CORE_REFERENCE_POLICY
WAKE_CONVECTION_POLICY = "constant-inertial-marker-transport-finite-material-core-1"


def marker_velocity(value):
    result = np.array(value, dtype=float, copy=True)
    if result.shape != (3,) or not np.isfinite(result).all():
        raise ValueError("Explicit finite three-component inertial marker velocity required (m/s).")
    result.flags.writeable = False
    return result


class _FiniteCorePrescribedTransportSolver(finite._FiniteMaterialCoreSolver):
    def __init__(self, *args, wake_marker_velocity_world_mps, **kwargs):
        self.marker_velocity_world = marker_velocity(wake_marker_velocity_world_mps)
        self.marker_velocity_raw = marker_velocity(WORLD_TO_PTERA_INERTIAL.polar(self.marker_velocity_world))
        self._marker_transport_active = False
        super().__init__(*args, **kwargs)

    def _operating_point_at(self, step):
        # Pinned populate-points reads only .vInf; no actual OperatingPoint is
        # replaced or edited. All other paths retain the physical OperatingPoint.
        if self._marker_transport_active:
            if step != self._current_step + 1:
                raise RuntimeError("Transport-only proxy requested outside the successor interval.")
            return SimpleNamespace(vInf_GP1__E=self.marker_velocity_raw)
        return super()._operating_point_at(step)

    def _populate_next_airplanes_wake_vortex_points(self, stackVIndGridWrvp_GP1__E=None):
        if self._current_step >= self.num_steps - 1:
            return
        if self._marker_transport_active:
            raise RuntimeError("Nested marker transport is not supported.")
        if stackVIndGridWrvp_GP1__E is not None:
            raise ValueError("Prescribed marker transport accepts no self-induced velocity input.")
        if np.any(self._convectionOmegasRad_GP1__E() != 0):
            raise ValueError("This isolated adapter requires the external fixed inertial coordinate frame.")
        step, next_step = self._current_step, self._current_step + 1
        next_airplanes = self._get_steady_problem_at(next_step).airplanes
        ambient_ref = self._currentVInf_GP1__E
        ambient_copy = ambient_ref.copy()
        physical_op = self.current_operating_point
        accepted_names = ("_currentVInf_GP1__E", "_current_bound_vortex_strengths",
            "_current_wake_vortex_strengths", "_current_bound_r_c0s", "_current_wake_r_c0s",
            "_current_wake_vortex_ages")
        accepted_arrays = {name: (getattr(self, name), getattr(self, name).copy()) for name in accepted_names}
        prescribed_entry = self._prescribed_wake
        expected, source_grids = [], []
        for ai, airplane in enumerate(self.current_airplanes):
            for wi, wing in enumerate(airplane.wings):
                span = wing.num_spanwise_panels
                base = self._per_wing_panel_offsets[ai][wi] + (wing.num_chordwise_panels-1)*span
                front = np.vstack((self._listStackBlbrvp_GP1_CgP1[next_step][base:base+span],
                                   self._listStackBrbrvp_GP1_CgP1[next_step][base+span-1]))[None]
                if step == 0:
                    # Preserve pinned startup: both rows start at successor TE;
                    # initial Gamma is zero in the cold rigid fixture.
                    grid = np.vstack((front, front + self.marker_velocity_raw*self.delta_time))
                else:
                    source_grids.append((wing, wing.gridWrvp_GP1_CgP1, wing.gridWrvp_GP1_CgP1.copy()))
                    grid = np.vstack((front, wing.gridWrvp_GP1_CgP1+self.marker_velocity_raw*self.delta_time))
                    if self._max_wake_rows is not None:
                        grid = grid[:self._max_wake_rows+1]
                expected.append((wing.name, next_airplanes[ai].wings[wi], grid))
        self.last_wake_convection = {
            "policy": WAKE_CONVECTION_POLICY, "sourceNativeStep": step,
            "intervalStartS": step*self.delta_time, "intervalEndS": next_step*self.delta_time,
            "prescribedMarkerVelocityWorldMps": self.marker_velocity_world.tolist(),
            "physicalAmbientWorldMps": list(PTERA_INERTIAL_TO_WORLD.polar(ambient_copy)),
            "untunedTransportSensitivityAssumption": True,
            "selfInducedMarkerConvection": False, "actualNativeTransportFieldCalls": 0,
            "physicalAmbientBoundaryConditionChanged": False,
            "nativeLoadCalculationChangedByTransportProxy": False,
            "maxMarkerConvectionSpeedMps": float(np.linalg.norm(self.marker_velocity_world)),
            "markerDisplacementWorldM": (self.marker_velocity_world*self.delta_time).tolist(),
            "nativeMarkerGeometryCommitPassed": False, "nativeRingGammaCoreCommitPassed": False,
            "transportContextRestored": False, "physicalAmbientUnchanged": False,
            "acceptedSourceMarkerGridsUnchanged": False, "outerIntervalCompleted": False,
            "acceptedInputRestorationChecks": {}, "unexpectedAcceptedInputMutations": [],
            "nativeWakeCoreAgeSheddingOrTruncationChanged": False,
            "externalCirculationOrForceCorrection": False,
            "boundCorePolicy": BOUND_CORE_POLICY, "boundCoreFraction": BOUND_CORE_FRACTION,
            "startupRowPolicy": "Unchanged pinned successor-TE start; no startup indexing correction.",
        }
        try:
            self._marker_transport_active = True
            self._prescribed_wake = True
            super()._populate_next_airplanes_wake_vortex_points()
        finally:
            self._prescribed_wake = prescribed_entry
            self._marker_transport_active = False
            mutations, restored = [], {}

            def restore_array(key, current, ref, copy, setter):
                if current is not ref or not np.array_equal(ref, copy):
                    mutations.append(key)
                    setter(ref)
                    writable = ref.flags.writeable
                    try:
                        ref.flags.writeable = True
                        ref[...] = copy
                    finally:
                        ref.flags.writeable = writable
                restored[key] = np.array_equal(ref, copy)

            for name, (ref, copy) in accepted_arrays.items():
                restore_array(name, getattr(self, name), ref, copy, lambda value, n=name: setattr(self, n, value))
                restored[name] = restored[name] and getattr(self, name) is ref
            for wing, ref, copy in source_grids:
                key = "sourceMarkerGrid:"+wing.name
                restore_array(key, wing.gridWrvp_GP1_CgP1, ref, copy,
                    lambda value, w=wing: setattr(w, "gridWrvp_GP1_CgP1", value))
                restored[key] = restored[key] and wing.gridWrvp_GP1_CgP1 is ref
            if self.current_operating_point is not physical_op:
                mutations.append("physicalOperatingPoint")
                self.current_operating_point = physical_op
            restored["physicalOperatingPoint"] = self.current_operating_point is physical_op
            self.last_wake_convection.update(transportContextRestored=True,
                physicalAmbientUnchanged="_currentVInf_GP1__E" not in mutations and "physicalOperatingPoint" not in mutations,
                acceptedSourceMarkerGridsUnchanged=not any(k.startswith("sourceMarkerGrid:") for k in mutations),
                acceptedInputRestorationChecks=restored, unexpectedAcceptedInputMutations=mutations)
            if mutations or not all(restored.values()):
                raise RuntimeError("Unexpected accepted input mutation during marker transport; restored and rejected: "+", ".join(mutations))
        if any(not np.array_equal(wing.gridWrvp_GP1_CgP1, grid) for _, wing, grid in expected):
            raise RuntimeError("Actual native marker commit differs from prescribed constant transport.")
        self.last_wake_convection.update(nativeMarkerGeometryCommitPassed=True,
            perWing=[{"name": name, "committedMarkerGridShape": list(grid.shape),
                      "maxMarkerCommitErrorM": 0.} for name, _, grid in expected])

    def _populate_next_airplanes_wake(self):
        super()._populate_next_airplanes_wake()
        if self._current_step >= self.num_steps-1:
            return
        step, nxt = self._current_step, self._current_step+1
        old_rows = min(step, self._max_wake_rows) if self._max_wake_rows else step
        rows = min(nxt, self._max_wake_rows) if self._max_wake_rows else nxt
        gamma_blocks, core_blocks = [], []
        cumulative = 0
        for ai, airplane in enumerate(self.current_airplanes):
            for wi, wing in enumerate(airplane.wings):
                span = wing.num_spanwise_panels
                base = self._per_wing_panel_offsets[ai][wi]+(wing.num_chordwise_panels-1)*span
                gamma_blocks.append(np.r_[self._current_bound_vortex_strengths[base:base+span],
                    self._list_wake_vortex_strengths[step][old_rows*cumulative:old_rows*cumulative+(rows-1)*span]])
                # Pinned history stores ONE initial radius per ring; collapse
                # repeats it over four legs in _current_wake_r_c0s.
                core_blocks.append(np.r_[np.full(span, .03*wing.standard_mean_chord),
                    self._list_wake_r_c0s[step][old_rows*cumulative:old_rows*cumulative+(rows-1)*span]])
                cumulative += span
        if not np.array_equal(self._list_wake_vortex_strengths[nxt], np.concatenate(gamma_blocks)) or not np.array_equal(
                self._list_wake_r_c0s[nxt], np.concatenate(core_blocks)):
            raise RuntimeError("Native shedding Gamma/core inheritance changed.")
        self._check_bound_cores("nativePrescribedMarkerCommit")
        self.last_wake_convection.update(nativeRingGammaCoreCommitPassed=True, outerIntervalCompleted=True,
            actualBoundInitialCoreArrayM=self._current_bound_r_c0s.tolist(),
            actualWakeInitialCoreArrayM=self._current_wake_r_c0s.tolist(),
            committedNextWakeInitialCorePerRingM=self._list_wake_r_c0s[nxt].tolist(),
            nativeContextChecks=dict(self.bound_core_checks))


class ModernExternalPteraFiniteCorePrescribedTransportSession(finite.ModernExternalPteraFiniteMaterialCoreSession):
    def __init__(self, *, wake_marker_velocity_world_mps, **kwargs):
        self.marker_velocity_world = marker_velocity(wake_marker_velocity_world_mps)
        super().__init__(**kwargs)

    def run(self, initial: MeshFrame, next_geometry, on_frame=None):
        if self.used:
            raise RuntimeError("Persistent session already run; restart would discard wake history.")
        self.used = True
        problem = finite.original._ExternalProblem(finite.build_objective_problem(initial, self.op,
            dict(self.reference_chord_m)), self.dt, self.steps, self.wake_limit)
        frames, snapshots = [initial], []
        started = last_step_started = time.perf_counter()

        def after_loads(solver, step):
            nonlocal last_step_started
            snapshot = finite.streaming._snapshot(solver, frames[step], step,
                self.wake_output_stride is not None and step % self.wake_output_stride == 0)
            now = time.perf_counter()
            ambient = list(PTERA_INERTIAL_TO_WORLD.polar(solver._currentVInf_GP1__E))
            snapshot.update(elapsedWallS=now-started, elapsedAeroStepWallS=now-last_step_started,
                snapshotRetainedByAdapter=self.retain_snapshots, wakeOutputStride=self.wake_output_stride,
                vortexCoreReference={"policy": CORE_REFERENCE_POLICY, "referenceChordM": dict(self.reference_chord_m),
                    "newShedWakeInitialCoreRadiusM": {s: .03*c for s, c in self.reference_chord_m.items()},
                    "rigidGlobalPoseIndependent": True, "referenceChordTunedToHover": False},
                boundCoreModel={"policy": BOUND_CORE_POLICY, "fixedFraction": BOUND_CORE_FRACTION,
                    "engineeringRegularizationAssumption": True, "allFourBoundLegs": True,
                    "nativeInfluenceAndLoadCoreAllocationChanged": True,
                    "frozenUpstreamBoundCoreAllocationPreserved": False,
                    "actualBoundInitialCoreArrayM": solver._current_bound_r_c0s.tolist(),
                    "actualWakeInitialCoreArrayM": solver._current_wake_r_c0s.tolist(),
                    "nativeContextChecks": dict(solver.bound_core_checks)},
                wakeConvectionPolicy={"policy": WAKE_CONVECTION_POLICY,
                    "prescribedMarkerVelocityWorldMps": self.marker_velocity_world.tolist(),
                    "physicalAmbientWorldMps": ambient, "untunedTransportSensitivityAssumption": True,
                    "selfInducedMarkerConvection": False, "physicalAmbientBoundaryConditionChanged": False,
                    "nativeLoadCalculationChangedByTransportProxy": False,
                    "nativeWakeCoreAgeSheddingOrTruncationChanged": False,
                    "lastAdvance": solver.last_wake_convection})
            temporal = solver.experimental_temporal_diagnostics()
            force_parts = solver.experimental_native_force_diagnostics()
            if (temporal["step"] != step or force_parts["step"] != step
                    or temporal["pointCacheLastCaptureStep"] != step
                    or temporal["nativeDtS"] != self.dt
                    or not math.isclose(snapshot["timestampS"], initial.timestamp_s + step*self.dt, rel_tol=0, abs_tol=1e-10)):
                raise ValueError("BDF2 actual solver/cache/recording clock mismatch.")
            snapshot.update(experimentalTemporalDiagnostics=temporal,
                            actualNativeForceAssemblyParts=force_parts)
            if self.retain_snapshots:
                snapshots.append(snapshot)
            if on_frame:
                on_frame(snapshot)
            if step == self.steps-1:
                return
            geometry = next_geometry(snapshot)
            if not math.isclose(geometry.timestamp_s, initial.timestamp_s+(step+1)*self.dt, rel_tol=0, abs_tol=1e-10):
                raise ValueError("Next geometry must retain the persistent native time step.")
            if any(getattr(geometry, f"{side}_world_m").shape != getattr(initial, f"{side}_world_m").shape
                   for side in ("left", "right")):
                raise ValueError("External wing topology changed inside persistent wake history.")
            frames.append(geometry)
            problem.items.append(finite.build_objective_problem(geometry, self.op, dict(self.reference_chord_m)))
            last_step_started = time.perf_counter()

        self.solver = _FiniteCorePrescribedTransportSolver(problem, after_loads, self.diagnostics_stride,
            wake_marker_velocity_world_mps=self.marker_velocity_world)
        self.solver.run(prescribed_wake=False, calculate_streamlines=False, show_progress=False)
        return snapshots


ModernExternalPteraStreamingSession = ModernExternalPteraFiniteCorePrescribedTransportSession


def provenance():
    result = finite.provenance()
    result.update(prescribedTransportAdapterSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        wakeConvectionPolicy=WAKE_CONVECTION_POLICY, selfInducedMarkerConvection=False,
        explicitCallerSuppliedConstantInertialMarkerVelocity=True, untunedTransportSensitivityAssumption=True,
        physicalAmbientBoundaryConditionChanged=False, nativeLoadCalculationChangedByTransportProxy=False,
        transportProxyScope="Only native wake-point convection; physical OperatingPoint and current ambient never replaced.",
        constantTransportIntegrator="Exact constant-vector displacement over dt, using unchanged native point addition.",
        boundCoreScope="All four bound legs in native influence and load fields; no induced field is evaluated for marker transport.",
        recordingPhysicsPolicy="New declared finite-core and imposed marker-transport model; native interacting Gamma and signed dimensional loads, no force adjustment.",
        physicsRevision="Untuned constant inertial marker transport assumption, separate from ambient BC and all frozen free-wake results.",
        calibratedDownwash=False, weightBalanceAssumption=False, environmentalWindAssumption=False,
        nativeWakeCoreAgeSheddingOrTruncationChanged=False, externalCirculationOrForceCorrection=False,
        temporalAlgorithmBranch="experimental-causal-bdf2-local-aero-derivatives-runtime-v3",
        unchangedUpstreamNumericalDerivatives=False,
        actualNativeDerivativeAndForcePartRecording=True,
        fullCoupledSecondOrderQualified=False,
        stableHoverClaim=False, nativeResponseQualified=False, diagnosticOnly=True)
    return result
