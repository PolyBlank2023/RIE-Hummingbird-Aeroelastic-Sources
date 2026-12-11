from __future__ import annotations

import copy
import importlib.util
import contextlib
import io
import json
import math
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

try:
    from .aeroelastic_replay import validate_animation_replay
    from .inventor_points import generate_inventor_points_csv
    from .sharpy_bridge import run_sharpy_aeroelastic_animation, sharpy_runtime_status
    from .wing_step import generate_wing_step
except ImportError:
    from aeroelastic_replay import validate_animation_replay
    from inventor_points import generate_inventor_points_csv
    from sharpy_bridge import run_sharpy_aeroelastic_animation, sharpy_runtime_status
    from wing_step import generate_wing_step


AIR_DYNAMIC_VISCOSITY = 1.81e-5
PTERA_SPANWISE_PANELS = 8
PTERA_CHORDWISE_PANELS = 4
PTERA_UVLM_STEPS_PER_CYCLE = 13
PTERA_UVLM_DEFAULT_CYCLES = 3
PTERA_UVLM_DEFAULT_MAX_WAKE_ROWS = 28
PTERA_UVLM_DEFAULT_FREESTREAM_MPS = 0.45
PTERA_AEROELASTIC_NUM_SPAN_STRIPS = 12
PTERA_AEROELASTIC_CHORDWISE_PANELS = 6
PTERA_AEROELASTIC_CYCLES = 4
PTERA_AEROELASTIC_STEPS_PER_CYCLE = 21
PTERA_AEROELASTIC_SCALE = 10.0
PTERA_AEROELASTIC_MAX_WAKE_ROWS = 96
PTERA_AEROELASTIC_WING_DENSITY = 0.012
PTERA_AEROELASTIC_SPRING_CONSTANT = 10.0
PTERA_AEROELASTIC_DAMPING_CONSTANT = 1.0
PTERA_AEROELASTIC_STIFFNESS_SCALE = 5.0
PTERA_AEROELASTIC_LEADING_EDGE_LOCK = 1.0
PTERA_AEROELASTIC_MEMBRANE_FLEXIBILITY = 0.35
_LOCAL_PTERA_ROOT = Path(__file__).resolve().parents[1] / "PteraSoftware-main" / "PteraSoftware-main"
if _LOCAL_PTERA_ROOT.exists():
    local_ptera_path = str(_LOCAL_PTERA_ROOT)
    if local_ptera_path not in sys.path:
        sys.path.insert(0, local_ptera_path)
_SERVER_INFO: dict[str, Any] | None = None
_SERVER_LOCK = threading.Lock()
_SIMULATION_JOBS: dict[str, dict[str, Any]] = {}
_SIMULATION_JOBS_LOCK = threading.Lock()
_SAVED_CASES_DIR = Path(__file__).resolve().parents[1] / "saved_cases"
ProgressCallback = Callable[[float, str], None]


class _ExclusiveThreadingHTTPServer(ThreadingHTTPServer):
    # Windows can otherwise bind two local services to the same port with
    # SO_REUSEADDR, leaving browser requests routed to stale simulator code.
    allow_reuse_address = False


def start_aero_service() -> str:
    """Start the local JSON aero service used by the editor iframe."""
    global _SERVER_INFO
    with _SERVER_LOCK:
        if _SERVER_INFO is not None:
            return str(_SERVER_INFO["url"])

        for port in range(8765, 8795):
            try:
                server = _ExclusiveThreadingHTTPServer(
                    ("127.0.0.1", port), _AeroRequestHandler
                )
            except OSError:
                continue

            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            _SERVER_INFO = {
                "server": server,
                "thread": thread,
                "url": f"http://127.0.0.1:{port}",
            }
            return str(_SERVER_INFO["url"])

    raise RuntimeError("Could not start the local aero service.")


def pterasoftware_available() -> bool:
    return importlib.util.find_spec("pterasoftware") is not None


def pterasoftware_has_aeroelastic() -> bool:
    if not pterasoftware_available():
        return False
    try:
        import pterasoftware as ps

        return hasattr(ps, "aeroelastic_unsteady_ring_vortex_lattice_method")
    except Exception:
        return False


class _AeroRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def do_OPTIONS(self) -> None:
        self._send_json({"ok": True})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        endpoint = parsed.path.rstrip("/")
        if endpoint == "/health":
            self._send_json(
                {
                    "ok": True,
                    "service": "hummingbird-aero",
                    "pterasoftwareAvailable": pterasoftware_available(),
                    "pterasoftwareAeroelasticAvailable": pterasoftware_has_aeroelastic(),
                    "sharpy": sharpy_runtime_status(),
                }
            )
            return
        if endpoint == "/cases/list":
            self._send_json(list_saved_cases())
            return
        if endpoint == "/jobs/status":
            job_id = str(parse_qs(parsed.query).get("jobId", [""])[0])
            result = simulation_job_status(job_id)
            self._send_json(result, status=200 if result.get("ok") else 404)
            return
        self._send_json({"ok": False, "error": "Not found."}, status=404)

    def do_POST(self) -> None:
        endpoint = self.path.rstrip("/")
        if endpoint not in {
            "/simulate",
            "/uvlm-animation",
            "/aeroelastic-animation",
            "/cases/list",
            "/cases/save",
            "/cases/load",
            "/cases/delete",
            "/jobs/start",
            "/step-export",
            "/inventor-points-export",
        }:
            self._send_json({"ok": False, "error": "Not found."}, status=404)
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(size).decode("utf-8")
            payload = json.loads(raw_body) if raw_body else {}
            if endpoint == "/cases/list":
                result = list_saved_cases()
            elif endpoint == "/cases/save":
                result = save_case(payload)
            elif endpoint == "/cases/load":
                result = load_case(payload)
            elif endpoint == "/cases/delete":
                result = delete_case(payload)
            elif endpoint == "/jobs/start":
                result = start_simulation_job(payload)
            elif endpoint == "/step-export":
                result = generate_wing_step(payload)
            elif endpoint == "/inventor-points-export":
                result = generate_inventor_points_csv(payload)
            elif endpoint == "/aeroelastic-animation":
                result = run_aeroelastic_animation(payload)
            elif endpoint == "/uvlm-animation":
                result = run_uvlm_animation(payload)
            else:
                result = run_aero_simulation(payload)
            self._send_json(result)
        except Exception as exc:  # keep the UI alive even if the solver fails
            self._send_json(
                {
                    "ok": False,
                    "error": str(exc),
                    "solverUsed": "none",
                    "pterasoftwareAvailable": pterasoftware_available(),
                },
                status=500,
            )

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)


def _set_job_progress(job_id: str, percent: float, message: str) -> None:
    with _SIMULATION_JOBS_LOCK:
        job = _SIMULATION_JOBS.get(job_id)
        if job is None or job["state"] in {"complete", "failed"}:
            return
        job["state"] = "running"
        job["progress"] = max(job["progress"], min(99.0, float(percent)))
        job["message"] = message
        job["updatedAt"] = time.time()


def _run_simulation_job(job_id: str, kind: str, payload: dict[str, Any]) -> None:
    runners: dict[str, Callable[..., dict[str, Any]]] = {
        "lift": run_aero_simulation,
        "uvlm": run_uvlm_animation,
        "aeroelastic": run_aeroelastic_animation,
    }
    try:
        _set_job_progress(job_id, 1, "Preparing simulation")
        result = runners[kind](
            payload,
            progress_callback=lambda percent, message: _set_job_progress(
                job_id, percent, message
            ),
        )
        with _SIMULATION_JOBS_LOCK:
            job = _SIMULATION_JOBS[job_id]
            if result.get("ok"):
                job.update(
                    {
                        "state": "complete",
                        "progress": 100.0,
                        "message": "Simulation complete",
                        "result": result,
                    }
                )
            else:
                job.update(
                    {
                        "state": "failed",
                        "message": result.get("error") or "Simulation failed",
                        "error": result.get("error") or "Simulation failed",
                    }
                )
            job["updatedAt"] = time.time()
    except BaseException as exc:
        with _SIMULATION_JOBS_LOCK:
            job = _SIMULATION_JOBS[job_id]
            job.update(
                {
                    "state": "failed",
                    "message": str(exc) or type(exc).__name__,
                    "error": str(exc) or type(exc).__name__,
                    "updatedAt": time.time(),
                }
            )


def start_simulation_job(payload: dict[str, Any]) -> dict[str, Any]:
    kind = str(payload.get("kind") or "").lower()
    if kind not in {"lift", "uvlm", "aeroelastic"}:
        raise ValueError("Unknown simulation job type.")
    simulation_payload = payload.get("payload")
    if not isinstance(simulation_payload, dict):
        raise ValueError("Missing simulation payload.")

    job_id = uuid.uuid4().hex
    now = time.time()
    with _SIMULATION_JOBS_LOCK:
        _SIMULATION_JOBS[job_id] = {
            "id": job_id,
            "kind": kind,
            "state": "queued",
            "progress": 0.0,
            "message": "Queued",
            "result": None,
            "error": None,
            "createdAt": now,
            "updatedAt": now,
        }
        if len(_SIMULATION_JOBS) > 24:
            completed = sorted(
                (
                    job
                    for job in _SIMULATION_JOBS.values()
                    if job["state"] in {"complete", "failed"}
                ),
                key=lambda job: job["updatedAt"],
            )
            for old_job in completed[: max(0, len(_SIMULATION_JOBS) - 24)]:
                _SIMULATION_JOBS.pop(old_job["id"], None)

    threading.Thread(
        target=_run_simulation_job,
        args=(job_id, kind, simulation_payload),
        daemon=True,
    ).start()
    return {"ok": True, "jobId": job_id, "kind": kind}


def simulation_job_status(job_id: str) -> dict[str, Any]:
    with _SIMULATION_JOBS_LOCK:
        job = _SIMULATION_JOBS.get(job_id)
        if job is None:
            return {"ok": False, "error": "Simulation job not found."}
        result = {
            "ok": True,
            "jobId": job["id"],
            "kind": job["kind"],
            "state": job["state"],
            "progress": job["progress"],
            "message": job["message"],
            "error": job["error"],
        }
        if job["state"] == "complete":
            result["result"] = job["result"]
        return result


def _report_progress(
    progress_callback: ProgressCallback | None, percent: float, message: str
) -> None:
    if progress_callback is not None:
        progress_callback(percent, message)


def _run_solver_with_progress(
    solver: Any,
    num_steps: int,
    run_solver: Callable[[], None],
    progress_callback: ProgressCallback | None,
    *,
    start_percent: float = 12.0,
    end_percent: float = 88.0,
) -> None:
    if progress_callback is None:
        run_solver()
        return

    stop_monitor = threading.Event()

    def monitor() -> None:
        while not stop_monitor.wait(0.1):
            current_step = max(0, int(getattr(solver, "_current_step", 0) or 0))
            fraction = min(1.0, (current_step + 1) / max(1, num_steps))
            percent = start_percent + fraction * (end_percent - start_percent)
            _report_progress(
                progress_callback,
                percent,
                f"Solving timestep {min(current_step + 1, num_steps)} of {num_steps}",
            )

    monitor_thread = threading.Thread(target=monitor, daemon=True)
    monitor_thread.start()
    try:
        run_solver()
    finally:
        stop_monitor.set()
        monitor_thread.join(timeout=1.0)
    _report_progress(progress_callback, end_percent, "Solver timesteps complete")


def _case_slug(name: Any) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name or "").strip())
    slug = slug.strip("._-")
    return slug[:80] or "case"


def _case_directory(slug: str) -> Path:
    case_dir = (_SAVED_CASES_DIR / slug).resolve()
    root = _SAVED_CASES_DIR.resolve()
    if root not in case_dir.parents and case_dir != root:
        raise ValueError("Invalid case name.")
    return case_dir


def list_saved_cases() -> dict[str, Any]:
    _SAVED_CASES_DIR.mkdir(parents=True, exist_ok=True)
    cases: list[dict[str, Any]] = []
    for case_dir in sorted(_SAVED_CASES_DIR.iterdir(), key=lambda path: path.name.lower()):
        if not case_dir.is_dir():
            continue
        json_path = case_dir / "case.json"
        metadata: dict[str, Any] = {}
        if json_path.exists():
            try:
                with json_path.open("r", encoding="utf-8") as handle:
                    data = json.load(handle)
                metadata = data.get("caseMetadata", {}) if isinstance(data, dict) else {}
            except Exception:
                metadata = {}
        stat_path = json_path if json_path.exists() else case_dir
        cases.append(
            {
                "slug": case_dir.name,
                "name": metadata.get("name") or case_dir.name,
                "path": str(case_dir),
                "modifiedAt": stat_path.stat().st_mtime,
                "files": {
                    "json": str(json_path) if json_path.exists() else None,
                    "dat": str(case_dir / "case.dat") if (case_dir / "case.dat").exists() else None,
                    "udf": str(case_dir / "fluent_wing_motion.c") if (case_dir / "fluent_wing_motion.c").exists() else None,
                    "step": str(case_dir / "undeformed_wing_pair.step") if (case_dir / "undeformed_wing_pair.step").exists() else None,
                    "inventorPoints": str(case_dir / "wing_designer_control_points.csv") if (case_dir / "wing_designer_control_points.csv").exists() else None,
                    "csv": str(case_dir / "case_summary.csv") if (case_dir / "case_summary.csv").exists() else None,
                    "frameCsv": str(case_dir / "simulation_frames.csv") if (case_dir / "simulation_frames.csv").exists() else None,
                    "panelCsv": str(case_dir / "selected_frame_panel_loads.csv") if (case_dir / "selected_frame_panel_loads.csv").exists() else None,
                },
            }
        )
    return {"ok": True, "casesDirectory": str(_SAVED_CASES_DIR), "cases": cases}


def save_case(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("caseName") or "case").strip() or "case"
    slug = _case_slug(name)
    case_dir = _case_directory(slug)
    case_dir.mkdir(parents=True, exist_ok=True)

    dataset = payload.get("dataset")
    if not isinstance(dataset, dict):
        raise ValueError("Missing dataset.")

    dataset = dict(dataset)
    dataset["caseMetadata"] = {
        "name": name,
        "slug": slug,
        "savedDirectory": str(case_dir),
    }
    with (case_dir / "case.json").open("w", encoding="utf-8") as handle:
        json.dump(dataset, handle, indent=2, allow_nan=False)

    dat_text = str(payload.get("datText") or "")
    if dat_text:
        (case_dir / "case.dat").write_text(dat_text, encoding="utf-8")

    udf_text = str(payload.get("udfText") or "")
    if udf_text:
        (case_dir / "fluent_wing_motion.c").write_text(udf_text, encoding="utf-8")

    inventor_result = generate_inventor_points_csv(dataset)
    (case_dir / "wing_designer_control_points.csv").write_text(
        inventor_result["csvText"], encoding="utf-8"
    )

    step_result = generate_wing_step(dataset)
    (case_dir / "undeformed_wing_pair.step").write_text(
        step_result["stepText"], encoding="ascii"
    )

    csv_text = str(payload.get("csvText") or "")
    if csv_text:
        (case_dir / "case_summary.csv").write_text(csv_text, encoding="utf-8")

    frame_csv_text = str(payload.get("frameCsvText") or "")
    if frame_csv_text:
        (case_dir / "simulation_frames.csv").write_text(frame_csv_text, encoding="utf-8")

    panel_csv_text = str(payload.get("panelCsvText") or "")
    if panel_csv_text:
        (case_dir / "selected_frame_panel_loads.csv").write_text(panel_csv_text, encoding="utf-8")

    readme_text = str(payload.get("readmeText") or "")
    if readme_text:
        (case_dir / "README_case.md").write_text(readme_text, encoding="utf-8")

    listing = list_saved_cases()
    listing.update(
        {
            "saved": True,
            "caseName": name,
            "caseSlug": slug,
            "casePath": str(case_dir),
        }
    )
    return listing


