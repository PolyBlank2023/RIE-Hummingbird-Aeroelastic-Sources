"""Run UVLM on critical kinematic cases and cross-compare with screening models.

Updated prescribed-geometry UVLM preset (12x6, 4 cycles, 21 steps) for
reproducible S6 results.

Run from V2 root:
    .venv/Scripts/python.exe paper/critical_case_uvlm_study.py
"""

from __future__ import annotations

import json
import random
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
V2_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(V2_ROOT))

from hummingbird_simulator.aero_service import run_aero_simulation, run_aeroelastic_animation  # noqa: E402
from hummingbird_simulator.design_optimizer import build_candidate_payload  # noqa: E402
from nan_wing_solver.design_target import MotorGearBudget  # noqa: E402
from nan_wing_solver.geometry import WingGeometry  # noqa: E402
from nan_wing_solver.solver import NanSolver  # noqa: E402
from paper.paper_simulation_presets import UPDATED_ARTICLE_LABEL_COMPACT, UPDATED_ARTICLE_SOLVER  # noqa: E402

OUT_DIR = SCRIPT_DIR / "critical_cases"
FIG_DIR = V2_ROOT / "interactcadlatex" / "figures"
GF_TO_N = 9.80665e-3

ARTICLE_SOLVER = UPDATED_ARTICLE_SOLVER

FAMILY5 = {
    "root_chord_mm": 19.4,
    "tip_chord_mm": 10.8,
    "twist_angle_deg": 24.0,
    "camber_angle_deg": 16.0,
    "wing_gap_mm": 30.0,
    "bar_count": 2,
    "bar_diameter_mm": 0.8,
}


@dataclass(frozen=True)
class CriticalCase:
    case_id: str
    label: str
    span_mm: float
    flap_angle_deg: float
    flapping_rate_hz: float
    role: str


CRITICAL_CASES = [
    CriticalCase("C1_baseline", "Baseline", 70.0, 55.0, 25.0, "manuscript reference"),
    CriticalCase("C2_low_freq", "Low $f$", 70.0, 55.0, 15.0, "E7 frequency minimum"),
    CriticalCase("C3_high_freq", "High $f$", 70.0, 55.0, 30.0, "E7 frequency maximum"),
    CriticalCase("C4_high_stroke", "High $A_f$", 70.0, 90.0, 25.0, "E7 stroke maximum"),
    CriticalCase("C5_large_span", "Large $R$", 120.0, 55.0, 25.0, "E7 span maximum"),
]


def design_dict(case: CriticalCase) -> dict[str, Any]:
    return {
        "case_id": case.case_id,
        "source": "critical_study",
        **FAMILY5,
        "span_mm": case.span_mm,
        "flap_angle_deg": case.flap_angle_deg,
        "flapping_rate_hz": case.flapping_rate_hz,
    }


def nan_prediction(case: CriticalCase) -> dict[str, float]:
    # The simulator's flap angle is the one-sided harmonic amplitude A_f.
    # Nan's quasi-steady relation uses the full peak-to-peak stroke, 2*A_f.
    geom = WingGeometry(
        wing_length_m=case.span_mm / 1000.0,
        root_chord_m=FAMILY5["root_chord_mm"] / 1000.0,
        tip_chord_m=FAMILY5["tip_chord_mm"] / 1000.0,
        camber_deg=FAMILY5["camber_angle_deg"],
        stroke_amplitude_deg=2.0 * case.flap_angle_deg,
        frequency_hz=case.flapping_rate_hz,
    )
    pred = NanSolver().predict(geom)
    budget = MotorGearBudget()
    return {
        "lift_gf": pred.lift_gram_force,
        "power_w": pred.power_watt,
        "effective_cl": pred.effective_cl,
        "reynolds": pred.reynolds_number,
        "motor_rpm": budget.motor_rpm_for_flap(case.flapping_rate_hz),
        "within_power": pred.power_watt <= budget.usable_aero_power_w + 1e-9,
        "motor_speed_ok": budget.motor_rpm_for_flap(case.flapping_rate_hz) <= budget.no_load_motor_rpm + 1e-6,
    }


def frame_metrics(result: dict[str, Any]) -> dict[str, Any]:
    frames = result.get("frames") or []
    if not frames:
        return {}
    steps_per_cycle = max(2, int(result.get("stepsPerCycle") or len(frames)))
    final_frames = frames[-min(len(frames), steps_per_cycle):]
    signed_lifts = [
        float(frame.get("signedLiftN", frame.get("liftN", 0.0))) / GF_TO_N
        for frame in final_frames
    ]
    useful_lifts = [
        float(frame.get("usefulLiftN", max(0.0, frame.get("liftN", 0.0)))) / GF_TO_N
        for frame in final_frames
    ]
    wakes = [
        sum(len(wing.get("wakeRings") or []) for wing in frame.get("wings") or [])
        for frame in frames
    ]
    stroke = result.get("strokeLiftAnalysis") or {}
    convergence = result.get("cycleConvergence") or {}
    quality = result.get("numericalQuality") or {}
    return {
        "frame_count": len(frames),
        "final_useful_mean_lift_gf": float(
            result.get("finalMeanUsefulLiftN") or 0.0
        )
        / GF_TO_N,
        "final_peak_signed_lift_gf": max(abs(value) for value in signed_lifts),
        "final_peak_useful_lift_gf": max(useful_lifts),
        "positive_lift_duty": float(stroke.get("positiveLiftDuty") or 0.0),
        "last_cycle_relative_change": convergence.get("lastCycleRelativeChange"),
        "cycle_converged": convergence.get("converged"),
        "peak_to_rms_signed_lift": quality.get("peakToRmsSignedLift"),
        "stored_wake_rings": int(sum(wakes)),
    }


