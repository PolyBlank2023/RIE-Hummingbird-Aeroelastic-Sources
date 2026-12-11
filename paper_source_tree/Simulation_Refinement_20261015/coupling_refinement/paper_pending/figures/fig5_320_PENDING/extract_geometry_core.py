"""One sequential closed-archive pass for a pending native-geometry montage.

Reusable for the final 320-step child only after it has actually closed and been
assessed. No native aerodynamic/structural solver is imported or executed.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np

V3 = Path("D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v3")
sys.path.insert(0, str(V3/"structural_interface"))
from fixed_rig_interface import FixedWingConfig, FixedRigInterface, DONOR
from fixed_kinematics import state_rotation, rig_points_in_world
from v5_app.frames import wing_point_to_body


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def bind(path):
    path = Path(path)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


def require(condition, message):
    if not condition:
        raise ValueError(message)


class SequentialDigestReader:
    def __init__(self, stream):
        self.stream, self.digest, self.bytes = stream, hashlib.sha256(), 0
    def read(self, size=-1):
        value = self.stream.read(size)
        self.digest.update(value)
        self.bytes += len(value)
        return value
    def tell(self):
        return self.stream.tell()
    def seek(self, *args):
        raise RuntimeError("A second/archive-seeking pass is forbidden by this extractor.")


def reconstructed_world(interface, side, timestamp, native, zero_beam=False):
    phase = interface.phase_rate*timestamp
    nodes, reference = np.asarray(native["nodesAM"]), np.asarray(native["referenceNodesAM"])
    delta = np.zeros(len(nodes)) if zero_beam else nodes[:, 2]-reference[:, 2]
    shape = interface.reconstruction.solve(interface.case, side, interface.root_at(side, phase), phase, None,
        beam_delta_z_m=tuple(delta), membrane_flexibility=interface.cfg.membrane_flexibility)
    body_points = [[wing_point_to_body(side, p, interface.case.wing_gap_m, interface.cfg.rig_mount_height_m,
                   interface.case.root_upper_m) for p in row] for row in shape.mesh.points]
    return rig_points_in_world(body_points, interface.rig_at(timestamp), interface.cg)


def extract(closed_case, output):
    directory, output = Path(closed_case).resolve(strict=True), Path(output).resolve()
    require(not output.exists(), "Geometry extraction is append-only; select a new output directory.")
    manifest = load(directory/"run_manifest.json")
    cfg_input, resolved = load(directory/"case.json"), load(directory/"resolved_config.json")
    metrics, owner = load(directory/"metrics.json"), load(directory/"worker_ownership.json")
    require(manifest["status"] == "completed" and manifest["failure"] is None and manifest.get("endedUtc"), "Only a completed closed native child is allowed.")
    require(owner["nativeClosed"] and owner["actualDockerClientExitCode"] == 0 and owner["ownedContainerFinalCheck"]["confirmedAbsent"], "Owned native worker closure is required.")
    require(metrics == manifest["metrics"] and metrics["completeFullResearchHorizon"] and not metrics["explicitLimitedPrefix"], "A limited/unfinished native child cannot supply this pending plate.")
    config = FixedWingConfig.from_dict(cfg_input)
    require(config.resolved() == resolved == manifest["resolvedConfig"], "Closed geometry configuration is inconsistent.")
    n, cycles = resolved["steps_per_cycle"], resolved["cycle_count"]
    require(n % 20 == 0 and cycles >= 1 and resolved["geometry_branch"] == "live_effective_beam_z", "Twenty exact equally spaced native phases with live beam feedback required.")
    require(metrics["acceptedPhysicalIntervals"] == n*cycles and metrics["acceptedRecordedFrames"] == n*cycles+1, "Full closed accepted geometry coverage required.")
    source_interface = V3/"structural_interface/fixed_rig_interface.py"
    expected = manifest["sourceBindings"][str(source_interface)]
    require(bind(source_interface)["sha256"] == expected["sha256"], "Source-bound geometry interface changed.")
    snapshot_path = DONOR/"snapshot_manifest.json"
    expected_snapshot = manifest["sourceBindings"][str(snapshot_path)]
    require(bind(snapshot_path)["sha256"] == expected_snapshot["sha256"], "Frozen geometry donor snapshot differs from closed run.")
    snapshot = load(snapshot_path)
    geometry_sources = ("v5_app/structural.py", "v5_app/geometry.py", "v5_app/frames.py", "v5_app/kinematics.py", "v5_app/actuation.py")
    verified_sources = {}
    for name in geometry_sources:
        actual = bind(DONOR/name)
        expected_sha = next(row["sha256"] for row in snapshot["rows"] if row["path"] == name)
        require(actual["sha256"] == expected_sha, "Frozen geometry formula source differs: "+name)
        verified_sources[name] = actual
    interface = FixedRigInterface(config, resolved)
    selected_steps = [(cycles-1)*n + j*(n//20) for j in range(20)]
    selected = set(selected_steps)
    archive = directory/"raw_outputs/accepted_frames.jsonl.gz"
    declaration = manifest["outputs"]["raw_outputs/accepted_frames.jsonl.gz"]
    require(archive.stat().st_size == declaration["bytes"], "Closed accepted archive byte count differs before reading.")
    meshes, references, body_meshes, displacements, states, ledger = [], [], [], [], [], []
    frame_count = 0
    prefix = re.compile(rb'^\s*\{\s*"step"\s*:\s*(\d+)')
    with archive.open("rb") as compressed:
        tracked = SequentialDigestReader(compressed)
        with gzip.GzipFile(fileobj=tracked, mode="rb") as stream:
            for line in stream:
                match = prefix.match(line)
                require(match is not None, "Accepted raw schema no longer has the source-bound leading step field.")
                step = int(match.group(1))
                require(step == frame_count, "Native accepted archive step skipped or repeated.")
                frame_count += 1
                if step not in selected:
                    continue
                raw = json.loads(line)
                timestamp, phase = raw["timestampS"], raw["unwrappedPhaseRad"]
                native = raw["liveStructuralStates"]
                interface.validate_states(native, timestamp, 4*step)
                require(phase == interface.phase_rate*timestamp, "Recorded phase differs from exact frozen geometry evaluation clock.")
                actual = np.asarray(raw["meshesWorldM"]["right"], dtype=float)
                rebuilt = reconstructed_world(interface, "right", timestamp, native["right"], False)
                reference = reconstructed_world(interface, "right", timestamp, native["right"], True)
                require(actual.shape == reference.shape == (config.span_panels+1, config.chord_panels+1, 3), "Material mesh topology differs.")
                error = float(np.max(np.abs(actual-rebuilt)))
                require(error <= 1e-12, "Cannot defend the same-phase reference: G does not reconstruct actual recorded geometry.")
                distance = np.linalg.norm(actual-reference, axis=-1)
                require(np.isfinite(distance).all(), "Reference separation is nonfinite.")
                rig = interface.rig_at(timestamp)
                rotation = state_rotation(rig)
                body = (actual-np.asarray(rig.position_world_m))@rotation + interface.cg
                body_reference = (reference-np.asarray(rig.position_world_m))@rotation + interface.cg
                delta = np.asarray(native["right"]["nodesAM"])[:, 2]-np.asarray(native["right"]["referenceNodesAM"])[:, 2]
                require(float(np.max(distance)) <= float(np.max(np.abs(delta))) + 1e-12, "Affine beam-Z surface map distance exceeds its native input bound.")
                require(float(np.max(np.abs(actual[:, 0]-reference[:, 0]))) <= 1e-12 and float(np.max(np.abs(actual[0]-reference[0]))) <= 1e-12, "Same-phase reference violates retained leading-edge/root constraints.")
                j = selected_steps.index(step)
                relative_phase = phase - interface.phase_rate*((cycles-1)/config.frequency_hz)
                require(abs(relative_phase - j*2*np.pi/20) < 1e-10, "Selected native phases are not equally spaced.")
                meshes.append(actual); references.append(reference); body_meshes.append(body)
                displacements.append(distance); states.append(delta)
                ledger.append({"panelIndex": j, "nativeFrameIndex": step, "nativeStructuralQuarterStep": native["right"]["step"],
                    "timestampS": timestamp, "timestampHex": float(timestamp).hex(), "unwrappedPhaseRad": phase,
                    "cycleRelativePhaseDeg": j*18, "actualRecordedMeshMatchesFrozenGExactly": bool(np.array_equal(actual, rebuilt)),
                    "maximumActualVsRebuiltCoordinateDifferenceM": error,
                    "maximumCorrespondingVertexSeparationM": float(np.max(distance)),
                    "maximumNativeBeamZInputMagnitudeM": float(np.max(np.abs(delta))),
                    "maximumBodyProjectionRoundTripResidualM": float(np.max(np.abs(((body-interface.cg)@rotation.T+rig.position_world_m)-actual))),
                    "nativeStructuralGuard": native["right"].get("structuralGuard"),
                    "bodyToWorldRotationMatrix": rotation.tolist(), "rigWorldPositionM": list(rig.position_world_m),
                    "rigOriginToReferenceBodyM": interface.cg.tolist()})
    require(frame_count == cycles*n+1 and len(ledger) == 20, "Full accepted archive or selected phase coverage differs.")
    require(tracked.bytes == declaration["bytes"] and tracked.digest.hexdigest() == declaration["sha256"], "One-pass compressed archive SHA/byte-count guard failed.")
    require("pterasoftware" not in sys.modules and "sharpy" not in sys.modules, "No numerical engine import is allowed during geometry extraction.")
    output.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(output/"selected_geometry.npz", actual_world_m=np.asarray(meshes), zero_beam_reference_world_m=np.asarray(references),
        actual_body_rig_m=np.asarray(body_meshes), vertex_separation_m=np.asarray(displacements), native_beam_z_m=np.asarray(states),
        native_frame_indices=np.asarray(selected_steps), timestamps_s=np.asarray([r["timestampS"] for r in ledger]),
        relative_phase_deg=np.arange(20)*18, reference_body_rig_m=np.asarray([(x-np.asarray(interface.rig_at(t["timestampS"]).position_world_m))@state_rotation(interface.rig_at(t["timestampS"]))+interface.cg for x,t in zip(references,ledger)]))
    input_paths = [directory/name for name in ("run_manifest.json", "case.json", "resolved_config.json", "metrics.json", "worker_ownership.json")]
    result = {"schema": "pending-right-native-wing-cycle-geometry-extraction-1", "createdUtc": datetime.now(timezone.utc).isoformat(),
        "status": "PENDING_CLOSED_320_SOURCE_REQUIRES_FULL_FAMILY" if n == 320 else "PENDING_OTHER_RESOLUTION_REQUIRES_FULL_ASSESSMENT",
        "manuscriptReplacementPerformed": False, "case": str(directory), "wing": "right", "testWingIdentifier": Path(config.case_dat).parent.name,
        "sourceResolutionIntervalsPerCycle": n, "nativeDtS": interface.dt, "structuralQuarterDtS": interface.dt/4,
        "selectedCycle": cycles, "selectedSamples": 20, "phaseIncrementDeg": 18, "nativeFrameStride": n//20,
        "panelTopology": [config.span_panels, config.chord_panels], "frameLedger": ledger,
        "archive": {"path": str(archive), "compressedBytesRead": tracked.bytes, "sha256Verified": tracked.digest.hexdigest(),
                    "sequentialReadPasses": 1, "totalAcceptedFramesObserved": frame_count},
        "surfaceDefinition": "Actual recorded mesh X=G(q_z,m), reconstructed by unchanged frozen ReferenceMembraneAdapter and named wing-to-body/world transforms.",
        "referenceDefinition": "X0=G(q_z=0,m) at the identical recorded timestamp/phase, with the same prescribed camber, feathering, flap, constrained root, fixture and body pose. This is a geometric zero-beam reference, not a new suppressed-feedback native solve.",
        "colorDefinition": "Vertex d_v=norm(X_v-X0_v) in metres; panel color is mean of its four d_v values, displayed in millimetres.",
        "displayTransform": "X_body_rig=((X_world-r_world) @ R_body_to_world)+cg_body; identical rigid translation/rotation for actual and reference. Flap/feathering stay in geometry; no body/wing pose is invented.",
        "geometryMagnification": 1, "deformationMagnification": 1, "pressureWakeOrViscousFieldInferred": False,
        "fullSHARPyMembraneOrMaterialStrainClaim": False, "nativeSolverExecuted": False, "numericEngineImported": False,
        "maximumSelectedVertexSeparationM": float(np.max(displacements)), "source": bind(__file__),
        "frozenFormulaSources": verified_sources, "interfaceSource": bind(source_interface), "donorSnapshot": bind(snapshot_path),
        "caseDat": bind(config.case_dat), "inputs": [bind(p) for p in input_paths], "selectedArrayFile": bind(output/"selected_geometry.npz")}
    (output/"selected_geometry_ledger.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "selected": len(ledger), "maxSelectedSeparationMM": result["maximumSelectedVertexSeparationM"]*1000,
        "sourceFrames": selected_steps, "onePassCompressedBytesRead": tracked.bytes, "archiveSha256": tracked.digest.hexdigest(),
        "allActualReconstructionExact": all(r["actualRecordedMeshMatchesFrozenGExactly"] for r in ledger)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--closed-case", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    extract(args.closed_case, args.output)