def load_case(payload: dict[str, Any]) -> dict[str, Any]:
    slug = _case_slug(payload.get("caseSlug") or payload.get("caseName"))
    case_dir = _case_directory(slug)
    json_path = case_dir / "case.json"
    if not json_path.exists():
        raise FileNotFoundError(f"Case not found: {slug}")
    with json_path.open("r", encoding="utf-8") as handle:
        dataset = json.load(handle)
    dat_text = (case_dir / "case.dat").read_text(encoding="utf-8") if (case_dir / "case.dat").exists() else ""
    udf_text = (
        (case_dir / "fluent_wing_motion.c").read_text(encoding="utf-8")
        if (case_dir / "fluent_wing_motion.c").exists()
        else ""
    )
    step_text = (
        (case_dir / "undeformed_wing_pair.step").read_text(encoding="ascii")
        if (case_dir / "undeformed_wing_pair.step").exists()
        else ""
    )
    inventor_points_path = case_dir / "wing_designer_control_points.csv"
    if not inventor_points_path.exists():
        inventor_points_path = case_dir / "inventor_udf_coordinates.csv"
    inventor_points_text = (
        inventor_points_path.read_text(encoding="utf-8")
        if inventor_points_path.exists()
        else ""
    )
    csv_text = (
        (case_dir / "case_summary.csv").read_text(encoding="utf-8")
        if (case_dir / "case_summary.csv").exists()
        else ""
    )
    frame_csv_text = (
        (case_dir / "simulation_frames.csv").read_text(encoding="utf-8")
        if (case_dir / "simulation_frames.csv").exists()
        else ""
    )
    panel_csv_text = (
        (case_dir / "selected_frame_panel_loads.csv").read_text(encoding="utf-8")
        if (case_dir / "selected_frame_panel_loads.csv").exists()
        else ""
    )
    return {
        "ok": True,
        "caseName": dataset.get("caseMetadata", {}).get("name") or slug,
        "caseSlug": slug,
        "casePath": str(case_dir),
        "dataset": dataset,
        "datText": dat_text,
        "udfText": udf_text,
        "stepText": step_text,
        "inventorPointsText": inventor_points_text,
        "csvText": csv_text,
        "frameCsvText": frame_csv_text,
        "panelCsvText": panel_csv_text,
    }


def delete_case(payload: dict[str, Any]) -> dict[str, Any]:
    slug = _case_slug(payload.get("caseSlug") or payload.get("caseName"))
    case_dir = _case_directory(slug)
    if not case_dir.exists():
        return list_saved_cases()
    for child in case_dir.iterdir():
        if child.is_file():
            child.unlink()
    case_dir.rmdir()
    listing = list_saved_cases()
    listing.update({"deleted": True, "caseSlug": slug})
    return listing


def run_aero_simulation(
    payload: dict[str, Any], progress_callback: ProgressCallback | None = None
) -> dict[str, Any]:
    _report_progress(progress_callback, 8, "Computing geometry and motion")
    metrics = payload.get("metrics", {})
    motion = payload.get("motion", {})
    structure = payload.get("structure", {})
    solver_settings = payload.get("solver", {})

    rho = _bounded_number(solver_settings.get("rho"), 1.225, 0.05, 5.0)
    pitch_angle_deg = _bounded_number(
        solver_settings.get("pitchAngleDeg"), 12.0, -30.0, 45.0
    )
    solver_mode = str(solver_settings.get("mode", "auto")).lower()

    area_half = _positive_number(_first(metrics, "area", "halfWingAreaM2"), 1e-9)
    area_full = _positive_number(
        _first(metrics, "fullArea", "fullWingAreaM2"), 2 * area_half
    )
    span = _positive_number(_first(metrics, "span", "semiSpanM"), 1e-9)
    mean_chord = _positive_number(_first(metrics, "meanChord", "meanChordM"), 1e-9)
    root_chord = _positive_number(_first(metrics, "rootChord", "rootChordM"), mean_chord)
    tip_chord = _positive_number(_first(metrics, "tipChord", "tipChordM"), mean_chord)
    root_upper_chord = _root_upper_chord_coordinate(metrics, root_chord)
    aspect_ratio = _positive_number(metrics.get("aspectRatio"), 1.0)
    chord_data = list(metrics.get("chordData") or [])

    flap_angle_rad = math.radians(
        _bounded_number(motion.get("flapAngleDeg"), 0.0, 0.0, 90.0)
    )
    flapping_rate_hz = _bounded_number(motion.get("flappingRateHz"), 0.0, 0.0, 500.0)
    twist_angle_deg = _bounded_number(motion.get("twistAngleDeg"), 0.0, -90.0, 90.0)
    camber_angle_deg = _bounded_number(motion.get("camberAngleDeg"), 0.0, 0.0, 45.0)

    chord_moments = _integrate_chord_moments(chord_data, span, area_half)
    v_rms = _flapping_rms_velocity(flap_angle_rad, flapping_rate_hz, chord_moments)
    dynamic_pressure = 0.5 * rho * v_rms * v_rms
    reynolds = rho * v_rms * mean_chord / AIR_DYNAMIC_VISCOSITY

    carbon = _carbon_effects(structure, span, area_half, dynamic_pressure)
    effective_camber_deg = camber_angle_deg * carbon["camberEfficiency"]
    effective_twist_deg = twist_angle_deg * carbon["twistEfficiency"]
    effective_alpha_deg = _bounded_number(
        pitch_angle_deg + 0.35 * effective_camber_deg + 0.18 * effective_twist_deg,
        pitch_angle_deg,
        -25.0,
        35.0,
    )
    calculation_details = _base_calculation_details(
        area_half=area_half,
        area_full=area_full,
        span=span,
        mean_chord=mean_chord,
        root_chord=root_chord,
        tip_chord=tip_chord,
        aspect_ratio=aspect_ratio,
        flap_angle_rad=flap_angle_rad,
        flapping_rate_hz=flapping_rate_hz,
        chord_moments=chord_moments,
        v_rms=v_rms,
        rho=rho,
        dynamic_pressure=dynamic_pressure,
        reynolds=reynolds,
        pitch_angle_deg=pitch_angle_deg,
        camber_angle_deg=camber_angle_deg,
        twist_angle_deg=twist_angle_deg,
        carbon=carbon,
        effective_camber_deg=effective_camber_deg,
        effective_twist_deg=effective_twist_deg,
        effective_alpha_deg=effective_alpha_deg,
    )

    fallback = _quasi_steady_result(
        rho=rho,
        area_full=area_full,
        aspect_ratio=aspect_ratio,
        v_rms=v_rms,
        dynamic_pressure=dynamic_pressure,
        reynolds=reynolds,
        effective_alpha_deg=effective_alpha_deg,
        carbon_drag_n=carbon["rodDragN"],
    )
    fallback.update(
        {
            "ok": True,
            "solverUsed": "quasi-steady fallback",
            "pterasoftwareAvailable": pterasoftware_available(),
            "rhoKgM3": rho,
            "pitchAngleDeg": pitch_angle_deg,
            "effectiveAlphaDeg": effective_alpha_deg,
            "effectiveCamberDeg": effective_camber_deg,
            "camberModel": "boundary-pinned membrane bulge",
            "membraneInitialPeakM": _membrane_bulge_peak(
                root_chord, tip_chord, camber_angle_deg
            )["rise"],
            "effectiveTwistDeg": effective_twist_deg,
            "barStiffnessIndex": carbon["stiffnessIndex"],
            "barCamberEfficiency": carbon["camberEfficiency"],
            "barTwistEfficiency": carbon["twistEfficiency"],
            "carbonRodDragN": carbon["rodDragN"],
            "notes": [
                "Rough hover estimate using RMS flapping speed.",
                "Carbon bars are approximated as stiffness and parasite-drag corrections.",
            ],
        }
    )
    fallback["calculationDetails"] = calculation_details + _fallback_calculation_details(
        fallback, aspect_ratio=aspect_ratio, area_full=area_full
    )

    if solver_mode == "fast":
        _report_progress(progress_callback, 95, "Finalizing lift estimate")
        return fallback

    if v_rms <= 1e-6:
        fallback["notes"].append("PteraSoftware skipped because equivalent speed is zero.")
        _report_progress(progress_callback, 95, "Finalizing lift estimate")
        return fallback

    _report_progress(progress_callback, 42, "Running steady Ptera lift check")
    ptera_result, ptera_issue = _try_pterasoftware_isolated(
        span=span,
        root_chord=root_chord,
        tip_chord=tip_chord,
        mean_chord=mean_chord,
        area_full=area_full,
        aspect_ratio=aspect_ratio,
        rho=rho,
        v_rms=v_rms,
        effective_alpha_deg=effective_alpha_deg,
        effective_camber_deg=effective_camber_deg,
        effective_twist_deg=effective_twist_deg,
        carbon_drag_n=carbon["rodDragN"],
    )
    if ptera_result is not None:
        ptera_result.update(
            {
                "ok": True,
                "rhoKgM3": rho,
                "pitchAngleDeg": pitch_angle_deg,
                "effectiveAlphaDeg": effective_alpha_deg,
                "effectiveCamberDeg": effective_camber_deg,
                "camberModel": "boundary-pinned membrane bulge",
                "membraneInitialPeakM": _membrane_bulge_peak(
                    root_chord, tip_chord, camber_angle_deg
                )["rise"],
                "effectiveTwistDeg": effective_twist_deg,
                "barStiffnessIndex": carbon["stiffnessIndex"],
                "barCamberEfficiency": carbon["camberEfficiency"],
                "barTwistEfficiency": carbon["twistEfficiency"],
                "carbonRodDragN": carbon["rodDragN"],
                "notes": [
                    "PteraSoftware steady VLM run at equivalent RMS flapping speed.",
                    "Planform is reduced to root/tip cross sections for this first pass.",
                ],
            }
        )
        ptera_result["calculationDetails"] = (
            calculation_details + _ptera_calculation_details(ptera_result)
        )
        _report_progress(progress_callback, 95, "Finalizing lift result")
        return ptera_result

    fallback["notes"].insert(
        0,
        f"PteraSoftware steady check failed safely; fallback used. {ptera_issue}"
        if ptera_issue
        else "PteraSoftware was unavailable or failed; fallback used.",
    )
    _report_progress(progress_callback, 95, "Finalizing fallback lift result")
    return fallback


