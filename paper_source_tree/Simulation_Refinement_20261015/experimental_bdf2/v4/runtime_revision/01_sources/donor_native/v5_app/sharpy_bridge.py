"""Managed, isolated, persistent SHARPy container transport."""

from collections import deque
from functools import lru_cache
import json
from pathlib import Path
import queue
import subprocess
import threading
import time
from uuid import uuid4


SHARPY_IMAGE = "ghcr.io/imperialcollegelondon/sharpy@sha256:638f4ef8764a0f5e189f992ad18053b9390f53b093836bb3ad7884372e547c2f"
SHARPY_EXECUTION_THREADS = 1


@lru_cache(maxsize=1)
def _image_available_at(_time_bucket):
    try:
        return subprocess.run(["docker", "image", "inspect", SHARPY_IMAGE], capture_output=True,
                              timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def image_available():
    """Engine/image availability only; not evidence of solver qualification."""
    return _image_available_at(int(time.monotonic()//30))


class SharpySession:
    def __init__(self, timeout_s=90):
        self.timeout = timeout_s
        self.name = "v5-sharpy-"+uuid4().hex[:12]
        self.lines = queue.Queue()
        self.diagnostics = deque(maxlen=40)
        self.failed = False
        source = Path(__file__).resolve().parent
        command = ["docker", "run", "--rm", "-i", "--network", "none", "--name", self.name,
                   "--mount", f"type=bind,source={source},target=/v5,readonly",
                   "--env", "PYTHONDONTWRITEBYTECODE=1",
                   "--env", f"OMP_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
                   "--env", f"OPENBLAS_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
                   "--env", f"MKL_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
                   "--entrypoint", "/bin/bash", SHARPY_IMAGE,
                   "-lc", "source /root/bashrc >/dev/null; exec python -u /v5/sharpy_worker.py"]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                        bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.stderr_reader = threading.Thread(target=self._errors, daemon=True)
        self.reader.start()
        self.stderr_reader.start()

    def _read(self):
        for line in self.process.stdout:
            if line.startswith("V5_SHARPY_JSON "):
                self.lines.put(line[len("V5_SHARPY_JSON "):])
            else:
                self.diagnostics.append(line.rstrip())
        self.lines.put(None)

    def _errors(self):
        for line in self.process.stderr:
            self.diagnostics.append(line.rstrip())

    def request(self, payload):
        if self.failed or self.process.poll() is not None:
            raise RuntimeError("SHARPy session is not usable. " + "\n".join(self.diagnostics))
        self.process.stdin.write(json.dumps(payload, allow_nan=False)+"\n")
        self.process.stdin.flush()
        try:
            line = self.lines.get(timeout=self.timeout)
            if line is None:
                raise RuntimeError("SHARPy worker exited. " + "\n".join(self.diagnostics))
            response = json.loads(line)
            if not response["ok"]:
                raise RuntimeError(response["error"])
            return response["result"]
        except (queue.Empty, RuntimeError, ValueError) as exc:
            # A failed update may have advanced only one wing. Never continue
            # with that mixed state, and never silently spawn a replacement.
            self.failed = True
            raise RuntimeError("SHARPy update failed; session invalidated. " + str(exc) + "\n" + "\n".join(self.diagnostics)) from exc

    def close(self):
        self.failed = True
        if self.process.poll() is None:
            try:
                self.process.stdin.write('{"command":"close"}\n')
                self.process.stdin.flush()
                self.process.wait(timeout=10)
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                self.diagnostics.append(f"SHARPy graceful shutdown failed: {exc}")
                # Remove only this session's uniquely named temporary container.
                try:
                    removal = subprocess.run(["docker", "rm", "-f", self.name], capture_output=True, timeout=15,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    if removal.returncode:
                        self.diagnostics.append(f"SHARPy container removal returned {removal.returncode}")
                except (OSError, subprocess.TimeoutExpired) as exc:
                    self.diagnostics.append(f"SHARPy container removal failed: {exc}")
                # Reap the local Docker client even when its engine is unavailable.
                try:
                    self.process.kill()
                except OSError as exc:
                    self.diagnostics.append(f"SHARPy process termination failed: {exc}")
                try:
                    self.process.wait(timeout=10)
                except (OSError, subprocess.TimeoutExpired) as exc:
                    self.diagnostics.append(f"SHARPy process wait failed: {exc}")
        self.reader.join(timeout=2)
        self.stderr_reader.join(timeout=2)
        for name in ("stdin", "stdout", "stderr"):
            try:
                getattr(self.process, name).close()
            except (OSError, ValueError) as exc:
                # Windows may fail while flushing an already-broken stdin pipe.
                # Continue closing the other streams and retain the native error.
                self.diagnostics.append(f"SHARPy {name} cleanup failed: {exc}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            self.close()
        except Exception as cleanup_error:
            if exc is None:
                raise
            exc.add_note(f"SHARPy cleanup also failed: {cleanup_error}")
