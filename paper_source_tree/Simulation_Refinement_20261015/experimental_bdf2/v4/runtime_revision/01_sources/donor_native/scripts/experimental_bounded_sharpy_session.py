"""Opt-in transport to the separate bounded SHARPy worker in the pinned image."""

from __future__ import annotations

from collections import deque
from pathlib import Path
import queue
import subprocess
import threading
from uuid import uuid4

from v5_app.sharpy_bridge import (
    SHARPY_EXECUTION_THREADS, SHARPY_IMAGE, SharpySession,
)


class ExperimentalBoundedSharpySession(SharpySession):
    """Same two-wing request protocol, one retained step per native beam.

    Only this new transport mounts the project root and launches the bounded
    worker. The production session and worker keep their existing behavior.
    """

    bounded_rollback = True

    def __init__(self, timeout_s=90):
        self.timeout = timeout_s
        self.name = "v5-experimental-bounded-"+uuid4().hex[:12]
        self.lines = queue.Queue()
        self.diagnostics = deque(maxlen=40)
        self.failed = False
        root = Path(__file__).resolve().parents[1]
        command = ["docker", "run", "--rm", "-i", "--network", "none", "--name", self.name,
                   "--mount", f"type=bind,source={root},target=/workspace,readonly",
                   "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONPATH=/workspace",
                   "--env", f"OMP_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
                   "--env", f"OPENBLAS_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
                   "--env", f"MKL_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
                   "--entrypoint", "/bin/bash", SHARPY_IMAGE,
                   "-lc", "source /root/bashrc >/dev/null; exec python -u /workspace/scripts/experimental_bounded_sharpy_worker.py"]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
            bufsize=1, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.stderr_reader = threading.Thread(target=self._errors, daemon=True)
        self.reader.start()
        self.stderr_reader.start()