def run_uvlm_animation(
    payload: dict[str, Any], progress_callback: ProgressCallback | None = None
) -> dict[str, Any]:
    if os.environ.get("HB_UVLM_CHILD") != "1":
        return _run_uvlm_subprocess(payload, progress_callback)

    _report_progress(progress_callback, 3, "Preparing true UVLM geometry")
    if not pterasoftware_available():
        return {
            "ok": False,
            "error": "Ptera Software is not installed in this Python environment.",
            "solverUsed": "none",
            "pterasoftwareAvailable": False,
        }

    metrics = payload.get("metrics", {})
    motion = payload.get("motion", {})
    solver_settings = payload.get("solver", {})

    area_half = _positive_number(_first(metrics, "area", "halfWingAreaM2"), 1e-9)
    area_full = _positive_number(
        _first(metrics, "fullArea", "fullWingAreaM2"), 2.0 * area_half
    )
    span = _positive_number(_first(metrics, "span", "semiSpanM"), 1e-9)
    mean_chord = _positive_number(_first(metrics, "meanChord", "meanChordM"), 1e-9)
    root_chord = _positive_number(_first(metrics, "rootChord", "rootChordM"), mean_chord)
    tip_chord = _positive_number(_first(metrics, "tipChord", "tipChordM"), mean_chord)
    root_upper_chord = _root_upper_chord_coordinate(metrics, root_chord)

    rho = _bounded_number(solver_settings.get("rho"), 1.225, 0.05, 5.0)
    flap_angle_deg = _bounded_number(motion.get("flapAngleDeg"), 0.0, 0.0, 85.0)
    flapping_rate_hz = _bounded_number(motion.get("flappingRateHz"), 25.0, 0.1, 500.0)
    twist_angle_deg = _bounded_number(motion.get("twistAngleDeg"), 0.0, 0.0, 85.0)
    phase_deg = _bounded_number(motion.get("phaseDeg"), 90.0, -180.0, 180.0)
    camber_angle_deg = _bounded_number(motion.get("camberAngleDeg"), 0.0, 0.0, 45.0)
    wing_gap = _positive_number(motion.get("wingGapM"), 0.030)
    uvlm_cycles = int(
        round(
            _bounded_number(
                solver_settings.get("uvlmCycles"),
                PTERA_UVLM_DEFAULT_CYCLES,
                1,
                5,
            )
        )
    )
    uvlm_steps_per_cycle = int(
        round(
            _bounded_number(
                solver_settings.get("uvlmStepsPerCycle"),
                PTERA_UVLM_STEPS_PER_CYCLE,
                9,
                25,
            )
        )
    )
    uvlm_max_wake_rows = int(
        round(
            _bounded_number(
                solver_settings.get("uvlmWakeRows"),
                PTERA_UVLM_DEFAULT_MAX_WAKE_ROWS,
                4,
                80,
            )
        )
    )
    uvlm_freestream_mps = _bounded_number(
        solver_settings.get("uvlmFreestreamMps"),
        PTERA_UVLM_DEFAULT_FREESTREAM_MPS,
        0.02,
        3.0,
    )
    flow_condition = _flow_condition_from_solver(solver_settings)

    period = 1.0 / flapping_rate_hz
    flap_period = period if abs(flap_angle_deg) > 1e-9 else 0.0
    flap_phase_left = 180.0 if abs(flap_angle_deg) > 1e-9 else 0.0
    twist_period = period if abs(twist_angle_deg) > 1e-9 else 0.0
    twist_phase = phase_deg if abs(twist_angle_deg) > 1e-9 else 0.0
    num_steps = uvlm_cycles * (uvlm_steps_per_cycle - 1) + 1
    delta_time = period / (uvlm_steps_per_cycle - 1)
    duration_s = delta_time * (num_steps - 1)
    airfoil_name = _membrane_bulge_label(camber_angle_deg)

    try:
        _report_progress(progress_callback, 5, "Building true UVLM wing geometry")
        import pterasoftware as ps

        right_root_airfoil = _make_membrane_bulge_airfoil(ps, camber_angle_deg, 0.0)
        right_mid_airfoil = _make_membrane_bulge_airfoil(ps, camber_angle_deg, 0.5)
        right_tip_airfoil = _make_membrane_bulge_airfoil(ps, camber_angle_deg, 1.0)

        right_root = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=right_root_airfoil,
            num_spanwise_panels=max(1, PTERA_SPANWISE_PANELS // 2),
            chord=root_chord,
            Lp_Wcsp_Lpp=(0.0, 0.0, 0.0),
            spanwise_spacing="cosine",
        )
        right_mid = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=right_mid_airfoil,
            num_spanwise_panels=max(1, PTERA_SPANWISE_PANELS // 2),
            chord=0.5 * (root_chord + tip_chord),
            Lp_Wcsp_Lpp=(0.0, 0.5 * span, 0.0),
            spanwise_spacing="cosine",
        )
        right_tip = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=right_tip_airfoil,
            num_spanwise_panels=None,
            chord=tip_chord,
            Lp_Wcsp_Lpp=(0.0, 0.5 * span, 0.0),
        )
        right_wing = ps.geometry.wing.Wing(
            wing_cross_sections=[right_root, right_mid, right_tip],
            name="right true UVLM wing",
            Ler_Gs_Cgs=(0.0, 0.5 * wing_gap, 0.0),
            symmetric=False,
            num_chordwise_panels=PTERA_CHORDWISE_PANELS,
            chordwise_spacing="cosine",
        )

        # Ptera Software requires each WingCrossSection to advance in positive local
        # span. The left side is therefore built from outer tip to inner root and
        # rotated about the inner-root hinge using rotationPointOffset_Gs_Ler.
        left_tip = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=right_tip_airfoil,
            num_spanwise_panels=max(1, PTERA_SPANWISE_PANELS // 2),
            chord=tip_chord,
            Lp_Wcsp_Lpp=(0.0, 0.0, 0.0),
            spanwise_spacing="cosine",
        )
        left_mid = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=right_mid_airfoil,
            num_spanwise_panels=max(1, PTERA_SPANWISE_PANELS // 2),
            chord=0.5 * (root_chord + tip_chord),
            Lp_Wcsp_Lpp=(0.0, 0.5 * span, 0.0),
            spanwise_spacing="cosine",
        )
        left_root = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=right_root_airfoil,
            num_spanwise_panels=None,
            chord=root_chord,
            Lp_Wcsp_Lpp=(0.0, 0.5 * span, 0.0),
        )
        left_wing = ps.geometry.wing.Wing(
            wing_cross_sections=[left_tip, left_mid, left_root],
            name="left true UVLM wing",
            Ler_Gs_Cgs=(0.0, -0.5 * wing_gap - span, 0.0),
            symmetric=False,
            num_chordwise_panels=PTERA_CHORDWISE_PANELS,
            chordwise_spacing="cosine",
        )

        airplane = ps.geometry.airplane.Airplane(
            wings=[right_wing, left_wing],
            name="Hummingbird true UVLM pair",
            s_ref=area_full,
            c_ref=mean_chord,
            b_ref=2.0 * span + wing_gap,
        )

        _report_progress(progress_callback, 8, "Building true UVLM motion")
        right_wcs_movements = [
            ps.movements.wing_cross_section_movement.WingCrossSectionMovement(
                right_root
            ),
            ps.movements.wing_cross_section_movement.WingCrossSectionMovement(
                right_mid,
                ampAngles_Wcsp_to_Wcs_ixyz=(0.0, 0.5 * twist_angle_deg, 0.0),
                periodAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_period, 0.0),
                phaseAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_phase, 0.0),
            ),
            ps.movements.wing_cross_section_movement.WingCrossSectionMovement(
                right_tip,
                ampAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_angle_deg, 0.0),
                periodAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_period, 0.0),
                phaseAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_phase, 0.0),
            ),
        ]
        left_wcs_movements = [
            ps.movements.wing_cross_section_movement.WingCrossSectionMovement(left_tip),
            ps.movements.wing_cross_section_movement.WingCrossSectionMovement(
                left_mid,
                ampAngles_Wcsp_to_Wcs_ixyz=(0.0, 0.5 * twist_angle_deg, 0.0),
                periodAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_period, 0.0),
                phaseAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_phase, 0.0),
            ),
            ps.movements.wing_cross_section_movement.WingCrossSectionMovement(
                left_root,
                ampAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_angle_deg, 0.0),
                periodAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_period, 0.0),
                phaseAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_phase, 0.0),
            ),
        ]

        right_movement = ps.movements.wing_movement.WingMovement(
            base_wing=right_wing,
            wing_cross_section_movements=right_wcs_movements,
            ampAngles_Gs_to_Wn_ixyz=(flap_angle_deg, 0.0, 0.0),
            periodAngles_Gs_to_Wn_ixyz=(flap_period, 0.0, 0.0),
            phaseAngles_Gs_to_Wn_ixyz=(0.0, 0.0, 0.0),
            rotationPointOffset_Gs_Ler=(0.0, 0.0, 0.0),
        )
        left_movement = ps.movements.wing_movement.WingMovement(
            base_wing=left_wing,
            wing_cross_section_movements=left_wcs_movements,
            ampAngles_Gs_to_Wn_ixyz=(flap_angle_deg, 0.0, 0.0),
            periodAngles_Gs_to_Wn_ixyz=(flap_period, 0.0, 0.0),
            phaseAngles_Gs_to_Wn_ixyz=(flap_phase_left, 0.0, 0.0),
            rotationPointOffset_Gs_Ler=(0.0, span, 0.0),
        )
        airplane_movement = ps.movements.airplane_movement.AirplaneMovement(
            base_airplane=airplane,
            wing_movements=[right_movement, left_movement],
        )
        operating_point = ps.operating_point.OperatingPoint(
            rho=rho,
            vCg__E=uvlm_freestream_mps,
            alpha=float(flow_condition["alphaDeg"]),
            beta=0.0,
        )
        operating_point_movement = (
            ps.movements.operating_point_movement.OperatingPointMovement(
                base_operating_point=operating_point
            )
        )
        movement = ps.movements.movement.Movement(
            airplane_movements=[airplane_movement],
            operating_point_movement=operating_point_movement,
            delta_time=delta_time,
            num_steps=num_steps,
            max_wake_rows=uvlm_max_wake_rows,
        )
        unsteady_problem = ps.problems.UnsteadyProblem(
            movement=movement,
            only_final_results=False,
        )
        _report_progress(progress_callback, 10, "Initializing true UVLM solver")
        solver = ps.unsteady_ring_vortex_lattice_method.UnsteadyRingVortexLatticeMethodSolver(
            unsteady_problem=unsteady_problem
        )

        # Ptera Software's solver prints a progress bar. Capture it so the local API
        # stays quiet while Streamlit is running.
        _report_progress(progress_callback, 12, "Starting true UVLM timesteps")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            _run_solver_with_progress(
                solver,
                num_steps,
                lambda: solver.run(prescribed_wake=True),
                progress_callback,
            )

        _report_progress(progress_callback, 91, "Serializing UVLM frames and wake")
        frames = _serialize_uvlm_frames(unsteady_problem, delta_time)
        final_mean_forces = (
            _vector_to_list(unsteady_problem.finalMeanForces_W[0])
            if unsteady_problem.finalMeanForces_W
            else [0.0, 0.0, 0.0]
        )
        final_rms_forces = (
            _vector_to_list(unsteady_problem.finalRmsForces_W[0])
            if unsteady_problem.finalRmsForces_W
            else [0.0, 0.0, 0.0]
        )

        _report_progress(progress_callback, 98, "Finalizing true UVLM result")
        return {
            "ok": True,
            "solverUsed": "PteraSoftware unsteady ring UVLM",
            "pterasoftwareAvailable": True,
            "motionLaw": "simple harmonic sine",
            "motionEquation": "phi(t)=Phi*sin(2*pi*f*t); theta(t)=Theta*sin(2*pi*f*t+psi)",
            "airfoil": airfoil_name,
            "camberModel": "boundary-pinned membrane bulge",
            "membraneInitialPeakM": _membrane_bulge_peak(
                root_chord, tip_chord, camber_angle_deg
            )["rise"],
            "numSteps": num_steps,
            "numCycles": uvlm_cycles,
            "stepsPerCycle": uvlm_steps_per_cycle,
            "deltaTimeS": delta_time,
            "periodS": period,
            "durationS": duration_s,
            "spanwisePanelsPerWing": PTERA_SPANWISE_PANELS,
            "chordwisePanelsPerWing": PTERA_CHORDWISE_PANELS,
            "maxWakeRows": uvlm_max_wake_rows,
            "freestreamMps": uvlm_freestream_mps,
            "flightCondition": {
                "freestreamDirection": flow_condition["freestreamDirection"],
                "freestreamDirectionLabel": flow_condition["freestreamDirectionLabel"],
                "gravityOn": flow_condition["gravityOn"],
                "description": f"Ptera True UVLM {flow_condition['description']}",
            },
            "finalMeanForcesW": final_mean_forces,
            "finalRmsForcesW": final_rms_forces,
            "finalMeanLiftN": max(0.0, -final_mean_forces[2]),
            "finalRmsLiftN": abs(final_rms_forces[2]),
            "frames": frames,
            "notes": [
                "True Ptera Software UnsteadyRingVortexLatticeMethodSolver result.",
                "Geometry uses explicit left and right non-symmetric wings so flapping can leave the symmetry plane.",
                "The chamber/root and outer membrane boundaries remain straight; the initial protrusion is distributed across the interior membrane.",
            ],
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "solverUsed": "PteraSoftware unsteady ring UVLM",
            "pterasoftwareAvailable": True,
        }


def _payload_with_aeroelastic_backend(
    payload: dict[str, Any], backend: str
) -> dict[str, Any]:
    cloned = copy.deepcopy(payload)
    cloned.setdefault("solver", {})["aeroelasticBackend"] = backend
    return cloned


def _slice_progress(
    progress_callback: ProgressCallback | None,
    start: float,
    end: float,
    prefix: str,
) -> ProgressCallback | None:
    if progress_callback is None:
        return None

    def _wrapped(percent: float, message: str) -> None:
        span = max(0.0, end - start)
        _report_progress(
            progress_callback,
            start + span * max(0.0, min(100.0, float(percent))) / 100.0,
            f"{prefix}: {message}",
        )

    return _wrapped


def _wing_mean_y(wing: dict[str, Any]) -> float:
    values: list[float] = []
    grid = wing.get("gridVertices")
    if isinstance(grid, list):
        for row in grid:
            if isinstance(row, list):
                values.extend(
                    float(vertex[1])
                    for vertex in row
                    if isinstance(vertex, list) and len(vertex) >= 2
                )
    for panel in wing.get("panels") or []:
        for corner in panel.get("corners") or []:
            if isinstance(corner, list) and len(corner) >= 2:
                values.append(float(corner[1]))
    return sum(values) / max(len(values), 1)


def _sorted_wings_by_side(frame: dict[str, Any]) -> list[dict[str, Any]]:
    wings = [wing for wing in frame.get("wings") or [] if isinstance(wing, dict)]
    return sorted(wings, key=_wing_mean_y, reverse=True)


def _panel_key(panel: dict[str, Any]) -> tuple[int, int]:
    return (
        int(panel.get("spanIndex", -1) if panel.get("spanIndex") is not None else -1),
        int(panel.get("chordIndex", -1) if panel.get("chordIndex") is not None else -1),
    )


def _vector3(value: Any) -> list[float]:
    if not isinstance(value, list | tuple):
        return [0.0, 0.0, 0.0]
    out: list[float] = []
    for index in range(3):
        try:
            component = float(value[index])
        except (IndexError, TypeError, ValueError):
            component = 0.0
        out.append(component if math.isfinite(component) else 0.0)
    return out


def _vec_sub(a: list[float], b: list[float]) -> list[float]:
    return [a[index] - b[index] for index in range(3)]


def _vec_cross(a: list[float], b: list[float]) -> list[float]:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def _vec_dot(a: list[float], b: list[float]) -> float:
    return sum(a[index] * b[index] for index in range(3))


def _vec_norm(a: list[float]) -> float:
    return math.sqrt(max(0.0, _vec_dot(a, a)))


def _quad_area_normal(corners: Any) -> tuple[float, list[float]]:
    if not isinstance(corners, list) or len(corners) < 4:
        return 1e-12, [0.0, 0.0, 1.0]
    a, b, c, d = [_vector3(corner) for corner in corners[:4]]
    normal_abc = _vec_cross(_vec_sub(b, a), _vec_sub(c, a))
    normal_acd = _vec_cross(_vec_sub(c, a), _vec_sub(d, a))
    area_vec = [
        0.5 * (normal_abc[index] + normal_acd[index])
        for index in range(3)
    ]
    area = _vec_norm(area_vec)
    if area <= 1e-12:
        return 1e-12, [0.0, 0.0, 1.0]
    return area, [component / area for component in area_vec]


def _reproject_panel_load_on_deformed_geometry(
    fluid_panel: dict[str, Any],
    deformation_panel: dict[str, Any],
) -> bool:
    deformed_corners = deformation_panel.get("corners")
    if not isinstance(deformed_corners, list):
        return False

    original_force = _vector3(fluid_panel.get("forceW"))
    original_force_mag = _vec_norm(original_force)
    original_area = max(float(fluid_panel.get("areaM2") or 0.0), 1e-12)
    deformed_area, deformed_normal = _quad_area_normal(deformed_corners)
    if original_force_mag > 1e-12 and _vec_dot(deformed_normal, original_force) < 0.0:
        deformed_normal = [-component for component in deformed_normal]

    pressure = float(fluid_panel.get("resultantPressurePa") or 0.0)
    if not math.isfinite(pressure) or pressure <= 0.0:
        pressure = original_force_mag / original_area
    new_force_mag = pressure * deformed_area
    new_force = [component * new_force_mag for component in deformed_normal]
    raw_lift = -new_force[2]
    resultant_pressure = _vec_norm(new_force) / max(deformed_area, 1e-12)

    fluid_panel["corners"] = copy.deepcopy(deformed_corners)
    fluid_panel["areaM2"] = deformed_area
    fluid_panel["forceW"] = [float(component) for component in new_force]
    fluid_panel["resultantPressurePa"] = resultant_pressure
    fluid_panel["signedLiftPressurePa"] = raw_lift / max(deformed_area, 1e-12)
    fluid_panel["usefulLiftPressurePa"] = max(0.0, raw_lift) / max(deformed_area, 1e-12)
    fluid_panel["horizontalPressurePa"] = math.hypot(new_force[0], new_force[1]) / max(
        deformed_area, 1e-12
    )
    fluid_panel["inducedDragPressurePa"] = -new_force[0] / max(deformed_area, 1e-12)
    fluid_panel["sidePressurePa"] = new_force[1] / max(deformed_area, 1e-12)
    fluid_panel["rawLiftN"] = raw_lift
    fluid_panel["loadReprojectedFromPtera"] = True
    return True


def _recompute_frame_panel_loads(frame: dict[str, Any]) -> None:
    total_force = [0.0, 0.0, 0.0]
    for wing in frame.get("wings") or []:
        for panel in wing.get("panels") or []:
            force = _vector3(panel.get("forceW"))
            for axis in range(3):
                total_force[axis] += force[axis]
    frame["forceW"] = [float(component) for component in total_force]
    frame["liftN"] = max(0.0, -total_force[2])


