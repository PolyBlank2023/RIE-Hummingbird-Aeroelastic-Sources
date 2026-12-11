"""Versioned, isolated SHARPy last-step rollback prototype.

This class is deliberately not connected to ``sharpy_worker.serve`` or the
native flight driver. It is valid only for the pinned
``NonLinearDynamicPrescribedStep`` path, whose current call takes its last
structural step, static beam arrays, ``ini_info`` and the current dynamic
input slot. Every future call must overwrite that slot before ``run``.
The class does not checkpoint Ptera, body state, phase or actuator history.
"""

from __future__ import annotations

from v5_app.sharpy_worker import BeamState


SCHEMA = "v5-experimental-bounded-beam-state-1"


class ExperimentalBoundedBeamState(BeamState):
    """Keep one structural step and one restorable last-step token."""

    def __init__(self, config):
        super().__init__(config)
        self.checkpoint = None
        self.data.structure.timestep_info = self.data.structure.timestep_info[-1:]

    def advance(self, loads_a, for_vel=None, for_acc=None):
        result = super().advance(loads_a, for_vel, for_acc)
        self.data.structure.timestep_info = self.data.structure.timestep_info[-1:]
        return result

    def save_checkpoint(self):
        if len(self.data.structure.timestep_info) != 1:
            raise RuntimeError("Bounded structural history has more than its latest step.")
        self.checkpoint = (self.data.ts,
                           self.data.structure.timestep_info[-1].copy(),
                           self.applied_a.copy())
        return self.snapshot()

    def restore_checkpoint(self):
        if self.checkpoint is None:
            raise RuntimeError("No bounded structural checkpoint exists.")
        index, step, loads = self.checkpoint
        self.data.ts = index
        self.data.structure.timestep_info = [step.copy()]
        self.applied_a = loads.copy()
        return self.snapshot()
