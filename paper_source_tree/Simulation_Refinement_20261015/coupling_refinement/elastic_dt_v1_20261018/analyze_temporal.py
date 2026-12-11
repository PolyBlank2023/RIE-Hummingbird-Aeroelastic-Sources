"""Analyze only a genuinelyclosed320x12 against exactalreadyclosed640x12.

No native calls or rawframe/trialarchive reads. Signed, unshifted frozenstatistical
criteria are reused exactly. Spectral observationsnever establish broadstability.
"""
from __future__ import annotations
import argparse,csv,json,math,sys
from pathlib import Path
import numpy as np
import temporal_support as support
from temporal_support import ROOT,EV,FINE,load,write,sha,shared,long
AXES=shared.AXES;GROUPS=shared.GROUPS
TIP=("tip_z_m","tip_velocity_z_mps","tip_acceleration_z_mps2")

def table(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f);names=reader.fieldnames;rows=list(reader)
    if not names or len(names)!=len(set(names)):raise ValueError("Duplicate/missingCSVschema")
    a=np.asarray([[float(row[k]) for k in names] for row in rows])
    if not np.isfinite(a).all():raise ValueError("NonfiniteactualCSV")
    return {k:a[:,i] for i,k in enumerate(names)}

def histories(case,manifest,n):
    h=table(Path(case)/"history.csv");q=table(Path(case)/"accepted_quarters.csv");cfg=manifest["resolvedConfig"];m=manifest["metrics"];count=12*n
    if not(len(h["step"])==count+1 and np.array_equal(h["step"],np.arange(count+1)) and len(q["native_step"])==4*count+1 and np.array_equal(q["native_step"],np.arange(4*count+1))):raise ValueError("Incompleteendpoint/quarterclocks")
    dt=cfg["resolved_native_dt_s"]
    if np.max(np.abs(h["time_s"]-np.arange(count+1)*dt))>1e-12 or np.max(np.abs(q["time_s"]-np.arange(4*count+1)*(dt/4)))>1e-12:raise ValueError("Actualnativeclocksdiffer")
    if not(np.max(np.abs(h["phase_rad"]-h["time_s"]*2*np.pi*cfg["frequency_hz"]))<1e-9 and np.array_equal(h["coupling_iterations"][1:],m["acceptedEndpointCouplingIterations"])):raise ValueError("Actualphase/iterationsmismatch")
    if not np.all((h["linear_backward_error"]>=0)&(h["linear_backward_error"]<=1e-10)):raise ValueError("Frozenbackwarderrorguardfailed")
    for side in ("left","right"):
        for channel in TIP:
            if not np.array_equal(q[side+"_"+channel][::4],h[side+"_"+channel]):raise ValueError("Actualquarter/endpointtelemetrymismatch")
    wrench={g:np.column_stack([h[a if g=="total" else g+"_"+a] for a in AXES]) for g in GROUPS}
    error=np.max(np.abs(wrench["total"]-wrench["left"]-wrench["right"]),axis=0)
    if np.any(error>1e-11):raise ValueError("Sixsignedperwingsumfailed")
    return h,q,wrench,error

def coarse_closed(case):
    case=Path(case).resolve();campaign=case.parent
    if not case.is_relative_to(EV/"runs"):raise ValueError("Unexpectednewcoarsecasepath")
    receipt=load(campaign/"execution_receipt.json");terminal=load(campaign/"actual_retained_tool_terminal.json");m=load(case/"run_manifest.json")
    if not(receipt.get("schema")=="owned-elastic-rate-temporal320-v1" and receipt.get("status")=="completed" and receipt.get("actualDriverExitCode")==0 and receipt.get("ownershipReleased") is True and terminal.get("exit_code")==0 and terminal.get("session_id") is None):raise ValueError("Actualretainedcoarsecommandnotclosedzero")
    if not(len(receipt["cases"])==1 and Path(receipt["cases"][0]["result"]["output"]).resolve()==case and m.get("schema")=="native-elastic-velocity-coupled-v1" and m.get("status")=="completed" and m.get("failure") is None):raise ValueError("Unexpectedactualcoarserecording")
    support.frozen.verify_bindings(receipt["sourceBindings"]);support.frozen.verify_bindings(m["sourceBindings"])
    if m["resolvedConfig"]!=support.configuration_contract()["coarse"]:raise ValueError("Actualcoarseconfigdiffersfromadmittedonlytimechange")
    metrics=m["metrics"];own=m["workerOwnership"]
    if not(m.get("requestedFullResearchIntervals")==3840 and m.get("requestedExecutedIntervals")==3840 and m.get("explicitLimitedPrefix") is False and metrics.get("successfulFourQuarterReplayProbeIndices")==[0,320] and metrics.get("successfulElasticRateReplayEndpoints")==[1,2,1280,1281]):raise ValueError("Admittedhorizon/replaycompletionledgerdiffers")
    counts=metrics["acceptedEndpointCouplingIterations"]
    if not(len(counts)==3840 and all(type(x) is int and 2<=x<=40 for x in counts) and metrics["maximumAcceptedEndpointCouplingIterations"]==max(counts)):raise ValueError("Actualacceptediterationledgerinvalid")
    if not(metrics.get("acceptedPhysicalIntervals")==3840 and metrics.get("acceptedRecordedFrames")==3841 and metrics.get("acceptedRecordedNativeQuarterRows")==15361 and metrics.get("completeFullResearchHorizon") is True and metrics.get("explicitLimitedPrefix") is False and own.get("nativeClosed") is True and own.get("actualDockerClientExitCode")==0 and own.get("ownedContainerFinalCheck",{}).get("confirmedAbsent") is True):raise ValueError("Actualcoarsehorizon/workerclosureincomplete")
    for name in ("history.csv","accepted_quarters.csv","resolved_config.json","metrics.json","initialize_request.json","worker_ownership.json"):
        long.verify_bound_output(case,m,name)
    replays=long.verify_replays(case,m)
    for name,item in m["outputs"].items():
        if name.startswith("raw_outputs/"):
            p=(case/name).resolve()
            if not(p.is_relative_to(case) and p.is_file() and p.stat().st_size==item["bytes"]):raise ValueError("Preservedrawrecordingsmissingorchangedsize")
    fine_initialize=load(FINE/"initialize_request.json")
    for side in ("left","right"):
        native=load(case/"initialize_request.json")[side]
        if not(native["dtS"]==.00003125 and native["numSteps"]==15360):raise ValueError("Actualcoarsestructuralinitializationdifferent")
        if {k:v for k,v in native.items() if k not in ("dtS","numSteps")}!={k:v for k,v in fine_initialize[side].items() if k not in ("dtS","numSteps")}:raise ValueError("Actualnativebeam/initialframephysicschanged")
    return m,receipt,terminal,replays

