"""Long-lived SHARPy beam worker. Executed only in the pinned V5 container.

Stiffness/mass laws are inherited from V2 sharpy_runner._write_sharpy_case,
using SI dimensions (scale=1). This is a beam-supported reduced membrane,
not a membrane shell FE model. Source V2's y_B=y_A was parallel to its span
beam, an invalid triad; V5 explicitly uses y_B=x_A for the +y_A beam.
All loads arrive in each beam's A frame and are rotated into SHARPy's local
follower-force B frame. Native state persists separately on both sides.
"""

from contextlib import redirect_stdout
from copy import deepcopy
import json
import math
import sys
from types import SimpleNamespace

import numpy as np
import sharpy
from sharpy.structure.models.beam import Beam
from sharpy.solvers.nonlineardynamicprescribedstep import NonLinearDynamicPrescribedStep
from sharpy.solvers.beamloader import BeamLoader
from sharpy.utils import algebra, generate_cases


class BeamState:
    def __init__(self, config):
        self.dt = float(config["dtS"])
        self.steps = int(config["numSteps"])
        span = float(config["spanM"])
        chord = float(config["meanChordM"])
        thickness = float(config.get("thicknessM", .001))
        stiffness = float(config.get("stiffnessScale", 5.0))
        if not all(math.isfinite(v) and v > 0 for v in (self.dt, span, chord, thickness, stiffness)):
            raise ValueError("Positive finite structural inputs required.")
        elements = int(config.get("elements", 6))
        if elements < 1 or self.steps < 1:
            raise ValueError("Positive element and step counts required.")
        nodes = np.zeros((2*elements+1, 3))
        nodes[:, 1] = np.linspace(0, span, len(nodes))
        m_per_length = max(1e-5, 1200*thickness*chord)
        inertia_ref = max(m_per_length*chord**2/12, 1e-8)
        ea = 1e8*stiffness*max(chord, 1e-4)
        bend = stiffness*max(chord, 1e-4)*max(span, 1e-4)
        generated = generate_cases.StructuralInformation()
        generated.generate_uniform_beam(nodes, m_per_length, inertia_ref, inertia_ref, inertia_ref,
                                        np.zeros(3), ea, .35*ea, .35*ea,
                                        200*bend, 100*bend, 250*bend,
                                        num_node_elem=3, y_BFoR="x_AFoR")
        generated.boundary_conditions[0] = 1
        generated.boundary_conditions[-1] = -1
        keys = ("coordinates", "connectivities", "num_node_elem", "num_node", "num_elem",
                "stiffness_db", "elem_stiffness", "mass_db", "elem_mass", "frame_of_reference_delta",
                "structural_twist", "boundary_conditions", "beam_number", "body_number", "app_forces")
        beam = Beam()
        beam.ini_mb_dict = {}
        beam_settings = dict(BeamLoader.settings_default)
        beam_settings.update({"orientation": np.array([1., 0., 0., 0.]), "for_pos": np.zeros(3), "unsteady": True})
        beam.generate({key: getattr(generated, key) for key in keys}, beam_settings)
        beam.dyn_dict = {}
        initial_motion = config.get("initialFrameMotion", {})
        for name, key in (("for_vel", "frameVelocityA"), ("for_acc", "frameAccelerationA")):
            value = np.asarray(initial_motion.get(key, np.zeros(6)), dtype=float)
            if value.shape != (6,) or not np.isfinite(value).all():
                raise ValueError("Initial prescribed-frame motion requires finite six-vectors.")
            getattr(beam.ini_info, name)[:] = value
            getattr(beam.timestep_info[0], name)[:] = value
        self.data = SimpleNamespace(structure=beam, ts=0)
        self.solver = NonLinearDynamicPrescribedStep()
        self.solver.initialise(self.data, {"print_info": False, "dt": self.dt, "num_steps": self.steps,
                                           "gravity_on": False, "min_delta": 1e-9, "max_iterations": 150})
        self.reference = beam.ini_info.pos.copy()
        self.applied_a = np.zeros((beam.num_node, 6))
        self.checkpoint = None
        self.mass_per_length = m_per_length
        self.stiffness_diagonal = generated.stiffness_db[0].diagonal().tolist()

    def advance(self, loads_a, for_vel=None, for_acc=None):
        if self.data.ts >= self.steps:
            raise ValueError("Structural session exceeded its declared step count.")
        beam = self.data.structure
        loads = np.array(loads_a, dtype=float)
        if loads.shape != (beam.num_node, 6) or not np.isfinite(loads).all():
            raise ValueError("Each node requires a finite force and moment in the beam A frame.")
        velocity = np.asarray(for_vel if for_vel is not None else np.zeros(6), dtype=float)
        acceleration = np.asarray(for_acc if for_acc is not None else np.zeros(6), dtype=float)
        if velocity.shape != (6,) or acceleration.shape != (6,) or not np.isfinite(np.r_[velocity, acceleration]).all():
            raise ValueError("Prescribed frame velocities/accelerations must be finite six-vectors.")
        self.solver.add_step()
        self.data.ts += 1
        step = beam.timestep_info[-1]
        for n in range(beam.num_node):
            element, local = beam.node_master_elem[n]
            a_from_b = algebra.crv2rotation(step.psi[element, local])
            step.steady_applied_forces[n, :3] = a_from_b.T @ loads[n, :3]
            step.steady_applied_forces[n, 3:] = a_from_b.T @ loads[n, 3:]
        beam.dynamic_input[self.data.ts-1]["for_vel"] = velocity
        beam.dynamic_input[self.data.ts-1]["for_acc"] = acceleration
        self.solver.run(structural_step=step, dt=self.dt)
        self.applied_a = loads
        if not all(np.isfinite(v).all() for v in (step.pos, step.pos_dot, step.psi, step.q, step.dqdt)):
            raise FloatingPointError("SHARPy returned nonfinite structural state.")
        return self.snapshot()

    def snapshot(self):
        step = self.data.structure.timestep_info[-1]
        return {"step": self.data.ts, "timestampS": self.data.ts*self.dt,
                "referenceNodesAM": self.reference.tolist(), "nodesAM": step.pos.tolist(),
                "velocityAMps": step.pos_dot.tolist(), "accelerationAMps2": step.pos_ddot.tolist(),
                "rotationCRV": step.psi.tolist(), "rotationRate": step.psi_dot.tolist(),
                "q": step.q.tolist(), "dqdt": step.dqdt.tolist(),
                "dqddt": step.dqddt.tolist(),
                "frameVelocityA": step.for_vel.tolist(),
                "frameAccelerationA": step.for_acc.tolist(),
                "frameQuaternion": step.quat.tolist(),
                "appliedNodalWrenchA": self.applied_a.tolist(),
                "massPerLengthKgM": self.mass_per_length,
                "stiffnessDiagonal": self.stiffness_diagonal,
                "backend": "SHARPy NonLinearDynamicPrescribedStep", "missionQualified": False,
                "structuralModel": "V2 empirical beam; SI scale=1; y_B=x_A triad correction"}

    def save_checkpoint(self):
        beam = self.data.structure
        self.checkpoint = (self.data.ts, [step.copy() for step in beam.timestep_info],
                           deepcopy(beam.dynamic_input), self.applied_a.copy())
        return self.snapshot()

    def restore_checkpoint(self):
        if self.checkpoint is None:
            raise RuntimeError("No native structural checkpoint exists.")
        index, history, inputs, loads = self.checkpoint
        self.data.ts = index
        self.data.structure.timestep_info = [step.copy() for step in history]
        self.data.structure.dynamic_input = deepcopy(inputs)
        self.applied_a = loads.copy()
        return self.snapshot()


