"""Diagnostics only: native-output capture and structural state screening.

No numerical equation, load, timestep, material, damping or solver tolerance is
changed here. A returned step with no observed native error is not advertised
as a positive native convergence certificate.
"""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
import ctypes.util
import math
import os
from pathlib import Path
import re
import sys


_NONCONVERGENCE = re.compile(r"(?:solver|solution|static\s+equations)\s+did\s+not\s+converge", re.I)
_LINEAR_FAILURE = re.compile(r"\binfo\s+in\s+(DGESV|DGBSV|DGETRF|DGETRS|DSYSV)\s*=\s*([+-]?\d+)", re.I)


def native_failure_markers(text):
    """Return observed explicit native failures; an INFO=0 message is valid."""
    hits = [{"kind": "nonconvergence", "text": m.group(0)} for m in _NONCONVERGENCE.finditer(text)]
    hits.extend({"kind": "linear_solver_info", "solver": m.group(1).upper(),
                 "info": int(m.group(2)), "text": m.group(0)}
                for m in _LINEAR_FAILURE.finditer(text) if int(m.group(2)) != 0)
    return hits


def json_safe(value):
    """Preserve failed state values explicitly without emitting invalid JSON."""
    if hasattr(value, "tolist"):
        return json_safe(value.tolist())
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if math.isnan(value) else ("+Infinity" if value > 0 else "-Infinity")
    return value


def finite_nested(value):
    """Useful for protocol tests; the native worker additionally names arrays."""
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, dict):
        return all(finite_nested(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(finite_nested(v) for v in value)
    if isinstance(value, (float, int)):
        return math.isfinite(value)
    return True


class NativeFlusher:
    """Flush C stdio and GNU Fortran units while OS descriptors are redirected."""

    def __init__(self, require_fortran=True):
        self.libc = ctypes.CDLL(None)
        self.libc.fflush.argtypes = [ctypes.c_void_p]
        self.libc.fflush.restype = ctypes.c_int
        name = ctypes.util.find_library("gfortran")
        self.fortran = ctypes.CDLL(name) if name else None
        self.flush_fortran = getattr(self.fortran, "_gfortran_flush_i4", None)
        if self.flush_fortran is not None:
            self.flush_fortran.argtypes = [ctypes.POINTER(ctypes.c_int)]
            self.flush_fortran.restype = None
        if require_fortran and self.flush_fortran is None:
            raise RuntimeError("Synchronous GNU Fortran flushing is unavailable; native guard not admitted.")

    def __call__(self):
        sys.stdout.flush()
        sys.stderr.flush()
        self.libc.fflush(None)
        if self.flush_fortran is not None:
            for unit in (6, 0):
                self.flush_fortran(ctypes.byref(ctypes.c_int(unit)))
        self.libc.fflush(None)


@contextmanager
def capture_native_fds(path, flusher):
    """Capture fd 1 and 2, including Fortran prints, into a persistent file.

    A Fortran STOP may kill Python before finally executes. The file resides on
    the caller's evidence mount, so output written before termination survives.
    Use only in this dedicated single-threaded worker, never in the host client.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    flusher()
    saved = (os.dup(1), os.dup(2))
    evidence = {"path": str(path), "startByte": path.stat().st_size if path.exists() else 0}
    try:
        with path.open("a+b", buffering=0) as stream:
            os.dup2(stream.fileno(), 1)
            os.dup2(stream.fileno(), 2)
            try:
                yield evidence
            finally:
                flusher()
                os.fsync(stream.fileno())
    finally:
        os.dup2(saved[0], 1)
        os.dup2(saved[1], 2)
        os.close(saved[0])
        os.close(saved[1])
        evidence["endByte"] = path.stat().st_size
        with path.open("rb") as stream:
            stream.seek(evidence["startByte"])
            evidence["text"] = stream.read(evidence["endByte"] - evidence["startByte"]).decode("utf-8", errors="replace")
        evidence["failureMarkers"] = native_failure_markers(evidence["text"])
