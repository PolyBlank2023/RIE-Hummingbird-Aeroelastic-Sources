"""External-mesh branch with objective, explicit material reference chords.

The frozen shell-based adapter remains unchanged. Its parametric Wing normal
does not follow externally supplied meshes, so Wing.standard_mean_chord can be
the area projected on a fixed raw/world plane divided by span. Upstream uses
that quantity in the physical initial vortex-core radius, not just coefficients.

This branch binds each wing's nominal planform-area/span chord explicitly and
uses the unchanged upstream r_c0=0.03*c_ref law at every frame. No velocity,
circulation, signed load, wake position, or body state is corrected or clipped.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
import time
from types import MappingProxyType

import numpy as np

import modern_external_bridge as original
import modern_external_streaming as streaming
from modern_external_bridge import MeshFrame

CORE_REFERENCE_POLICY = 'fixed-material-planform-area-over-span-1'


def _reference_chords(values):
    if isinstance(values, dict):
        if set(values) != {'left', 'right'}:
            raise ValueError('Explicit left and right material reference chords required.')
        result = {side: float(values[side]) for side in ('left', 'right')}
    else:
        result = {side: float(values) for side in ('left', 'right')}
    if any(not math.isfinite(v) or v <= 1e-8 for v in result.values()):
        raise ValueError('Material reference chords must be finite positive metres.')
    return MappingProxyType(result)


def build_objective_problem(frame, operating_point, reference_chord_m):
    """Fresh ordinary panels plus an explicit nominal material mean chord.

    Private cached property override is isolated to freshly constructed external
    Wing shells. Their fixed shell normal is never used as a physical core scale.
    Other panel geometry, winding and coordinate construction are unchanged.
    """
    chords = _reference_chords(reference_chord_m)
    problem = original.build_problem(frame, operating_point)
    for wing in problem.airplanes[0].wings:
        # Standard mean chord is the only shell metric that enters this native
        # solver's dimensional vortex-core law. Airplane coefficient dimensions
        # remain bookkeeping-only; normalized coefficients are not exported.
        wing._standard_mean_chord = chords[wing.name]
    return problem


class ModernExternalPteraObjectiveSession(streaming.ModernExternalPteraStreamingSession):
    def __init__(self, *, reference_chord_m, **kwargs):
        super().__init__(**kwargs)
        self.reference_chord_m = _reference_chords(reference_chord_m)

    def run(self, initial: MeshFrame, next_geometry, on_frame=None):
        if self.used:
            raise RuntimeError('Persistent session already run; restart would discard wake history.')
        self.used = True
        problem = original._ExternalProblem(build_objective_problem(initial, self.op,
            dict(self.reference_chord_m)), self.dt, self.steps, self.wake_limit)
        frames, snapshots = [initial], []
        started = last_step_started = time.perf_counter()

        def after_loads(solver, step):
            nonlocal last_step_started
            include_wake = self.wake_output_stride is not None and step % self.wake_output_stride == 0
            snapshot = streaming._snapshot(solver, frames[step], step, include_wake)
            now = time.perf_counter()
            snapshot.update(elapsedWallS=now-started, elapsedAeroStepWallS=now-last_step_started,
                snapshotRetainedByAdapter=self.retain_snapshots, wakeOutputStride=self.wake_output_stride,
                vortexCoreReference={'policy':CORE_REFERENCE_POLICY,
                    'description':'Explicit fixed material planform-area/span mean chord; original upstream 3% law.',
                    'referenceChordM':dict(self.reference_chord_m),
                    'newShedWakeInitialCoreRadiusM':{s:.03*c for s,c in self.reference_chord_m.items()},
                    'rigidGlobalPoseIndependent':True, 'referenceChordTunedToHover':False})
            if self.retain_snapshots:
                snapshots.append(snapshot)
            if on_frame:
                on_frame(snapshot)
            if step == self.steps-1:
                return
            geometry = next_geometry(snapshot)
            expected = initial.timestamp_s+(step+1)*self.dt
            if not math.isclose(geometry.timestamp_s, expected, rel_tol=0, abs_tol=1e-10):
                raise ValueError('Next geometry must retain the persistent native time step.')
            for side in ('left','right'):
                if getattr(geometry,f'{side}_world_m').shape != getattr(initial,f'{side}_world_m').shape:
                    raise ValueError('External wing topology changed inside persistent wake history.')
            frames.append(geometry)
            problem.items.append(build_objective_problem(geometry,self.op,dict(self.reference_chord_m)))
            last_step_started = time.perf_counter()

        self.solver = streaming._StreamingSolver(problem,after_loads,self.diagnostics_stride)
        self.solver.run(prescribed_wake=self.prescribed,calculate_streamlines=False,show_progress=False)
        return snapshots


# A drop-in name for a new runner import; reference_chord_m is still required.
ModernExternalPteraStreamingSession = ModernExternalPteraObjectiveSession


def provenance():
    result = streaming.provenance()
    result.update(objectiveAdapterSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        vortexCoreReferencePolicy=CORE_REFERENCE_POLICY,
        vortexCoreReferenceDescription='Explicit fixed nominal material reference chord per wing; unchanged upstream r_c0=0.03*c_ref.',
        physicsRevision='Corrects shell-axis projected-chord pose dependence. Previous force/wake recordings and calibrations remain bound to the old adapter.',
        referenceChordMustComeFrom='Reference planform area divided by undeformed material span; no world projection, deformed surface area or hover-target fitting.')
    return result