def serve():
    beams = {}
    for line in sys.stdin:
        try:
            request = json.loads(line)
            with redirect_stdout(sys.stderr):
                command = request["command"]
                if command == "initialize":
                    if beams:
                        raise RuntimeError("Structural state already initialized; no silent reset allowed.")
                    beams = {side: BeamState(request[side]) for side in ("left", "right")}
                    value = {side: beam.snapshot() for side, beam in beams.items()}
                    value["sharpySource"] = sharpy.__file__
                elif command == "advance":
                    if not beams:
                        raise RuntimeError("Structural session is not initialized.")
                    value = {side: beam.advance(request[side]["loadsA"], request[side].get("frameVelocityA"),
                                                request[side].get("frameAccelerationA")) for side, beam in beams.items()}
                elif command == "snapshot":
                    value = {side: beam.snapshot() for side, beam in beams.items()}
                elif command == "checkpoint":
                    value = {side: beam.save_checkpoint() for side, beam in beams.items()}
                elif command == "restore":
                    value = {side: beam.restore_checkpoint() for side, beam in beams.items()}
                elif command == "close":
                    break
                else:
                    raise ValueError("Unknown structural command.")
            response = {"ok": True, "result": value}
        except Exception as exc:
            response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        print("V5_SHARPY_JSON " + json.dumps(response, allow_nan=False), flush=True)


if __name__ == "__main__":
    serve()
