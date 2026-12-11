"""Independent same-time coupling interface to the unchanged frozen wing model.

Geometry, analytic prescribed motion, beam parameters and generalized-load map
are imported from the frozen v4 donor/port. Only the external interval policy is
new: a checkpointed four-quarter trial with linearly interpolated endpoint loads.
No aerodynamic or structural solver is launched by importing this module.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


V4 = Path("D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision")
DONOR = V4 / "01_sources/donor_native"
PORT = V4 / "02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native"
V1_STRUCTURE = V4.parents[2] / "coupling_refinement/v1/structure_component"
for path in (DONOR, DONOR / "experiments/ptera_mujoco", PORT, V1_STRUCTURE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from configuration import FixedWingConfig
from fixed_kinematics import (FixedRigState, state_rotation, moving_material_transform,
                              rig_points_in_world, moving_hinge_motion)
from v5_app import geometry as material_geometry
from v5_app.actuation import L0Command, constrained_l0
from v5_app.frames import wing_point_to_body
from v5_app.structural import ReferenceMembraneAdapter
from v5_app.load_transfer import reduced_mesh_jacobian, transfer_reduced_loads
from guarded_session import GuardedSharpySession


SIDES = ("left", "right")
CLOCK_ATOL_S = 1e-10


def _clock(actual, expected, label):
    if not math.isfinite(float(actual)) or not math.isclose(float(actual), float(expected), rel_tol=0., abs_tol=CLOCK_ATOL_S):
        raise ValueError(label + " clock mismatch: " + repr(actual) + " vs " + repr(expected))


class FixedRigInterface:
    """Reconstruct actual beam-Z geometry and transfer unmodified panel loads."""

    def __init__(self, cfg, resolved=None):
        if isinstance(cfg, dict):
            cfg = FixedWingConfig.from_dict(cfg)
        self.cfg = cfg
        actual = cfg.resolved()
        if resolved is not None and dict(resolved) != actual:
            raise ValueError("Provided resolved configuration differs from frozen config resolution.")
        self.resolved = actual
        if cfg.geometry_branch != "live_effective_beam_z":
            raise ValueError("Iterative coupling interface requires actual beam-Z feedback, not suppressed feedback.")
        if cfg.implementation_branch != "fixed_port":
            raise ValueError("This explicit interface binds the frozen fixed-port kinematics.")
        self.dt = actual["resolved_native_dt_s"]
        self.phase_rate = 2 * math.pi * cfg.frequency_hz
        dat = Path(actual["case_dat"])
        # Identical parser root selection to frozen backend.py lines 121–126.
        material_geometry.FIXTURE_ROOT = dat.parent.parent
        source_case = material_geometry.load_v2_case(dat.parent.name)
        self.case = replace(source_case, flapping_rate_hz=cfg.frequency_hz,
                            flapping_angle_deg=cfg.flap_amplitude_deg,
                            twist_angle_deg=cfg.twist_amplitude_deg, twist_phase_deg=cfg.twist_phase_deg)
        self.reference_chord_m = material_geometry.planform_area(self.case) / self.case.semi_span_m
        self.cg = np.asarray(cfg.rig_origin_to_reference_body_m, dtype=float)
        self.reconstruction = ReferenceMembraneAdapter(cfg.span_panels + 1, cfg.chord_panels + 1)
        self.node_count = 2 * cfg.beam_elements + 1
        self._configuration_identity = hashlib.sha256(json.dumps(actual, sort_keys=True, allow_nan=False).encode()).hexdigest()
        self._jacobian_phase_key = None
        self._jacobians = {}

    def rig_at(self, timestamp):
        if not math.isfinite(float(timestamp)) or float(timestamp) < 0:
            raise ValueError("Finite nonnegative fixed-rig time required.")
        return FixedRigState(float(timestamp), tuple(self.cfg.position_world_m), tuple(self.cfg.quaternion_body_to_world))

    def root_at(self, side, phase):
        if side not in SIDES:
            raise ValueError("Independent left/right side required.")
        value = constrained_l0(self.case, side, L0Command(self.cfg.shared_root_x_mm, self.cfg.shared_root_y_mm),
                               self.case.flapping_angle_deg * math.sin(phase))
        if value.command_scale != 1.:
            raise ValueError("Root command requires clipping; reject instead of changing the request.")
        return value

    def validate_states(self, native_states, timestamp, expected_step=None):
        self.rig_at(timestamp)
        for side in SIDES:
            state = native_states[side]
            _clock(state["timestampS"], timestamp, side + " structural")
            step = state["step"]
            if type(step) is not int:
                raise ValueError("Integer native structural step required.")
            if expected_step is not None and step != expected_step:
                raise ValueError(side + " structural step mismatch.")
            _clock(step * (self.dt / 4), timestamp, side + " native step/time")
            for name in ("nodesAM", "referenceNodesAM"):
                values = np.asarray(state[name], dtype=float)
                if values.shape != (self.node_count, 3) or not np.isfinite(values).all():
                    raise ValueError(side + " " + name + " topology/finite guard failed.")
        if native_states["left"]["step"] != native_states["right"]["step"]:
            raise ValueError("Paired structural steps differ.")

    def moving_frame(self, side, phase, timestamp):
        _clock(float(phase) / self.phase_rate, timestamp, "prescribed phase/time")
        return moving_hinge_motion(self.case, side, phase, self.phase_rate, 0., self.rig_at(timestamp),
                                   self.cg, self.cfg.rig_mount_height_m, self.cfg.gravity_mps2)

    def initialize_request(self, nintervals=None):
        n = self.resolved["num_intervals"] if nintervals is None else nintervals
        if type(n) is not int or n < 1:
            raise ValueError("Positive integer physical interval count required.")
        beam = {"dtS": self.dt / 4, "numSteps": 4 * n, "spanM": self.case.semi_span_m,
                "meanChordM": self.reference_chord_m, "elements": self.cfg.beam_elements,
                "stiffnessScale": self.cfg.stiffness_scale, "thicknessM": self.cfg.effective_beam_thickness_m}
        return {"command": "initialize", **{s: {**beam, "initialFrameMotion": self.moving_frame(s, 0., 0.)} for s in SIDES}}

    def jacobian_at(self, side, phase, node_count=None):
        """Exact phase-local cache; native beam delta is not a map input."""
        count = self.node_count if node_count is None else node_count
        if count != self.node_count:
            raise ValueError("Retained material node topology differs from initialized beam.")
        phase_key = (self._configuration_identity, float(phase))
        if self._jacobian_phase_key != phase_key:
            self._jacobians.clear()
            self._jacobian_phase_key = phase_key
        root = self.root_at(side, phase)
        key = (self._configuration_identity, side, float(phase), count, tuple(root.endpoint_delta_m),
               self.cfg.span_panels + 1, self.cfg.chord_panels + 1,
               self.cfg.membrane_flexibility, self.cfg.rig_mount_height_m)
        if key not in self._jacobians:
            jac = reduced_mesh_jacobian(self.case, side, root, phase, self.cfg.span_panels + 1,
                self.cfg.chord_panels + 1, count, self.cfg.membrane_flexibility, self.cfg.rig_mount_height_m)
            jac.flags.writeable = False
            self._jacobians[key] = jac
        return self._jacobians[key]

    def frame_at(self, timestamp, native_states):
        # Import only when an actual mesh frame is requested; this imports the
        # pinned aerodynamic package but does not execute an aerodynamic solve.
        from modern_external_bridge import MeshFrame
        self.validate_states(native_states, timestamp)
        rig = self.rig_at(timestamp)
        phase = self.phase_rate * timestamp
        values = []
        for side in SIDES:
            native = native_states[side]
            delta = np.asarray(native["nodesAM"])[:, 2] - np.asarray(native["referenceNodesAM"])[:, 2]
            shape = self.reconstruction.solve(self.case, side, self.root_at(side, phase), phase, None,
                beam_delta_z_m=tuple(delta), membrane_flexibility=self.cfg.membrane_flexibility)
            points = [[wing_point_to_body(side, p, self.case.wing_gap_m, self.cfg.rig_mount_height_m, self.case.root_upper_m)
                       for p in row] for row in shape.mesh.points]
            values.append(rig_points_in_world(points, rig, self.cg))
        return MeshFrame(timestamp, phase, *values, cg_world_m=tuple(rig.position_world_m))

    def loads_from_raw(self, raw, native_states, timestamp):
        self.validate_states(native_states, timestamp)
        _clock(raw["timestampS"], timestamp, "raw aerodynamic")
        phase = self.phase_rate * timestamp
        _clock(raw["unwrappedPhaseRad"] / self.phase_rate, timestamp, "raw phase/time")
        rig = self.rig_at(timestamp)
        rotation = state_rotation(rig)
        loads, evidence = {}, {}
        for side in SIDES:
            nodes = np.asarray(native_states[side]["nodesAM"], dtype=float)
            jac = self.jacobian_at(side, phase, len(nodes))
            world_jac = np.einsum("ab,ijbn->ijan", rotation, jac)
            transform = moving_material_transform(self.case, side, phase, rig, self.cg, self.cfg.rig_mount_height_m)
            wing = raw["wings"][side]
            loads[side], proof = transfer_reduced_loads(wing["panels"], raw["meshesWorldM"][side], world_jac,
                                                       nodes, transform, np.asarray(rig.position_world_m))
            # The exact reduced map retains only generalized beam-Z work. All
            # other native signed forces/moments remain visible as reactions.
            panel_wrench = np.zeros(6)
            for panel in wing["panels"]:
                panel_wrench += np.r_[panel["forceWorldN"], panel["momentAboutCgWorldNm"]]
            raw_wrench = np.r_[wing["forceWorldN"], wing["momentAboutCgWorldNm"]]
            if not np.isfinite(np.r_[panel_wrench, raw_wrench, loads[side].ravel()]).all():
                raise ValueError("Native signed load or generalized force contains nonfinite values.")
            reactions = np.r_[proof["prescribedConstraintForceWorldN"], proof["prescribedConstraintMomentWorldNm"]]
            proof.update(rawSignedWingWrenchWorldAboutCg=raw_wrench.tolist(),
                rawSignedPanelSumWrenchWorldAboutCg=panel_wrench.tolist(),
                rawWingMinusPanelSumWrench=(raw_wrench-panel_wrench).tolist(),
                representedSignedWrenchWorldAboutCg=(panel_wrench-reactions).tolist(),
                prescribedConstraintSignedWrenchWorldAboutCg=reactions.tolist(),
                nativeSixSignedLoadsPreserved=True, forceAuthority="unchanged native dimensional panel loads",
                geometryBranch="live_effective_beam_z", nativeConvergenceEstablished=False)
            evidence[side] = proof
        return loads, evidence


class FixedStructuralInterval:
    """Checkpoint once, restore for every actual four-quarter endpoint trial.

    A trial leaves both native beams at its endpoint. A caller accepts one trial
    by retaining it and constructing the next interval. Failed trials invalidate
    this object/session; they cannot be restored and continued silently.
    """

    def __init__(self, interface, session, timestamp, accepted_states, start_loads):
        self.interface, self.session = interface, session
        self.native_step = accepted_states["left"]["step"]
        if type(self.native_step) is not int or self.native_step < 0 or self.native_step % 4:
            raise ValueError("Coupling checkpoint must be at an accepted full aerodynamic interval.")
        # Match the actual SHARPy worker clock: integer native quarter step
        # multiplied once by structural dt. Repeated t+dt representations must
        # not select a different phase/Jacobian for an otherwise identical frame.
        self.timestamp = self.native_step * (interface.dt / 4)
        _clock(timestamp, self.timestamp, "requested accepted interval start")
        interface.validate_states(accepted_states, self.timestamp, self.native_step)
        self.accepted_states = deepcopy(accepted_states)
        self.start_loads = self._loads(start_loads)
        self.failed = False
        self.trial_count = 0
        self.last_trial = None
        try:
            saved = self.session.request({"command": "checkpoint"})
            self._check_start(saved)
        except Exception:
            self._invalidate()
            raise

    def _invalidate(self):
        self.failed = True
        if hasattr(self.session, "failed"):
            self.session.failed = True

    def _loads(self, loads):
        result = {}
        for side in SIDES:
            value = np.array(loads[side], dtype=float, copy=True)
            if value.shape != (self.interface.node_count, 6) or not np.isfinite(value).all():
                raise ValueError("Finite nodal A-frame six-vectors required for " + side)
            result[side] = value
        return result

    def _check_start(self, states):
        self.interface.validate_states(states, self.timestamp, self.native_step)
        # A stale or silently replaced token must not be accepted merely because
        # its clock matches; the geometric state is compared exactly too.
        for side in SIDES:
            for name in ("nodesAM", "referenceNodesAM"):
                if not np.array_equal(np.asarray(states[side][name]), np.asarray(self.accepted_states[side][name])):
                    raise ValueError("Restored " + side + " checkpoint geometry differs from accepted state.")

    def trial(self, end_loads):
        if self.failed or getattr(self.session, "failed", False):
            raise RuntimeError("Failed structural trial cannot be reused.")
        endpoint = self._loads(end_loads)
        self.trial_count += 1
        trial = {"trialIndex": self.trial_count, "intervalStartS": self.timestamp,
                 "intervalEndS": (self.native_step + 4) * (self.interface.dt / 4), "structuralSubsteps": [],
                 "loadPolicy": "Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint; four native h/4 advances",
                 "completed": False, "nativeConvergenceEstablished": False}
        self.last_trial = trial
        try:
            restored = self.session.request({"command": "restore"})
            self._check_start(restored)
            trial["restoredStartNativeStates"] = deepcopy(restored)
            solved = None
            for j in range(1, 5):
                fraction = j / 4
                t = (self.native_step + j) * (self.interface.dt / 4)
                phase = self.interface.phase_rate * t
                loads = {s: (1-fraction)*self.start_loads[s] + fraction*endpoint[s] for s in SIDES}
                payload = {"command": "advance", **{s: {"loadsA": loads[s].tolist(),
                    **self.interface.moving_frame(s, phase, t)} for s in SIDES}}
                quarter = {"index": j, "timestampS": t, "loadFraction": fraction,
                           "request": deepcopy(payload), "completed": False}
                trial["structuralSubsteps"].append(quarter)
                solved = self.session.request(payload)
                quarter["nativeStates"] = deepcopy(solved)
                self.interface.validate_states(solved, t, self.native_step + j)
                for side in SIDES:
                    guard = solved[side].get("structuralGuard")
                    if not guard or not guard.get("nativeStepReturned") or not guard.get("finiteArraysPassed") or guard.get("nativeFailureMarkerObserved"):
                        raise ValueError("Returned structural state lacks successful native-output/finite observation guard.")
                quarter["completed"] = True
            trial["nativeStates"] = deepcopy(solved)
            trial["frame"] = self.interface.frame_at((self.native_step + 4) * (self.interface.dt / 4), solved)
            trial["completed"] = True
            return trial
        except Exception as exc:
            trial["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            self._invalidate()
            raise
