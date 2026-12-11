"""Prospective elastic-rate-only motion adapter over frozen V3 transactions.

Importing this module initializes no native engine. Ordinary panel geometry,
the negative apparent-velocity convention, Gamma differentiation, all native
force/influence/core/wake kernels and the monotonic transaction owner remain
the frozen implementation. Only an instance's movement-velocity return is
changed, from -D(X) to -D(X) + D(e) - e_dot, after frame/panel mapping.

The supplied WORLD e and e_dot are not whole-mesh velocities: they are the
elastic contribution and its actual rate in the prescribed moving frame.
Native cold-start motion remains zero. No accuracy/stability qualification is
implied by this experimental adapter or its source-level tests.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import MappingProxyType, MethodType, SimpleNamespace

import numpy as np


HERE = Path(__file__).resolve().parent
FROZEN_TRANSACTION = HERE.parent / "v3/transactional_aero/transactional_aero.py"
FROZEN_TRANSACTION_SHA256 = "23ed33b329008299d254d7ce14b0eea10c5e5d06558f983615e4433ad94a04fd"
FROZEN_DONOR = HERE.parent.parent / "experimental_bdf2/v4/runtime_revision/01_sources/donor_native"
GEOMETRY_SOURCE_SHA256 = {
    "v5_app/frames.py": "46f924a515cd72c508b4445957273e1afd79226af0c407c3e53073a7c986b914",
    "experiments/ptera_mujoco/modern_external_bridge.py": "66f48d91bf85c00acc95c1d9ce9fa3e816ef59a0cdca8a2599410f4003c63ead",
    "experiments/ptera_mujoco/upstream/pterasoftware/_panel.py": "2b24dbf042f6b3336db88db1c0dde804495a954c86c39338c3fd0f9674432731",
    "experiments/ptera_mujoco/upstream/pterasoftware/_functions.py": "1154ff2a1e5bbd9c83848ab436d8f7f37f0f1b35325e3574372914b259bcedf3",
    "experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py": "aae76507a325b0b2aee7a3aa1c428e8943c8718e33331dfc200a62db4444ed64",
}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if _sha(FROZEN_TRANSACTION) != FROZEN_TRANSACTION_SHA256:
    raise RuntimeError("Frozen V3 transaction source differs from the candidate binding.")
_MODULE = "_rineng_elastic_velocity_frozen_v3_transaction"
if _MODULE not in sys.modules:
    _spec = importlib.util.spec_from_file_location(_MODULE, FROZEN_TRANSACTION)
    _base = importlib.util.module_from_spec(_spec)
    sys.modules[_MODULE] = _base
    _spec.loader.exec_module(_base)
else:
    _base = sys.modules[_MODULE]
    if Path(_base.__file__).resolve() != FROZEN_TRANSACTION.resolve():
        raise RuntimeError("An unrelated module occupies the frozen transaction binding.")

TransactionalAero = _base.TransactionalAero
TransactionError = _base.TransactionError
array_digest = _base.array_digest
SIDES = ("left", "right")
POINT_ATTRIBUTES = MappingProxyType({
    "collocation": "stackCpp_GP1_CgP1", "right": "stackCblvpr_GP1_CgP1",
    "front": "stackCblvpf_GP1_CgP1", "left": "stackCblvpl_GP1_CgP1",
    "back": "stackCblvpb_GP1_CgP1",
})
SCHEMA = "native-elastic-velocity-motion-v1"
POLICY = "original negative native apparent velocity + native-stencil D(elastic point) - actual elastic point rate"


def immutable_array(value):
    """Detached bytes-backed arrays cannot be made writable by a later trial."""
    a = np.asarray(value, dtype=float)
    if not np.isfinite(a).all():
        raise TransactionError("Elastic motion contains a nonfinite value.")
    return np.frombuffer(a.tobytes(order="C"), dtype=float).reshape(a.shape)


def validate_source_binding():
    for relative, expected in GEOMETRY_SOURCE_SHA256.items():
        if _sha(FROZEN_DONOR / relative) != expected:
            raise TransactionError("Frozen elastic point-mapping source differs: " + relative)
    return {"transactionSource": FROZEN_TRANSACTION.as_posix(),
            "transactionSourceSha256": FROZEN_TRANSACTION_SHA256,
            "pointMappingSources": dict(GEOMETRY_SOURCE_SHA256)}


def _raw_grid(world, side):
    # Exact WORLD_TO_PTERA_INERTIAL polar reflection from frames.py. The
    # left-wing reversal is indexing only, matching modern_external_bridge.
    raw = world * np.array((-1., 1., 1.))
    return raw[::-1] if side == "left" else raw


def point_sets_from_elastic(vertex_world, previous_world=None):
    """Linear elastic contribution at the five actual native panel point sets.

    Inputs have both wings in (span, chord, xyz) material vertex order. Output
    follows left/right, then panels.flat (chord outer, span inner), in Ptera GP1.
    For a moving TE back vertex use .75 e_n + .25 e_(n-1); native frame 0 has
    no preceding geometry and therefore uses e_0. Apply this same map to rates.
    The ambient TE extrusion is independent of elasticity and is absent here.
    """
    if set(vertex_world) != set(SIDES) or (previous_world is not None and set(previous_world) != set(SIDES)):
        raise TransactionError("Elastic vertex mapping requires both physical wings.")
    collected = {key: [] for key in POINT_ATTRIBUTES}
    for side in SIDES:
        current = np.asarray(vertex_world[side], dtype=float)
        if (current.ndim != 3 or current.shape[2] != 3 or min(current.shape[:2]) < 2
                or not np.isfinite(current).all()):
            raise TransactionError("Invalid elastic vertex topology.")
        raw = _raw_grid(current, side)
        previous = None
        if previous_world is not None:
            p = np.asarray(previous_world[side], dtype=float)
            if p.shape != current.shape or not np.isfinite(p).all():
                raise TransactionError("Previous elastic vertex topology differs.")
            previous = _raw_grid(p, side)
        # Arrays begin in (span panels, chord panels, 3). Transpose before
        # flattening to preserve the exact native panels.flat correspondence.
        fl, fr = raw[:-1, :-1], raw[1:, :-1]
        bl, br = raw[:-1, 1:], raw[1:, 1:]
        front_l, front_r = .75*fl + .25*bl, .75*fr + .25*br
        back_l, back_r = np.empty_like(front_l), np.empty_like(front_r)
        back_l[:, :-1] = front_l[:, 1:]
        back_r[:, :-1] = front_r[:, 1:]
        if previous is None:
            back_l[:, -1], back_r[:, -1] = bl[:, -1], br[:, -1]
        else:
            back_l[:, -1] = .75*bl[:, -1] + .25*previous[:-1, -1]
            back_r[:, -1] = .75*br[:, -1] + .25*previous[1:, -1]
        mapped = {"collocation": .125*fl + .125*fr + .375*bl + .375*br,
                  "right": .5*(back_r+front_r), "front": .5*(front_r+front_l),
                  "left": .5*(front_l+back_l), "back": .5*(back_l+back_r)}
        for key, values in mapped.items():
            collected[key].append(values.transpose(1, 0, 2).reshape(-1, 3))
    return MappingProxyType({key: immutable_array(np.concatenate(values))
                             for key, values in collected.items()})


@dataclass(frozen=True)
class ElasticMotion:
    step: int
    timestamp_s: float
    mesh: object
    rate: object
    points: object
    point_rates: object

    def digest(self):
        return {"step": self.step, "timestampS": self.timestamp_s,
                "vertexElasticWorldM": {s: array_digest(self.mesh[s]) for s in SIDES},
                "vertexElasticRateWorldMps": {s: array_digest(self.rate[s]) for s in SIDES},
                "nativePointElasticM": {s: array_digest(self.points[s]) for s in POINT_ATTRIBUTES},
                "nativePointElasticRateMps": {s: array_digest(self.point_rates[s]) for s in POINT_ATTRIBUTES}}


class ElasticTransactionalAero(TransactionalAero):
    """Same lifecycle as frozen TransactionalAero; no internal acceptance gate."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.elastic_source_binding = validate_source_binding()
        self._elastic_accepted = {}
        self._elastic_pending = None
        self._elastic_maximum_retained = 0
        self._elastic_commit_count = 0
        self._elastic_original_movement = None
        self._elastic_trial_point_evidence = {}

    def _validate_frame(self, frame, step):
        super()._validate_frame(frame, step)
        for name in ("elastic_mesh_world_m", "elastic_rate_world_mps"):
            values = getattr(frame, name, None)
            if values is None or set(values) != set(SIDES):
                raise TransactionError("Frame must supply both wings in " + name)
            for side in SIDES:
                a = np.asarray(values[side])
                if a.shape != self.topology[side] or not np.isfinite(a).all():
                    raise TransactionError("Elastic frame topology/finite contract failed: " + name)

    def _prepare_motion(self, frame):
        step = self.accepted_step + 1
        self._validate_frame(frame, step)
        mesh = MappingProxyType({s: immutable_array(frame.elastic_mesh_world_m[s]) for s in SIDES})
        rate = MappingProxyType({s: immutable_array(frame.elastic_rate_world_mps[s]) for s in SIDES})
        previous = self._elastic_accepted.get(step-1)
        if step and previous is None:
            raise TransactionError("Required accepted elastic predecessor is missing.")
        self._elastic_pending = ElasticMotion(
            step, float(frame.timestamp_s), mesh, rate,
            point_sets_from_elastic(mesh, None if previous is None else previous.mesh),
            point_sets_from_elastic(rate, None if previous is None else previous.rate))
        self._elastic_trial_point_evidence = {}

    def _install_instance_movement(self):
        if self._elastic_original_movement is not None:
            return
        original = self.solver._calculate_current_movement_velocities
        self._elastic_original_movement = original
        owner = self

        def elastic_movement(native, current, last, older=None):
            if native is not owner.solver:
                raise TransactionError("Elastic velocity override belongs only to its authoritative solver instance.")
            result = original(current, last, older)
            return owner._replace_elastic_velocity(current, result)

        self.solver._calculate_current_movement_velocities = MethodType(elastic_movement, self.solver)

    def _replace_elastic_velocity(self, current, original_result):
        solver, step = self.solver, self.solver._current_step
        names = [name for name, attr in POINT_ATTRIBUTES.items() if getattr(solver, attr) is current]
        if len(names) != 1:
            raise TransactionError("Elastic correction requires one actual native point-set identity.")
        name = names[0]
        motion = self._elastic_pending
        if motion is None or motion.step != step:
            raise TransactionError("Native and pending elastic clocks differ.")
        if motion.points[name].shape != current.shape:
            raise TransactionError("Native and mapped elastic point counts differ.")
        entries = [motion]
        if step:
            entries.append(self._elastic_accepted[step-1])
        if step >= 2:
            entries.append(self._elastic_accepted[step-2])
        zero = (all(not np.any(m.points[name]) for m in entries)
                and not np.any(motion.point_rates[name]))
        evidence = {"nativeStep": step, "originalStencil": ("zero-start" if step == 0 else
                    "backward1-starter" if step == 1 else "causal-BDF2"),
                    "elasticDisplacementStateIndices": [m.step for m in entries],
                    "allRelevantElasticPointsAndCurrentRateExactlyZero": zero,
                    "originalReturnSha256": array_digest(original_result),
                    "nativePointElasticSha256": array_digest(motion.points[name]),
                    "nativePointElasticRateSha256": array_digest(motion.point_rates[name])}
        if step == 0 or zero:
            # No +0/-0 arithmetic: the exact original object is returned.
            evidence.update({"changed": False, "returnedOriginalArrayObject": True,
                             "reason": "native zero-start" if step == 0 else "exact zero elasticity",
                             "actualReturnSha256": array_digest(original_result)})
            self._elastic_trial_point_evidence[name] = evidence
            return original_result
        if step == 1:
            derivative = (entries[0].points[name] - entries[1].points[name]) / self.dt
        else:
            derivative = (3.*entries[0].points[name] - 4.*entries[1].points[name]
                          + entries[2].points[name]) / (2.*self.dt)
        result = original_result + derivative - motion.point_rates[name]
        if not np.isfinite(result).all():
            raise TransactionError("Nonfinite elastic movement correction.")
        evidence.update({"changed": True, "returnedOriginalArrayObject": False,
                         "elasticFiniteDifferenceSha256": array_digest(derivative),
                         "actualReturnSha256": array_digest(result)})
        self._elastic_trial_point_evidence[name] = evidence
        # This is the frozen actual-return recorder, after replacing the return
        # value. Its gamma recorder, numerator, caches and force assembly stay intact.
        return solver._record_bdf2_movement_return(current, result,
            evidence["originalStencil"] + "+replace-elastic-FD-with-actual-rate")

    def evaluate_trial(self, frame):
        self._require("pending")
        try:
            self._prepare_motion(frame)
            self._install_instance_movement()
            return super().evaluate_trial(frame)
        except Exception:
            self.abort()
            raise

    def _accepted_sources(self):
        sources = super()._accepted_sources()
        sources["acceptedElasticMotion"] = {str(i): m.digest() for i, m in self._elastic_accepted.items()}
        sources["elasticCommitCount"] = self._elastic_commit_count
        return sources

    def _snapshot(self, frame, *, accepted, include_wake=None):
        raw = super()._snapshot(frame, accepted=accepted, include_wake=include_wake)
        motion = self._elastic_pending
        if (motion is None or motion.step != self.solver._current_step or
                set(self._elastic_trial_point_evidence) != set(POINT_ATTRIBUTES)):
            raise TransactionError("Incomplete actual elastic movement return evidence.")
        raw["elasticVelocityEvidence"] = {
            "schema": SCHEMA, "nativeStep": motion.step, "timestampS": motion.timestamp_s,
            "policy": POLICY, "nativeApparentVelocitySign": "opposite geometric motion",
            "nativeGammaDerivativeChanged": False, "nativeGeometryChangedHere": False,
            "nativeInfluenceForceWakeKernelsChanged": False,
            "nativeZeroStartPreserved": True,
            "TEBackVertexElasticMap": ".75 current + .25 accepted previous; frame 0 current only",
            "pointPanelOrder": "left/right then chordwise/spanwise panels.flat, exact frozen bridge reflection/indexing",
            "inputElasticMeshWorldM": {s: motion.mesh[s].tolist() for s in SIDES},
            "inputElasticRateWorldMps": {s: motion.rate[s].tolist() for s in SIDES},
            "inputMotionDigests": motion.digest(),
            "acceptedMotionSourceDigestsBeforeCommit": {str(i): m.digest() for i, m in self._elastic_accepted.items()},
            "actualPerPointReturn": dict(self._elastic_trial_point_evidence),
            "sourceBinding": self.elastic_source_binding,
            "nativeAccuracyQualified": False, "coupledStabilityQualified": False}
        if accepted:
            temporal = raw["experimentalTemporalDiagnostics"]
            temporal["baseNativeMovementVelocityStencil"] = temporal.get("movementVelocityStencil")
            temporal["movementVelocityStencil"] = ("native-zero-start-or-exact-zero-elasticity" if
                all(not v["changed"] for v in self._elastic_trial_point_evidence.values()) else
                "native prescribed finite difference with elastic part replaced by actual rate")
            temporal["movementStencils"] = {name: item["stencil"]
                for name, item in self.solver._bdf2_derivative_uses["movement"].items()}
        return raw

    @staticmethod
    def _replay_payload(raw):
        """Actual native output fields only; no trial counter or log timing."""
        required = ("wings", "forceWorldN", "momentAboutCgWorldNm",
                    "actualNativeForceAssemblyParts", "trialTemporalDiagnostics")
        if any(name not in raw for name in required):
            raise TransactionError("Pending replay requires all actual native wing/wrench/derivative fields.")
        if set(raw["wings"]) != set(SIDES):
            raise TransactionError("Pending replay requires both native wing outputs.")
        for side in SIDES:
            if any(name not in raw["wings"][side] for name in
                   ("forceWorldN", "momentAboutCgWorldNm", "boundCirculationM2ps")):
                raise TransactionError("Missing native per-wing load or circulation in replay.")
        temporal = raw["trialTemporalDiagnostics"]
        return {name: raw[name] for name in required if name != "trialTemporalDiagnostics"} | {
            "trialTemporalDiagnostics": {name: temporal[name] for name in (
                "actualMovementReturnValuesPteraMps", "actualGammaDerivativeNumeratorM2ps",
                "gammaDerivativeStencil", "movementStencils")}}

    @staticmethod
    def _json_digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
            allow_nan=False).encode("utf-8")).hexdigest()

    def pending_replay_proof(self, frame):
        """Re-evaluate A/B/A before accept; B changes rates only and is discarded.

        Failure is terminal if the underlying evaluation aborts. This helper
        never calls accept or rewinds the solver and never tries restoration
        after an invalidated native transaction. The final successful trial is
        A again. All proof fields are JSON-safe; exact arrays remain in their
        native snapshots and are identified here by hashes.
        """
        self._require("pending")
        step = self.accepted_step + 1
        proof = {"schema": "native-elastic-rate-only-pending-A-B-A-v1",
                 "nativeStep": step, "passed": False, "completed": False,
                 "acceptCalledHere": False, "authoritativeClockRewound": False,
                 "perturbationWorldMps": [1.e-4, -2.e-4, 3.e-4],
                 "qualification": "Transaction repeatability only; no accuracy/stability claim."}
        try:
            if step < 1 or self.last_trial is None:
                raise TransactionError("A/B/A requires a solved non-cold-start pending endpoint.")
            before = self._accepted_sources()
            original = self._replay_payload(self.last_trial)
            proof["acceptedSourcesBeforeSha256"] = self._json_digest(before)
            proof["originalFinalTrialPayloadSha256"] = self._json_digest(original)
            first = self.evaluate_trial(frame)
            first_payload = self._replay_payload(first)
            changed_rates = MappingProxyType({s: immutable_array(
                np.asarray(frame.elastic_rate_world_mps[s]) + np.array(proof["perturbationWorldMps"]))
                for s in SIDES})
            perturbed = SimpleNamespace(
                timestamp_s=frame.timestamp_s, phase_rad=frame.phase_rad,
                left_world_m=frame.left_world_m, right_world_m=frame.right_world_m,
                cg_world_m=frame.cg_world_m,
                elastic_mesh_world_m=frame.elastic_mesh_world_m,
                elastic_rate_world_mps=changed_rates)
            middle = self.evaluate_trial(perturbed)
            middle_payload = self._replay_payload(middle)
            last = self.evaluate_trial(frame)
            last_payload = self._replay_payload(last)
            after = self._accepted_sources()
            a0, a1, b, a2 = [self._json_digest(v) for v in
                             (original, first_payload, middle_payload, last_payload)]
            points_first = first_payload["trialTemporalDiagnostics"]["actualMovementReturnValuesPteraMps"]
            points_middle = middle_payload["trialTemporalDiagnostics"]["actualMovementReturnValuesPteraMps"]
            points_last = last_payload["trialTemporalDiagnostics"]["actualMovementReturnValuesPteraMps"]
            per_point = {key: {"A1equalsA2": points_first[key] == points_last[key],
                               "BdiffersFromA": points_first[key] != points_middle[key]}
                         for key in POINT_ATTRIBUTES}
            proof.update({"completed": True, "originalEqualsFirstA": a0 == a1,
                "A1equalsA2AllNativeWingsLoadsCirculationAndDerivatives": a1 == a2,
                "originalEqualsFinalA": a0 == a2,
                "BdiffersFromA": b != a1, "perPointActualReturnedVelocity": per_point,
                "firstAPayloadSha256": a1, "BPayloadSha256": b, "finalAPayloadSha256": a2,
                "BInputElasticMotionDigests": middle["elasticVelocityEvidence"]["inputMotionDigests"],
                "AInputElasticMotionDigests": last["elasticVelocityEvidence"]["inputMotionDigests"],
                "acceptedSourcesAfterSha256": self._json_digest(after),
                "acceptedSourcesUnchanged": before == after,
                "acceptedMotionCommitCount": self._elastic_commit_count,
                "actualNativeStepAfter": self.solver._current_step})
            proof["passed"] = (a0 == a1 == a2 and b != a1 and before == after
                and all(v["A1equalsA2"] and v["BdiffersFromA"] for v in per_point.values())
                and self.solver._current_step == step and self.state == "pending")
        except Exception as exc:
            proof["failure"] = {"type": type(exc).__name__, "message": str(exc)}
            proof["stateAfterFailure"] = self.state
        return proof

    def accept(self, *, include_wake=None):
        motion = self._elastic_pending
        if motion is None or motion.step != self.accepted_step + 1:
            raise TransactionError("No matching solved elastic motion to commit.")
        raw = super().accept(include_wake=include_wake)
        self._elastic_accepted[motion.step] = motion
        self._elastic_accepted = {i: m for i, m in self._elastic_accepted.items() if i >= motion.step-3}
        self._elastic_commit_count += 1
        self._elastic_maximum_retained = max(self._elastic_maximum_retained, len(self._elastic_accepted))
        self._elastic_pending = None
        return raw

    def diagnostics(self):
        result = super().diagnostics()
        result["elasticVelocityAdapter"] = {
            "schema": SCHEMA, "policy": POLICY, "acceptedMotionCommitCount": self._elastic_commit_count,
            "acceptedMotionSteps": sorted(self._elastic_accepted),
            "maximumRetainedAcceptedMotions": self._elastic_maximum_retained,
            "pendingMotionStep": None if self._elastic_pending is None else self._elastic_pending.step,
            "acceptedMotionDigests": {str(i): m.digest() for i, m in self._elastic_accepted.items()},
            "instanceOnlyMovementOverride": self._elastic_original_movement is not None,
            "sourceBinding": self.elastic_source_binding,
            "nativeGammaDerivativeChanged": False,
            "nativeAccuracyQualified": False, "coupledStabilityQualified": False}
        return result
