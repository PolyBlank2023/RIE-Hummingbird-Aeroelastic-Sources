"""Independent diagnostics worker; uses the unchanged frozen native beam law."""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import traceback

import numpy as np
import sharpy

from scripts.experimental_bounded_beam_state import ExperimentalBoundedBeamState
from guard_utils import NativeFlusher, capture_native_fds, json_safe


STATE_ARRAYS = ("pos", "pos_dot", "pos_ddot", "psi", "psi_dot", "psi_ddot",
                "q", "dqdt", "dqddt", "for_pos", "for_vel", "for_acc", "quat",
                "steady_applied_forces", "unsteady_applied_forces", "gravity_forces")


class GuardFailure(RuntimeError):
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


class GuardedBeamState(ExperimentalBoundedBeamState):
    """Adds observation only; all actual integrator settings remain inherited."""

    def __init__(self, config, side, flusher, evidence_directory):
        self.side = side
        self.flusher = flusher
        self.evidence_directory = Path(evidence_directory)
        self.last_guard = None
        super().__init__(config)

    def state_array_screen(self):
        step = self.data.structure.timestep_info[-1]
        arrays = {}
        for name in STATE_ARRAYS:
            value = np.asarray(getattr(step, name), dtype=float)
            finite = np.isfinite(value)
            arrays[name] = {"shape": list(value.shape), "allFinite": bool(finite.all()),
                            "nonfiniteCount": int(value.size - np.count_nonzero(finite)),
                            "maxAbsFinite": float(np.max(np.abs(value[finite]))) if finite.any() else None}
        return {"allFinite": all(a["allFinite"] for a in arrays.values()), "arrays": arrays}

    def snapshot(self):
        value = super().snapshot()
        step = self.data.structure.timestep_info[-1]
        value["rotationAcceleration"] = step.psi_ddot.tolist()
        value["framePosition"] = step.for_pos.tolist()
        value["structuralGuard"] = deepcopy(self.last_guard)
        return value

    def advance(self, loads_a, for_vel=None, for_acc=None):
        before = self.data.ts
        self.last_guard = None
        log = self.evidence_directory / (self.side + "_native_fd_capture.log")
        caught = None
        with capture_native_fds(log, self.flusher) as capture:
            try:
                super().advance(loads_a, for_vel, for_acc)
            except Exception as exc:
                caught = exc
        screen = self.state_array_screen()
        self.last_guard = {"schema": "rie-native-structural-observation-1", "side": self.side,
            "previousNativeStep": before, "returnedNativeStep": self.data.ts,
            "nativeStepReturned": caught is None, "nativeFailureMarkerObserved": bool(capture["failureMarkers"]),
            "nativeConvergenceFlagAvailable": False, "nativeConvergenceEstablished": False,
            "statusMeaning": "Returned, finite and no explicit native failure marker observed; no positive native convergence flag exists in this prescribed-step API.",
            "finiteArraysPassed": screen["allFinite"], "stateArrayScreen": screen,
            "nativeOutputCapture": capture}
        if caught is not None or capture["failureMarkers"] or not screen["allFinite"]:
            evidence = {"guard": self.last_guard, "returnedOrPartialState": self.snapshot(),
                        "caughtException": None if caught is None else type(caught).__name__ + ": " + str(caught)}
            raise GuardFailure("Native structural step rejected by explicit diagnostic or finite-state guard.", json_safe(evidence)) from caught
        return self.snapshot()

    def save_checkpoint(self):
        value = super().save_checkpoint()
        self.guard_checkpoint = deepcopy(self.last_guard)
        return value

    def restore_checkpoint(self):
        super().restore_checkpoint()
        self.last_guard = deepcopy(getattr(self, "guard_checkpoint", None))
        return self.snapshot()


