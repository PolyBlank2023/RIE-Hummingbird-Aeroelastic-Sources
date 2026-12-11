"""Declared all-bound finite material-core diagnostic, using native Euler wake.

The same untuned 3% nominal material chord supplies every bound leg's initial
core in native influence, load and convection fields. This changes the native
model assumption; circulation and all signed loads are solved natively with
no external adjustment. Pinned source and frozen results remain unchanged.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import time

import numpy as np

import modern_external_bridge as original
import modern_external_streaming as streaming
import modern_external_objective as objective
from modern_external_bridge import MeshFrame
from modern_external_objective import CORE_REFERENCE_POLICY, build_objective_problem, _reference_chords

BOUND_CORE_POLICY="all-bound-legs-fixed-3pct-material-chord-native-fields-1"
WAKE_CONVECTION_POLICY="unchanged-native-explicit-euler-all-bound-material-core-1"
BOUND_CORE_FRACTION=.03


class _FiniteMaterialCoreSolver(streaming._StreamingSolver):
    def __init__(self,*args,**kwargs):
        self.bound_core_checks={}
        self.last_wake_convection=None
        super().__init__(*args,**kwargs)

    def _collapse_geometry(self):
        super()._collapse_geometry()
        self.bound_core_checks={}
        offset=0
        for airplane in self.current_airplanes:
            for wing in airplane.wings:
                radius=BOUND_CORE_FRACTION*wing.standard_mean_chord
                if not math.isfinite(radius) or radius<=0:
                    raise ValueError("Finite fixed material chord required for all-bound core model.")
                self._current_bound_r_c0s[offset:offset+wing.num_panels,:]=radius
                offset+=wing.num_panels
        if offset!=len(self._current_bound_r_c0s):
            raise ValueError("All-bound material core panel topology differs.")
        self._check_bound_cores("afterNativeCollapseBeforeInfluence")

    def _check_bound_cores(self,context):
        expected=np.empty_like(self._current_bound_r_c0s)
        offset=0
        for airplane in self.current_airplanes:
            for wing in airplane.wings:
                expected[offset:offset+wing.num_panels,:]=BOUND_CORE_FRACTION*wing.standard_mean_chord
                offset+=wing.num_panels
        if expected.shape!=(self.num_panels,4) or offset!=self.num_panels or not np.array_equal(expected,self._current_bound_r_c0s):
            raise RuntimeError("Native field did not receive the declared all-bound finite material cores.")
        self.bound_core_checks[context]={"passed":True,"shape":list(expected.shape),
            "zeroCount":int(np.count_nonzero(self._current_bound_r_c0s==0)),
            "uniqueActualInitialCoreRadiiM":np.unique(self._current_bound_r_c0s).tolist()}

    def _calculate_wing_wing_influences(self):
        self._check_bound_cores("nativeInfluenceAssembly")
        return super()._calculate_wing_wing_influences()

    def _calculate_loads(self):
        self._check_bound_cores("nativeSignedLoadCalculation")
        return super()._calculate_loads()

    def _calculate_induced_velocity(self,*args,**kwargs):
        self._check_bound_cores("nativeBoundWakeFieldEvaluation")
        return super()._calculate_induced_velocity(*args,**kwargs)

    def _calculate_wake_grid_induced_velocities(self,*args,**kwargs):
        self._check_bound_cores("nativeEulerAgedWakeConvection")
        result=super()._calculate_wake_grid_induced_velocities(*args,**kwargs)
        speed=max(float(np.linalg.norm(v,axis=1).max()) for group in result for v in group)
        self.last_wake_convection={"sourceNativeStep":self._current_step,
            "maxStageInducedSpeedMps":speed,"maxNativeEulerConvectionSpeedMps":speed,
            "stageEvaluations":1,"wakeSubsteps":1,"substepDtS":self.delta_time,
            "nativeEulerStages":1,"actualNativeFieldCalls":sum(len(a.wings) for a in self.current_airplanes),
            "nativeContextChecks":dict(self.bound_core_checks),
            "actualBoundInitialCoreArrayM":self._current_bound_r_c0s.tolist(),
            "actualWakeInitialCoreArrayM":self._current_wake_r_c0s.tolist(),
            "boundCorePolicy":BOUND_CORE_POLICY,"boundCoreFraction":BOUND_CORE_FRACTION,
            "coreChangeScope":"All bound legs in native influence, signed-load and convection fields.",
            "nativeConvectionIntegratorChanged":False,
            "nativeWakeCoreAgeSheddingOrTruncationChanged":False,
            "externalCirculationOrForceCorrection":False}
        return result


class ModernExternalPteraFiniteMaterialCoreSession(streaming.ModernExternalPteraStreamingSession):
    def __init__(self,*,reference_chord_m,**kwargs):
        super().__init__(**kwargs)
        self.reference_chord_m=_reference_chords(reference_chord_m)
        if self.prescribed:
            raise ValueError("All-bound finite material-core diagnostic requires native free wake.")

    def run(self,initial:MeshFrame,next_geometry,on_frame=None):
        if self.used:
            raise RuntimeError("Persistent session already run; restart would discard wake history.")
        self.used=True
        problem=original._ExternalProblem(build_objective_problem(initial,self.op,dict(self.reference_chord_m)),
            self.dt,self.steps,self.wake_limit)
        frames,snapshots=[initial],[]
        started=last_step_started=time.perf_counter()

        def after_loads(solver,step):
            nonlocal last_step_started
            include_wake=self.wake_output_stride is not None and step%self.wake_output_stride==0
            snapshot=streaming._snapshot(solver,frames[step],step,include_wake)
            now=time.perf_counter()
            snapshot.update(elapsedWallS=now-started,elapsedAeroStepWallS=now-last_step_started,
                snapshotRetainedByAdapter=self.retain_snapshots,wakeOutputStride=self.wake_output_stride,
                vortexCoreReference={"policy":CORE_REFERENCE_POLICY,"referenceChordM":dict(self.reference_chord_m),
                    "newShedWakeInitialCoreRadiusM":{s:.03*c for s,c in self.reference_chord_m.items()},
                    "rigidGlobalPoseIndependent":True,"referenceChordTunedToHover":False},
                boundCoreModel={"policy":BOUND_CORE_POLICY,"fixedFraction":BOUND_CORE_FRACTION,
                    "engineeringRegularizationAssumption":True,
                    "allFourBoundLegs":True,"nativeInfluenceAndLoadCoreAllocationChanged":True,
                    "frozenUpstreamBoundCoreAllocationPreserved":False,
                    "description":"Finite material core on every bound leg in all native fields; signed loads/circulation solved natively.",
                    "actualBoundInitialCoreArrayM":solver._current_bound_r_c0s.tolist(),
                    "actualWakeInitialCoreArrayM":solver._current_wake_r_c0s.tolist(),
                    "nativeContextChecks":dict(solver.bound_core_checks)},
                wakeConvectionPolicy={"policy":WAKE_CONVECTION_POLICY,"wakeSubsteps":1,
                    "lastAdvance":solver.last_wake_convection})
            if self.retain_snapshots:
                snapshots.append(snapshot)
            if on_frame:
                on_frame(snapshot)
            if step==self.steps-1:
                return
            geometry=next_geometry(snapshot)
            expected=initial.timestamp_s+(step+1)*self.dt
            if not math.isclose(geometry.timestamp_s,expected,rel_tol=0,abs_tol=1e-10):
                raise ValueError("Next geometry must retain the persistent native time step.")
            for side in ("left","right"):
                if getattr(geometry,f"{side}_world_m").shape!=getattr(initial,f"{side}_world_m").shape:
                    raise ValueError("External wing topology changed inside persistent wake history.")
            frames.append(geometry)
            problem.items.append(build_objective_problem(geometry,self.op,dict(self.reference_chord_m)))
            last_step_started=time.perf_counter()

        self.solver=_FiniteMaterialCoreSolver(problem,after_loads,self.diagnostics_stride)
        self.solver.run(prescribed_wake=False,calculate_streamlines=False,show_progress=False)
        return snapshots


ModernExternalPteraStreamingSession=ModernExternalPteraFiniteMaterialCoreSession


def provenance():
    result=objective.provenance()
    result.update(allBoundFiniteCoreAdapterSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        boundCorePolicy=BOUND_CORE_POLICY,boundCoreFraction=BOUND_CORE_FRACTION,
        allFourBoundLegs=True,nativeInfluenceAndLoadCoreAllocationChanged=True,
        frozenUpstreamBoundCoreAllocationPreserved=False,
        boundCoreScope="Every bound leg in native influence assembly, native signed-load fields and unchanged native Euler convection.",
        engineeringRegularizationAssumption=True,coreFractionTunedToLift=False,
        nativeWakeCoreAgeSheddingOrTruncationChanged=False,
        externalCirculationOrForceCorrection=False,
        nativeInfluenceCache="No unsteady influence cache: matrix rebuilt every native step after finite-core collapse hook.",
        physicsRevision="New engineering all-bound finite-core allocation in every native field; not a correction to frozen upstream results.",
        recordingPhysicsPolicy="Changed bound core allocation in newly declared model; native dimensional circulation and signed loads recorded without external adjustment.",
        wakeConvectionPolicy=WAKE_CONVECTION_POLICY,diagnosticOnly=True,stableHoverClaim=False)
    return result
