"""Versioned fixed-endpoint transaction adapter over the frozen V4 native UVLM.

The authoritative native clock advances once per pending endpoint and never
rewinds. Native influence, loads, motion derivatives, cores and wake kernels
are inherited unchanged. This is experimental infrastructure, not proof of
native equivalence, FSI stability, or physical membrane qualification.

Importing this file does not import/initialize Ptera or launch SHARPy. Native
bindings load only when initialize() is called; their source closure is checked.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys

import numpy as np


SCHEMA = "rineng-monotonic-endpoint-aero-transaction-v2-1"
FROZEN_DONOR = Path("D:/A_paper_revision_RIE/Simulation_Refinement_20261015/"
                    "experimental_bdf2/v4/runtime_revision/01_sources/donor_native")
BOUND_NAMES = tuple("_listStack" + c + "brvp_GP1_CgP1" for c in ("Br", "Fr", "Fl", "Bl"))
WAKE_NAMES = ("_list_wake_vortex_strengths", "_list_wake_r_c0s") + tuple(
    "listStack" + c + "wrvp_GP1_CgP1" for c in ("Br", "Fr", "Fl", "Bl"))
SOURCE_ARRAY_NAMES = ("_currentVInf_GP1__E", "_current_bound_vortex_strengths",
                      "_current_wake_vortex_strengths", "_current_bound_r_c0s",
                      "_current_wake_r_c0s", "_current_wake_vortex_ages")


class TransactionError(RuntimeError):
    pass


def _integer(value, name):
    if type(value) is not int:
        raise TypeError(name + " must be a Python integer.")
    return value


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_digest(value):
    if value is None:
        return "none"
    arr = np.asarray(value)
    if arr.dtype.hasobject:
        raise TransactionError("Object arrays cannot identify native numerical state.")
    h = hashlib.sha256()
    h.update(str(arr.dtype).encode("ascii"))
    h.update(repr(arr.shape).encode("ascii"))
    h.update(np.ascontiguousarray(arr).tobytes())
    return h.hexdigest()


class PendingAdjacentHistory:
    """Three adjacent absolute slots, with replacement of one pending slot only.

    len() is the visible prefix required by the native problem API. The accepted
    prefix is explicit and excludes the pending slot. Old accepted slots can
    never be recreated or replaced. No native lazy-array guard is modified.
    """
    def __init__(self, initial, horizon):
        if _integer(horizon, "horizon") < 2:
            raise ValueError("At least two frames are required.")
        self.horizon = horizon
        self._items = {0: initial}
        self._count = 1
        self.accepted_count = 0
        self.pending_step = 0
        self.maximum_retained = 1
        self.aborted = False

    def __len__(self):
        return self._count

    def __getitem__(self, step):
        _integer(step, "absolute native step")
        if step < 0 or step >= self._count or step not in self._items:
            raise TransactionError("Absent/evicted native slot: " + str(step))
        return self._items[step]

    def __iter__(self):
        if self._count != len(self._items):
            raise TransactionError("Full history iteration after eviction is forbidden.")
        return (self._items[i] for i in range(self._count))

    def begin(self, value):
        if self.aborted or self.pending_step is not None:
            raise TransactionError("No new endpoint while pending or aborted.")
        if self._count != self.accepted_count or self._count >= self.horizon:
            raise TransactionError("Endpoint does not follow the accepted prefix.")
        step = self._count
        self._items = {i: item for i, item in self._items.items() if i >= step-2}
        self._items[step] = value
        self._count += 1
        self.pending_step = step
        self.maximum_retained = max(self.maximum_retained, len(self._items))
        return step

    def replace_pending(self, step, value):
        _integer(step, "pending step")
        if self.aborted or step != self.pending_step or step != self.accepted_count:
            raise TransactionError("Only the current pending endpoint may be replaced.")
        self._items[step] = value

    def commit(self, step):
        if self.aborted or step != self.pending_step or step != self.accepted_count:
            raise TransactionError("Pending endpoint cannot be committed.")
        self.accepted_count += 1
        self.pending_step = None

    def abort(self):
        self.aborted = True

    def diagnostics(self):
        return {"visiblePrefixFrames": self._count,
                "acceptedPrefixFrames": self.accepted_count,
                "pendingStep": self.pending_step, "retainedSteps": sorted(self._items),
                "maximumRetainedSteps": self.maximum_retained, "aborted": self.aborted}


def load_frozen_bindings(donor_root=FROZEN_DONOR):
    """Verify copied source closure before importing the frozen native facade."""
    from types import SimpleNamespace
    root = Path(donor_root).resolve()
    manifest = root / "snapshot_manifest.json"
    snapshot = json.loads(manifest.read_text(encoding="utf-8-sig"))
    for row in snapshot["rows"]:
        path = (root / row["path"]).resolve()
        if not path.is_relative_to(root) or sha(path) != row["sha256"]:
            raise TransactionError("Frozen donor source differs: " + row["path"])
    native = root / "experiments/ptera_mujoco"
    for name, expected in (("v5_app", root / "v5_app"),
                           ("native_bounded_transport_runtime_20261003",
                            native / "native_bounded_transport_runtime_20261003.py")):
        existing = sys.modules.get(name)
        if existing is not None:
            actual = Path(existing.__file__).resolve()
            if (actual.parent != expected if expected.suffix == "" else actual != expected):
                raise TransactionError("Existing module belongs to another donor: " + name)
    sys.path[:0] = [str(root), str(native)]
    sys.dont_write_bytecode = True  # Frozen donor source remains read-only.
    bounded = importlib.import_module("native_bounded_transport_runtime_20261003")
    facade = bounded.load_adapter()  # verifies hashes and all numerical-method identities
    retained = importlib.import_module("modern_external_finite_core_prescribed_transport")
    core_functions = importlib.import_module("pterasoftware._functions")
    return SimpleNamespace(
        facade=facade, retained=retained,
        build_problem=retained.finite.build_objective_problem,
        snapshot=retained.finite.streaming._snapshot,
        solve_loop_thread_limits=core_functions.solve_loop_thread_limits,
        source_binding={"donorRoot": root.as_posix(),
                        "snapshotManifestSha256": sha(manifest),
                        "storageAdapterSha256": sha(native / "native_bounded_transport_runtime_20261003.py"),
                        "nativeNumericalMethodsInherited": dict(facade.numerical_method_identity),
                        "provenance": facade.provenance()})


@dataclass
class AcceptedSeed:
    """Accepted predecessor helper; no mutable numerical trial arrays are sources."""
    helper: object
    source_values: dict
    digest: str
    step: int


def _source_digest(values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


class TransactionalAero:
    def __init__(self, *, reference_chord_m, wake_marker_velocity_world_mps,
                 dt_s, num_steps, max_wake_rows, ambient_world_mps=(0., 0., 0.),
                 rho_kg_m3=1.225, diagnostics_stride=20, include_wake=True,
                 donor_root=FROZEN_DONOR, _bindings_factory=None):
        if (not math.isfinite(dt_s) or dt_s <= 0 or type(num_steps) is not int
                or num_steps < 2 or type(max_wake_rows) is not int or max_wake_rows < 1
                or type(diagnostics_stride) is not int or diagnostics_stride < 1):
            raise ValueError("Explicit positive native clock, horizon, wake and stride required.")
        if set(reference_chord_m) != {"left", "right"}:
            raise ValueError("Independent fixed material reference chords required.")
        self.reference_chord_m = dict(reference_chord_m)
        self.marker = tuple(wake_marker_velocity_world_mps)
        self.dt, self.steps, self.wake_rows = float(dt_s), num_steps, max_wake_rows
        self.ambient, self.rho = tuple(ambient_world_mps), rho_kg_m3
        self.diagnostics_stride, self.include_wake = diagnostics_stride, bool(include_wake)
        self.donor_root = Path(donor_root)
        self._factory = _bindings_factory or load_frozen_bindings
        self.state = "new"
        self.accepted_step = -1
        self.trial_count = self.capture_count = self.gamma_shift_count = 0
        self.last_trial = self.last_accepted = None
        self.solver = self.problem = self.frames = self.bindings = self.seed = None

    def _require(self, state):
        if self.state != state:
            raise TransactionError("Require state " + state + "; actual " + self.state)

    def _validate_frame(self, frame, step):
        expected = self.initial_timestamp + step*self.dt
        if not math.isclose(frame.timestamp_s, expected, rel_tol=0, abs_tol=1e-10):
            raise TransactionError("Trial endpoint timestamp differs from the fixed native clock.")
        for side in ("left", "right"):
            mesh = np.asarray(getattr(frame, side + "_world_m"))
            if mesh.shape != self.topology[side] or not np.isfinite(mesh).all():
                raise TransactionError("Trial topology or finite geometry contract failed.")
        if not math.isfinite(frame.phase_rad) or not np.isfinite(frame.cg_world_m).all():
            raise TransactionError("Trial phase/CG must be finite.")

    def initialize(self, frame):
        """Solve and accept the ordinary native cold-start frame 0 once."""
        self._require("new")
        try:
            self.bindings = self._factory(self.donor_root)
            retained = self.bindings.retained
            session = retained.ModernExternalPteraStreamingSession(
                reference_chord_m=self.reference_chord_m,
                wake_marker_velocity_world_mps=self.marker, dt_s=self.dt,
                num_steps=self.steps, max_wake_rows=self.wake_rows,
                ambient_world_mps=self.ambient, rho_kg_m3=self.rho,
                prescribed_wake=False, diagnostics_stride=self.diagnostics_stride)
            self.op = session.op
            self.initial_timestamp = frame.timestamp_s
            self.topology = {s: np.asarray(getattr(frame, s+"_world_m")).shape
                             for s in ("left", "right")}
            self._validate_frame(frame, 0)
            initial_problem = self.bindings.build_problem(frame, self.op, self.reference_chord_m)
            self.problem = self.bindings.facade.BoundedExternalProblem(
                initial_problem, self.dt, self.steps, self.wake_rows)
            self.problem.items = PendingAdjacentHistory(initial_problem, self.steps)
            self.frames = PendingAdjacentHistory(frame, self.steps)
            self.solver = self.bindings.facade.BoundedNativeSolver(
                self.problem, self._forbidden_streaming_callback, self.diagnostics_stride,
                wake_marker_velocity_world_mps=self.marker)
            self.solver._prescribed_wake = False
            self.solver._force_method = "joukowski"
            self.state = "pending"
            self.evaluate_trial(frame)
            return self.accept()
        except Exception:
            self.abort()
            raise

    @staticmethod
    def _forbidden_streaming_callback(*_):
        raise TransactionError("Streaming run callback must not drive endpoint transactions.")

    def _accepted_sources(self):
        """Digest all resident accepted numerical inputs, not trial outputs."""
        solver, n = self.solver, self.accepted_step
        arrays = {}
        for name, history in solver._bounded_native_arrays.items():
            for step, array in history._items.items():
                # The native lazy owner evicts n-1 on its first n+1 access.
                # Only n corner/wake arrays are inputs to endpoint n+1; the
                # n-1 kinematic points needed by BDF2 live in its separate cache.
                if step == n:
                    arrays[name+":"+str(step)] = array_digest(array)
        points = {str(step): {key: array_digest(value) for key, value in sets.items()}
                  for step, sets in solver._bdf2_point_history.items()}
        geometries = {}
        for step, problem in self.problem.items._items.items():
            if not max(0, n-1) <= step <= n:
                continue
            for ai, airplane in enumerate(problem.airplanes):
                for wi, wing in enumerate(airplane.wings):
                    key = f"{step}:{ai}:{wi}"
                    corners = [[getattr(p, c+"pp_GP1_CgP1")
                                for c in ("Fr", "Fl", "Bl", "Br")]
                               for p in wing.panels.flat]
                    geometries[key] = {"panelCorners": array_digest(corners),
                                       "collocation": array_digest([p.Cpp_GP1_CgP1 for p in wing.panels.flat]),
                                       "wakeGrid": array_digest(wing.gridWrvp_GP1_CgP1),
                                       "referenceChordM": float(wing.standard_mean_chord)}
        return {"step": n, "arrays": arrays, "points": points,
                "captureStep": solver._bdf2_last_capture_step,
                "gamma_n": array_digest(solver._last_bound_vortex_strengths),
                "gamma_n_minus_1": array_digest(solver._second_last_bound_vortex_strengths),
                "acceptedGeometries": geometries,
                "acceptedProblemPrefix": self.problem.items.accepted_count,
                "acceptedMeshPrefix": self.frames.accepted_count}

    def _freeze_seed(self):
        solver = self.solver
        if solver._current_step != self.accepted_step:
            raise TransactionError("Predecessor context is not the accepted native step.")
        if not np.array_equal(solver._current_bound_vortex_strengths,
                              solver._last_bound_vortex_strengths):
            raise TransactionError("Accepted Gamma was not committed exactly once.")
        helper = copy.copy(solver)
        helper.bound_core_checks = copy.deepcopy(solver.bound_core_checks)
        helper.last_wake_convection = copy.deepcopy(solver.last_wake_convection)
        # Helper's current input arrays are detached immutable copies. All shared
        # native histories remain owned by the authoritative monotonic solver.
        for name in SOURCE_ARRAY_NAMES:
            copied = np.array(getattr(solver, name), copy=True)
            copied.flags.writeable = False
            setattr(helper, name, copied)
        for history in solver._bounded_native_arrays.values():
            for step, array in history._items.items():
                if step <= self.accepted_step:
                    array.flags.writeable = False
        for problem in self.problem.items._items.values():
            for airplane in problem.airplanes:
                for wing in airplane.wings:
                    if wing.gridWrvp_GP1_CgP1 is not None:
                        wing.gridWrvp_GP1_CgP1.flags.writeable = False
        values = self._accepted_sources()
        return AcceptedSeed(helper, values, _source_digest(values), self.accepted_step)

    def _assert_source_unchanged(self):
        if self.seed is None:
            return
        actual = self._accepted_sources()
        if actual != self.seed.source_values:
            raise TransactionError("A trial mutated an accepted predecessor input.")
        if self.solver._current_step != self.seed.step+1:
            raise TransactionError("Authoritative aerodynamic clock moved inside a trial.")
        if self.seed.helper._current_step != self.seed.step:
            raise TransactionError("Frozen predecessor wake-builder clock changed.")

    def begin_endpoint(self, frameguess):
        """Install one pending endpoint; this does not solve or accept it."""
        self._require("accepted")
        try:
            target = self.accepted_step+1
            if target >= self.steps:
                raise TransactionError("Declared native horizon is complete.")
            self._validate_frame(frameguess, target)
            self.seed = self._freeze_seed()
            pending = self.bindings.build_problem(frameguess, self.op, self.reference_chord_m)
            a = self.problem.items.begin(pending)
            b = self.frames.begin(frameguess)
            if a != target or b != target:
                raise TransactionError("Pending histories and native target differ.")
            self.solver._current_step = target
            self.state = "pending"
            self.trial_count = 0
            self.last_trial = None
            self._assert_source_unchanged()
            return target
        except Exception:
            self.abort()
            raise

    def evaluate_trial(self, frame):
        """Native aero at one pending endpoint, with frozen accepted history."""
        self._require("pending")
        try:
            target = self.accepted_step+1
            self._validate_frame(frame, target)
            self._assert_source_unchanged()
            problem = self.bindings.build_problem(frame, self.op, self.reference_chord_m)
            self.problem.items.replace_pending(target, problem)
            self.frames.replace_pending(target, frame)
            solver = self.solver
            # This bypasses ONLY the initialized-step set optimization, so every
            # candidate writes its actual current bound geometry with the kernel.
            solver._initialize_panel_vortices_at(target)
            if self.seed is not None:
                # This helper keeps n while all ten history owners stay at n+1.
                # Rebuild from n each time, never from a prior trial's n+1 wake.
                self.seed.helper._populate_next_airplanes_wake()
                solver.last_wake_convection = copy.deepcopy(self.seed.helper.last_wake_convection)
            solver.current_airplanes = problem.airplanes
            solver.current_operating_point = problem.operating_point
            solver._currentVInf_GP1__E = problem.operating_point.vInf_GP1__E
            # These two buffers are diagnostic-only. The frozen instrumented
            # capture rejects repeated step IDs, so discard only trial telemetry.
            solver._bdf2_native_force_parts = None
            solver._bdf2_derivative_uses = {"step": -1, "movement": {}, "gamma": None}
            with self.bindings.solve_loop_thread_limits(solver.num_panels):
                solver._evaluate_step_aerodynamics()
            diag = solver.numerical_diagnostics
            if (diag.get("linearSolveCompleted") is not True
                    or not math.isfinite(diag.get("relativeLinearResidual", float("nan")))
                    or diag["relativeLinearResidual"] > 1e-10):
                raise TransactionError("Native linear solve backward-error guard failed.")
            self._assert_source_unchanged()
            self.trial_count += 1
            raw = self._snapshot(frame, accepted=False)
            self.last_trial = raw
            return raw
        except Exception:
            self.abort()
            raise

    def _snapshot(self, frame, *, accepted, include_wake=None):
        solver, step = self.solver, self.solver._current_step
        export_wake = self.include_wake if include_wake is None else bool(include_wake)
        raw = self.bindings.snapshot(solver, frame, step, export_wake)
        raw["boundCoreModel"] = {
            "actualBoundInitialCoreArrayM": solver._current_bound_r_c0s.tolist(),
            "actualWakeInitialCoreArrayM": solver._current_wake_r_c0s.tolist(),
            "nativeContextChecks": copy.deepcopy(solver.bound_core_checks),
            "source": "unchanged frozen finite-material-core kernel"}
        raw["wakeConvectionPolicy"] = {
            "prescribedMarkerVelocityWorldMps": list(self.marker),
            "physicalAmbientWorldMps": list(self.ambient),
            "lastAdvance": copy.deepcopy(solver.last_wake_convection),
            "acceptedPredecessorRebasedPerTrial": self.seed is not None,
            "source": "unchanged frozen constant-inertial-marker transport kernel"}
        raw["actualNativeForceAssemblyParts"] = solver.experimental_native_force_diagnostics()
        if accepted:
            raw["experimentalTemporalDiagnostics"] = solver.experimental_temporal_diagnostics()
        else:
            uses = solver._bdf2_derivative_uses
            if (uses["step"] != step or set(uses["movement"]) !=
                    {"collocation", "right", "front", "left", "back"} or uses["gamma"] is None):
                raise TransactionError("Incomplete actual derivative diagnostics on trial.")
            raw["trialTemporalDiagnostics"] = {
                "step": step, "pointCacheLastCaptureStep": solver._bdf2_last_capture_step,
                "actualMovementReturnValuesPteraMps": {k: v["values"].tolist()
                                                      for k, v in uses["movement"].items()},
                "actualGammaDerivativeNumeratorM2ps": uses["gamma"]["numerator"].tolist(),
                "gammaDerivativeStencil": uses["gamma"]["stencil"],
                "movementStencils": {k: v["stencil"] for k, v in uses["movement"].items()}}
        raw["endpointTransaction"] = {
            "schema": SCHEMA, "accepted": accepted, "nativeStep": step,
            "trialCount": self.trial_count,
            "acceptedPrefixFramesBeforeCommit": self.accepted_step+1,
            "sourceAcceptedStep": None if self.seed is None else self.seed.step,
            "acceptedSourceDigest": None if self.seed is None else self.seed.digest,
            "couplingConvergenceAssessedHere": False,
            "nativeKernelEquivalenceEstablished": False,
            "authoritativeClockRewound": False}
        return raw

    def accept(self, *, include_wake=None):
        """Accept the most recently solved candidate once; caller owns FSI gate."""
        self._require("pending")
        if self.last_trial is None:
            raise TransactionError("Cannot accept an endpoint without a successful native trial.")
        try:
            self._assert_source_unchanged()
            solver, step = self.solver, self.solver._current_step
            if solver._bdf2_last_capture_step != step-1:
                raise TransactionError("Accepted point history already captured or skipped.")
            solver._capture_bdf2_current_points()
            raw = self._snapshot(self.frames[step], accepted=True, include_wake=include_wake)
            # Capture output with the same pre-shift semantics as frozen V4.
            solver._second_last_bound_vortex_strengths = solver._last_bound_vortex_strengths.copy()
            solver._last_bound_vortex_strengths = solver._current_bound_vortex_strengths.copy()
            self.problem.items.commit(step)
            self.frames.commit(step)
            self.capture_count += 1
            self.gamma_shift_count += 1
            self.accepted_step = step
            self.state = "accepted"
            self.seed = None
            self.last_accepted = raw
            return raw
        except Exception:
            self.abort()
            raise

    def abort(self):
        """Terminal abort. Retain failed pending data; no rewind or silent reuse."""
        self.state = "aborted"
        for history in (self.frames, None if self.problem is None else self.problem.items):
            if history is not None:
                history.abort()

    def diagnostics(self):
        return {"schema": SCHEMA, "state": self.state,
                "acceptedStep": self.accepted_step,
                "authoritativeNativeStep": None if self.solver is None else self.solver._current_step,
                "acceptedPointCaptureCount": self.capture_count,
                "acceptedGammaShiftCount": self.gamma_shift_count,
                "pendingTrialCount": self.trial_count,
                "problemHistory": None if self.problem is None else self.problem.items.diagnostics(),
                "meshHistory": None if self.frames is None else self.frames.diagnostics(),
                "nativeStorage": None if self.solver is None else self.solver.storage_diagnostics(),
                "sourceBinding": None if self.bindings is None else self.bindings.source_binding,
                "nativeEquivalenceEstablished": False, "nativeFSIStabilityEstablished": False}
