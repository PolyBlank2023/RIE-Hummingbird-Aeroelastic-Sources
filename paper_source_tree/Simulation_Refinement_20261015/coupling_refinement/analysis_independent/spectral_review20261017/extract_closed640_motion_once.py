"""One sequential pass of the explicitly authorized CLOSED640 accepted archive.

Preserve actual native endpoint arrays and mapped aerodynamic loads separately.
No trial archive, geometry reconstruction, native import or solver is used.
"""
from datetime import datetime, timezone
from pathlib import Path
import csv
import gzip
import hashlib
import json
import math
import time
import numpy as np

HERE=Path(__file__).resolve().parent
CPL=HERE.parents[1]
CASE=CPL/"family_ops_v1/runs/f_810927821fe14190/n640_bdb7f0300b034c00"
OUT=HERE/"closed640_native_motion"
SIDES=("left","right")
FIELDS=("nodesAM","referenceNodesAM","velocityAMps","accelerationAMps2",
        "rotationCRV","rotationRate","rotationAcceleration","q","dqdt","dqddt",
        "frameVelocityA","frameAccelerationA","frameQuaternion","framePosition","appliedNodalWrenchA")
N=7681
DT=1/16000


def load(path):return json.loads(Path(path).read_text(encoding="utf-8-sig"))
def bind(path):
    path=Path(path)
    return dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size)
def require(ok,message):
    if not ok:raise ValueError(message)


class SequentialDigestReader:
    def __init__(self,stream):self.stream,self.digest,self.bytes=stream,hashlib.sha256(),0
    def read(self,size=-1):
        value=self.stream.read(size);self.digest.update(value);self.bytes+=len(value);return value
    def tell(self):return self.stream.tell()
    def seek(self,*args):raise RuntimeError("Archive seeking or a second pass is forbidden")


def wrench(value):
    v=np.r_[value["forceWorldN"],value["momentAboutCgWorldNm"]]
    require(v.shape==(6,) and np.isfinite(v).all(),"Actual recorded six-load vector missing/nonfinite")
    return v