def compare_replay(first, second):
    fields = ("nodesAM", "velocityAMps", "accelerationAMps2", "rotationCRV", "rotationRate",
              "rotationAcceleration", "q", "dqdt", "dqddt", "frameVelocityA", "frameAccelerationA",
              "frameQuaternion", "framePosition", "appliedNodalWrenchA")
    errors = {side: {field: float(np.max(np.abs(np.asarray(first[side][field]) - np.asarray(second[side][field]))))
                     for field in fields} for side in ("left", "right")}
    clocks_equal = all(first[s]["step"] == second[s]["step"] and first[s]["timestampS"] == second[s]["timestampS"]
                       for s in ("left", "right"))
    return {"maximumAbsoluteDifferenceByWingAndField": errors, "clocksEqual": clocks_equal,
            "allObservedArraysExactlyEqual": clocks_equal and all(v == 0. for e in errors.values() for v in e.values()),
            "scope": "One actual replay from the same last-step checkpoint; not a proof for other solver paths."}


def serve():
    beams = {}
    invalidated = False
    directory = Path(os.environ.get("COUPLING_GUARD_EVIDENCE_DIR", "/evidence"))
    directory.mkdir(parents=True, exist_ok=True)
    flusher = NativeFlusher(require_fortran=True)
    command_index = 0
    for line in sys.stdin:
        request = None
        try:
            request = json.loads(line)
            command = request["command"]
            if command == "close":
                break
            if invalidated:
                raise RuntimeError("Guarded structural worker invalidated by prior failed state mutation.")
            command_index += 1
            (directory / "last_request.json").write_text(json.dumps(request, indent=2, allow_nan=False) + "\n")
            if command == "initialize":
                if beams:
                    raise RuntimeError("Already initialized; no silent reset.")
                with capture_native_fds(directory / "initialization_native_fd_capture.log", flusher) as capture:
                    beams = {s: GuardedBeamState(request[s], s, flusher, directory) for s in ("left", "right")}
                if capture["failureMarkers"]:
                    raise GuardFailure("Native initialization failure marker observed.", capture)
                value = {s: beam.snapshot() for s, beam in beams.items()}
                value.update(sharpySource=sharpy.__file__, rollbackBackend="bounded-last-step-two-beam-with-native-output-guard")
            elif command in ("advance", "checkpoint_probe"):
                if set(beams) != {"left", "right"}:
                    raise RuntimeError("Both native beams must be initialized.")
                def advance_pair():
                    return {s: beams[s].advance(request[s]["loadsA"], request[s].get("frameVelocityA"),
                                                request[s].get("frameAccelerationA")) for s in ("left", "right")}
                if command == "advance":
                    value = advance_pair()
                else:
                    before = {s: beams[s].save_checkpoint() for s in ("left", "right")}
                    first = advance_pair()
                    restored = {s: beams[s].restore_checkpoint() for s in ("left", "right")}
                    second = advance_pair()
                    comparison = compare_replay(first, second)
                    final = {s: beams[s].restore_checkpoint() for s in ("left", "right")}
                    value = {"before": before, "first": first, "restored": restored,
                             "second": second, "finalRestored": final, "comparison": comparison,
                             "netPhysicalStepsAccepted": 0}
                    if not comparison["allObservedArraysExactlyEqual"]:
                        raise GuardFailure("Deterministic checkpoint replay differs.", json_safe(value))
            elif command == "snapshot":
                value = {s: beam.snapshot() for s, beam in beams.items()}
            elif command in ("checkpoint", "restore"):
                if set(beams) != {"left", "right"}:
                    raise RuntimeError("Both native beams must be initialized.")
                method = "save_checkpoint" if command == "checkpoint" else "restore_checkpoint"
                value = {s: getattr(beams[s], method)() for s in ("left", "right")}
            else:
                raise ValueError("Unknown guarded worker command.")
            response = {"ok": True, "result": value}
        except Exception as exc:
            if request and request.get("command") in ("initialize", "advance", "checkpoint_probe", "checkpoint", "restore"):
                invalidated = True
            evidence = json_safe(getattr(exc, "evidence", {}))
            response = {"ok": False, "error": type(exc).__name__ + ": " + str(exc),
                        "failureEvidence": evidence, "commandIndex": command_index}
            (directory / ("failure_%06d.json" % command_index)).write_text(json.dumps(response, indent=2, allow_nan=False) + "\n")
            traceback.print_exc(file=sys.stderr)
        print("V5_SHARPY_JSON " + json.dumps(response, allow_nan=False), flush=True)


if __name__ == "__main__":
    serve()