def pair_statistics(coarse,fine,stats,criteria):
    result=shared.assess_pair(coarse,fine,stats,criteria)
    result["compatibility"]["runtimeScope"]="Two separatelyclosed,identity-boundelastic-ratecampaigns; exactsamefrozennumericalsourceclosure; onlydeclaredtimeresolutiondiffers."
    extra={}
    for group in GROUPS:
        row={}
        for j,axis in enumerate(AXES):
            a=coarse["summary"]["waveforms"][group][:,j];b=fine["summary"]["waveforms"][group][:,j]
            diff=stats.exact_linear_rms(a-b,fine["summary"]["phase"]);ref=stats.exact_linear_rms(b,fine["summary"]["phase"])
            row[axis]={"unit":"N" if j<3 else "N m","coarseSignedFinalThreeCycleMean":coarse["summary"]["finalThreeCycleSignedMeans"][group][axis],"fineSignedFinalThreeCycleMean":fine["summary"]["finalThreeCycleSignedMeans"][group][axis],"unshiftedFinalCyclePhaseWaveformRmsDifference":diff,"finePhaseWaveformRms":ref,"relativeRmsDifference":diff/ref if ref else None,"newThresholdAdded":False}
        extra[group]=row
    result["allGroupsSixSignedLoadsDescriptive"]=extra
    return result

def common_bands(values,sample_rate,common_upper):
    f,c,p=shared.resolved_spectrum(values,sample_rate)
    if common_upper>sample_rate/2:raise ValueError("RequestedbandabovephysicalNyquist")
    rows=[]
    for lo in np.arange(0,common_upper,500.):
        hi=min(lo+500.,common_upper);mask=(f>=lo)&(f<hi)
        rows.append({"lowHzInclusive":float(lo),"highHzExclusive":float(hi),"rms":float(np.sqrt(p[mask].sum())),"bins":int(mask.sum())})
    nyquist=sample_rate/2
    return {"sampleRateHz":sample_rate,"nativeNyquistHz":nyquist,"commonBandHighExclusiveHz":common_upper,"nativeFullDisjoint500HzBands":shared.spectral_bands(f,p,nyquist)["disjoint500HzBands"],"disjointCommon500HzBands":rows,"commonResolvedRms":float(np.sqrt(p[f<common_upper].sum())),"nativeNyquistBinRmsSeparatelyReported":float(np.sqrt(p[-1])) if f[-1]==nyquist else None,"nativeAboveCommonRangeRmsSeparatelyReported":float(np.sqrt(p[f>=common_upper].sum())),"unresolvedCoarseFrequenciesAreNotZero":True,"nyquistComparisonCaveat":"CoarsenativeNyquistbinexcludedfromordinarycommonbandcomparison; one-sidedweight differsfromfineinteriorbin andaliasingcannotbediagnosedbyzero-filling."}

