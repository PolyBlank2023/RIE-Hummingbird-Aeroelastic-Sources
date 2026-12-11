"""Strict closed-320 entry point; preparation/import never reads a native case.

Run only after the retained driver reports the320 child completed and640 began.
The source-only preparation does not constitute authorization to read a live run.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
N, CYCLES, FREQUENCY=320,12,25.


def phase_plan():
    return [{"nativeFrameIndex":3520+16*k,"cycleRelativePhaseDeg":18*k,
             "nominalPlannedTimeS":(3520+16*k)/(N*FREQUENCY)} for k in range(20)]


def require(condition,message):
    if not condition:
        raise ValueError(message)


def validate_closed320_metadata(manifest,metrics,resolved,owner):
    require(manifest.get("status")=="completed" and manifest.get("failure") is None and bool(manifest.get("endedUtc")),
            "The320 native child must actually be completed/closed before any archive read.")
    require(manifest.get("metrics")==metrics and manifest.get("resolvedConfig")==resolved,
            "Closed child manifest and metric/config files differ.")
    require(owner.get("nativeClosed") is True and owner.get("actualDockerClientExitCode")==0
            and owner.get("ownedContainerFinalCheck",{}).get("confirmedAbsent") is True
            and owner.get("containerName","").startswith("v5-coupling-guard-"),
            "The320 owned structural worker has not been confirmed closed/absent.")
    require(resolved.get("steps_per_cycle")==N and resolved.get("cycle_count")==CYCLES
            and resolved.get("num_intervals")==3840 and resolved.get("num_frames")==3841,
            "Only the completed320-step12-cycle child with3840 intervals/3841 frames is admitted.")
    require(metrics.get("acceptedPhysicalIntervals")==3840 and metrics.get("acceptedRecordedFrames")==3841
            and metrics.get("completeFullResearchHorizon") is True
            and metrics.get("completeRequestedExecutedHorizon") is True
            and metrics.get("explicitLimitedPrefix") is False,
            "An incomplete/prefix320 child cannot supply this montage.")
    require(manifest.get("requestedFullResearchIntervals")==3840
            and manifest.get("requestedExecutedIntervals")==3840 and manifest.get("explicitLimitedPrefix") is False,
            "The manifest describes a limited/different native horizon.")
    require(resolved.get("frequency_hz")==FREQUENCY and resolved.get("resolved_native_dt_s")==.000125
            and resolved.get("resolved_structural_dt_s")==.00003125 and resolved.get("structural_substeps")==4,
            "The declared320 native/four-quarter clock differs from the planned source.")
    require(resolved.get("span_panels")==20 and resolved.get("chord_panels")==8
            and resolved.get("geometry_branch")=="live_effective_beam_z"
            and resolved.get("max_wake_rows")==640,
            "The intended S6C1 native geometry/panel/wake setup differs.")
    require(Path(resolved.get("case_dat","")).parent.name=="S6_C1_baseline",
            "The selected child is not the intended S6C1 test-wing configuration.")
    require(math.isclose(metrics.get("acceptedDurationS",-1),.48,rel_tol=0,abs_tol=1e-10),
            "Completed320 native duration differs from0.48s.")
    return phase_plan()


def extract(closed_case,output):
    # These compact CLOSED child receipts are read only when explicitly called.
    # No parent receipt, other native child or active-history path is followed.
    case=Path(closed_case).resolve(strict=True)
    read=lambda name:json.loads((case/name).read_text(encoding="utf-8-sig"))
    manifest,metrics,resolved,owner=[read(name) for name in ("run_manifest.json","metrics.json","resolved_config.json","worker_ownership.json")]
    validate_closed320_metadata(manifest,metrics,resolved,owner)
    spec=importlib.util.spec_from_file_location("pending_closed320_geometry_core",HERE/"extract_geometry_core.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The preserved method performs exactly one sequential compressed archive
    # pass with inline SHA/byte verification, retains only20 actual right meshes,
    # and verifies G(q_z,m) reconstruction before accepting G(0,m) colour.
    return module.extract(case,output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--closed-case",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    extract(args.closed_case,args.output)