def evaluate_case(case: CriticalCase, rng: random.Random) -> dict[str, Any]:
    design = design_dict(case)
    payload = build_candidate_payload(
        design,
        solver="aeroelastic",
        aeroelastic_steps=17,
        aeroelastic_wake_rows=64,
        aeroelastic_scale=10.0,
        freestream_mps=0.45,
        rng=rng,
        jitter_bars=False,
    )
    payload["solver"].update(ARTICLE_SOLVER)
    payload["solver"]["mode"] = "auto"

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "payloads").mkdir(exist_ok=True)
    (OUT_DIR / "raw_results").mkdir(exist_ok=True)
    (OUT_DIR / "payloads" / f"{case.case_id}.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    nan = nan_prediction(case)

    fast_payload = json.loads(json.dumps(payload))
    fast_payload["solver"] = dict(fast_payload["solver"], mode="fast")
    t0 = time.perf_counter()
    fast_result = run_aero_simulation(fast_payload)
    fast_elapsed = time.perf_counter() - t0
    fast_lift = float(fast_result.get("liftG") or fast_result.get("liftN", 0) / GF_TO_N)

    t0 = time.perf_counter()
    uvlm_result = run_aeroelastic_animation(payload)
    uvlm_elapsed = time.perf_counter() - t0
    (OUT_DIR / "raw_results" / f"{case.case_id}.json").write_text(
        json.dumps({k: v for k, v in uvlm_result.items() if k != "frames"}, indent=2),
        encoding="utf-8",
    )
    # Store compact frame series only
    if uvlm_result.get("frames"):
        compact = [
            {
                "step": frame.get("step"),
                "timeS": frame.get("timeS"),
                "liftN": frame.get("liftN"),
                "signedLiftN": frame.get("signedLiftN"),
                "usefulLiftN": frame.get("usefulLiftN"),
                "forceW": frame.get("forceW"),
                "wakeRings": sum(len(w.get("wakeRings") or []) for w in frame.get("wings") or []),
            }
            for frame in uvlm_result["frames"]
        ]
        (OUT_DIR / "raw_results" / f"{case.case_id}_frames.json").write_text(
            json.dumps(compact, indent=2), encoding="utf-8"
        )

    uvlm_lift = float(
        uvlm_result.get("liftG")
        or uvlm_result.get("finalMeanLiftN", 0) / GF_TO_N
        or 0.0
    )
    metrics = frame_metrics(uvlm_result)

    return {
        "case_id": case.case_id,
        "label": case.label,
        "role": case.role,
        "geometry": {
            "span_mm": case.span_mm,
            "flap_angle_deg": case.flap_angle_deg,
            "flapping_rate_hz": case.flapping_rate_hz,
            **FAMILY5,
        },
        "nan_quasi_steady": nan,
        "fast_estimate_gf": fast_lift,
        "fast_elapsed_s": fast_elapsed,
        "uvlm": {
            "ok": bool(uvlm_result.get("ok")),
            "solver_used": uvlm_result.get("solverUsed", ""),
            "num_cycles": uvlm_result.get("numCycles"),
            "steps_per_cycle": uvlm_result.get("stepsPerCycle"),
            "spanwise_panels": uvlm_result.get("spanwisePanelsPerWing"),
            "chordwise_panels": uvlm_result.get("chordwisePanelsPerWing"),
            "max_wake_rows": uvlm_result.get("maxWakeRows"),
            "geometry_mode": "prescribed",
            "lift_gf": uvlm_lift,
            "elapsed_s": uvlm_elapsed,
            "error": uvlm_result.get("error", ""),
            **metrics,
        },
        "ratios": {
            "uvlm_to_nan": uvlm_lift / max(nan["lift_gf"], 1e-9),
            "fast_to_nan": fast_lift / max(nan["lift_gf"], 1e-9),
            "uvlm_to_fast": uvlm_lift / max(fast_lift, 1e-9),
        },
    }


def load_screening_best() -> dict[str, Any]:
    path = V2_ROOT / "optimization_runs" / "20260610_155345" / "candidate_results.csv"
    import csv

    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    best = max((r for r in rows if r.get("ok") == "True"), key=lambda r: float(r["lift_gf"]))
    return {
        "case_id": "C6_screening_best",
        "label": "Screening best",
        "role": "E4 Latin-hypercube optimum (coarse 3x2 mesh)",
        "geometry": {
            "span_mm": float(best["span_mm"]),
            "flap_angle_deg": float(best["flap_angle_deg"]),
            "flapping_rate_hz": float(best["flapping_rate_hz"]),
            "root_chord_mm": float(best["root_chord_mm"]),
            "tip_chord_mm": float(best["tip_chord_mm"]),
            "camber_angle_deg": float(best["camber_angle_deg"]),
        },
        "uvlm_coarse": {
            "lift_gf": float(best["lift_gf"]),
            "elapsed_s": float(best["elapsed_s"]),
            "mesh": "3x2, 1 cycle",
            "max_deformation_mm": float(best["max_deformation_mm"]),
        },
    }


def main() -> None:
    rng = random.Random(20260611)
    rows = [evaluate_case(case, rng) for case in CRITICAL_CASES]
    rows.append(load_screening_best())
    summary = {
        "mesh_preset": f"updated article {UPDATED_ARTICLE_LABEL_COMPACT}",
        "cases": rows,
    }
    (OUT_DIR / "critical_case_results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