def spectra(h,q,n,dt):
    result={};endpoint_upper=4000.;quarter_upper=16000.
    channels={g+"/"+a:(h[a if g=="total" else g+"_"+a],n,1/dt,endpoint_upper) for g in GROUPS for a in AXES}
    channels.update({"quarter/"+side+"/"+channel:(q[side+"_"+channel],4*n,4/dt,quarter_upper) for side in ("left","right") for channel in TIP})
    for name,(values,count,fs,upper) in channels.items():
        cycles=[common_bands(values[i*count:(i+1)*count],fs,upper) for i in range(12)]
        growth=[]
        for a,b in zip(cycles[2]["disjointCommon500HzBands"],cycles[11]["disjointCommon500HzBands"]):
            growth.append({"lowHzInclusive":a["lowHzInclusive"],"highHzExclusive":a["highHzExclusive"],"cycle3Rms":a["rms"],"cycle12Rms":b["rms"],"cycle12OverCycle3":b["rms"]/a["rms"] if a["rms"]>0 else None,"acceptanceThreshold":None})
        native_growth=[]
        for a,b in zip(cycles[2]["nativeFullDisjoint500HzBands"],cycles[11]["nativeFullDisjoint500HzBands"]):
            native_growth.append({"lowHzInclusive":a["lowHzInclusive"],"highHz":a["highHz"],"highInclusive":a["highInclusive"],"cycle3Rms":a["rms"],"cycle12Rms":b["rms"],"cycle12OverCycle3":b["rms"]/a["rms"] if a["rms"]>0 else None,"acceptanceThreshold":None,"crossResolutionComparisonAllowed":a["highHz"]<upper})
        result[name]={"cycles":cycles,"cycle3To12DescriptiveGrowth":growth,"nativeFullRangeCycle3To12Growth":native_growth}
    return result

def analyze(case):
    case=Path(case).resolve();cm,cr,ct,cp=coarse_closed(case);fm,fr,ft,fp=support.fine_closed()
    ch,cq,cw,ce=histories(case,cm,320);fh,fq,fw,fe=histories(FINE,fm,640)
    if cm["sourceBindings"]!=fm["sourceBindings"]:raise ValueError("Numericalsourceclosureisnotidentical")
    stats=shared.statistics();criteria=stats.criteria_from(shared.CRITERIA_PATH)
    coarse={"directory":str(case),"config":cm["resolvedConfig"],"manifest":cm,"times":ch["time_s"],"wrenches":cw,"summary":shared.summarize_signed_history(ch["time_s"],cw,25.,stats,criteria)}
    fine={"directory":str(FINE),"config":fm["resolvedConfig"],"manifest":fm,"times":fh["time_s"],"wrenches":fw,"summary":shared.summarize_signed_history(fh["time_s"],fw,25.,stats,criteria)}
    pair=pair_statistics(coarse,fine,stats,criteria)
    output=case/"analysis_temporal";output.mkdir(exist_ok=False)
    result={"schema":"closed-exact-elastic-rate320-to640-temporal-assessment-v1","coarseCase":str(case),"fineReferenceCase":str(FINE),"fineReferenceIdentity":fr["identity"],"fineReferenceRerun":False,"coarseCampaignClosed":True,"fineCampaignClosed":True,"rawArchivesRead":0,"configurationContract":support.configuration_contract(),"criteriaBinding":{"path":str(shared.CRITERIA_PATH),"sha256":sha(shared.CRITERIA_PATH)},"criteria":criteria,"nativeReplayBindings":{"coarse":cp,"fine":fp},"comparison":pair,"coarseSummary":{k:v for k,v in coarse["summary"].items() if k not in ("phase","waveforms")},"fineSummary":{k:v for k,v in fine["summary"].items() if k not in ("phase","waveforms")},"sixSignedSumMaxError":{"coarse":ce.tolist(),"fine":fe.tolist()},"temporalScreenPassed":pair["compatibleRefinementPairPassed"] and pair["bothFinalPeriodicityScreensPassed"],"nativeFSIStabilityEstablished":False,"physicalValidationEstablished":False,"fullCoupledSecondOrderEstablished":False,"scope":"Oneelastic-rate320/640mean-wave-periodicityscreen; startupcyclesexcludedfromreportedfinalmeans; noasymptoticorderclaim,twolevelsnotenoughforRichardsonestimate,nomesh/wake/materialvalidation.","operationalEvidenceGuard":cr.get("operationalEvidenceGuard"),"spectra":{"coarse":spectra(ch,cq,320,.000125),"fine":spectra(fh,fq,640,.0000625)}}
    write(output/"assessment.json",result)
    with (output/"final_cycle_phase_waveforms.csv").open("x",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(["phase","phase_deg",*[branch+"_"+g+"_"+a for branch in ("coarse","fine") for g in GROUPS for a in AXES]])
        for i,p in enumerate(fine["summary"]["phase"]):w.writerow([p,p*360,*[float(branch["summary"]["waveforms"][g][i,j]) for branch in (coarse,fine) for g in GROUPS for j in range(6)]])
    print(json.dumps({"output":str(output),"temporalScreenPassed":result["temporalScreenPassed"],"nativeFSIStabilityEstablished":False}));return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--case",required=True,type=Path);args=p.parse_args();analyze(args.case)
