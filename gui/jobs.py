"""Standard-library job service for the portable desktop demonstrator.

The GUI itself runs with the base Python installation. Numerical dependencies
are installed only in this repository's .venv, and native work runs in a separate
process. This module does not import the scientific source or numerical packages.
"""
from __future__ import annotations

import copy
import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
from typing import Any
import uuid


ROOT = Path(__file__).resolve().parents[1]
SHARPY_IMAGE = (
    "ghcr.io/imperialcollegelondon/sharpy@"
    "sha256:638f4ef8764a0f5e189f992ad18053b9390f53b093836bb3ad7884372e547c2f"
)
WING_CASES = {
    "S6_C1_baseline": {"label": "70 mm baseline", "span_mm": 70, "flap_amplitude_deg": 55.0},
    "Curve_Example_105_SpanOnly": {"label": "105 mm curved wing", "span_mm": 105, "flap_amplitude_deg": 80.0},
}
MAX_FRAMES = 96
MINIMUM_COMMIT_HEADROOM = 2 * 1024**3
MAX_LOG_BYTES = 8 * 1024**2
LOG_TAIL_BYTES = 16 * 1024
MAX_JSON_BYTES = 2 * 1024**2
MAX_FRAME_BYTES = 1024**2
MAX_RESULTS_BYTES = 24 * 1024**2
MAX_PLOT_BYTES = 8 * 1024**2
TERMINAL_STAGES = frozenset(("completed", "failed", "cancelled"))
DEFAULT_PARAMETERS = {
    "mode": "rigid",
    "wing_case": "S6_C1_baseline",
    "frequency_hz": None,
    "flap_amplitude_deg": None,
    "twist_amplitude_deg": None,
    "camber_scale": 0.35,
    "stiffness_scale": 4.285714285714286,
    "steps": 12,
    "wall_budget_s": 300.0,
}
_PARAMETER_FLAGS = {
    "wing_case": "--wing-case",
    "frequency_hz": "--frequency-hz",
    "flap_amplitude_deg": "--flap-amplitude-deg",
    "twist_amplitude_deg": "--twist-amplitude-deg",
    "camber_scale": "--camber-scale",
    "stiffness_scale": "--stiffness-scale",
}
_PYTHON_PROBE = """
import importlib.metadata, json, sys
expected = json.loads(sys.argv[1])
versions, missing, mismatched = {}, [], []
for name, wanted in expected.items():
    try:
        actual = importlib.metadata.version(name)
        versions[name] = actual
        if actual != wanted:
            mismatched.append({'name': name, 'expected': wanted, 'actual': actual})
    except importlib.metadata.PackageNotFoundError:
        missing.append(name)
print(json.dumps({'version': list(sys.version_info[:3]), 'executable': sys.executable,
    'prefix': sys.prefix, 'base_prefix': sys.base_prefix, 'versions': versions,
    'missing': missing, 'mismatched': mismatched}))
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_new_json(path: Path, value: Any) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def _bounded_json(path: Path, limit: int = MAX_JSON_BYTES) -> dict:
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{path.name} exceeds the desktop result size limit.")
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object.")
    return value


def memory_status() -> dict:
    """Report actual host commit headroom, without reserving memory.

    Windows commit, rather than free physical RAM, limits the native worker on
    machines with a small page file. Fail closed if that Windows query fails.
    """
    result = {"available": False, "commit_headroom_bytes": None,
              "minimum_commit_headroom_bytes": MINIMUM_COMMIT_HEADROOM,
              "admitted": True, "message": "Windows commit gate is not required on this platform."}
    if sys.platform != "win32":
        return result
    try:
        import ctypes
        from ctypes import wintypes

        class PerformanceInformation(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in (
                    "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal", "PhysicalAvailable",
                    "SystemCache", "KernelTotal", "KernelPaged", "KernelNonpaged", "PageSize")
            ] + [(name, wintypes.DWORD) for name in ("HandleCount", "ProcessCount", "ThreadCount")]

        info = PerformanceInformation()
        info.cb = ctypes.sizeof(info)
        function = ctypes.WinDLL("psapi", use_last_error=True).GetPerformanceInfo
        function.argtypes = [ctypes.POINTER(PerformanceInformation), wintypes.DWORD]
        function.restype = wintypes.BOOL
        if not function(ctypes.byref(info), info.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        headroom = int((info.CommitLimit - info.CommitTotal) * info.PageSize)
        result.update(available=True, commit_headroom_bytes=headroom,
                      physical_available_bytes=int(info.PhysicalAvailable * info.PageSize),
                      admitted=headroom >= MINIMUM_COMMIT_HEADROOM)
        result["message"] = (
            f"Windows commit headroom: {headroom / 1024**3:.2f} GiB; native runs require at least 2 GiB."
        )
    except (OSError, AttributeError, ValueError) as exc:
        result.update(admitted=False, message=f"Cannot check Windows commit headroom: {exc}")
    return result


def validate_parameters(parameters: dict | None) -> dict:
    if parameters is not None and not isinstance(parameters, dict):
        raise ValueError("Parameters must be a dictionary.")
    supplied = parameters or {}
    unknown = set(supplied) - set(DEFAULT_PARAMETERS)
    if unknown:
        raise ValueError("Unknown parameter(s): " + ", ".join(sorted(unknown)))
    values = {**DEFAULT_PARAMETERS, **copy.deepcopy(supplied)}
    if values["mode"] not in ("rigid", "coupled"):
        raise ValueError("Mode must be rigid or coupled.")
    if values["wing_case"] not in WING_CASES:
        raise ValueError("Choose one of the included wing cases.")
    steps = values["steps"]
    if isinstance(steps, bool) or not isinstance(steps, int) or not 2 <= steps <= MAX_FRAMES:
        raise ValueError(f"Recorded frames must be an integer from 2 to {MAX_FRAMES}.")
    ranges = {"frequency_hz": (1., 40.), "flap_amplitude_deg": (1., 85.),
              "twist_amplitude_deg": (0., 85.), "camber_scale": (0.01, 1.),
              "stiffness_scale": (0.1, 20.), "wall_budget_s": (10., 3600.)}
    for name, (lower, upper) in ranges.items():
        value = values[name]
        if value is None and name in ("frequency_hz", "flap_amplitude_deg", "twist_amplitude_deg"):
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number from {lower:g} to {upper:g}.")
        if not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError(f"{name} must be finite and between {lower:g} and {upper:g}.")
        values[name] = float(value)
    return values


@dataclass
class _Job:
    id: str
    kind: str
    job_dir: Path
    output_dir: Path
    parameters: dict
    stage: str = "checking"
    started_utc: str = field(default_factory=_utc_now)
    started_clock: float = field(default_factory=time.monotonic)
    finished_clock: float | None = None
    returncode: int | None = None
    error: str | None = None
    log_tail: bytes = b""
    cancel_requested: bool = False
    process: Any = None
    repository_lock: Any = None
    independent_validation: dict = field(default_factory=dict)

    @property
    def log_path(self) -> Path:
        return self.job_dir / "process.log"

    @property
    def cancel_file(self) -> Path:
        return self.job_dir / "cancel.requested"


class JobManager:
    """Own one setup or native subprocess at a time; all UI calls return promptly.

    Call ``environment_status(refresh=True)`` to start a background readiness
    check. ``install_environment`` and ``start`` return a snapshot immediately;
    poll ``status`` from Tk's ``after`` callback. No thread calls Tk methods.
    """

    def __init__(self, root: str | Path | None = None, python_executable: str | Path | None = None):
        self.root = Path(root or ROOT).resolve()
        if not (self.root / "examples/run_minimal_simulation.py").is_file():
            raise ValueError("Repository root must contain examples/run_minimal_simulation.py.")
        self.base_python = Path(python_executable or getattr(sys, "_base_executable", sys.executable)).resolve()
        # pythonw hosts Tk without a console; python.exe provides the standard
        # handles needed by pip and the separately logged native worker.
        if self.base_python.name.lower() == "pythonw.exe":
            self.base_python = self.base_python.with_name("python.exe")
        self.venv_dir = self.root / ".venv"
        self.venv_python = self.venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.output_root = self.root / "outputs/gui"
        self._ensure_repository_path(self.venv_dir)
        self._ensure_repository_path(self.output_root)
        self._lock = threading.RLock()
        self._jobs: dict[str, _Job] = {}
        self._current: _Job | None = None
        self._last_simulation: str | None = None
        self._environment_checking = False
        self._environment = self._empty_environment()

    def _ensure_repository_path(self, path: Path) -> None:
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root) or resolved.is_relative_to(self.root / "paper_source_tree"):
            raise ValueError("GUI environment and outputs must stay inside this repository, outside frozen sources.")

    def _empty_environment(self) -> dict:
        return {"checking": False, "base_python": {"path": str(self.base_python), "version": None, "supported": False},
                "venv_python": str(self.venv_python),
                "dependencies": {"ready": False, "missing": [], "mismatched": [], "versions": {}},
                "docker": {"available": False, "image_ready": False, "message": "Not checked yet."},
                "memory": memory_status(), "ready_rigid": False, "ready_coupled": False,
                "message": "Environment has not been checked. Click Check environment or Prepare Python environment."}

    def environment_status(self, refresh: bool = False) -> dict:
        with self._lock:
            if refresh and not self._environment_checking:
                self._environment_checking = True
                thread = threading.Thread(target=self._refresh_environment, name="rie-environment-check", daemon=True)
                thread.start()
            value = copy.deepcopy(self._environment)
            value["checking"] = self._environment_checking
            return value

    def _refresh_environment(self) -> None:
        try:
            result = self._probe_environment()
        except Exception as exc:
            result = self._empty_environment()
            result["message"] = f"Environment check failed: {exc}"
        with self._lock:
            self._environment = result
            self._environment_checking = False

    def _requirements(self) -> dict[str, str]:
        path = self.root / "examples/requirements.txt"
        if path.stat().st_size > 64 * 1024:
            raise ValueError("The dependency list is unexpectedly large.")
        wanted = {}
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([A-Za-z0-9.+!_-]+)", line)
            if match is None:
                raise ValueError("The desktop installer requires pinned package==version entries.")
            wanted[match[1]] = match[2]
        if not wanted:
            raise ValueError("The pinned dependency list is empty.")
        return wanted

    def _probe_python(self, executable: Path, wanted: dict[str, str]) -> dict:
        result = subprocess.run([str(executable), "-I", "-B", "-c", _PYTHON_PROBE, json.dumps(wanted)],
                                cwd=self.root, capture_output=True, text=True, timeout=25,
                                shell=False, **self._subprocess_options())
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout or "Python probe failed.")[-2000:].strip())
        if len(result.stdout) > 64 * 1024:
            raise RuntimeError("Python readiness output was unexpectedly large.")
        return json.loads(result.stdout)

    @staticmethod
    def _subprocess_options() -> dict:
        return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}

    def _probe_docker(self) -> dict:
        docker = shutil.which("docker")
        if not docker:
            return {"available": False, "image_ready": False,
                    "message": "Docker is not installed or is not on PATH. Rigid UVLM does not require it."}
        try:
            engine = subprocess.run([docker, "version", "--format", "{{.Server.Version}}"], cwd=self.root,
                                    capture_output=True, text=True, timeout=12, shell=False,
                                    **self._subprocess_options())
            if engine.returncode or not engine.stdout.strip():
                return {"available": False, "image_ready": False,
                        "message": "Docker engine is unavailable. Start Docker Desktop in Linux-container mode."}
            image = subprocess.run([docker, "image", "inspect", "--format", "{{json .RepoDigests}}", SHARPY_IMAGE],
                                   cwd=self.root, capture_output=True, text=True, timeout=12, shell=False,
                                   **self._subprocess_options())
            digests = json.loads(image.stdout) if image.returncode == 0 else []
            ready = isinstance(digests, list) and SHARPY_IMAGE in digests
            return {"available": True, "image_ready": ready, "image": SHARPY_IMAGE,
                    "message": "Pinned SHARPy image is ready." if ready else
                    "The pinned SHARPy image is missing. Follow the optional coupled-mode setup guide."}
        except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
            return {"available": False, "image_ready": False, "message": f"Docker check failed: {exc}"}

    def _probe_environment(self) -> dict:
        self._ensure_repository_path(self.venv_dir)
        environment = self._empty_environment()
        issues = []
        try:
            base = self._probe_python(self.base_python, {})
            supported = base.get("version", [])[:2] == [3, 13]
            environment["base_python"].update(version=".".join(map(str, base["version"])), supported=supported)
            if not supported:
                issues.append("Use the standard Python 3.13 installation to launch this GUI.")
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            issues.append(f"Cannot use the base Python installation: {exc}")
        try:
            wanted = self._requirements()
            if self.venv_python.is_file():
                native = self._probe_python(self.venv_python, wanted)
                correct_prefix = self._isolated_venv(native)
                ready = (native.get("version", [])[:2] == [3, 13] and correct_prefix
                         and not native["missing"] and not native["mismatched"])
                environment["dependencies"] = {"ready": ready, "missing": native["missing"],
                                               "mismatched": native["mismatched"], "versions": native["versions"]}
                if not ready:
                    issues.append("Repository .venv dependencies are incomplete or do not match the pinned versions.")
            else:
                environment["dependencies"]["missing"] = list(wanted)
                issues.append("Prepare the repository Python environment before running a simulation.")
        except (OSError, ValueError, RuntimeError, KeyError, subprocess.TimeoutExpired) as exc:
            issues.append(f"Cannot check the repository environment: {exc}")
        environment["docker"] = self._probe_docker()
        environment["memory"] = memory_status()
        if not environment["memory"]["admitted"]:
            issues.append(environment["memory"]["message"])
        environment["ready_rigid"] = bool(environment["dependencies"]["ready"] and environment["memory"]["admitted"])
        environment["ready_coupled"] = bool(environment["ready_rigid"] and environment["docker"]["image_ready"])
        environment["checked_utc"] = _utc_now()
        environment["message"] = " ".join(issues) if issues else "Python dependencies are ready. Native runs use recorded solver results."
        return environment

    def _isolated_venv(self, probe: dict) -> bool:
        configuration = self.venv_dir / "pyvenv.cfg"
        if not configuration.is_file() or configuration.stat().st_size > 64 * 1024:
            return False
        settings = {}
        for line in configuration.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line:
                name, value = line.split("=", 1)
                settings[name.strip().lower()] = value.strip().lower()
        return (Path(probe["prefix"]).resolve() == self.venv_dir.resolve()
                and Path(probe["base_prefix"]).resolve() != self.venv_dir.resolve()
                and settings.get("include-system-site-packages") == "false")

    def _acquire_repository_lock(self):
        """OS file locks release automatically if the GUI process crashes."""
        path = self.output_root / ".active-job.lock"
        self._ensure_repository_path(path)
        handle = path.open("a+b")
        try:
            if path.stat().st_size == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return handle
        except OSError as exc:
            handle.close()
            raise RuntimeError("Another GUI instance is preparing or running this repository. Wait for that task to finish.") from exc

    @staticmethod
    def _release_repository_lock(job: _Job) -> None:
        handle = job.repository_lock
        if handle is None:
            return
        job.repository_lock = None
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    def _new_job(self, kind: str, parameters: dict) -> _Job:
        with self._lock:
            if self._current is not None and self._current.stage not in TERMINAL_STAGES:
                raise RuntimeError("Another setup or simulation is still running. Wait for it to finish or request cancellation.")
            self._ensure_repository_path(self.output_root)
            self.output_root.mkdir(parents=True, exist_ok=True)
            lock = self._acquire_repository_lock()
            job_id = uuid.uuid4().hex
            directory = self.output_root / job_id
            try:
                directory.mkdir(exist_ok=False)
                job = _Job(job_id, kind, directory, directory / "result", copy.deepcopy(parameters), repository_lock=lock)
                _write_new_json(directory / "requested_parameters.json", {
                    "schema": "rie-desktop-job-1", "job_id": job.id, "kind": kind,
                    "started_utc": job.started_utc, "parameters": job.parameters})
                job.log_path.touch(exist_ok=False)
            except Exception:
                lock.close()
                raise
            self._jobs[job.id] = self._current = job
            if kind == "simulation":
                self._last_simulation = job.id
            return job

    def install_environment(self) -> dict:
        job = self._new_job("setup", {})
        threading.Thread(target=self._install_worker, args=(job,), name="rie-python-setup", daemon=True).start()
        return self._snapshot(job)

    def prepare_sharpy_image(self) -> dict:
        """Download only the pinned optional image; Docker must already run."""
        job = self._new_job("setup", {"target": "sharpy_image"})
        threading.Thread(target=self._sharpy_setup_worker, args=(job,), name="rie-sharpy-image-setup", daemon=True).start()
        return self._snapshot(job)

    def start(self, parameters: dict | None = None) -> dict:
        job = self._new_job("simulation", validate_parameters(parameters))
        threading.Thread(target=self._simulation_worker, args=(job,), name="rie-native-simulation", daemon=True).start()
        return self._snapshot(job)

    def _set_stage(self, job: _Job, stage: str) -> None:
        with self._lock:
            job.stage = "cancelling" if job.cancel_requested and stage not in TERMINAL_STAGES else stage

    def _append_log(self, job: _Job, data: str | bytes) -> None:
        block = data.encode("utf-8", errors="replace") if isinstance(data, str) else data
        with self._lock:
            job.log_tail = (job.log_tail + block)[-LOG_TAIL_BYTES:]
        size = job.log_path.stat().st_size
        if size < MAX_LOG_BYTES:
            with job.log_path.open("ab") as stream:
                stream.write(block[:MAX_LOG_BYTES - size])

    def _run_logged(self, job: _Job, command: list[str]) -> int:
        environment = os.environ.copy()
        # Do not let a host pip target/prefix or user configuration redirect the
        # repository installer into global or unrelated Python directories.
        for name in list(environment):
            if name.upper().startswith("PIP_"):
                del environment[name]
        environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1", MPLBACKEND="Agg",
                           NUMBA_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                           PIP_CONFIG_FILE=os.devnull)
        self._append_log(job, "$ " + subprocess.list2cmdline(command) + "\n")
        process = subprocess.Popen(command, cwd=self.root, env=environment, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, bufsize=0,
                                   shell=False, **self._subprocess_options())
        with self._lock:
            job.process = process
        try:
            while True:
                chunk = process.stdout.read(4096)
                if not chunk:
                    break
                self._append_log(job, chunk)
            return process.wait()
        finally:
            process.stdout.close()

    def _finish(self, job: _Job, stage: str, error: str | None = None, returncode: int | None = None) -> None:
        with self._lock:
            if job.stage in TERMINAL_STAGES:
                return
            job.stage, job.error, job.returncode = stage, error, returncode
            job.finished_clock = time.monotonic()
        try:
            if error:
                self._append_log(job, "\n" + error + "\n")
            # This owned metadata file is separate from the simulator's evidence.
            _write_new_json(job.job_dir / "job_finished.json", self._snapshot(job))
        except OSError as exc:
            with self._lock:
                job.error = (job.error + " " if job.error else "") + f"Could not save GUI job metadata: {exc}"
        finally:
            self._release_repository_lock(job)

    def _install_worker(self, job: _Job) -> None:
        try:
            self._append_log(job, "Checking base Python 3.13. Packages are installed only in this repository's .venv.\n")
            base = self._probe_python(self.base_python, {})
            if base.get("version", [])[:2] != [3, 13]:
                raise RuntimeError("Launch the GUI using Python 3.13. No global packages were installed.")
            self._requirements()
            self._ensure_repository_path(self.venv_dir)
            if job.cancel_requested:
                return self._finish(job, "cancelled")
            if not self.venv_python.is_file():
                if self.venv_dir.exists() and not (self.venv_dir / "pyvenv.cfg").is_file():
                    raise RuntimeError(".venv already exists but is not a Python environment. It was left untouched.")
                self._set_stage(job, "creating_environment")
                code = self._run_logged(job, [str(self.base_python), "-I", "-B", "-m", "venv", str(self.venv_dir)])
                if code:
                    return self._finish(job, "failed", "Creating the repository .venv failed. See the setup log.", code)
            native = self._probe_python(self.venv_python, {})
            if native.get("version", [])[:2] != [3, 13] or not self._isolated_venv(native):
                raise RuntimeError("The repository .venv is not an isolated Python 3.13 environment. It was left untouched.")
            if job.cancel_requested:
                return self._finish(job, "cancelled")
            self._set_stage(job, "installing_dependencies")
            code = self._run_logged(job, [str(self.venv_python), "-I", "-B", "-m", "pip", "--isolated", "install", "--no-user",
                                         "--disable-pip-version-check", "--requirement", "examples/requirements.txt"])
            if code:
                return self._finish(job, "failed", "Installing pinned dependencies failed. See the setup log.", code)
            code = self._run_logged(job, [str(self.venv_python), "-I", "-B", "-m", "pip", "--isolated", "check"])
            if code:
                return self._finish(job, "failed", "Installed packages have an inconsistent dependency set. See pip check in the setup log.", code)
            self._refresh_environment()
            with self._lock:
                ready = self._environment["dependencies"]["ready"]
            if not ready:
                return self._finish(job, "failed", "Installation finished, but the pinned repository dependencies could not be verified.", code)
            self._finish(job, "cancelled" if job.cancel_requested else "completed", returncode=code)
        except Exception as exc:
            self._finish(job, "failed", f"Python setup failed: {exc}")

    def _simulation_command(self, job: _Job) -> list[str]:
        params = job.parameters
        command = [str(self.venv_python), "-I", "-B", "examples/run_minimal_simulation.py",
                   "--mode", params["mode"], "--steps", str(params["steps"]),
                   "--output", str(job.output_dir), "--wall-budget-s", str(params["wall_budget_s"]),
                   "--cancel-file", str(job.cancel_file)]
        for name, flag in _PARAMETER_FLAGS.items():
            if params[name] is not None:
                command.extend((flag, str(params[name])))
        return command

    def _sharpy_setup_worker(self, job: _Job) -> None:
        try:
            self._append_log(job, "Checking Docker and the pinned SHARPy distribution image.\n")
            docker = self._probe_docker()
            if not docker["available"]:
                raise RuntimeError(docker["message"] + " Install and start Docker Desktop before preparing the image.")
            if job.cancel_requested:
                return self._finish(job, "cancelled")
            if docker["image_ready"]:
                self._append_log(job, "Pinned SHARPy image is already present; no download was needed.\n")
                self._refresh_environment()
                return self._finish(job, "completed", returncode=0)
            executable = shutil.which("docker")
            if executable is None:
                raise RuntimeError("Docker is no longer on PATH.")
            self._set_stage(job, "pulling_sharpy_image")
            code = self._run_logged(job, [executable, "pull", SHARPY_IMAGE])
            if code:
                return self._finish(job, "failed", "Downloading the pinned SHARPy image failed. See the Docker progress log.", code)
            self._refresh_environment()
            with self._lock:
                ready = self._environment["docker"]["image_ready"]
            if not ready:
                return self._finish(job, "failed", "Docker pull finished, but the pinned image digest could not be verified.", code)
            self._finish(job, "cancelled" if job.cancel_requested else "completed", returncode=code)
        except Exception as exc:
            self._finish(job, "failed", f"SHARPy image setup failed: {exc}")

    def _simulation_worker(self, job: _Job) -> None:
        try:
            self._append_log(job, "Checking pinned dependencies, memory headroom and requested solver mode.\n")
            environment = self._probe_environment()
            with self._lock:
                self._environment = environment
            if not environment["memory"]["admitted"]:
                raise RuntimeError(environment["memory"]["message"] + " Close memory-heavy programs or increase the Windows page file, then check again.")
            if not environment["dependencies"]["ready"]:
                raise RuntimeError("The repository Python dependencies are not ready. Use Prepare Python environment first. " + environment["message"])
            if job.parameters["mode"] == "coupled" and not environment["docker"]["image_ready"]:
                raise RuntimeError("Coupled mode cannot start: " + environment["docker"]["message"])
            if job.cancel_requested:
                return self._finish(job, "cancelled")
            self._set_stage(job, "running")
            code = self._run_logged(job, self._simulation_command(job))
            summary = _bounded_json(job.output_dir / "summary.json") if (job.output_dir / "summary.json").is_file() else {}
            actual = summary.get("status")
            if actual == "cancelled":
                self._finish(job, "cancelled", returncode=code)
            elif code == 0 and actual == "completed" and summary.get("completedNativeFrames") == job.parameters["steps"]:
                self._append_log(job, "Native process completed. Checking recorded clocks, loads, geometry, wake, plot and owned-worker closure.\n")
                job.independent_validation = self._validate_result(job.output_dir, job.parameters["steps"])
                self._validate_requested_configuration(job.parameters, _bounded_json(job.output_dir / "configuration.json"))
                self._finish(job, "completed", returncode=code)
            else:
                detail = summary.get("failure") or {}
                message = detail.get("message") if isinstance(detail, dict) else str(detail)
                self._finish(job, "failed", message or f"Native worker exited with code {code} without a complete verified recording.", code)
        except Exception as exc:
            self._finish(job, "failed", f"Simulation could not complete: {exc}")

    def cancel(self) -> dict:
        with self._lock:
            job = self._current
            if job is None or job.stage in TERMINAL_STAGES:
                return self.status()
            if job.cancel_requested:
                return self._snapshot(job)
            job.cancel_requested = True
            job.stage = "cancelling"
            if job.kind == "simulation":
                # The worker checks this marker at a safe step boundary and
                # closes only its own SHARPy context. No process is killed here.
                with job.cancel_file.open("x", encoding="utf-8") as stream:
                    stream.write("Cancellation requested by the owning desktop job.\n")
                self._append_log(job, "Cancellation requested; waiting for the current native step and owned-worker cleanup.\n")
            else:
                self._append_log(job, "Setup cancellation requested; the current preparation command will finish first.\n")
            return self._snapshot(job)

    def _frame_count(self, job: _Job) -> int:
        path = job.output_dir / "frames.jsonl"
        count = 0
        try:
            with path.open("rb") as stream:
                while count < MAX_FRAMES:
                    line = stream.readline(MAX_FRAME_BYTES + 1)
                    if not line or len(line) > MAX_FRAME_BYTES or not line.endswith(b"\n"):
                        break
                    count += 1
        except OSError:
            pass
        return count

    def _snapshot(self, job: _Job) -> dict:
        with self._lock:
            requested = job.parameters.get("steps", 0)
            count = self._frame_count(job) if job.kind == "simulation" else 0
            clock = job.finished_clock if job.finished_clock is not None else time.monotonic()
            return {"id": job.id, "kind": job.kind, "stage": job.stage,
                    "parameters": copy.deepcopy(job.parameters), "started_utc": job.started_utc,
                    "output_dir": str(job.output_dir), "job_dir": str(job.job_dir),
                    "log_path": str(job.log_path), "log_tail": job.log_tail.decode("utf-8", errors="replace"),
                    "error": job.error, "returncode": job.returncode, "elapsed_s": max(0., clock - job.started_clock),
                    "frames_completed": count, "frames_requested": requested,
                    "progress_fraction": min(1., count / requested) if requested else None,
                    "cancel_requested": job.cancel_requested,
                    "independent_validation": copy.deepcopy(job.independent_validation),
                    "result_available": job.kind == "simulation" and job.stage in TERMINAL_STAGES
                        and (job.output_dir / "summary.json").is_file()}

    def status(self) -> dict:
        with self._lock:
            if self._current is not None:
                return self._snapshot(self._current)
            return {"id": None, "kind": None, "stage": "idle", "parameters": {}, "output_dir": None,
                    "job_dir": None, "log_path": None, "log_tail": "", "error": None, "returncode": None,
                    "elapsed_s": 0., "frames_completed": 0, "frames_requested": 0, "progress_fraction": None,
                    "cancel_requested": False, "result_available": False}

    def completed_results(self, job_id: str | None = None) -> dict:
        with self._lock:
            selected = job_id or self._last_simulation
            job = self._jobs.get(selected) if selected else None
            if job is None or job.kind != "simulation":
                raise ValueError("There is no completed simulation job in this GUI session.")
            if job.stage not in TERMINAL_STAGES:
                raise RuntimeError("The native recording is still running. Wait for it to finish before loading results.")
        return self._read_results(job)

    # Kept as an alias for small external frontends using the initial API name.
    completedresults = completed_results

    @staticmethod
    def _validate_requested_configuration(parameters: dict, configuration: dict) -> None:
        recorded_fields = {"mode": "mode", "steps": "nativeFramesRequested", "frequency_hz": "frequencyHz",
                           "flap_amplitude_deg": "flapAmplitudeDeg", "twist_amplitude_deg": "twistAmplitudeDeg",
                           "camber_scale": "membraneCamberScale", "stiffness_scale": "effectiveBeamStiffnessScale"}
        for name, field_name in recorded_fields.items():
            wanted = parameters.get(name)
            if wanted is None:
                continue
            actual = configuration.get(field_name)
            if isinstance(wanted, (int, float)) and not isinstance(wanted, bool):
                same = type(actual) in (int, float) and math.isclose(wanted, actual, abs_tol=1e-12, rel_tol=1e-12)
            else:
                same = actual == wanted
            if not same:
                raise ValueError(f"Saved native configuration does not match the requested {name}.")
        recorded_case = configuration.get("wingCase") or Path(configuration.get("case", "")).parent.name
        if parameters.get("wing_case") is not None and parameters["wing_case"] != recorded_case:
            raise ValueError("Saved native configuration does not match the requested wing case.")

    def _validate_result(self, output: Path, expected_frames: int) -> dict:
        if isinstance(expected_frames, bool) or not isinstance(expected_frames, int) or not 2 <= expected_frames <= MAX_FRAMES:
            raise ValueError(f"The desktop player supports 2 to {MAX_FRAMES} recorded frames.")
        limits = {"configuration.json": MAX_JSON_BYTES, "summary.json": MAX_JSON_BYTES,
                  "structural_intervals.json": MAX_JSON_BYTES, "frames.jsonl": MAX_RESULTS_BYTES,
                  "loads.csv": MAX_JSON_BYTES, "loads.png": MAX_PLOT_BYTES}
        if (output / "worker_ownership.json").exists():
            limits["worker_ownership.json"] = MAX_JSON_BYTES
        for name, limit in limits.items():
            file = output / name
            if file.resolve().parent != output.resolve() or file.stat().st_size > limit:
                raise ValueError(f"{name} exceeds the desktop result size or directory limit.")
        configuration = _bounded_json(output / "configuration.json")
        summary = _bounded_json(output / "summary.json")
        for key, value in configuration.items():
            if key not in summary or summary[key] != value:
                raise ValueError(f"Saved configuration and summary differ for {key}.")
        spec = importlib.util.spec_from_file_location("rie_desktop_output_check", self.root / "examples/check_output.py")
        checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(checker)
        # Tighten the reused independent checker to the desktop player's caps.
        checker.MAX_JSON_BYTES = MAX_JSON_BYTES
        checker.MAX_FRAME_BYTES = MAX_FRAME_BYTES
        checker.MAX_PNG_BYTES = MAX_PLOT_BYTES
        return checker.check(output, expected_frames)

    def load_result(self, output_dir: str | Path) -> dict:
        """Read a saved completed recording; this never starts any solver."""
        output = Path(output_dir).expanduser().resolve()
        if not (output / "summary.json").is_file() and (output / "result/summary.json").is_file():
            output = output / "result"
        summary = _bounded_json(output / "summary.json")
        validation = self._validate_result(output, summary.get("nativeFramesRequested"))
        configuration = _bounded_json(output / "configuration.json")
        requested = output.parent / "requested_parameters.json"
        parameters = {
            "mode": configuration.get("mode"), "wing_case": Path(configuration.get("case", "")).parent.name,
            "steps": configuration.get("nativeFramesRequested"), "frequency_hz": configuration.get("frequencyHz"),
            "flap_amplitude_deg": configuration.get("flapAmplitudeDeg"), "twist_amplitude_deg": configuration.get("twistAmplitudeDeg"),
            "camber_scale": configuration.get("membraneCamberScale"), "stiffness_scale": configuration.get("effectiveBeamStiffnessScale")}
        if requested.is_file():
            parameters = _bounded_json(requested).get("parameters", parameters)
            self._validate_requested_configuration(parameters, configuration)
        job = _Job("saved-" + uuid.uuid4().hex, "simulation", output.parent, output, parameters,
                   stage="completed", returncode=0, independent_validation=validation)
        job.finished_clock = job.started_clock
        return self._read_results(job)

    load_results = load_result

    def _read_results(self, job: _Job) -> dict:
        result = {"job": self._snapshot(job), "parameters": copy.deepcopy(job.parameters), "configuration": {}, "summary": {},
                  "csv_rows": [], "frames": [], "plot_path": None, "output_dir": str(job.output_dir), "errors": []}
        for key, path in (("parameters", job.job_dir / "requested_parameters.json"),
                          ("configuration", job.output_dir / "configuration.json"),
                          ("summary", job.output_dir / "summary.json")):
            try:
                if key == "parameters" and not path.is_file() and job.id.startswith("saved-"):
                    continue
                value = _bounded_json(path)
                result[key] = value.get("parameters", {}) if key == "parameters" else value
            except (OSError, ValueError) as exc:
                result["errors"].append(str(exc))
        csv_path = job.output_dir / "loads.csv"
        try:
            with csv_path.open("rb") as stream:
                data = stream.read(MAX_JSON_BYTES + 1)
            if len(data) > MAX_JSON_BYTES:
                raise ValueError("loads.csv exceeds the desktop result size limit.")
            for index, row in enumerate(csv.DictReader(io.StringIO(data.decode("utf-8-sig")))):
                if index >= MAX_FRAMES:
                    raise ValueError("loads.csv exceeds the desktop frame limit.")
                result["csv_rows"].append(row)
        except (OSError, ValueError, csv.Error) as exc:
            result["errors"].append(str(exc))
        try:
            total = 0
            with (job.output_dir / "frames.jsonl").open("rb") as stream:
                for index in range(MAX_FRAMES + 1):
                    line = stream.readline(MAX_FRAME_BYTES + 1)
                    if not line:
                        break
                    total += len(line)
                    if index >= MAX_FRAMES or len(line) > MAX_FRAME_BYTES or total > MAX_RESULTS_BYTES:
                        raise ValueError("Native recording exceeds the desktop playback size limit; files remain available on disk.")
                    if not line.endswith(b"\n"):
                        raise ValueError("Native recording contains an incomplete frame line.")
                    frame = json.loads(line)
                    if not isinstance(frame, dict):
                        raise ValueError("Native recording contains a non-object frame.")
                    result["frames"].append(frame)
        except (OSError, ValueError) as exc:
            result["errors"].append(str(exc))
        plot = job.output_dir / "loads.png"
        try:
            if plot.is_file():
                if plot.stat().st_size > MAX_PLOT_BYTES:
                    raise ValueError("loads.png exceeds the desktop plot size limit.")
                with plot.open("rb") as stream:
                    if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                        raise ValueError("loads.png is not a PNG image.")
                result["plot_path"] = str(plot)
        except (OSError, ValueError) as exc:
            result["errors"].append(str(exc))
        result["independent_validation"] = copy.deepcopy(job.independent_validation)
        return result
