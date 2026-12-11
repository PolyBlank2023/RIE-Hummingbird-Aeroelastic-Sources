"""Closed 33-frame native prefix conformance check; no native engine imports.

The accepted archive is read exactly once. A compact numerical extraction is
saved before offline checks. Native point geometry is reconstructed with the
exact frozen Panel, initializer and five-point population functions (AST only).
This checks implementation conformance, never a short-prefix stability claim.
"""
from __future__ import annotations
import csv
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace, MethodType
import numpy as np

OUT = Path(__file__).resolve().parent
CPL = OUT.parents[1]
RUNTIME = CPL / "elastic_velocity_v1"
CAMPAIGN = RUNTIME / "runs/p_0d318fbd83e745b8"
CASE = CAMPAIGN / "c_4648cbc1c8824d46"
sys.path.insert(0, str(RUNTIME))
import elastic_aero as adapter
import test_elastic_aero as geometry


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(name, value):
    (OUT / name).write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def entry(path):
    return {"path": Path(path).as_posix(), "sha256": sha(path), "bytes": Path(path).stat().st_size}


def native_points(meshes, times, cg, dt, ambient):
    op = SimpleNamespace(vInf_GP1__E=np.asarray(ambient))
    frames = [SimpleNamespace(timestamp_s=float(t), phase_rad=0., cg_world_m=tuple(cg[i]),
        left_world_m=meshes[i, 0], right_world_m=meshes[i, 1]) for i, t in enumerate(times)]
    problems = [geometry.problem(f, op, {"left": .02, "right": .02}) for f in frames]
    n = sum(w.panels.size for w in problems[0].airplanes[0].wings)
    owner = SimpleNamespace(delta_time=dt, num_panels=n,
        _get_steady_problem_at=lambda k: problems[k], _operating_point_at=lambda k: op)
    for corner in ("Fr", "Fl", "Bl", "Br"):
        setattr(owner, "_listStack"+corner+"brvp_GP1_CgP1", [np.zeros((n, 3)) for _ in frames])
    initialize = MethodType(geometry.frozen_methods["_initialize_panel_vortices_at"], owner)
    results = []
    for i in range(len(frames)):
        initialize(i)
        geometry.populate_points(owner, i)
        results.append([getattr(owner, attr).copy() for attr in adapter.POINT_ATTRIBUTES.values()])
    return np.asarray(results)


