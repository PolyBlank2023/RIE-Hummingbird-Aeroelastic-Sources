"""Source-only prepared refined-mesh laminar diagnostic; dry by default.

Launch requires actual normal Prime, serial and16-rank preparation closures,
closed finite600-inner baseline, independent review and a fresh root admission.
Combined surface/local-volume refinement; no wall-normal independence claim.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,math,re,socket,sys,time
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'mesh_refine'))
import runner as r
import run_refined_registration as prep
import refined_physical as physical
import refined_runtime as runtime
import wall_fields
from refined_geometry import binding,require

def verified(b):
    require(binding(b['path'])==b,'Bound predecessor/source changed: '+b['path'])
    return json.loads(Path(b['path']).read_text(encoding='utf8-sig'))

def closed_owner(b,rank):
    o=verified(b)
    require(o.get('normalNativeClosurePassed') is True and o.get('success') is True and o.get('actualLauncherExitCode')==0 and
        o.get('actualRetainedPopenWaitReturned') is True and o.get('ownershipReleased') is True and o.get('processorCount')==rank,'Actual successful retained owner closure0 required')
    require(o.get('allFreshHostSolversConfirmedAbsent') is True and not o.get('actualOtherHostSolversAfterClosure'),'Actual no-remaining-owned-engine check required')
    return o

def checked_routes(b):
    m=verified(b)
    require(m.get('schema')=='refined-material-sixteen-rank-routes-v1' and m.get('oldSerialSourceReused') is False,'Old registration forbidden')
    require(m['coverage']['completeSerialBoundaryUnionVerified'] is True and m['coverage']['completeNewMaterialBoundaryProof']['completeNewMaterialCoverage'] is True,'Incomplete new-node boundary union')
    require(len(m['outputs'])==64 and len(m['inputBindings'])==41,'Complete64 routes/all41 evidence inputs required')
    for item in m['outputs']+m['inputBindings']+m['sourceBindings']:require(binding(item['path'])==item,'Refined map input/source/output changed')
    return m

def admission(a):
    require(a.get('schema')=='authorized-q7-refined-fluid-startup-diagnostic-v2' and a.get('rootAuthorizedFluidPilot') is True,'Explicit source-bound refined fluid authorization required')
    require(a.get('driverSource')==binding(__file__) and a.get('sourceReadiness')==binding(prep.HERE/'SOURCE_READY.json'),'Refined fluid source/readiness changed')
    require(a.get('steps')==100 and a.get('dtS')==.0001 and a.get('maxInnerIterations')==600,'Only100-step/10ms600-inner diagnostic admitted')
    stamp=datetime.fromisoformat(a['checkedUtc'].replace('Z','+00:00'))
    require(stamp.tzinfo is not None and 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=300,'Fresh admission within300seconds required')
    require(a.get('computerName','').casefold()==socket.gethostname().casefold(),'Admission belongs to another host')
    prep.check_independent_review(a);baseline=physical.closed_baseline(a)
    p=verified(a['preparationReceipt']);owner=closed_owner(a['preparationOwnerExit'],16)
    require(p.get('schema')=='actual-q7-refined-SIMPLE100us600-preparation-v2' and p.get('prepared') is True and p.get('fluidStepsExecuted')==0,'Actual refined preparation required')
    require(p.get('sourceReadiness')==binding(prep.HERE/'SOURCE_READY.json') and p.get('source')==binding(prep.__file__),'Preparation source changed')
    require(Path(a['preparationReceipt']['path']).parent==Path(owner['output']).resolve() and p['ownerToken']==owner['token'],'Preparation owner identity mismatch')
    require(p.get('trueT0RestoredAfterPreview') is True and p.get('fresh64RoutesAfterRestore') is True and p.get('oldSerialMapperUsed') is False,'TrueT0 and new post-preview registration required')
    require(p.get('closedBaselineOwner')==a['closedBaselineOwner'] and p.get('closedBaselineEnd')==a['closedBaselineEnd'],'Preparation/baseline chain differs')
    prime=verified(p['actualPrimeReceipt']);require(prime.get('success') is True and prime.get('normalEngineClosure') is True and prime.get('actualLauncherExitCode')==0 and prime.get('actualRetainedWaitReturned') is True and prime.get('ownershipReleased') is True,'Actual normal retained Prime exit0 required')
    require(prime.get('sourceReadiness')==a['sourceReadiness'] and p['actualSourceMesh']==prime['unqualifiedMesh'],'Prime geometry/source chain differs')
    require(binding(p['actualSourceMesh']['path'])==p['actualSourceMesh'],'New generated mesh changed')
    serial_owner=closed_owner(p['actualSerialOwner'],1);serial=p['serialEvidence']
    for key in ('assignment','capture','complete','case','context','nodeBindings','registration'):require(binding(serial[key]['path'])==serial[key],'Actual serial evidence changed')
    require(Path(serial['registrationOutput']).parent==Path(serial_owner['output']).resolve(),'Serial registrar belongs to another owner')
    for key in ('actualSerialRegistrationExit','actualFinalRegistrationExit'):
        receipt=verified(p[key]);require(receipt.get('actualExitCode')==0,'Actual registration child exit0 required')
    require(Path(p['actualSerialRegistrationExit']['path']).parent==Path(serial_owner['output']).resolve(),'Serial exit/owner mismatch')
    require(Path(p['actualFinalRegistrationExit']['path']).parent==Path(owner['output']).resolve(),'16 registration exit/owner mismatch')
    first=checked_routes(p['actualInitialRegistration']);final=checked_routes(p['actualFinalRegistration'])
    preview=verified(p['actualPreview'])
    require(preview.get('schema')=='actual-refined-material16-mesh-preview-v2' and preview.get('passed') is True and preview.get('steps')==100 and preview.get('dtS')==.0001 and preview.get('fluidStepsExecuted')==0,'Actual full requested mesh-only preview required')
    require(preview.get('sourceReadiness')==a['sourceReadiness'] and preview.get('actualRegistration')==p['actualInitialRegistration'],'Preview source/registration differs')
    require([x['step'] for x in preview['stepReports']]==list(range(1,101)),'All actual preview reports required')
    for row in preview['stepReports']:
        require(abs(row['timeS']-row['step']*.0001)<=1e-12 and row['minimumVolumeM3']>0 and row['minimumQuality']>=.01 and row['callback'],'Actual preview clock/quality/callback failed')
    require(preview['geometryChecks'] and all(x['strict1e12PositionGatePassed'] and x['maximumPositionErrorM']<=1e-12 for x in preview['geometryChecks']),'Actual new node motion accuracy required')
    for b in p['actualInitializedCaseData']+p['actualPrePreviewInitializedCaseData']:require(binding(b['path'])==b,'Genuine initialized T0 pair changed')
    require(len(p['actualInitializedCaseData'])==2 and {Path(b['path']).suffixes[-2] for b in p['actualInitializedCaseData']}=={'.cas','.dat'},'Actual case+data pair required')
    require(first['inputBindings'][0]==serial['assignment'] and final['inputBindings'][0]==serial['assignment'],'Fresh serial assignment linkage differs')
    return p,baseline

def execute_fluid(o,p,mods,registration):
    """Same complete signed pressure/viscous reports and strict residual screen.

    Baseline runner remains immutable. Added actual64callback and off-knot
    geometry checks observe this new surface; residual misses are retained.
    """
    import numpy as np
    s=o.session;reader=mods['settingsReader'];parser=mods['residualParser'];reports=mods['reports'];loads=mods['loadParser'];smoke=mods['smoke']
    zones=[x for x in registration['context']['actualAllWallClassification'] if x['side'] in (0,1)]
    walls={wing:[x['name'] for x in zones if x['side']==side] for side,wing in enumerate(('left','right'))};sides={name:wing for wing,names in walls.items() for name in names}
    (o.out/'loads').mkdir();observations=[];started=time.monotonic();history=o.out/'pilot_history.jsonl';native_seconds=[]
    positions=np.load(p['recordedPositions']['path'],mmap_mode='r');times=np.load(p['recordedTimes']['path'],mmap_mode='r')
    def signed_reports(step):
        require(reader.completed_time_steps(s)==step,'Actual signed-load step differs')
        clock=float(s.scheme.eval("(rpgetvar 'flow-time)"));require(abs(clock-step*.0001)<1e-12,'Actual load clock differs')
        dest=reports.capture_six_decomposed_reports(s,walls,o.out/'loads',f'step_{step:04d}');signed={}
        for kind in ('forces','moments'):
            for axis in ('x','y','z'):
                sections=loads.parse(dest/(kind+'_'+axis+'.txt'),sides);vec=next(x for x in sections if x['vectorSection']);proj=next(x for x in sections if not x['vectorSection'])
                value,arithmetic=loads.arithmetic(vec,proj,sides);require(all(x['passed'] for x in arithmetic),'Actual pressure/viscous/paired arithmetic differs')
                require(all(math.isfinite(v) for wing in value.values() for part in wing for v in part),'Actual signed load nonfinite')
                if kind in signed:require(r.canon(signed[kind])==r.canon(value),'Vector reports differ across projection queries')
                else:signed[kind]=value
        return dict(step=step,timeS=clock,signedLoads=signed,actualReportReceipt=binding(dest/'actual_report_receipt.json'))
    initial=signed_reports(0);r.save(o.out/'actual_initial_signed_loads.json',initial);r.capture_mass_report(o,reader,0)
    with history.open('x',encoding='utf8') as hist:
        hist.write(json.dumps(initial,allow_nan=False)+'\n');hist.flush()
        for step in range(1,101):
            r.assert_no_native_overlap();resource=r.resources();require(resource['availableCommitGiB']>=12 and resource['DfreeGiB']>=50,'Unchanged runtime resource floors failed')
            physical.settings_match(o,r,reader,.0001);require(reader.completed_time_steps(s)==step-1,'Actual prior completed step differs')
            log=o.out/'actual_fluent_transcript.log';offset=log.stat().st_size;t0=time.monotonic()
            s.settings.solution.run_calculation.dual_time_iterate(time_step_count=1,max_iter_per_step=600);native_seconds.append(time.monotonic()-t0)
            clock=float(s.scheme.eval("(rpgetvar 'flow-time)"));count=reader.completed_time_steps(s)
            for _ in range(21):
                with log.open('rb') as f:f.seek(offset);text=f.read().decode('utf8',errors='replace')
                if len(parser.analyze_text(text,target=1e-5)['completedSteps'])==1:break
                time.sleep(.1)
            gate=reader.segment_gate(parser,text,step,step*.0001,clock,count);actual=gate['actualResidualAnalysis']['completedSteps'][0]
            require(gate['exactStepAndClockPassed'] and gate['fatalDiagnosticAbsent'] and actual['lastResidualsFinite'] and not r.FATAL.search(text),'Actual flow clock/nonfinite/fatal gate failed')
            callback=smoke.callback_receipt(text,step*.0001,registration['routes'],registration['members'])
            signed=signed_reports(step)['signedLoads'];prep.mesh_quality(o,f'actual_fluid_mesh_{step:04d}')
            quality=r.read(o.out/f'actual_fluid_mesh_{step:04d}.json')
            row=dict(step=step,timeS=clock,strictResidualAndMarkerPassed=gate['strictGatePassed'],actualResidual=actual,signedLoads=signed,
                minimumVolumeM3=quality['minimumVolumeM3'],minimumQuality=quality['minimumQuality'],actual64Callback=callback,
                elapsedS=time.monotonic()-started,nativeFluidCallWallS=native_seconds[-1],resourcesBeforeStep=resource)
            hist.write(json.dumps(row,allow_nan=False)+'\n');hist.flush();observations.append(row)
            if step in p['offKnotCaptureSteps']:
                r.capture_geometry(o,smoke,np,positions,times,clock,registration['bindings'],registration['members'],registration['routes'],f'actual_fluid_new_node_geometry_{step:04d}')
            if step%20==0 or step==100:r.capture_mass_report(o,reader,step)
            if step in p['checkpointSteps']:
                path=o.out/f'checkpoint_{step:04d}';path.mkdir();s.settings.file.write_case_data(file_name=str(path/'actual_fields.cas.h5'));o.allowedSaveNames.add(r.disabled_save_metadata(path/'actual_fields.cas.h5'))
                physical.settings_match(o,r,reader,.0001);wall_fields.capture(s,o.out,[name for names in walls.values() for name in names],step)
            if step%20==0:print(json.dumps(dict(event='bounded_refined_mesh_fluid_progress',step=step,steps=100,timeS=clock)),flush=True)
    r.save(o.out/'actual_refined_fluid_end_receipt.json',dict(schema='actual-q7-refined-mesh100us600inner-result-v2',completedSteps=len(observations),requestedSteps=100,actualEndS=.01,
        maxInnerIterations=600,strictPassedSteps=sum(x['strictResidualAndMarkerPassed'] for x in observations),strictPassedStepIds=[x['step'] for x in observations if x['strictResidualAndMarkerPassed']],
        historyIncludesActualT0AndAllReturnedSteps=True,allResidualMissesPreserved=True,residualThresholdUnchanged=1e-5,history=binding(history),source=binding(__file__),
        matchedBaselineOwnerSource=binding(r.__file__),sourceReadiness=binding(prep.HERE/'SOURCE_READY.json'),profile=binding(r.PROFILE),elapsedS=time.monotonic()-started,nativeFluidCallsWallSeconds=sum(native_seconds),
        actualRegistration=registration['manifest'],combinedSurfaceAndLocalVolumeRefinement=True,isolatedWallNormalControl=False,
        sameUnderlyingRecordedBilinearMotion=True,triangularSurfaceApproximationChanged=True,CFDQualified=False,physicalAccuracyQualified=False,settledPeriodicityQualified=False,fullCycleAdmitted=False))

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run',action='store_true');parser.add_argument('--admission',type=Path);args=parser.parse_args()
    prep.verify_ready();p=r.planned_profile(100)
    if not args.run:
        print(json.dumps(dict(sourcePreflightPassed=True,source=binding(__file__),solverLaunched=False,scope='bounded100-step combined mesh-discretization diagnostic')));return
    require(args.admission is not None,'Explicit reviewed source-bound authorization required')
    a=r.read(args.admission);prepared,baseline=admission(a)
    r.assert_no_native_overlap();require(not prep.host_inventory(),'Another live engine exists')
    mods={k:r.load('q7refinedfluid_'+k,b) for k,b in p['unchangedSourceDependencies'].items()}
    compiler=mods['compilerGuard'].closed_guard().compiler16_closed(p['compilerRun'],p['compilerSession'])
    evidence=prepared['serialEvidence'];serial={k:Path(evidence[k]['path']) for k in ('assignment','capture','complete','case','context')};serial['output']=Path(evidence['registrationOutput'])
    template=prepared['actualOriginalPhysicalTemplate']
    with r.Owner(p,compiler) as o:
        o.record('actual_refined_fluid_admission',dict(admission=binding(args.admission),prepared=a['preparationReceipt'],baselineAssessment=baseline,sourceReadiness=a['sourceReadiness']))
        initial=runtime.restore_T0(o,r,mods,prepared['actualInitializedCaseData'],serial,template,prep,'fresh_owner_initial16')
        own=runtime.save_T0(o,r,mods,'own_refined_fluid_true_T0')
        preview=runtime.preview(o,r,mods,initial,'fresh_owner_full_requested_preview')
        final=runtime.restore_T0(o,r,mods,own,serial,template,prep,'fresh_owner_post_preview16')
        r.save(o.out/'actual_refined_fluid_start_receipt.json',dict(actualPreview=preview,actualRestoredTrueT0Pair=own,actualFinalFresh64Routes=final['manifest'],preparationReceipt=a['preparationReceipt'],baselineAssessment=baseline,
            noClockOnlyReset=True,old378NodeMapperUsed=False,fluidStepsExecuted=0,actualClockS=0,actualCompletedSteps=0))
        execute_fluid(o,p,mods,final);prep.verify_ready();r.source_preflight()
    print(json.dumps(dict(actualOwnerExit=str(o.out/'actual_owner_exit.json'),actualFluidReceipt=str(o.out/'actual_refined_fluid_end_receipt.json'),scientificAssessmentPending=True)))

if __name__=='__main__':main()