def _recompute_animation_load_summary(result: dict[str, Any]) -> None:
    frames = result.get("frames") or []
    raw_values: list[float] = []
    for frame in frames:
        _recompute_frame_panel_loads(frame)
        for wing in frame.get("wings") or []:
            for panel in wing.get("panels") or []:
                raw_values.append(float(panel.get("rawLiftN") or 0.0))

    max_abs_value = max([abs(value) for value in raw_values] + [1e-12])
    for frame in frames:
        for wing in frame.get("wings") or []:
            for panel in wing.get("panels") or []:
                raw_lift = float(panel.get("rawLiftN") or 0.0)
                panel["value"] = max(
                    0.0,
                    min(1.0, 0.5 + 0.5 * raw_lift / max_abs_value),
                )

    steps_per_cycle = int(result.get("stepsPerCycle") or len(frames) or 1)
    final_window = frames[-max(1, steps_per_cycle):] if frames else []
    if final_window:
        mean_force = [
            sum(_vector3(frame.get("forceW"))[axis] for frame in final_window)
            / len(final_window)
            for axis in range(3)
        ]
    else:
        mean_force = [0.0, 0.0, 0.0]
    result["finalMeanForcesW"] = [float(component) for component in mean_force]
    result["finalMeanLiftN"] = max(0.0, -mean_force[2])


def _replace_fluid_wing_surface_with_deformation(
    fluid_wing: dict[str, Any], deformation_wing: dict[str, Any]
) -> int:
    replacements = 0
    if isinstance(deformation_wing.get("gridVertices"), list):
        fluid_wing["gridVertices"] = copy.deepcopy(deformation_wing["gridVertices"])

    fluid_panels = fluid_wing.get("panels") or []
    deformation_panels = deformation_wing.get("panels") or []
    deformation_by_key = {
        _panel_key(panel): panel
        for panel in deformation_panels
        if _panel_key(panel) != (-1, -1)
    }
    for index, fluid_panel in enumerate(fluid_panels):
        source_panel = deformation_by_key.get(_panel_key(fluid_panel))
        if source_panel is None and index < len(deformation_panels):
            source_panel = deformation_panels[index]
        if source_panel and isinstance(source_panel.get("corners"), list):
            if _reproject_panel_load_on_deformed_geometry(fluid_panel, source_panel):
                replacements += 1
    return replacements


def _animation_summary_for_comparison(result: dict[str, Any]) -> dict[str, Any]:
    frames = result.get("frames") or []
    panel_pressures: list[float] = []
    useful_pressures: list[float] = []
    peak_lift = 0.0
    for frame in frames:
        peak_lift = max(peak_lift, abs(float(frame.get("liftN") or 0.0)))
        for wing in frame.get("wings") or []:
            for panel in wing.get("panels") or []:
                panel_pressures.append(abs(float(panel.get("resultantPressurePa") or 0.0)))
                useful_pressures.append(abs(float(panel.get("usefulLiftPressurePa") or 0.0)))

    regularization = result.get("surfaceRegularization") or {}
    final_lift = float(result.get("finalMeanLiftN") or 0.0)
    return {
        "solverUsed": result.get("solverUsed") or "",
        "coordinateMode": result.get("coordinateMode") or "",
        "frames": len(frames),
        "wakeRows": int(result.get("maxWakeRows") or 0),
        "finalMeanLiftN": final_lift,
        "finalMeanLiftGf": final_lift / 9.80665 * 1000.0,
        "finalMeanForcesW": result.get("finalMeanForcesW") or [0.0, 0.0, 0.0],
        "peakFrameLiftN": peak_lift,
        "peakFrameLiftGf": peak_lift / 9.80665 * 1000.0,
        "peakResultantPressurePa": max(panel_pressures + [0.0]),
        "peakUsefulLiftPressurePa": max(useful_pressures + [0.0]),
        "stressProxyPa": max(panel_pressures + [0.0]),
        "maxMembraneDeflectionM": float(
            regularization.get("maxPressureMembraneDeflectionM")
            or result.get("maxAbsVerticalM")
            or result.get("maxDeformation")
            or 0.0
        ),
        "forceSteps": int(regularization.get("sharpyUnsteadyForceTimesteps") or 0),
        "forceModel": result.get("forceModel") or "",
        "flightCondition": result.get("flightCondition") or {},
    }


def _merge_ptera_fluid_with_sharpy_deformation(
    ptera_result: dict[str, Any],
    sharpy_result: dict[str, Any],
    metrics: dict[str, Any],
) -> dict[str, Any]:
    merged = copy.deepcopy(ptera_result)
    merged_frames = merged.get("frames") or []
    sharpy_frames = sharpy_result.get("frames") or []
    frame_count = min(len(merged_frames), len(sharpy_frames))
    replacement_count = 0

    for frame_index in range(frame_count):
        fluid_wings = _sorted_wings_by_side(merged_frames[frame_index])
        deformation_wings = _sorted_wings_by_side(sharpy_frames[frame_index])
        for fluid_wing, deformation_wing in zip(fluid_wings, deformation_wings):
            replacement_count += _replace_fluid_wing_surface_with_deformation(
                fluid_wing, deformation_wing
            )
        _recompute_frame_panel_loads(merged_frames[frame_index])

    _recompute_animation_load_summary(merged)

    sharpy_regularization = copy.deepcopy(sharpy_result.get("surfaceRegularization") or {})
    ptera_regularization = copy.deepcopy(ptera_result.get("surfaceRegularization") or {})
    merged["solverUsed"] = "Hybrid: PteraSoftware loads reprojected on SHARPy deformation"
    merged["coordinateMode"] = "ptera-sharpy-hybrid"
    merged["fluidSource"] = "PteraSoftware aeroelastic unsteady ring UVLM pressure/wake basis"
    merged["deformationSource"] = "SHARPy Docker prescribed UVLM pressure-membrane replay"
    merged["forceModel"] = (
        "PteraSoftware panel pressure loads reprojected onto SHARPy-deformed panels; "
        "PteraSoftware wake retained for fluid visualization"
    )
    merged["surfaceRegularization"] = {
        **ptera_regularization,
        **sharpy_regularization,
        "hybridMode": True,
        "hybridLoadModel": "ptera-pressure-reprojected-on-sharpy-surface",
        "fluidSource": merged["fluidSource"],
        "deformationSource": merged["deformationSource"],
        "pteraWakeRows": int(ptera_result.get("maxWakeRows") or 0),
        "surfacePanelsReplaced": replacement_count,
        "loadPanelsReprojected": replacement_count,
        "surfaceFrameCount": frame_count,
    }
    merged["maxDeformation"] = float(
        sharpy_regularization.get("maxPressureMembraneDeflectionM")
        or sharpy_result.get("maxAbsVerticalM")
        or ptera_result.get("maxDeformation")
        or 0.0
    )
    merged["hybridComparison"] = {
        "mode": "ptera-loads-on-sharpy-deformed-geometry",
        "applied": _animation_summary_for_comparison(merged),
        "pteraOriginal": _animation_summary_for_comparison(ptera_result),
        "sharpyOriginal": _animation_summary_for_comparison(sharpy_result),
        "notes": [
            "The applied hybrid result uses SHARPy-derived wing surface coordinates for deformation and UDF export.",
            "PteraSoftware panel pressure magnitudes are reprojected onto the SHARPy-deformed panel normals and areas, so reported forces/lift change with the SHARPy shape.",
            "The PteraSoftware wake is retained for fluid visualization; a full Ptera internal solve on arbitrary SHARPy panel grids is not implemented.",
            "The stress proxy is UVLM panel resultant force divided by panel area; it is not material stress.",
        ],
    }
    merged["pteraOriginalSummary"] = merged["hybridComparison"]["pteraOriginal"]
    merged["sharpyOriginalSummary"] = merged["hybridComparison"]["sharpyOriginal"]
    merged["notes"] = [
        "Hybrid aeroelastic result: SHARPy supplies the deformation surface used by the viewer and Fluent UDF replay.",
        "PteraSoftware supplies the wake and pressure/loading basis; panel loads are reprojected on the SHARPy-deformed surface before reporting forces.",
        "SHARPy wake geometry is intentionally discarded in hybrid mode to avoid mixing fluid environments.",
        "This is a coupled replay/projection model, not a full rewrite of PteraSoftware's unsteady solver internals.",
        "Stress values shown are pressure/stress proxies from UVLM panel loads, not structural material stress.",
    ] + list(ptera_result.get("notes") or [])
    merged["udfReplayValidation"] = validate_animation_replay(merged, metrics)
    return merged


def _run_hybrid_ptera_fluid_sharpy_deformation(
    payload: dict[str, Any], progress_callback: ProgressCallback | None = None
) -> dict[str, Any]:
    _report_progress(progress_callback, 4, "Preparing hybrid Ptera/SHARPy run")
    metrics = payload.get("metrics", {})
    ptera_payload = _payload_with_aeroelastic_backend(payload, "ptera")
    sharpy_payload = _payload_with_aeroelastic_backend(payload, "sharpy")

    ptera_result = run_aeroelastic_animation(
        ptera_payload,
        _slice_progress(progress_callback, 6, 52, "Ptera fluid"),
    )
    if not ptera_result.get("ok"):
        ptera_result["solverUsed"] = "Hybrid failed during Ptera fluid run"
        return ptera_result

    sharpy_result = run_sharpy_aeroelastic_animation(
        sharpy_payload,
        _slice_progress(progress_callback, 52, 91, "SHARPy deformation"),
    )
    if not sharpy_result.get("ok"):
        return {
            "ok": False,
            "error": sharpy_result.get("error") or "SHARPy deformation run failed.",
            "solverUsed": "Hybrid failed during SHARPy deformation run",
            "pteraOriginalSummary": _animation_summary_for_comparison(ptera_result),
            "sharpyRuntime": sharpy_result.get("sharpyRuntime"),
            "notes": sharpy_result.get("notes") or [],
        }

    _report_progress(progress_callback, 94, "Merging Ptera fluid with SHARPy deformation")
    merged = _merge_ptera_fluid_with_sharpy_deformation(
        ptera_result,
        sharpy_result,
        metrics,
    )
    _report_progress(progress_callback, 98, "Finalizing hybrid result")
    return merged


