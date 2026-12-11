"""Fresh pinned SHARPy worker transport; frozen donor is read-only."""

from collections import deque
from pathlib import Path
import queue
import subprocess
import threading
from uuid import uuid4

from v5_app.sharpy_bridge import SHARPY_EXECUTION_THREADS, SHARPY_IMAGE, SharpySession


DONOR = Path("D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native")


class GuardedSharpySession(SharpySession):
    """Inherited fail-closed protocol and owned-container cleanup, new worker."""

    bounded_rollback = True

    def __init__(self, evidence_directory, timeout_s=90):
        self.timeout = timeout_s
        self.name = "v5-coupling-guard-" + uuid4().hex[:12]
        self.lines = queue.Queue()
        self.diagnostics = deque(maxlen=100)
        self.failed = False
        self.evidence_directory = Path(evidence_directory).resolve()
        self.evidence_directory.mkdir(parents=True, exist_ok=False)
        component = Path(__file__).resolve().parent
        command = ["docker", "run", "--rm", "-i", "--network", "none", "--name", self.name,
            "--mount", f"type=bind,source={DONOR},target=/workspace,readonly",
            "--mount", f"type=bind,source={component},target=/component,readonly",
            "--mount", f"type=bind,source={self.evidence_directory},target=/evidence",
            "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONPATH=/workspace:/component",
            "--env", "GFORTRAN_UNBUFFERED_ALL=1", "--env", "COUPLING_GUARD_EVIDENCE_DIR=/evidence",
            "--env", f"OMP_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
            "--env", f"OPENBLAS_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
            "--env", f"MKL_NUM_THREADS={SHARPY_EXECUTION_THREADS}",
            "--entrypoint", "/bin/bash", SHARPY_IMAGE,
            "-lc", "source /root/bashrc >/dev/null; exec python -u /component/guarded_worker.py"]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.stderr_reader = threading.Thread(target=self._errors, daemon=True)
        self.reader.start()
        self.stderr_reader.start()