def extract():
    require(not OUT.exists(),"Append-only extraction requires a new directory; never reread this archive automatically")
    paths=[CASE/name for name in ("run_manifest.json","metrics.json","resolved_config.json","worker_ownership.json","initialize_request.json","initial_native_states.json","history.csv")]
    manifest,metrics,cfg,owner,initialize,initial=[load(p) for p in paths[:-1]]
    require(manifest["status"]=="completed" and manifest["failure"] is None and manifest.get("endedUtc"),"640 child is not closed/completed")
    require(manifest["metrics"]==metrics and manifest["resolvedConfig"]==cfg,"Completed child metadata differs")
    require(owner==manifest["workerOwnership"] and owner["nativeClosed"] is True and owner["actualDockerClientExitCode"]==0
        and owner["ownedContainerFinalCheck"]["confirmedAbsent"] is True,"Actual owned native worker closure/absence missing")
    require(cfg["steps_per_cycle"]==640 and cfg["cycle_count"]==12 and cfg["num_intervals"]==7680 and cfg["num_frames"]==N
        and cfg["resolved_native_dt_s"]==DT and cfg["resolved_structural_dt_s"]==DT/4
        and cfg["structural_substeps"]==4 and cfg["span_panels"]==20 and cfg["chord_panels"]==8
        and cfg["geometry_branch"]=="live_effective_beam_z" and cfg["max_wake_rows"]==1280,"640 source configuration differs")
    require(metrics["acceptedPhysicalIntervals"]==7680 and metrics["acceptedRecordedFrames"]==N
        and metrics["completeFullResearchHorizon"] is True and metrics["explicitLimitedPrefix"] is False,"Full640 coverage missing")
    for p in paths[1:]:
        expected=manifest["outputs"][p.name]
        require(bind(p)["sha256"]==expected["sha256"] and p.stat().st_size==expected["bytes"],"Bound compact input differs: "+p.name)
    with paths[-1].open(newline="",encoding="utf-8-sig") as stream:
        reader=csv.DictReader(stream);header=reader.fieldnames
        hist=np.asarray([[float(r[k]) for k in header] for r in reader])
    cols={k:hist[:,i] for i,k in enumerate(header)}
    require(len(hist)==N and np.array_equal(cols["step"],np.arange(N)),"Compact native history is incomplete")
    archived=CASE/"raw_outputs/accepted_frames.jsonl.gz"
    declared=manifest["outputs"]["raw_outputs/accepted_frames.jsonl.gz"]
    require(archived.stat().st_size==declared["bytes"],"Closed archive byte declaration differs before reading")
    # Allocate only small selected native arrays. Schema is determined by the
    # separately bound actual initialization; no missing field is synthesized.
    native={side:{name:np.empty((N,*np.asarray(initial[side][name]).shape),dtype=float)
                    for name in FIELDS} for side in SIDES}
    mapped=np.empty((N,2,21),dtype=float)
    reactions=np.empty((N,2,6),dtype=float)
    wing_loads=np.empty((N,2,6),dtype=float)
    total_loads=np.empty((N,6),dtype=float)
    clocks=np.empty((N,));phases=np.empty((N,));native_steps=np.empty((N,2),dtype=np.int64)
    OUT.mkdir(exist_ok=False)
    started=time.perf_counter();count=0
    try:
        with archived.open("rb") as compressed:
            tracked=SequentialDigestReader(compressed)
            with gzip.GzipFile(fileobj=tracked,mode="rb") as stream:
                for line in stream:
                    require(count<N,"Closed archive contains excess native frames")
                    record=json.loads(line)
                    require(record["step"]==count,"Accepted native frame index skipped/repeated")
                    timestamp=(4*count)*(DT/4)
                    require(record["timestampS"]==timestamp and record["unwrappedPhaseRad"]==2*math.pi*25*timestamp,"Recorded canonical endpoint clock/phase differs")
                    require(record["endpointTransaction"]["accepted"] is True,"Uncommitted aerodynamic trial found in accepted archive")
                    clocks[count]=record["timestampS"];phases[count]=record["unwrappedPhaseRad"]
                    total_loads[count]=wrench(record)
                    for si,side in enumerate(SIDES):
                        state=record["liveStructuralStates"][side]
                        require(state["step"]==4*count and state["timestampS"]==timestamp,"Actual native quarter count/time differs")
                        native_steps[count,si]=state["step"]
                        if count:
                            guard=state["structuralGuard"]
                            require(guard["nativeStepReturned"] and guard["finiteArraysPassed"] and not guard["nativeFailureMarkerObserved"],"Native finite/failure observation guard missing")
                        for name,array in native[side].items():
                            value=np.asarray(state[name],dtype=float)
                            require(value.shape==array.shape[1:] and np.isfinite(value).all(),"Missing/malformed/nonfinite actual native field: "+side+"."+name)
                            array[count]=value
                        require(np.array_equal(native[side]["referenceNodesAM"][count],np.asarray(initial[side]["referenceNodesAM"])),"Native reference nodes changed")
                        proof=record["loadTransfer"][side]
                        value=np.asarray(proof["retainedGeneralizedForceN"],dtype=float)
                        require(value.shape==(21,) and np.isfinite(value).all() and proof["nativeSixSignedLoadsPreserved"] is True,"Actual mapped retained load missing/invalid")
                        mapped[count,si]=value
                        reactions[count,si]=np.r_[proof["prescribedConstraintForceWorldN"],proof["prescribedConstraintMomentWorldNm"]]
                        require(np.isfinite(reactions[count,si]).all(),"Recorded reaction wrench invalid")
                        wing_loads[count,si]=wrench(record["wings"][side])
                    count+=1
                    if count%1024==0:
                        print(json.dumps(dict(stage="closed640_single_archive_pass",actualFramesExtracted=count,expectedFrames=N,elapsedS=time.perf_counter()-started)),flush=True)
            require(count==N,"Closed accepted archive ended early")
            require(tracked.bytes==declared["bytes"] and tracked.digest.hexdigest()==declared["sha256"],"Same-pass compressed SHA/byte verification failed")
        require(np.array_equal(clocks,cols["time_s"]) and np.array_equal(phases,cols["phase_rad"]),"Archive/compact native clocks differ")
        for si,side in enumerate(SIDES):
            for k,axis in enumerate(("Fx_N","Fy_N","Fz_N","Mx_Nm","My_Nm","Mz_Nm")):
                require(np.array_equal(wing_loads[:,si,k],cols[side+"_"+axis]),"Archive/compact signed wing wrench differs")
        for k,axis in enumerate(("Fx_N","Fy_N","Fz_N","Mx_Nm","My_Nm","Mz_Nm")):
            require(np.array_equal(total_loads[:,k],cols[axis]),"Archive/compact native total wrench differs")
        arrays=dict(native_endpoint_step=np.arange(N),native_quarter_steps=native_steps,timestamps_s=clocks,phase_rad=phases,
            actual_total_wrench_world_about_CG=total_loads,actual_perwing_wrench_world_about_CG=wing_loads,
            mapped_aerodynamic_retained_generalized_z_N=mapped,
            recorded_prescribed_constraint_wrench_world_about_CG=reactions)
        for side in SIDES:
            arrays.update({side+"_"+k:v for k,v in native[side].items()})
            arrays[side+"_derived_beamZ_m"]=native[side]["nodesAM"][:,:,2]-native[side]["referenceNodesAM"][:,:,2]
        np.savez_compressed(OUT/"actual_native_endpoint_arrays.npz",**arrays)
        with (OUT/"actual_signed_endpoint_summary.csv").open("x",newline="",encoding="utf-8") as f:
            axes=("Fx_N","Fy_N","Fz_N","Mx_Nm","My_Nm","Mz_Nm")
            names=["native_step","time_s","phase_rad"]+[g+"_"+a for g in ("total","left","right") for a in axes]
            names += [s+"_"+v for s in SIDES for v in ("tip_beamZ_m","tip_native_velocityA_Z_mps","tip_native_accelerationA_Z_mps2","tip_mapped_generalizedA_Z_N","tip_native_appliedA_Z_N","maxabs_mapped_minus_applied_Z_N")]
            writer=csv.writer(f);writer.writerow(names)
            for i in range(N):
                row=[i,clocks[i],phases[i],*total_loads[i],*wing_loads[i,0],*wing_loads[i,1]]
                for si,side in enumerate(SIDES):
                    row.extend([arrays[side+"_derived_beamZ_m"][i,-1],native[side]["velocityAMps"][i,-1,2],
                        native[side]["accelerationAMps2"][i,-1,2],mapped[i,si,-1],native[side]["appliedNodalWrenchA"][i,-1,2],
                        np.max(np.abs(mapped[i,si]-native[side]["appliedNodalWrenchA"][i,:,2]))])
                writer.writerow(row)
        donor=CPL.parent/"experimental_bdf2/v4/runtime_revision/01_sources/donor_native"
        sources=[CPL/"family_ops_v1/coupled_backend_ops.py",CPL/"v3/coupling_controller/implicit_interval.py",
            CPL/"v3/structural_interface/fixed_rig_interface.py",donor/"v5_app/sharpy_worker.py",
            donor/"v5_app/load_transfer.py",
            CPL.parent/"experimental_bdf2/v4/runtime_revision/02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native/fixed_kinematics.py"]
        receipt=dict(schema="actual-closed640-native-endpoint-motion-extraction-1",completedUtc=datetime.now(timezone.utc).isoformat(),
            status="completed",sourceCase=str(CASE),source=bind(Path(__file__)),sourceInputs=[bind(p) for p in paths],
            sourceSemantics=[bind(p) for p in sources],frames=count,firstTimestampS=clocks[0],lastTimestampS=clocks[-1],
            archive=dict(path=str(archived),sequentialReadPasses=1,compressedBytesRead=tracked.bytes,
                verifiedSamePassSha256=tracked.digest.hexdigest()),nativeArrays=FIELDS,
            numericArrayShapes={k:list(v.shape) for k,v in arrays.items()},
            coordinateAndUnitDefinitions={"nodesAM/referenceNodesAM":"Actual native material A-frame coordinates, m",
                "velocityAMps/accelerationAMps2":"Actual returned native material A-frame nodal arrays, m/s and m/s²; not reconstructed WORLD velocities",
                "q/dqdt/dqddt":"Raw native packed coordinates and time derivatives; preserve component order and mixed native coordinate units; do not identify each component as a nodal Z displacement",
                "appliedNodalWrenchA":"Actual worker self.applied_a=advance loadsA, six columns force N then moment N m in material A; native local follower rotation is separate",
                "mapped_aerodynamic_retained_generalized_z_N":"Actual recorded loadTransfer.retainedGeneralizedForceN, N,21 material-Z coordinates; aerodynamic Qnew, not native applied trial input",
                "frameAccelerationA":"Prescribed moving-frame physical acceleration/rotation plus transformed gravity convention retained; gravity is not added to aerodynamic/generalized load arrays"},
            initialNativeAppliedWrenchMaxAbs={s:float(np.max(np.abs(native[s]["appliedNodalWrenchA"][0]))) for s in SIDES},
            initialMappedGeneralizedLoadMaxAbsN={s:float(np.max(np.abs(mapped[0,si]))) for si,s in enumerate(SIDES)},
            initialVsLaterLoadSemantics="Native frame0 has initialized applied arrays; OPS Qstart is separately mapped native aerodynamic frame0. Later native applied endpoint is final-trial QguessUsed by unchanged controller/interval source; accepted mapped Qnew may differ by finite residual. Both are preserved without replacement.",
            missingFieldsSynthesized=False,positiveNativeConvergenceClaim=False,physicalEnergyOrUniqueCauseClaim=False,
            rawTrialArchiveRead=False,nativeSolverImportedOrLaunched=False,geometryOrRuntimeOrManuscriptEdited=False,
            outputs={p.name:bind(p) for p in OUT.iterdir() if p.is_file()})
        (OUT/"extraction_receipt.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n",encoding="utf-8")
        print(json.dumps(dict(output=str(OUT),actualFrames=count,actualExitMeaning="extracted actual source-bound arrays; no native test executed",
            elapsedS=time.perf_counter()-started,archive=receipt["archive"],receipt=bind(OUT/"extraction_receipt.json")),indent=2),flush=True)
    except BaseException as exc:
        (OUT/"extraction_failure.json").write_text(json.dumps(dict(type=type(exc).__name__,message=str(exc),
            framesExtractedBeforeFailure=count,elapsedS=time.perf_counter()-started,
            note="Preserve failure; no automatic second archive pass is authorized"),indent=2)+"\n",encoding="utf-8")
        raise


if __name__=="__main__":extract()
