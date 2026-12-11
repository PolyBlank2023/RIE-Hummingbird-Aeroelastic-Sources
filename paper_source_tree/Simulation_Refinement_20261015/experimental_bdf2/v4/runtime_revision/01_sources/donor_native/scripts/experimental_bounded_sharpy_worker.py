"""Separate pinned-container worker for experimental bounded two-wing rollback.

The production SHARPy worker is unchanged. Its protocol is retained so the
experimental step can checkpoint and replay both native beams atomically from
the caller's perspective. A failed two-wing advance invalidates this worker.
"""

from __future__ import annotations

from collections import deque
from contextlib import redirect_stdout
import json
import sys

import sharpy

from scripts.experimental_bounded_beam_state import ExperimentalBoundedBeamState


def serve():
    beams = {}
    invalidated = False
    for line in sys.stdin:
        try:
            request = json.loads(line)
            with redirect_stdout(sys.stderr):
                command = request["command"]
                if command == "close":
                    break
                if invalidated:
                    raise RuntimeError("Bounded SHARPy worker was invalidated after a prior failed update.")
                try:
                    if command == "initialize":
                        if beams:
                            raise RuntimeError("Structural state already initialized; no silent reset allowed.")
                        beams = {side: ExperimentalBoundedBeamState(request[side])
                                 for side in ("left", "right")}
                        value = {side: beam.snapshot() for side, beam in beams.items()}
                        value["sharpySource"] = sharpy.__file__
                        value["rollbackBackend"] = "bounded-last-step-two-beam"
                    elif command == "advance":
                        if set(beams) != {"left", "right"}:
                            raise RuntimeError("Both beams must be initialized before advancing.")
                        value = {side: beams[side].advance(request[side]["loadsA"],
                            request[side].get("frameVelocityA"),
                            request[side].get("frameAccelerationA"))
                            for side in ("left", "right")}
                    elif command == "snapshot":
                        value = {side: beam.snapshot() for side, beam in beams.items()}
                    elif command == "checkpoint":
                        if set(beams) != {"left", "right"}:
                            raise RuntimeError("Both beams must be initialized before checkpointing.")
                        value = {side: beam.save_checkpoint() for side, beam in beams.items()}
                    elif command == "restore":
                        if set(beams) != {"left", "right"}:
                            raise RuntimeError("Both beams must be initialized before restoring.")
                        value = {side: beam.restore_checkpoint() for side, beam in beams.items()}
                    else:
                        raise ValueError("Unknown experimental structural command.")
                except Exception:
                    if command in ("initialize", "advance", "checkpoint", "restore"):
                        invalidated = True
                    raise
            response = {"ok": True, "result": value}
        except Exception as exc:
            response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        print("V5_SHARPY_JSON " + json.dumps(response, allow_nan=False), flush=True)


if __name__ == "__main__":
    serve()