def main():
    terminal = read(CAMPAIGN / "actual_retained_tool_terminal.json")
    execution = read(CAMPAIGN / "execution_receipt.json")
    manifest = read(CASE / "run_manifest.json")
    worker = read(CASE / "worker_ownership.json")
    config = read(CASE / "resolved_config.json")
    assert terminal["exit_code"] == 0 and execution["actualDriverExitCode"] == 0
    assert execution["ownershipReleased"] is True and execution["stage"] == "prefix"
    assert manifest["status"] == "completed" and manifest["failure"] is None
    assert manifest["requestedExecutedIntervals"] == 32 and manifest["explicitLimitedPrefix"] is True
    assert manifest["metrics"]["acceptedPhysicalIntervals"] == 32
    assert manifest["metrics"]["acceptedRecordedFrames"] == 33
    assert worker["actualDockerClientExitCode"] == 0 and worker["nativeClosed"] is True
    assert worker["ownedContainerFinalCheck"]["confirmedAbsent"] is True
    relevant = [Path(adapter.__file__), Path(geometry.__file__), adapter.FROZEN_TRANSACTION]
    relevant += [adapter.FROZEN_DONOR / relative for relative in adapter.GEOMETRY_SOURCE_SHA256]
    source_pins = {}
    for p in relevant:
        actual = entry(p)
        if str(p) in manifest["sourceBindings"]:
            assert actual["sha256"] == manifest["sourceBindings"][str(p)]["sha256"]
        elif p.is_relative_to(adapter.FROZEN_DONOR):
            assert actual["sha256"] == adapter.GEOMETRY_SOURCE_SHA256[p.relative_to(adapter.FROZEN_DONOR).as_posix()]
        source_pins[p.as_posix()] = actual
    raw_path = CASE / "raw_outputs/accepted_frames.jsonl.gz"
    compressed = raw_path.read_bytes()  # sole read of the original accepted archive
    raw_sha = hashlib.sha256(compressed).hexdigest()
    assert raw_sha == manifest["outputs"]["raw_outputs/accepted_frames.jsonl.gz"]["sha256"]
    records = [json.loads(line) for line in gzip.decompress(compressed).splitlines()]
    del compressed
    assert len(records) == 33
    names, sides = list(adapter.POINT_ATTRIBUTES), list(adapter.SIDES)
    parts = ["right_leg", "front_leg", "left_leg", "back_leg", "unsteady"]
    arrays = {"step": np.array([r["step"] for r in records]),
        "time_s": np.array([r["timestampS"] for r in records]),
        "cg_world_m": np.array([r["cgWorldM"] for r in records]),
        "world_mesh_m": np.array([[r["meshesWorldM"][s] for s in sides] for r in records]),
        "elastic_world_m": np.array([[r["elasticVelocityEvidence"]["inputElasticMeshWorldM"][s] for s in sides] for r in records]),
        "elastic_rate_world_mps": np.array([[r["elasticVelocityEvidence"]["inputElasticRateWorldMps"][s] for s in sides] for r in records]),
        "movement_return_ptera_mps": np.array([[r["experimentalTemporalDiagnostics"]["actualMovementReturnValuesPteraMps"][n] for n in names] for r in records]),
        "gamma": np.array([sum((r["wings"][s]["boundCirculationM2ps"] for s in sides), []) for r in records]),
        "gamma_derivative_numerator": np.array([r["experimentalTemporalDiagnostics"]["actualGammaDerivativeNumeratorM2ps"] for r in records]),
        "native_force_parts_GP1_N": np.array([[r["actualNativeForceAssemblyParts"]["forcesGP1N"][p] for p in parts] for r in records]),
        "native_moment_parts_GP1_Nm": np.array([[r["actualNativeForceAssemblyParts"]["momentsGP1AboutCgP1Nm"][p] for p in parts] for r in records]),
        "native_total_force_GP1_N": np.array([r["actualNativeForceAssemblyParts"]["nativeTotalForcesGP1N"] for r in records]),
        "native_total_moment_GP1_Nm": np.array([r["actualNativeForceAssemblyParts"]["nativeTotalMomentsGP1AboutCgP1Nm"] for r in records]),
        "panel_force_world_N": np.array([sum(([p["forceWorldN"] for p in r["wings"][s]["panels"]] for s in sides), []) for r in records]),
        "panel_moment_world_Nm": np.array([sum(([p["momentAboutCgWorldNm"] for p in r["wings"][s]["panels"]] for s in sides), []) for r in records]),
        "total_wrench_world": np.array([r["forceWorldN"]+r["momentAboutCgWorldNm"] for r in records]),
        "wing_wrench_world": np.array([[r["wings"][s]["forceWorldN"]+r["wings"][s]["momentAboutCgWorldNm"] for s in sides] for r in records])}
    np.savez_compressed(OUT / "actual_prefix_arrays.npz", **arrays)
    meta = [{"step": r["step"], "elasticVelocityEvidence": {k: v for k, v in r["elasticVelocityEvidence"].items()
             if k not in ("inputElasticMeshWorldM", "inputElasticRateWorldMps")},
             "temporal": {k: v for k, v in r["experimentalTemporalDiagnostics"].items()
             if k not in ("actualMovementReturnValuesPteraMps", "actualGammaDerivativeNumeratorM2ps")}}
            for r in records]
    write("recorded_motion_metadata.json", meta)
    np.testing.assert_array_equal(arrays["step"], np.arange(33))
    dt = config["resolved_native_dt_s"]
    np.testing.assert_array_equal(arrays["time_s"], np.arange(33)*dt)
    assert all(np.isfinite(v).all() for v in arrays.values())
    native = native_points(arrays["world_mesh_m"], arrays["time_s"], arrays["cg_world_m"], dt,
                           config["physical_ambient_world_mps"])
    epoints, rates = [], []
    point_digest_checks, per_frame = [], []
    expected_gamma = []
    for i, r in enumerate(records):
        ev = r["elasticVelocityEvidence"]
        mesh = {s: arrays["elastic_world_m"][i, j] for j, s in enumerate(sides)}
        rate = {s: arrays["elastic_rate_world_mps"][i, j] for j, s in enumerate(sides)}
        previous = None if i == 0 else {s: arrays["elastic_world_m"][i-1, j] for j, s in enumerate(sides)}
        previous_rate = None if i == 0 else {s: arrays["elastic_rate_world_mps"][i-1, j] for j, s in enumerate(sides)}
        # This invokes the executed candidate's exact, source-pinned linear map;
        # the independent native full-geometry map above is exact frozen AST.
        point = adapter.point_sets_from_elastic(mesh, previous)
        point_rate = adapter.point_sets_from_elastic(rate, previous_rate)
        epoints.append(np.array([point[n] for n in names])); rates.append(np.array([point_rate[n] for n in names]))
        for j, s in enumerate(sides):
            assert adapter.array_digest(mesh[s]) == ev["inputMotionDigests"]["vertexElasticWorldM"][s]
            assert adapter.array_digest(rate[s]) == ev["inputMotionDigests"]["vertexElasticRateWorldMps"][s]
            np.testing.assert_array_equal(mesh[s], r["elasticMotionInput"]["elasticMeshWorldM"][s])
            np.testing.assert_array_equal(rate[s], r["elasticMotionInput"]["elasticRateWorldMps"][s])
        current_original = np.zeros_like(native[i]) if i == 0 else (
            -(native[i]-native[i-1])/dt if i == 1 else -(3.*native[i]-4.*native[i-1]+native[i-2])/(2.*dt))
        ediff = np.zeros_like(epoints[i]) if i == 0 else (
            (epoints[i]-epoints[i-1])/dt if i == 1 else (3.*epoints[i]-4.*epoints[i-1]+epoints[i-2])/(2.*dt))
        predicted = current_original if i == 0 else current_original + ediff - rates[i]
        item = {"step": i, "points": {}}
        for j, n in enumerate(names):
            detail = ev["actualPerPointReturn"][n]
            checks = {"mappedElasticDigestMatches": adapter.array_digest(point[n]) == detail["nativePointElasticSha256"],
                "mappedRateDigestMatches": adapter.array_digest(point_rate[n]) == detail["nativePointElasticRateSha256"],
                "recordedActualReturnDigestMatches": adapter.array_digest(arrays["movement_return_ptera_mps"][i, j]) == detail["actualReturnSha256"],
                "reconstructedOriginalReturnDigestMatches": adapter.array_digest(current_original[j]) == detail["originalReturnSha256"],
                "reconstructedCorrectedReturnDigestMatches": adapter.array_digest(predicted[j]) == detail["actualReturnSha256"]}
            if i:
                checks["mappedElasticDifferenceDigestMatches"] = adapter.array_digest(ediff[j]) == detail["elasticFiniteDifferenceSha256"]
            point_digest_checks.append(checks)
            item["points"][n] = {**checks,
                "maximumExpectedMinusRecordedMps": float(np.max(np.abs(predicted[j]-arrays["movement_return_ptera_mps"][i, j]))),
                "maximumElasticReplacementMps": float(np.max(np.abs(ediff[j]-rates[i, j]))) if isinstance(rates, np.ndarray) else float(np.max(np.abs(ediff[j]-rates[i][j])))}
        per_frame.append(item)
        gamma = arrays["gamma"]
        expected_gamma.append(gamma[i] if i == 0 else gamma[i]-gamma[i-1] if i == 1
            else (3.*gamma[i]-4.*gamma[i-1]+gamma[i-2])/2.)
        assert r["experimentalTemporalDiagnostics"]["gammaDerivativeStencil"] == ("backward1-starter" if i < 2 else "causal-BDF2")
    expected_gamma = np.asarray(expected_gamma)
    gamma_equal = bool(np.array_equal(expected_gamma, arrays["gamma_derivative_numerator"]))
    force_sums = arrays["native_force_parts_GP1_N"][:, 0].copy()
    moment_sums = arrays["native_moment_parts_GP1_Nm"][:, 0].copy()
    for k in range(1, 5):
        force_sums += arrays["native_force_parts_GP1_N"][:, k]
        moment_sums += arrays["native_moment_parts_GP1_Nm"][:, k]
    world_force = arrays["native_total_force_GP1_N"] * np.array((-1., 1., 1.))
    world_moment = arrays["native_total_moment_GP1_Nm"] * np.array((1., -1., -1.)) - np.cross(arrays["cg_world_m"][:, None, :], world_force)
    csv_rows = list(csv.DictReader((CASE / "history.csv").open(encoding="utf-8")))
    fields = ("Fx_N", "Fy_N", "Fz_N", "Mx_Nm", "My_Nm", "Mz_Nm")
    hist = np.array([[float(row[k]) for k in fields] for row in csv_rows])
    assert len(hist) == 33
    world_assembled = []
    for i in range(33):
        wing_rows = []
        for side in range(2):
            force = np.zeros(3); moment = np.zeros(3)
            for p in range(side*160, (side+1)*160):
                force += world_force[i, p]; moment += world_moment[i, p]
            wing_rows.append(np.r_[force, moment])
        world_assembled.append(wing_rows)
    world_assembled = np.asarray(world_assembled)
    all_digest_match = all(all(checks.values()) for checks in point_digest_checks)
    forces_exact = bool(np.array_equal(force_sums, arrays["native_total_force_GP1_N"]))
    moments_exact = bool(np.array_equal(moment_sums, arrays["native_total_moment_GP1_Nm"]))
    panel_exact = bool(np.array_equal(world_force, arrays["panel_force_world_N"]) and np.array_equal(world_moment, arrays["panel_moment_world_Nm"]))
    wing_exact = bool(np.array_equal(world_assembled, arrays["wing_wrench_world"]))
    total_exact = bool(np.array_equal(arrays["wing_wrench_world"].sum(axis=1), arrays["total_wrench_world"]))
    csv_exact = bool(np.array_equal(hist, arrays["total_wrench_world"]))
    aba = {str(i): read(CASE / ("endpoint_replay_%06d.json" % i)) for i in (1, 2)}
    assert all(v["passed"] is True for v in aba.values())
    passed = all((all_digest_match, gamma_equal, forces_exact, moments_exact, panel_exact, wing_exact, total_exact, csv_exact))
    result = {"schema": "closed-actual-elastic-prefix-conformance-review-v1", "reviewSource": entry(__file__),
        "campaign": CAMPAIGN.as_posix(), "case": CASE.as_posix(),
        "originalAcceptedArchiveReadPasses": 1, "acceptedArchive": {"path": raw_path.as_posix(), "sha256": raw_sha},
        "nativeTerminal": terminal, "workerClosedAndAbsent": True, "nativeFrames": 33,
        "nativeIntervals": 32, "completeCycles": 0, "timeRangeS": [float(arrays["time_s"][0]), float(arrays["time_s"][-1])],
        "sourcePins": source_pins, "allFivePointsAll33FramesAllRecordedAndReconstructedDigestsExact": all_digest_match,
        "allRecordedGammaBDF2NumeratorsExactFromActualGamma": gamma_equal,
        "maximumGammaNumeratorDifferenceM2ps": float(np.max(np.abs(expected_gamma-arrays["gamma_derivative_numerator"]))),
        "fiveNativeForcePartsSumExactlyToNativePanelTotal": forces_exact,
        "fiveNativeMomentPartsSumExactlyToNativePanelTotal": moments_exact,
        "nativePolarAxialCGTransformsExactlyMatchRecordedPanelWrenches": panel_exact,
        "signedPanelSumsExactlyMatchEachWingWrench": wing_exact,
        "signedWingSumsExactlyMatchTotalWrench": total_exact,
        "allSixSignedCsvTotalWrenchesExactlyMatchRaw": csv_exact,
        "perFrameAllFiveMotionChecks": per_frame, "ABAreplayPassedAtEndpoints": [1, 2],
        "allImplementationChecksPassed": passed,
        "admitFreshThreeCycleImplementationGate": passed,
        "scope": "Admit own fresh 640-step/cycle, 3-cycle test with unchanged policy, physical model and full native guards; no stability inference from 0.002 s prefix.",
        "stableQualified": False, "physicalAccuracyQualified": False, "fullRefinementQualified": False,
        "derivedArrayExtraction": entry(OUT / "actual_prefix_arrays.npz")}
    write("review.json", result)
    (OUT / "FINDINGS.md").write_text(
        "The fresh native prefix closed successfully: 32 intervals, 33 frames, 0.002 s, zero complete cycles.\n\n"
        f"All implementation checks passed: **{passed}**. All five movement point sets were checked using exact frozen geometry functions, recorded elastic input/rate and accepted histories, including the TE .75/.25 map. "
        f"All recorded/reconstructed motion digests matched exactly: **{all_digest_match}**. "
        f"Actual Gamma starter/BDF2 numerators matched exactly: **{gamma_equal}**. Five force/moment contributions, polar/axial/CG transforms and every signed per-wing/total load matched: **{all((forces_exact,moments_exact,panel_exact,wing_exact,total_exact,csv_exact))}**. "
        "Native rate-only A/B/A proofs passed at endpoints 1 and 2.\n\n"
        "Recommendation: admit the candidate's own fresh three-cycle gate with unchanged settings and guards. This short implementation prefix supplies no cycle or stability qualification. "
        "No native process was launched by this review; the accepted archive was read once and a compact numerical extraction was saved.\n",
        encoding="utf-8")
    print(json.dumps({"allImplementationChecksPassed": passed,
        "allMotionDigestsExact": all_digest_match, "gammaExact": gamma_equal,
        "loadChecks": [forces_exact, moments_exact, panel_exact, wing_exact, total_exact, csv_exact],
        "review": (OUT / "review.json").as_posix()}))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