def _run_uvlm_subprocess(
    payload: dict[str, Any],
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    _report_progress(progress_callback, 5, "Launching isolated Ptera True UVLM worker")
    package_root = Path(__file__).resolve().parents[1]
    timeout_s = _bounded_number(
        os.environ.get("HB_PTERA_CHILD_TIMEOUT_S"),
        600.0,
        30.0,
        3600.0,
    )
    child_script = (
        "import json, os, sys, traceback\n"
        "os.environ['HB_UVLM_CHILD'] = '1'\n"
        "input_path, output_path = sys.argv[1], sys.argv[2]\n"
        "try:\n"
        "    from hummingbird_simulator.aero_service import run_uvlm_animation\n"
        "    with open(input_path, 'r', encoding='utf-8') as handle:\n"
        "        payload = json.load(handle)\n"
        "    result = run_uvlm_animation(payload)\n"
        "    with open(output_path, 'w', encoding='utf-8') as handle:\n"
        "        json.dump(result, handle)\n"
        "except BaseException as exc:\n"
        "    with open(output_path, 'w', encoding='utf-8') as handle:\n"
        "        json.dump({'ok': False, 'error': str(exc), 'traceback': traceback.format_exc(), 'solverUsed': 'Ptera True UVLM child failed'}, handle)\n"
        "    raise\n"
    )

    with tempfile.TemporaryDirectory(prefix="hb_ptera_uvlm_") as temp_dir:
        input_path = Path(temp_dir) / "payload.json"
        output_path = Path(temp_dir) / "result.json"
        input_path.write_text(json.dumps(payload), encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-c", child_script, str(input_path), str(output_path)],
                cwd=str(package_root),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "error": f"Ptera True UVLM worker timed out after {timeout_s:.0f} s.",
                "solverUsed": "Ptera True UVLM child timed out",
                "stdout": (exc.stdout or "")[-4000:],
                "stderr": (exc.stderr or "")[-4000:],
            }

        if output_path.exists():
            try:
                result = json.loads(output_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                result = {
                    "ok": False,
                    "error": f"Ptera True UVLM worker wrote invalid JSON: {exc}",
                    "solverUsed": "Ptera True UVLM child failed",
                }
        else:
            result = {
                "ok": False,
                "error": (
                    "Ptera True UVLM worker exited before writing a result. "
                    f"Return code {completed.returncode}."
                ),
                "solverUsed": "Ptera True UVLM child failed",
            }

        if completed.returncode != 0:
            result.setdefault("ok", False)
            result["error"] = result.get("error") or (
                f"Ptera True UVLM worker failed with return code {completed.returncode}."
            )
            result["stdout"] = (completed.stdout or "")[-4000:]
            result["stderr"] = (completed.stderr or "")[-4000:]
        if result.get("ok"):
            _report_progress(progress_callback, 95, "Isolated Ptera True UVLM worker complete")
        return result


def _run_ptera_aeroelastic_subprocess(
    payload: dict[str, Any],
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    _report_progress(progress_callback, 5, "Launching isolated Ptera aeroelastic worker")
    package_root = Path(__file__).resolve().parents[1]
    timeout_s = _bounded_number(
        os.environ.get("HB_PTERA_CHILD_TIMEOUT_S"),
        600.0,
        30.0,
        3600.0,
    )
    child_script = (
        "import json, os, sys, traceback\n"
        "os.environ['HB_AERO_CHILD'] = '1'\n"
        "input_path, output_path = sys.argv[1], sys.argv[2]\n"
        "try:\n"
        "    from hummingbird_simulator.aero_service import run_aeroelastic_animation\n"
        "    with open(input_path, 'r', encoding='utf-8') as handle:\n"
        "        payload = json.load(handle)\n"
        "    payload.setdefault('solver', {})['aeroelasticBackend'] = 'ptera'\n"
        "    result = run_aeroelastic_animation(payload)\n"
        "    with open(output_path, 'w', encoding='utf-8') as handle:\n"
        "        json.dump(result, handle)\n"
        "except BaseException as exc:\n"
        "    with open(output_path, 'w', encoding='utf-8') as handle:\n"
        "        json.dump({'ok': False, 'error': str(exc), 'traceback': traceback.format_exc(), 'solverUsed': 'Ptera aeroelastic child failed'}, handle)\n"
        "    raise\n"
    )

    with tempfile.TemporaryDirectory(prefix="hb_ptera_aeroelastic_") as temp_dir:
        input_path = Path(temp_dir) / "payload.json"
        output_path = Path(temp_dir) / "result.json"
        input_path.write_text(json.dumps(payload), encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-c", child_script, str(input_path), str(output_path)],
                cwd=str(package_root),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "error": f"Ptera aeroelastic worker timed out after {timeout_s:.0f} s.",
                "solverUsed": "Ptera aeroelastic child timed out",
                "stdout": (exc.stdout or "")[-4000:],
                "stderr": (exc.stderr or "")[-4000:],
            }

        if output_path.exists():
            try:
                result = json.loads(output_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                result = {
                    "ok": False,
                    "error": f"Ptera aeroelastic worker wrote invalid JSON: {exc}",
                    "solverUsed": "Ptera aeroelastic child failed",
                }
        else:
            result = {
                "ok": False,
                "error": (
                    "Ptera aeroelastic worker exited before writing a result. "
                    f"Return code {completed.returncode}."
                ),
                "solverUsed": "Ptera aeroelastic child failed",
            }

        if completed.returncode != 0:
            result.setdefault("ok", False)
            result["error"] = result.get("error") or (
                f"Ptera aeroelastic worker failed with return code {completed.returncode}."
            )
            result["stdout"] = (completed.stdout or "")[-4000:]
            result["stderr"] = (completed.stderr or "")[-4000:]
        if result.get("ok"):
            _report_progress(progress_callback, 95, "Isolated Ptera aeroelastic worker complete")
        return result


def run_aeroelastic_animation(
    payload: dict[str, Any], progress_callback: ProgressCallback | None = None
) -> dict[str, Any]:
    _report_progress(progress_callback, 3, "Preparing aeroelastic geometry")
    solver_settings = payload.get("solver", {})
    aeroelastic_backend = str(
        solver_settings.get("aeroelasticBackend") or "ptera"
    ).strip().lower()
    if aeroelastic_backend == "sharpy":
        return run_sharpy_aeroelastic_animation(payload, progress_callback)
    if aeroelastic_backend in {
        "hybrid",
        "ptera_sharpy",
        "ptera-fluid-sharpy-deformation",
        "ptera_fluid_sharpy_deformation",
    }:
        return _run_hybrid_ptera_fluid_sharpy_deformation(
            payload,
            progress_callback,
        )
    if aeroelastic_backend == "ptera" and os.environ.get("HB_AERO_CHILD") != "1":
        return _run_ptera_aeroelastic_subprocess(payload, progress_callback)
    if not pterasoftware_has_aeroelastic():
        return {
            "ok": False,
            "error": "The local Ptera Software aeroelastic solver is unavailable.",
            "solverUsed": "none",
            "pterasoftwareAvailable": pterasoftware_available(),
        }

    metrics = payload.get("metrics", {})
    motion = payload.get("motion", {})
    structure = payload.get("structure", {})

    area_half = _positive_number(_first(metrics, "area", "halfWingAreaM2"), 1e-9)
    area_full = _positive_number(
        _first(metrics, "fullArea", "fullWingAreaM2"), 2.0 * area_half
    )
    span = _positive_number(_first(metrics, "span", "semiSpanM"), 1e-9)
    mean_chord = _positive_number(_first(metrics, "meanChord", "meanChordM"), 1e-9)
    root_chord = _positive_number(_first(metrics, "rootChord", "rootChordM"), mean_chord)
    tip_chord = _positive_number(_first(metrics, "tipChord", "tipChordM"), mean_chord)
    root_upper_chord = _root_upper_chord_coordinate(metrics, root_chord)

    rho = _bounded_number(solver_settings.get("rho"), 1.225, 0.05, 5.0)
    flap_angle_deg = _bounded_number(motion.get("flapAngleDeg"), 0.0, 0.0, 85.0)
    flapping_rate_hz = _bounded_number(motion.get("flappingRateHz"), 25.0, 0.1, 500.0)
    twist_angle_deg = _bounded_number(motion.get("twistAngleDeg"), 0.0, 0.0, 45.0)
    phase_deg = _bounded_number(motion.get("phaseDeg"), 90.0, -180.0, 180.0)
    camber_angle_deg = _bounded_number(motion.get("camberAngleDeg"), 0.0, 0.0, 45.0)
    wing_gap = _positive_number(motion.get("wingGapM"), 0.030)

    solver_scale = _bounded_number(
        solver_settings.get("aeroelasticScale"),
        PTERA_AEROELASTIC_SCALE,
        1.0,
        40.0,
    )
    max_wake_rows = int(
        round(
            _bounded_number(
                solver_settings.get("aeroelasticWakeRows"),
                PTERA_AEROELASTIC_MAX_WAKE_ROWS,
                3,
                120,
            )
        )
    )
    num_cycles = int(
        round(
            _bounded_number(
                solver_settings.get("aeroelasticCycles"),
                PTERA_AEROELASTIC_CYCLES,
                1,
                5,
            )
        )
    )
    steps_per_cycle = int(
        round(
            _bounded_number(
                solver_settings.get("aeroelasticStepsPerCycle"),
                PTERA_AEROELASTIC_STEPS_PER_CYCLE,
                9,
                33,
            )
        )
    )
    num_span_strips = int(
        round(
            _bounded_number(
                solver_settings.get("aeroelasticSpanwisePanels"),
                PTERA_AEROELASTIC_NUM_SPAN_STRIPS,
                3,
                16,
            )
        )
    )
    num_chordwise_panels = int(
        round(
            _bounded_number(
                solver_settings.get("aeroelasticChordwisePanels"),
                PTERA_AEROELASTIC_CHORDWISE_PANELS,
                2,
                8,
            )
        )
    )
    free_wake = bool(solver_settings.get("aeroelasticFreeWake", True))
    freestream = _bounded_number(
        solver_settings.get("uvlmFreestreamMps"),
        PTERA_UVLM_DEFAULT_FREESTREAM_MPS,
        0.02,
        3.0,
    )
    flow_condition = _flow_condition_from_solver(solver_settings)

    carbon_stats = structure.get("stats", {}) if isinstance(structure, dict) else {}
    carbon_effects = _carbon_effects(structure, span, area_half, dynamic_pressure=0.0)
    stiffness_index = _bounded_number(
        carbon_stats.get("stiffnessIndex") if isinstance(carbon_stats, dict) else 0.0,
        carbon_effects["stiffnessIndex"],
        0.0,
        10.0,
    )
    # User-editable wing stiffness multiplier. The carbon bars set the relative
    # stiffness_index; this scale lets the user stiffen (or soften) the whole
    # torsional spring directly when the simulated wing looks too floppy. Damping
    # is scaled by sqrt(scale) so the structural damping ratio stays roughly fixed
    # as the spring stiffens.
    stiffness_scale = _bounded_number(
        solver_settings.get("aeroelasticStiffnessScale"),
        PTERA_AEROELASTIC_STIFFNESS_SCALE,
        0.1,
        50.0,
    )
    leading_edge_lock = _bounded_number(
        solver_settings.get("aeroelasticLeadingEdgeLock"),
        PTERA_AEROELASTIC_LEADING_EDGE_LOCK,
        0.0,
        1.0,
    )
    membrane_flexibility = _bounded_number(
        solver_settings.get("aeroelasticMembraneFlexibility"),
        PTERA_AEROELASTIC_MEMBRANE_FLEXIBILITY,
        0.05,
        1.0,
    )
    spring_constant = (
        PTERA_AEROELASTIC_SPRING_CONSTANT * (1.0 + 0.35 * stiffness_index) * stiffness_scale
    )
    damping_constant = (
        PTERA_AEROELASTIC_DAMPING_CONSTANT
        * (1.0 + 0.12 * stiffness_index)
        * math.sqrt(stiffness_scale)
    )

    period = 1.0 / flapping_rate_hz
    num_steps = num_cycles * (steps_per_cycle - 1) + 1
    delta_time = period / max(steps_per_cycle - 1, 1)
    duration_s = delta_time * (num_steps - 1)
    flap_period = period if abs(flap_angle_deg) > 1e-9 else 0.0
    twist_period = period if abs(twist_angle_deg) > 1e-9 else 0.0
    twist_phase = phase_deg if abs(twist_angle_deg) > 1e-9 else 0.0
    airfoil_name = _membrane_bulge_label(camber_angle_deg)

    scaled_span = span * solver_scale
    scaled_root_chord = root_chord * solver_scale
    scaled_tip_chord = tip_chord * solver_scale
    scaled_mean_chord = mean_chord * solver_scale
    scaled_gap = wing_gap * solver_scale

    try:
        _report_progress(progress_callback, 5, "Building aeroelastic wing geometry")
        import pterasoftware as ps

        wing_cross_sections = []
        for station_id in range(num_span_strips + 1):
            span_fraction = station_id / num_span_strips
            chord = scaled_root_chord + span_fraction * (
                scaled_tip_chord - scaled_root_chord
            )
            section_airfoil = _make_membrane_bulge_airfoil(
                ps, camber_angle_deg, span_fraction
            )
            wing_cross_sections.append(
                ps.geometry.wing_cross_section.WingCrossSection(
                    airfoil=section_airfoil,
                    num_spanwise_panels=(
                        1
                        if station_id < num_span_strips
                        else None
                    ),
                    chord=chord,
                    Lp_Wcsp_Lpp=(
                        (0.0, 0.0, 0.0)
                        if station_id == 0
                        else (
                            0.0,
                            scaled_span / num_span_strips,
                            0.0,
                        )
                    ),
                    angles_Wcsp_to_Wcs_ixyz=(0.0, 0.0, 0.0),
                    control_surface_symmetry_type="symmetric",
                    control_surface_hinge_point=0.75,
                    control_surface_deflection=0.0,
                    spanwise_spacing=(
                        "uniform"
                        if station_id < num_span_strips
                        else None
                    ),
                )
            )

        base_wing = ps.geometry.wing.Wing(
            wing_cross_sections=wing_cross_sections,
            name="Hummingbird official aeroelastic wing",
            Ler_Gs_Cgs=(0.0, 0.5 * scaled_gap, 0.0),
            angles_Gs_to_Wn_ixyz=(0.0, 0.0, 0.0),
            symmetric=True,
            mirror_only=False,
            symmetryNormal_G=(0.0, 1.0, 0.0),
            symmetryPoint_G_Cg=(0.0, 0.0, 0.0),
            explode_into_strips=False,
            num_chordwise_panels=num_chordwise_panels,
            chordwise_spacing="uniform",
        )
        airplane = ps.geometry.airplane.Airplane(
            wings=[base_wing],
            name="Hummingbird official aeroelastic pair",
            Cg_GP1_CgP1=(0.0, 0.0, 0.0),
            weight=0.0,
            s_ref=area_full * solver_scale * solver_scale,
            c_ref=scaled_mean_chord,
            b_ref=2.0 * scaled_span + scaled_gap,
        )

        _report_progress(progress_callback, 8, "Building aeroelastic motion")
        # Follow the official aeroelastic example pattern: type-5 symmetry creates a
        # reflected wing, and both wings share the strip movement objects.
        strip_movements = []
        for station_id, wing_cross_section in enumerate(
            airplane.wings[0].wing_cross_sections
        ):
            span_fraction = station_id / max(len(airplane.wings[0].wing_cross_sections) - 1, 1)
            twist_amp = twist_angle_deg * span_fraction
            strip_movements.append(
                ps.movements.aeroelastic_wing_cross_section_movement.AeroelasticWingCrossSectionMovement(
                    base_wing_cross_section=wing_cross_section,
                    ampAngles_Wcsp_to_Wcs_ixyz=(0.0, twist_amp, 0.0),
                    periodAngles_Wcsp_to_Wcs_ixyz=(
                        (0.0, twist_period, 0.0)
                        if abs(twist_amp) > 1e-9
                        else (0.0, 0.0, 0.0)
                    ),
                    phaseAngles_Wcsp_to_Wcs_ixyz=(
                        (0.0, twist_phase, 0.0)
                        if abs(twist_amp) > 1e-9
                        else (0.0, 0.0, 0.0)
                    ),
                )
            )

        wing_movements = []
        for wing in airplane.wings[:2]:
            wing_movements.append(
                ps.movements.aeroelastic_wing_movement.AeroelasticWingMovement(
                    base_wing=wing,
                    wing_cross_section_movements=strip_movements,
                    ampAngles_Gs_to_Wn_ixyz=(flap_angle_deg, 0.0, 0.0),
                    periodAngles_Gs_to_Wn_ixyz=(flap_period, 0.0, 0.0),
                    phaseAngles_Gs_to_Wn_ixyz=(0.0, 0.0, 0.0),
                )
            )

        airplane_movement = (
            ps.movements.aeroelastic_airplane_movement.AeroelasticAirplaneMovement(
                base_airplane=airplane,
                wing_movements=wing_movements,
            )
        )
        operating_point = ps.operating_point.OperatingPoint(
            rho=rho,
            vCg__E=freestream * solver_scale,
            alpha=float(flow_condition["alphaDeg"]),
            beta=0.0,
            externalFX_W=0.0,
            nu=15.06e-6,
        )
        operating_point_movement = (
            ps.movements.aeroelastic_operating_point_movement.AeroelasticOperatingPointMovement(
                base_operating_point=operating_point,
            )
        )
        movement = ps.movements.aeroelastic_movement.AeroelasticMovement(
            airplane_movements=[airplane_movement],
            operating_point_movement=operating_point_movement,
            delta_time=delta_time,
            num_steps=num_steps,
            max_wake_rows=max_wake_rows,
        )
        warmup_steps = (num_cycles - 1) * (steps_per_cycle - 1)
        problem = ps.problems.AeroelasticUnsteadyProblem(
            movement=movement,
            wing_density=PTERA_AEROELASTIC_WING_DENSITY,
            spring_constant=spring_constant,
            damping_constant=damping_constant,
            aero_scaling=1.0,
            step_discards=min(max(2, warmup_steps), max(0, num_steps - 2)),
            moment_scaling_factor=1.0,
            plot_flap_cycle=False,
        )
        _report_progress(progress_callback, 10, "Initializing coupled solver")
        solver = ps.aeroelastic_unsteady_ring_vortex_lattice_method.AeroelasticUnsteadyRingVortexLatticeMethodSolver(
            aeroelastic_unsteady_problem=problem,
        )

        _report_progress(progress_callback, 12, "Starting coupled aeroelastic timesteps")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            _run_solver_with_progress(
                solver,
                num_steps,
                lambda: solver.run(
                    prescribed_wake=not free_wake,
                    calculate_streamlines=False,
                    show_progress=False,
                ),
                progress_callback,
            )

        _report_progress(progress_callback, 91, "Serializing aeroelastic frames and wake")
        frames = _serialize_official_solver_frames(
            solver,
            delta_time,
            coordinate_scale=solver_scale,
            x_shift=0.5 * root_chord,
            force_scale=solver_scale**4,
        )
        surface_regularization = _regularize_aeroelastic_frames(
            frames,
            leading_edge_lock=leading_edge_lock,
            membrane_flexibility=membrane_flexibility,
            upper_chord_coordinate=root_upper_chord,
        )
        final_mean_forces = (
            _vector_to_list(problem.finalMeanForces_W[0])
            if problem.finalMeanForces_W
            else [0.0, 0.0, 0.0]
        )
        force_scale = solver_scale**4
        final_mean_forces_unscaled = _transform_solver_force(
            final_mean_forces, force_scale
        )
        max_deformation = _max_abs_nested(problem.net_data_per_wing)

        _report_progress(progress_callback, 96, "Validating exact UDF replay")
        result = {
            "ok": True,
            "solverUsed": "PteraSoftware aeroelastic unsteady ring UVLM",
            "pterasoftwareAvailable": True,
            "aeroelastic": True,
            "motionLaw": "simple harmonic sine",
            "motionEquation": "phi(t)=Phi*sin(2*pi*f*t); theta(t)=Theta*sin(2*pi*f*t+psi)",
            "coordinateMode": "ptera-official",
            "airfoil": airfoil_name,
            "camberModel": "boundary-pinned membrane bulge",
            "membraneInitialPeakM": _membrane_bulge_peak(
                root_chord, tip_chord, camber_angle_deg
            )["rise"],
            "numSteps": num_steps,
            "numCycles": num_cycles,
            "stepsPerCycle": steps_per_cycle,
            "deltaTimeS": delta_time,
            "periodS": period,
            "durationS": duration_s,
            "spanwisePanelsPerWing": num_span_strips,
            "chordwisePanelsPerWing": num_chordwise_panels,
            "maxWakeRows": max_wake_rows,
            "freestreamMps": freestream,
            "flightCondition": {
                "freestreamDirection": flow_condition["freestreamDirection"],
                "freestreamDirectionLabel": flow_condition["freestreamDirectionLabel"],
                "gravityOn": flow_condition["gravityOn"],
                "description": f"Ptera aeroelastic {flow_condition['description']}",
            },
            "aeroelasticScale": solver_scale,
            "freeWake": free_wake,
            "springConstant": spring_constant,
            "dampingConstant": damping_constant,
            "leadingEdgeLock": leading_edge_lock,
            "membraneFlexibility": membrane_flexibility,
            "surfaceRegularization": surface_regularization,
            "maxDeformation": max_deformation,
            "finalMeanForcesW": final_mean_forces_unscaled,
            "finalMeanLiftN": max(0.0, -final_mean_forces_unscaled[2]),
            "frames": frames,
            "notes": [
                "Official local PteraSoftware AeroelasticUnsteadyRingVortexLatticeMethodSolver result.",
                f"Article-quality mesh: {num_span_strips} spanwise by {num_chordwise_panels} chordwise panels per wing.",
                f"The serialized wake retains up to {max_wake_rows} rows across {num_cycles} flap cycles.",
                "The aeroelastic solve is run at an enlarged numerical scale and returned to viewer scale for stability.",
                "The initial aerodynamic mesh uses a boundary-pinned membrane dome with a straight root section.",
                "The official aeroelastic solver then changes mesh position and orientation in response to aerodynamic loading.",
                "The serialized replay surface is regularized by a stiff upper-edge constraint and membrane-flexibility limiter before preview/UDF export.",
                "Carbon fiber bars increase the torsional spring and damping constants through the carbon stiffness index.",
            ],
        }
        result["udfReplayValidation"] = validate_animation_replay(result, metrics)
        _report_progress(progress_callback, 98, "Finalizing aeroelastic result")
        return result
    except BaseException as exc:
        return {
            "ok": False,
            "error": str(exc) or type(exc).__name__,
            "solverUsed": "PteraSoftware aeroelastic unsteady ring UVLM",
            "pterasoftwareAvailable": True,
        }


def _try_pterasoftware(
    *,
    span: float,
    root_chord: float,
    tip_chord: float,
    mean_chord: float,
    area_full: float,
    aspect_ratio: float,
    rho: float,
    v_rms: float,
    effective_alpha_deg: float,
    effective_camber_deg: float,
    effective_twist_deg: float,
    carbon_drag_n: float,
) -> dict[str, Any] | None:
    if not pterasoftware_available():
        return None

    try:
        import pterasoftware as ps

        # Keep the lightweight steady comparison on PteraSoftware's robust NACA
        # path. The true UVLM and Aeroelastic UVLM paths below mesh the full
        # span-varying bridge geometry.
        airfoil_name = _ptera_airfoil_name(effective_camber_deg)
        airfoil = ps.geometry.airfoil.Airfoil(
            name=airfoil_name,
            resample=True,
            n_points_per_side=100,
        )
        root_section = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=airfoil,
            num_spanwise_panels=PTERA_SPANWISE_PANELS,
            chord=root_chord,
            Lp_Wcsp_Lpp=(0.0, 0.0, 0.0),
            angles_Wcsp_to_Wcs_ixyz=(0.0, 0.0, 0.0),
            control_surface_symmetry_type="symmetric",
            spanwise_spacing="cosine",
        )
        tip_section = ps.geometry.wing_cross_section.WingCrossSection(
            airfoil=airfoil,
            num_spanwise_panels=None,
            chord=tip_chord,
            Lp_Wcsp_Lpp=(0.0, span, 0.0),
            angles_Wcsp_to_Wcs_ixyz=(0.0, effective_twist_deg, 0.0),
            control_surface_symmetry_type="symmetric",
            spanwise_spacing=None,
        )
        wing = ps.geometry.wing.Wing(
            wing_cross_sections=[root_section, tip_section],
            name="Hummingbird Wing Equivalent",
            symmetric=True,
            mirror_only=False,
            symmetryNormal_G=(0.0, 1.0, 0.0),
            symmetryPoint_G_Cg=(0.0, 0.0, 0.0),
            num_chordwise_panels=PTERA_CHORDWISE_PANELS,
            chordwise_spacing="cosine",
        )
        airplane = ps.geometry.airplane.Airplane(
            wings=[wing],
            name="Hummingbird Robot Wing",
            s_ref=area_full,
            c_ref=mean_chord,
            b_ref=2.0 * span,
        )
        operating_point = ps.operating_point.OperatingPoint(
            rho=rho,
            vCg__E=v_rms,
            alpha=effective_alpha_deg,
            beta=0.0,
        )
        problem = ps.problems.SteadyProblem(
            airplanes=[airplane],
            operating_point=operating_point,
        )
        solver = (
            ps.steady_horseshoe_vortex_lattice_method.SteadyHorseshoeVortexLatticeMethodSolver(
                steady_problem=problem
            )
        )
        solver.run()

        forces = solver.airplanes[0].forces_W
        coefficients = solver.airplanes[0].forceCoefficients_W
        if forces is None or coefficients is None:
            return None

        lift_n = max(0.0, float(-forces[2]))
        drag_n = max(0.0, float(-forces[0])) + carbon_drag_n
        cl = float(-coefficients[2])
        cd = float(-coefficients[0]) + (
            carbon_drag_n / max(0.5 * rho * v_rms * v_rms * area_full, 1e-12)
        )

        return {
            "solverUsed": "PteraSoftware steady horseshoe VLM",
            "pterasoftwareAvailable": True,
            "pteraAirfoil": airfoil_name,
            "pteraSpanwisePanels": PTERA_SPANWISE_PANELS,
            "pteraChordwisePanels": PTERA_CHORDWISE_PANELS,
            "pteraHalfWingPanels": PTERA_SPANWISE_PANELS * PTERA_CHORDWISE_PANELS,
            "liftN": lift_n,
            "liftG": lift_n / 9.80665 * 1000.0,
            "dragN": drag_n,
            "dragG": drag_n / 9.80665 * 1000.0,
            "liftToDrag": lift_n / max(drag_n, 1e-12),
            "cl": cl,
            "cd": cd,
            "effectiveSpeedMps": v_rms,
            "dynamicPressurePa": 0.5 * rho * v_rms * v_rms,
            "reynolds": rho * v_rms * mean_chord / AIR_DYNAMIC_VISCOSITY,
            "aspectRatioUsed": aspect_ratio,
        }
    except Exception:
        return None


def _try_pterasoftware_isolated(**parameters: float) -> tuple[dict[str, Any] | None, str]:
    """Run the optional steady solver outside the long-lived UI service.

    Some Windows/Python/Ptera combinations can raise a native access violation in
    the steady horseshoe influence calculation. A subprocess keeps that native
    failure from terminating Streamlit and the local aero API.
    """
    if not pterasoftware_available():
        return None, "PteraSoftware is unavailable."

    project_root = Path(__file__).resolve().parents[1]
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "hummingbird_simulator.steady_worker"],
            input=json.dumps(parameters),
            text=True,
            capture_output=True,
            timeout=45,
            cwd=str(project_root),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, "The isolated Ptera steady check timed out."
    except Exception as exc:
        return None, f"The isolated Ptera steady check could not start: {exc}"

    if completed.returncode != 0:
        windows_exit_code = completed.returncode & 0xFFFFFFFF
        if windows_exit_code == 0xC0000005:
            return (
                None,
                "The isolated Ptera steady check hit a Windows access violation.",
            )
        return (
            None,
            f"The isolated Ptera steady check exited with code {completed.returncode}.",
        )
    try:
        response = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None, "The isolated Ptera steady check returned invalid output."

    result = response.get("result")
    if isinstance(result, dict):
        return result, ""
    return None, str(response.get("error") or "The Ptera steady check returned no result.")


def _membrane_bulge_span_envelope(span_fraction: float) -> float:
    xi = max(0.0, min(1.0, float(span_fraction)))
    return max(0.0, 4.0 * xi * (1.0 - xi)) ** 0.85


def _membrane_bulge_height_ratio(
    assembly_camber_angle_deg: float, span_fraction: float = 0.0
) -> float:
    """Return maximum interior bulge rise divided by local chord.

    All membrane boundaries, including the chamber/root member, are pinned at
    zero displacement. The broad first membrane mode distributes protrusion
    across the interior and reaches its maximum near mid-span and mid-chord.
    """
    angle = math.radians(max(0.0, min(45.0, assembly_camber_angle_deg)))
    return 0.25 * math.tan(angle) * _membrane_bulge_span_envelope(span_fraction)


def _membrane_bulge_peak(
    root_chord: float, tip_chord: float, assembly_camber_angle_deg: float
) -> dict[str, float]:
    peak = {"rise": 0.0, "spanFraction": 0.5}
    for index in range(101):
        span_fraction = index / 100.0
        chord = root_chord + span_fraction * (tip_chord - root_chord)
        rise = chord * _membrane_bulge_height_ratio(
            assembly_camber_angle_deg, span_fraction
        )
        if rise > peak["rise"]:
            peak = {"rise": rise, "spanFraction": span_fraction}
    return peak


def _membrane_bulge_label(assembly_camber_angle_deg: float) -> str:
    return f"membrane-dome-{assembly_camber_angle_deg:.1f}deg"


def _ptera_airfoil_name(effective_camber_deg: float) -> str:
    camber_digit = max(0, min(4, round(effective_camber_deg / 8.0)))
    return "naca0006" if camber_digit == 0 else f"naca{camber_digit}406"


def _make_membrane_bulge_airfoil(
    ps: Any,
    assembly_camber_angle_deg: float,
    span_fraction: float = 0.0,
    n_points_per_side: int = 80,
) -> Any:
    """Create a thin custom PteraSoftware airfoil around the membrane mean line."""
    count = max(20, int(n_points_per_side))
    height_ratio = _membrane_bulge_height_ratio(
        assembly_camber_angle_deg, span_fraction
    )
    x_values = [
        0.5 * (1.0 - math.cos(math.pi * index / (count - 1)))
        for index in range(count)
    ]

    def mean_line(x_value: float) -> float:
        return 4.0 * height_ratio * x_value * (1.0 - x_value)

    def half_thickness(x_value: float) -> float:
        return 0.003 * math.sin(math.pi * x_value)

    upper = [
        [x_value, mean_line(x_value) + half_thickness(x_value)]
        for x_value in reversed(x_values)
    ]
    lower = [
        [x_value, mean_line(x_value) - half_thickness(x_value)]
        for x_value in x_values[1:]
    ]
    return ps.geometry.airfoil.Airfoil(
        name=f"{_membrane_bulge_label(assembly_camber_angle_deg)}-{span_fraction:.3f}",
        outline_A_lp=upper + lower,
        resample=True,
        n_points_per_side=count,
    )


def _serialize_uvlm_frames(unsteady_problem: Any, delta_time: float) -> list[dict[str, Any]]:
    frames: list[dict[str, Any]] = []
    raw_lifts: list[float] = []

    for step, steady_problem in enumerate(unsteady_problem.steady_problems):
        airplane = steady_problem.airplanes[0]
        force = (
            _vector_to_list(airplane.forces_W)
            if airplane.forces_W is not None
            else [0.0, 0.0, 0.0]
        )
        frame = {
            "step": step,
            "timeS": step * delta_time,
            "forceW": force,
            "liftN": max(0.0, -force[2]),
            "wings": [],
        }

        for wing in airplane.wings:
            panels = []
            if wing.panels is not None:
                for panel in wing.panels.ravel():
                    panel_force = (
                        _vector_to_list(panel.forces_W)
                        if getattr(panel, "forces_W", None) is not None
                        else [0.0, 0.0, 0.0]
                    )
                    panel_area = max(float(panel.area), 1e-12)
                    raw_lift = (
                        -panel_force[2]
                    )
                    raw_lifts.append(raw_lift)
                    panels.append(
                        {
                            "corners": [
                                _vector_to_list(panel.Frpp_GP1_CgP1),
                                _vector_to_list(panel.Flpp_GP1_CgP1),
                                _vector_to_list(panel.Blpp_GP1_CgP1),
                                _vector_to_list(panel.Brpp_GP1_CgP1),
                            ],
                            "forceW": panel_force,
                            "areaM2": panel_area,
                            "resultantPressurePa": math.sqrt(sum(value * value for value in panel_force)) / panel_area,
                            "signedLiftPressurePa": -panel_force[2] / panel_area,
                            "usefulLiftPressurePa": max(0.0, -panel_force[2]) / panel_area,
                            "horizontalPressurePa": math.hypot(panel_force[0], panel_force[1]) / panel_area,
                            "inducedDragPressurePa": -panel_force[0] / panel_area,
                            "sidePressurePa": panel_force[1] / panel_area,
                            "spanIndex": int(getattr(panel, "local_spanwise_position", 0) or 0),
                            "chordIndex": int(getattr(panel, "local_chordwise_position", 0) or 0),
                            "rawLiftN": raw_lift,
                        }
                    )

            wake_rings = []
            wake_ring_vortices = getattr(wing, "wake_ring_vortices", None)
            if wake_ring_vortices is not None:
                for ring_vortex in wake_ring_vortices.ravel():
                    wake_rings.append(
                        {
                            "corners": [
                                _vector_to_list(ring_vortex.Frrvp_GP1_CgP1),
                                _vector_to_list(ring_vortex.Flrvp_GP1_CgP1),
                                _vector_to_list(ring_vortex.Blrvp_GP1_CgP1),
                                _vector_to_list(ring_vortex.Brrvp_GP1_CgP1),
                            ],
                            "strength": float(ring_vortex.strength),
                            "age": float(ring_vortex.age),
                        }
                    )

            frame["wings"].append(
                {
                    "name": wing.name,
                    "panels": panels,
                    "wakeRings": wake_rings,
                }
            )

        frames.append(frame)

    max_abs_lift = max([abs(value) for value in raw_lifts] + [1e-12])
    for frame in frames:
        for wing in frame["wings"]:
            for panel in wing["panels"]:
                panel["value"] = max(
                    0.0,
                    min(1.0, 0.5 + 0.5 * panel["rawLiftN"] / max_abs_lift),
                )
    return frames


def _serialize_official_solver_frames(
    solver: Any,
    delta_time: float,
    *,
    coordinate_scale: float = 1.0,
    x_shift: float = 0.0,
    force_scale: float = 1.0,
) -> list[dict[str, Any]]:
    frames: list[dict[str, Any]] = []
    raw_values: list[float] = []

    for step, steady_problem in enumerate(solver.steady_problems):
        airplane = steady_problem.airplanes[0]
        force = (
            _vector_to_list(airplane.forces_W)
            if airplane.forces_W is not None
            else [0.0, 0.0, 0.0]
        )
        display_force = _transform_solver_force(force, force_scale)
        frame = {
            "step": step,
            "timeS": step * delta_time,
            "forceW": display_force,
            "liftN": max(0.0, -display_force[2]),
            "wings": [],
        }

        for wing in airplane.wings:
            panels = []
            if wing.panels is not None:
                for panel in wing.panels.ravel():
                    raw_panel_force = (
                        _vector_to_list(panel.forces_W)
                        if getattr(panel, "forces_W", None) is not None
                        else [0.0, 0.0, 0.0]
                    )
                    display_panel_force = _transform_solver_force(
                        raw_panel_force, force_scale
                    )
                    display_panel_area = max(
                        float(panel.area) / max(coordinate_scale**2, 1e-12),
                        1e-12,
                    )
                    raw_lift = (
                        -raw_panel_force[2]
                    )
                    display_lift = raw_lift / max(force_scale, 1e-12)
                    q_inf = max(steady_problem.operating_point.qInf__E, 1e-12)
                    raw_coefficient = raw_lift / q_inf / max(panel.area, 1e-12)
                    raw_values.append(raw_coefficient)
                    panels.append(
                        {
                            "corners": [
                                _transform_solver_vector(
                                    panel.Flpp_GP1_CgP1,
                                    coordinate_scale,
                                    x_shift,
                                ),
                                _transform_solver_vector(
                                    panel.Frpp_GP1_CgP1,
                                    coordinate_scale,
                                    x_shift,
                                ),
                                _transform_solver_vector(
                                    panel.Brpp_GP1_CgP1,
                                    coordinate_scale,
                                    x_shift,
                                ),
                                _transform_solver_vector(
                                    panel.Blpp_GP1_CgP1,
                                    coordinate_scale,
                                    x_shift,
                                ),
                            ],
                            "forceW": display_panel_force,
                            "areaM2": display_panel_area,
                            "resultantPressurePa": math.sqrt(sum(value * value for value in display_panel_force)) / display_panel_area,
                            "signedLiftPressurePa": -display_panel_force[2] / display_panel_area,
                            "usefulLiftPressurePa": max(0.0, -display_panel_force[2]) / display_panel_area,
                            "horizontalPressurePa": math.hypot(display_panel_force[0], display_panel_force[1]) / display_panel_area,
                            "inducedDragPressurePa": -display_panel_force[0] / display_panel_area,
                            "sidePressurePa": display_panel_force[1] / display_panel_area,
                            "spanIndex": int(getattr(panel, "local_spanwise_position", 0) or 0),
                            "chordIndex": int(getattr(panel, "local_chordwise_position", 0) or 0),
                            "rawLiftN": display_lift,
                            "rawCoefficient": raw_coefficient,
                        }
                    )

            frame["wings"].append(
                {
                    "name": wing.name,
                    "panels": panels,
                    "gridVertices": _serialize_official_wing_grid(
                        wing,
                        coordinate_scale=coordinate_scale,
                        x_shift=x_shift,
                    ),
                    "wakeRings": [],
                }
            )

        wake_rings = []
        if step < len(solver.list_num_wake_vortices):
            num_wake_ring_vortices = solver.list_num_wake_vortices[step]
            for wake_id in range(num_wake_ring_vortices):
                wake_rings.append(
                    {
                        "corners": [
                            _transform_solver_vector(
                                solver.listStackFlwrvp_GP1_CgP1[step][wake_id],
                                coordinate_scale,
                                x_shift,
                            ),
                            _transform_solver_vector(
                                solver.listStackFrwrvp_GP1_CgP1[step][wake_id],
                                coordinate_scale,
                                x_shift,
                            ),
                            _transform_solver_vector(
                                solver.listStackBrwrvp_GP1_CgP1[step][wake_id],
                                coordinate_scale,
                                x_shift,
                            ),
                            _transform_solver_vector(
                                solver.listStackBlwrvp_GP1_CgP1[step][wake_id],
                                coordinate_scale,
                                x_shift,
                            ),
                        ],
                        "strength": 0.0,
                        "age": wake_id / max(num_wake_ring_vortices, 1),
                    }
                )
        if frame["wings"]:
            frame["wings"][0]["wakeRings"] = wake_rings

        frames.append(frame)

    max_abs_value = max([abs(value) for value in raw_values] + [1e-12])
    for frame in frames:
        for wing in frame["wings"]:
            for panel in wing["panels"]:
                panel["value"] = max(
                    0.0,
                    min(
                        1.0,
                        0.5 + 0.5 * panel["rawCoefficient"] / max_abs_value,
                    ),
                )
    return frames


def _serialize_official_wing_grid(
    wing: Any,
    *,
    coordinate_scale: float,
    x_shift: float,
) -> list[list[list[float]]]:
    panels = getattr(wing, "panels", None)
    if panels is None or getattr(panels, "ndim", 0) != 2:
        return []

    num_chordwise, num_spanwise = panels.shape
    grid: list[list[list[float] | None]] = [
        [None for _ in range(num_chordwise + 1)]
        for _ in range(num_spanwise + 1)
    ]

    for chord_index in range(num_chordwise):
        for span_index in range(num_spanwise):
            panel = panels[chord_index, span_index]
            grid[span_index][chord_index] = _transform_solver_vector(
                panel.Flpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )
            grid[span_index + 1][chord_index] = _transform_solver_vector(
                panel.Frpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )
            grid[span_index + 1][chord_index + 1] = _transform_solver_vector(
                panel.Brpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )
            grid[span_index][chord_index + 1] = _transform_solver_vector(
                panel.Blpp_GP1_CgP1,
                coordinate_scale,
                x_shift,
            )

    completed_grid = [
        [
            vertex if vertex is not None else [0.0, 0.0, 0.0]
            for vertex in row
        ]
        for row in grid
    ]

    def mean_span_radius(row: list[list[float]]) -> float:
        return sum(math.hypot(vertex[1], vertex[2]) for vertex in row) / max(len(row), 1)

    if completed_grid and mean_span_radius(completed_grid[0]) > mean_span_radius(completed_grid[-1]):
        completed_grid.reverse()

    return completed_grid


def _mix_vectors(a: list[float], b: list[float], blend: float) -> list[float]:
    blend = max(0.0, min(1.0, float(blend)))
    return [
        (1.0 - blend) * float(a[index]) + blend * float(b[index])
        for index in range(3)
    ]


def _bilinear_surface_point(
    lead_root: list[float],
    lead_tip: list[float],
    trail_root: list[float],
    trail_tip: list[float],
    span_fraction: float,
    chord_fraction: float,
) -> list[float]:
    leading = _mix_vectors(lead_root, lead_tip, span_fraction)
    trailing = _mix_vectors(trail_root, trail_tip, span_fraction)
    return _mix_vectors(leading, trailing, chord_fraction)


def _regularize_grid_stiff_upper_edge(
    grid: list[list[list[float]]],
    *,
    leading_edge_lock: float,
    membrane_flexibility: float,
    upper_chord_coordinate: float | None = None,
) -> list[list[list[float]]]:
    """Pull a solved aeroelastic membrane toward a stiff upper-edge ruled surface."""
    if not grid or not grid[0]:
        return grid

    reversed_chord = False
    working_grid = grid
    if upper_chord_coordinate is not None and len(grid[0]) >= 2:
        first_distance = abs(float(grid[0][0][0]) - float(upper_chord_coordinate))
        last_distance = abs(float(grid[0][-1][0]) - float(upper_chord_coordinate))
        if last_distance < first_distance:
            working_grid = [list(reversed(row)) for row in grid]
            reversed_chord = True

    span_count = len(working_grid)
    chord_count = len(working_grid[0])
    if span_count < 2 or chord_count < 2:
        return grid

    lead_root = working_grid[0][0]
    lead_tip = working_grid[-1][0]
    trail_root = working_grid[0][-1]
    trail_tip = working_grid[-1][-1]
    baseline_strength = max(0.0, min(1.0, 1.0 - membrane_flexibility))
    edge_lock = max(0.0, min(1.0, leading_edge_lock))
    regularized: list[list[list[float]]] = []

    for span_index, row in enumerate(working_grid):
        span_fraction = span_index / max(span_count - 1, 1)
        regularized_row: list[list[float]] = []
        for chord_index, vertex in enumerate(row):
            chord_fraction = chord_index / max(chord_count - 1, 1)
            ruled = _bilinear_surface_point(
                lead_root,
                lead_tip,
                trail_root,
                trail_tip,
                span_fraction,
                chord_fraction,
            )
            # Upper/leading edge is the real carbon-supported edge; lock it
            # strongly while still allowing the frame-level flap/twist endpoints.
            edge_strength = edge_lock * (1.0 - chord_fraction) ** 4.0
            strength = max(baseline_strength, edge_strength)
            regularized_row.append(_mix_vectors(vertex, ruled, strength))
        regularized.append(regularized_row)

    if reversed_chord:
        return [list(reversed(row)) for row in regularized]
    return regularized


def _refresh_panel_corners_from_grid(wing: dict[str, Any]) -> None:
    grid = wing.get("gridVertices")
    panels = wing.get("panels")
    if not isinstance(grid, list) or not isinstance(panels, list):
        return

    span_count = len(grid)
    chord_count = len(grid[0]) if span_count else 0
    if span_count < 2 or chord_count < 2:
        return

    for panel in panels:
        try:
            span_index = int(panel.get("spanIndex", 0))
            chord_index = int(panel.get("chordIndex", 0))
        except (TypeError, ValueError):
            continue
        if (
            span_index < 0
            or chord_index < 0
            or span_index + 1 >= span_count
            or chord_index + 1 >= chord_count
        ):
            continue
        panel["corners"] = [
            grid[span_index][chord_index],
            grid[span_index + 1][chord_index],
            grid[span_index + 1][chord_index + 1],
            grid[span_index][chord_index + 1],
        ]


def _regularize_aeroelastic_frames(
    frames: list[dict[str, Any]],
    *,
    leading_edge_lock: float,
    membrane_flexibility: float,
    upper_chord_coordinate: float | None = None,
) -> dict[str, Any]:
    max_adjustment = 0.0
    adjusted_vertices = 0

    for frame in frames:
        for wing in frame.get("wings", []):
            grid = wing.get("gridVertices")
            if not isinstance(grid, list) or not grid:
                continue
            regularized = _regularize_grid_stiff_upper_edge(
                grid,
                leading_edge_lock=leading_edge_lock,
                membrane_flexibility=membrane_flexibility,
                upper_chord_coordinate=upper_chord_coordinate,
            )
            for row_old, row_new in zip(grid, regularized):
                for vertex_old, vertex_new in zip(row_old, row_new):
                    max_adjustment = max(
                        max_adjustment,
                        math.sqrt(
                            sum(
                                (float(vertex_new[index]) - float(vertex_old[index])) ** 2
                                for index in range(3)
                            )
                        ),
                    )
                    adjusted_vertices += 1
            wing["gridVertices"] = regularized
            _refresh_panel_corners_from_grid(wing)

    return {
        "leadingEdgeLock": max(0.0, min(1.0, float(leading_edge_lock))),
        "membraneFlexibility": max(0.0, min(1.0, float(membrane_flexibility))),
        "upperChordCoordinateM": (
            None if upper_chord_coordinate is None else float(upper_chord_coordinate)
        ),
        "maxSurfaceRegularizationM": max_adjustment,
        "regularizedVertices": adjusted_vertices,
    }


def _transform_solver_vector(
    vector: Any,
    coordinate_scale: float,
    x_shift: float,
) -> list[float]:
    # Ptera measures chord from leading edge (raw x=0) to trailing edge
    # (raw x=chord). Wing Designer stores the U-edge at positive chord x and
    # the L-edge at negative chord x, so the chord axis must be reflected.
    return [
        x_shift - float(vector[0]) / coordinate_scale,
        float(vector[1]) / coordinate_scale,
        float(vector[2]) / coordinate_scale,
    ]


def _transform_solver_force(vector: Any, force_scale: float) -> list[float]:
    scale = max(float(force_scale), 1e-12)
    return [
        -float(vector[0]) / scale,
        float(vector[1]) / scale,
        float(vector[2]) / scale,
    ]


def _vector_to_list(vector: Any) -> list[float]:
    return [float(vector[0]), float(vector[1]), float(vector[2])]


def _max_abs_nested(values: Any) -> float:
    max_abs = 0.0

    def visit(value: Any) -> None:
        nonlocal max_abs
        if isinstance(value, (int, float)):
            max_abs = max(max_abs, abs(float(value)))
            return
        if hasattr(value, "ravel"):
            for item in value.ravel():
                visit(item)
            return
        if isinstance(value, (list, tuple)):
            for item in value:
                visit(item)

    visit(values)
    return max_abs


def _quasi_steady_result(
    *,
    rho: float,
    area_full: float,
    aspect_ratio: float,
    v_rms: float,
    dynamic_pressure: float,
    reynolds: float,
    effective_alpha_deg: float,
    carbon_drag_n: float,
) -> dict[str, Any]:
    finite_lift_slope = 2.0 * math.pi * aspect_ratio / max(aspect_ratio + 2.0, 1e-9)
    re_factor = 0.65 + 0.35 * min(1.0, math.sqrt(max(reynolds, 0.0) / 30000.0))
    cl = finite_lift_slope * math.radians(effective_alpha_deg) * re_factor
    cl = max(-1.2, min(1.65, cl))
    oswald_e = 0.76
    cd = 0.035 + cl * cl / max(math.pi * oswald_e * aspect_ratio, 1e-9)

    lift_n = max(0.0, dynamic_pressure * area_full * cl)
    drag_n = dynamic_pressure * area_full * cd + carbon_drag_n
    cd += carbon_drag_n / max(dynamic_pressure * area_full, 1e-12)
    return {
        "liftN": lift_n,
        "liftG": lift_n / 9.80665 * 1000.0,
        "dragN": drag_n,
        "dragG": drag_n / 9.80665 * 1000.0,
        "liftToDrag": lift_n / max(drag_n, 1e-12),
        "cl": cl,
        "cd": cd,
        "effectiveSpeedMps": v_rms,
        "dynamicPressurePa": dynamic_pressure,
        "reynolds": reynolds,
        "aspectRatioUsed": aspect_ratio,
    }


def _base_calculation_details(
    *,
    area_half: float,
    area_full: float,
    span: float,
    mean_chord: float,
    root_chord: float,
    tip_chord: float,
    aspect_ratio: float,
    flap_angle_rad: float,
    flapping_rate_hz: float,
    chord_moments: dict[str, float],
    v_rms: float,
    rho: float,
    dynamic_pressure: float,
    reynolds: float,
    pitch_angle_deg: float,
    camber_angle_deg: float,
    twist_angle_deg: float,
    carbon: dict[str, float],
    effective_camber_deg: float,
    effective_twist_deg: float,
    effective_alpha_deg: float,
) -> list[dict[str, str]]:
    omega_amp = 2.0 * math.pi * flapping_rate_hz * flap_angle_rad
    mean_r_squared = chord_moments["secondMoment"] / max(
        chord_moments["area"], 1e-12
    )
    return [
        _detail(
            "Planform area",
            "S = 2 * S_half",
            f"S = {_fmt_m2(area_full)}; S_half = {_fmt_m2(area_half)}",
            "Wing Details: Half-wing area and Full wing area.",
        ),
        _detail(
            "Reference dimensions",
            "AR = (2R)^2 / S, c_mean = S_half / R",
            (
                f"R = {_fmt_m(span)}, C_R = {_fmt_m(root_chord)}, "
                f"C_T = {_fmt_m(tip_chord)}, c_mean = {_fmt_m(mean_chord)}, "
                f"AR = {aspect_ratio:.3f}"
            ),
            "Wing Shape Editor and Wing Details: span, root chord, tip chord, mean chord.",
        ),
        _detail(
            "Boundary-pinned membrane bulge",
            "z0(xi,eta) = (C*tan(beta)/4)*[4*xi*(1-xi)]^0.85*[4*eta*(1-eta)]^0.85",
            (
                f"beta = {camber_angle_deg:.2f} deg, "
                f"initial peak = {_fmt_m(_membrane_bulge_peak(root_chord, tip_chord, camber_angle_deg)['rise'])}, "
                "chamber/root displacement = 0.00 mm"
            ),
            "Motion Settings: Assembly camber angle. All membrane boundaries remain pinned and straight.",
        ),
        _detail(
            "Flapping angular speed",
            "omega_amp = 2*pi*f*Phi",
            (
                f"Phi = {math.degrees(flap_angle_rad):.2f} deg, "
                f"f = {flapping_rate_hz:.2f} Hz, omega_amp = {omega_amp:.3f} rad/s"
            ),
            "Motion Settings: Flapping angle and Flapping rate.",
        ),
        _detail(
            "Span-weighted radius",
            "<r^2> = integral(c(r)*r^2 dr) / integral(c(r) dr)",
            (
                f"integral(c dr) = {_fmt_m2(chord_moments['area'])}, "
                f"sqrt(<r^2>) = {_fmt_m(math.sqrt(max(mean_r_squared, 0.0)))}"
            ),
            "Chord Distribution sampled from the current wing shape.",
        ),
        _detail(
            "Equivalent flapping speed",
            "V_rms = omega_amp * sqrt(<r^2> / 2)",
            f"V_rms = {v_rms:.3f} m/s",
            "Derived from Motion Settings and the current chord distribution.",
        ),
        _detail(
            "Dynamic pressure",
            "q = 0.5 * rho * V_rms^2",
            f"rho = {rho:.3f} kg/m3, q = {dynamic_pressure:.3f} Pa",
            "Aerodynamic Check: Air density. V_rms from the previous step.",
        ),
        _detail(
            "Reynolds number",
            "Re = rho * V_rms * c_mean / mu",
            f"mu = {AIR_DYNAMIC_VISCOSITY:.2e} Pa*s, Re = {reynolds:.2e}",
            "Air density from Aerodynamic Check; c_mean from Wing Details.",
        ),
        _detail(
            "Carbon stiffness index",
            "K_cf = clamp(0.28 * (L_half/R) * (d_avg/0.8 mm), 0, 1.5)",
            (
                f"L_half = {_fmt_m(carbon['halfLengthM'])}, "
                f"d_avg = {_fmt_m(carbon['avgDiameterM'])}, "
                f"K_cf = {carbon['stiffnessIndex']:.3f}"
            ),
            "Carbon Fiber Bars: generated bar length, diameter, and placement angle.",
        ),
        _detail(
            "Carbon flexibility factors",
            "eta_camber = max(0.55, 1 - 0.12*K_cf); eta_twist = max(0.50, 1 - 0.18*K_cf)",
            (
                f"eta_camber = {carbon['camberEfficiency']:.3f}, "
                f"eta_twist = {carbon['twistEfficiency']:.3f}"
            ),
            "Carbon stiffness index from the previous step.",
        ),
        _detail(
            "Carbon rod drag",
            "D_cf = q * (2*L_half*d_avg*orientation_factor) * C_D_bar",
            (
                f"orientation_factor = {carbon['orientationFactor']:.3f}, "
                f"C_D_bar = 0.90, D_cf = {carbon['rodDragN']:.5f} N"
            ),
            "Carbon Fiber Bars and dynamic pressure.",
        ),
        _detail(
            "Effective angles",
            "camber_eff = camber*eta_camber; twist_eff = twist*eta_twist",
            (
                f"camber = {camber_angle_deg:.2f} deg -> {effective_camber_deg:.2f} deg, "
                f"twist = {twist_angle_deg:.2f} deg -> {effective_twist_deg:.2f} deg"
            ),
            "Motion Settings and Carbon Fiber Bars.",
        ),
        _detail(
            "Effective aerodynamic angle",
            "alpha_eff = pitch + 0.35*camber_eff + 0.18*twist_eff",
            (
                f"pitch = {pitch_angle_deg:.2f} deg, "
                f"alpha_eff = {effective_alpha_deg:.2f} deg"
            ),
            "Aerodynamic Check pitch angle, camber angle, twist angle, and carbon factors.",
        ),
    ]


def _fallback_calculation_details(
    result: dict[str, Any], *, aspect_ratio: float, area_full: float
) -> list[dict[str, str]]:
    return [
        _detail(
            "Fallback lift coefficient",
            "CL = clamp((2*pi*AR/(AR+2))*alpha_eff_rad*f_Re, -1.2, 1.65)",
            f"AR = {aspect_ratio:.3f}, CL = {result['cl']:.3f}",
            "Used only when the fast estimate is selected or PteraSoftware is unavailable.",
        ),
        _detail(
            "Fallback drag coefficient",
            "CD = CD0 + CL^2/(pi*e*AR) + D_cf/(q*S)",
            f"CD0 = 0.035, e = 0.76, CD = {result['cd']:.3f}",
            "Quasi-steady fallback model plus carbon rod drag.",
        ),
        _detail(
            "Fallback lift and drag",
            "L = q*S*CL; D = q*S*CD",
            (
                f"S = {_fmt_m2(area_full)}, L = {result['liftN']:.5f} N, "
                f"D = {result['dragN']:.5f} N"
            ),
            "Fallback coefficients and dynamic pressure.",
        ),
    ]


def _ptera_calculation_details(result: dict[str, Any]) -> list[dict[str, str]]:
    return [
        _detail(
            "PteraSoftware geometry",
            "Wing = root/tip WingCrossSections + symmetric mirrored wing",
            (
                f"Airfoil = {result.get('pteraAirfoil', 'n/a')}, "
                f"mesh = {result.get('pteraSpanwisePanels', PTERA_SPANWISE_PANELS)} span x "
                f"{result.get('pteraChordwisePanels', PTERA_CHORDWISE_PANELS)} chord panels per side"
            ),
            "Wing Shape Editor dimensions and effective camber/twist.",
        ),
        _detail(
            "PteraSoftware operating point",
            "OperatingPoint(rho, V_rms, alpha_eff)",
            (
                f"rho = {result['rhoKgM3']:.3f} kg/m3, "
                f"V_rms = {result['effectiveSpeedMps']:.3f} m/s, "
                f"alpha_eff = {result['effectiveAlphaDeg']:.2f} deg"
            ),
            "Aerodynamic Check controls plus derived equivalent flapping speed.",
        ),
        _detail(
            "PteraSoftware lift and drag",
            "L = -F_W,z; D = -F_W,x + D_cf",
            (
                f"L = {result['liftN']:.5f} N, "
                f"D = {result['dragN']:.5f} N, "
                f"CL/CD = {result['cl']:.3f}/{result['cd']:.3f}"
            ),
            "PteraSoftware solver airplane force vector; carbon rod drag added to drag.",
        ),
        _detail(
            "Lift mass equivalent",
            "m_eq = L / g",
            f"m_eq = {result['liftG']:.2f} gf",
            "Final lift force result.",
        ),
    ]


def _detail(title: str, formula: str, value: str, source: str) -> dict[str, str]:
    return {
        "title": title,
        "formula": formula,
        "value": value,
        "source": source,
    }


def _fmt_m(value: float) -> str:
    return f"{value * 1000.0:.2f} mm"


def _fmt_m2(value: float) -> str:
    return f"{value:.6f} m2"


def _integrate_chord_moments(
    chord_data: list[Any], span: float, fallback_area: float
) -> dict[str, float]:
    samples: list[tuple[float, float]] = []
    for item in chord_data:
        if not isinstance(item, dict):
            continue
        x = _maybe_number(item.get("x"))
        chord = _maybe_number(item.get("chord"))
        if x is None or chord is None or chord < 0:
            continue
        samples.append((x, chord))

    if len(samples) < 2:
        return {
            "area": fallback_area,
            "secondMoment": fallback_area * span * span / 3.0,
        }

    samples.sort(key=lambda pair: pair[0])
    min_x = samples[0][0]
    area = 0.0
    second_moment = 0.0
    for (x0, c0), (x1, c1) in zip(samples, samples[1:]):
        dx = x1 - x0
        if dx <= 0:
            continue
        r0 = x0 - min_x
        r1 = x1 - min_x
        area += 0.5 * (c0 + c1) * dx
        chord_slope = (c1 - c0) / dx
        chord_intercept = c0 - chord_slope * r0
        second_moment += (
            chord_slope * (r1**4 - r0**4) / 4.0
            + chord_intercept * (r1**3 - r0**3) / 3.0
        )

    return {
        "area": max(area, fallback_area, 1e-12),
        "secondMoment": max(second_moment, fallback_area * span * span / 6.0, 1e-15),
    }


def _flapping_rms_velocity(
    flap_angle_rad: float, flapping_rate_hz: float, chord_moments: dict[str, float]
) -> float:
    angular_rate_amplitude = 2.0 * math.pi * flapping_rate_hz * flap_angle_rad
    mean_r_squared = chord_moments["secondMoment"] / max(chord_moments["area"], 1e-12)
    return abs(angular_rate_amplitude) * math.sqrt(max(mean_r_squared, 0.0) / 2.0)


def _carbon_effects(
    structure: dict[str, Any],
    span: float,
    area_half: float,
    dynamic_pressure: float,
) -> dict[str, float]:
    bars = structure.get("generatedPhysicalBars") or []
    half_length = 0.0
    weighted_diameter = 0.0
    orientation_sum = 0.0

    for bar in bars:
        if not isinstance(bar, dict):
            continue
        length = _positive_number(bar.get("lengthM"), 0.0)
        diameter = _positive_number(bar.get("diameterM"), 0.0008)
        angle_deg = _maybe_number(bar.get("angleDeg"))
        angle_rad = math.radians(angle_deg if angle_deg is not None else 30.0)
        orientation = 0.25 + 0.75 * abs(math.sin(angle_rad))
        half_length += length
        weighted_diameter += length * diameter
        orientation_sum += length * orientation

    avg_diameter = weighted_diameter / half_length if half_length > 0 else 0.0
    orientation_factor = orientation_sum / half_length if half_length > 0 else 0.0
    density_index = (half_length / max(span, 1e-9)) * (avg_diameter / 0.0008)
    stiffness_index = max(0.0, min(1.5, 0.28 * density_index))
    camber_efficiency = max(0.55, 1.0 - 0.12 * stiffness_index)
    twist_efficiency = max(0.50, 1.0 - 0.18 * stiffness_index)
    rod_reference_area = 2.0 * half_length * avg_diameter * orientation_factor
    rod_drag_n = dynamic_pressure * rod_reference_area * 0.9

    return {
        "stiffnessIndex": stiffness_index,
        "camberEfficiency": camber_efficiency,
        "twistEfficiency": twist_efficiency,
        "rodDragN": rod_drag_n,
        "halfLengthM": half_length,
        "avgDiameterM": avg_diameter,
        "orientationFactor": orientation_factor,
    }


def _bounded_number(
    value: Any, fallback: float, lower: float, upper: float
) -> float:
    number = _maybe_number(value)
    if number is None:
        number = fallback
    return max(lower, min(upper, number))


def _first(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def _flow_condition_from_solver(solver_settings: dict[str, Any]) -> dict[str, Any]:
    requested = str(
        solver_settings.get("flowDirection")
        or solver_settings.get("aeroelasticFlowDirection")
        or solver_settings.get("uvlmFlowDirection")
        or "vertical_downwash"
    ).strip().lower().replace("-", "_").replace(" ", "_")
    if requested in {"horizontal", "horizontal_x", "horizontal_chordwise", "x", "+x", "chord"}:
        return {
            "freestreamDirection": [1.0, 0.0, 0.0],
            "freestreamDirectionLabel": "horizontal +x chordwise",
            "alphaDeg": 180.0,
            "gravityOn": False,
            "description": "Horizontal chordwise freestream",
        }
    if requested in {
        "vertical_downwash",
        "downwash",
        "wing_chord",
        "wing_chord_down",
        "upper_to_lower",
        "u_to_l",
        "local_chord",
    }:
        return {
            "freestreamDirection": [-1.0, 0.0, 0.0],
            "freestreamDirectionLabel": "wing chord U->L (-x)",
            "alphaDeg": 0.0,
            "gravityOn": False,
            "description": "Wing-designer top-edge to bottom-edge downwash condition",
        }
    if requested in {"vertical_down", "down", "-z"}:
        return {
            "freestreamDirection": [0.0, 0.0, -1.0],
            "freestreamDirectionLabel": "vertical -z",
            "alphaDeg": -90.0,
            "gravityOn": False,
            "description": "Vertical-flight/hover reverse vertical condition",
        }
    if requested in {"vertical_up", "up", "+z", "z"}:
        return {
            "freestreamDirection": [0.0, 0.0, 1.0],
            "freestreamDirectionLabel": "vertical +z",
            "alphaDeg": 90.0,
            "gravityOn": False,
            "description": "Vertical-flight/hover upwash condition",
        }
    return {
        "freestreamDirection": [-1.0, 0.0, 0.0],
        "freestreamDirectionLabel": "wing chord U->L (-x)",
        "alphaDeg": 0.0,
        "gravityOn": False,
        "description": "Wing-designer top-edge to bottom-edge downwash condition",
    }


def _positive_number(value: Any, fallback: float) -> float:
    number = _maybe_number(value)
    if number is None or number <= 0:
        return fallback
    return number


def _root_upper_chord_coordinate(metrics: dict[str, Any], root_chord: float) -> float:
    chord_data = metrics.get("chordData")
    root_section = chord_data[0] if isinstance(chord_data, list) and chord_data else {}
    default_upper = 0.5 * root_chord
    root_upper = (
        root_section.get("upper") if isinstance(root_section, dict) else default_upper
    )
    return _bounded_number(root_upper, default_upper, -10.0 * root_chord, 10.0 * root_chord)


def _maybe_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number
