"""Fresh serial640 aero isolation then actual endpoint-ramp structural replay; dry plan by default."""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback
import uuid
from common import (ROOT, LOCKS, FOREIGN_LOCKS, EXPECTED_FAMILY, admit, resources, acquire,
    release, source_bindings, verify_bindings, utc, write, load, wall_budget,
    fresh_layout, closed_family_prerequisite)


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value;spec.loader.exec_module(value)
    return value


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launch',action='store_true')
    parser.add_argument('--closed-family-campaign',type=Path,default=EXPECTED_FAMILY)
    parser.add_argument('--aero-wall-budget-s',type=float,required=True)
    parser.add_argument('--structure-wall-budget-s',type=float,required=True)
    args=parser.parse_args()
    budgets=dict(aero_only=wall_budget(args.aero_wall_budget_s),structure_full_drive=wall_budget(args.structure_wall_budget_s))
    prerequisite=closed_family_prerequisite(args.closed_family_campaign)
    aero=module(ROOT/'aero_component/run_aero_component.py','component640_aerodynamics')
    frozen=aero.source_bindings();bindings=source_bindings()
    plan=dict(schema='components640-sequence-v1',nativeLaunched=False,createdUtc=utc(),
        sourceBindings=bindings,closedFamilyPrerequisite=prerequisite,
        frozenBranchManifestSha256=frozen['branchManifestSha256'],allFrozenDonorSnapshotRowsVerified=frozen['allDonorSnapshotRowsVerified'],
        resources=resources(),existingLocks=[str(p) for p in (*LOCKS,*FOREIGN_LOCKS) if p.exists()],
        originalConfigurationWallBudgetS=3600.,operationalWallBudgetsS=budgets,
        operationalOverrideScope='Elapsed host wall-time guards only; no numerical or physical parameter changes',
        queue=['aero_only_640_12cycles','structure_fresh_endpoint_ramp_640_12cycles'],
        prescribedStepsPerCycle=640,cycleCount=12,requestedAeroIntervals=7680,requestedAeroFrames=7681,
        requestedStructuralQuarterAdvances=30720,aeroDtS=.0000625,structuralDtS=.000015625,
        aeroSampleRateHz=16000.,aeroNyquistHz=8000.,structuralSampleRateHz=64000.,structuralNyquistHz=32000.,
        endpointLoadPolicy='Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint; four native h/4 advances',
        initialLoadConvention='Q_0 is the mapped actual native cold-start aerodynamic frame 0; no zero-load replacement',
        nativeCheckpointProbeQuarterStepsRequested=[1,2561],
        onFailure='Preserve failure and stop; no automatic control, retry or parameter change',
        limitations=['Diagnostic live beam-Z geometry feedback suppression only; no same-time iteration is performed',
            'No positive native SHARPy convergence flag','No new physics/material/stability qualification from completion'])
    if not args.launch:
        print(json.dumps(plan,indent=2));return 0
    readiness=load(ROOT/'source_readiness.json');verify_bindings(readiness['sourceBindings'])
    if readiness['sourceBindings']!=bindings or readiness['nativeLaunched'] is not False:
        raise ValueError('Current sources differ from reviewed source/mock readiness')
    if plan['existingLocks']:raise RuntimeError('Native ownership is active/unresolved; no old process may be resumed or terminated')
    plan['resources']=admit()
    token,aero_token,struct_token=(uuid.uuid4().hex for _ in range(3))
    paths=fresh_layout(token,aero_token,struct_token);output=paths['output'];output.mkdir(parents=True,exist_ok=False)
    identity='components640_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+token
    short=Path('D:/RIE_coupling_runtime')/('c640_'+uuid.uuid4().hex[:12]);short.mkdir(parents=True,exist_ok=False)
    for child in ('temp','numba_cache','mpl'):(short/child).mkdir()
    overrides=dict(TEMP=str(short/'temp'),TMP=str(short/'temp'),NUMBA_CACHE_DIR=str(short/'numba_cache'),
        MPLCONFIGDIR=str(short/'mpl'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONUNBUFFERED='1',
        NUMBA_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    os.environ.update(overrides);sys.dont_write_bytecode=True
    receipt={**plan,'identity':identity,'output':str(output),'status':'admitting','startedUtc':utc(),
        'environmentOverrides':overrides,'driverPid':os.getpid(),'components':[],'runtimeStorage':str(short),
        'staleRuntimeStorageReused':False,'actualCommandArguments':sys.argv[1:],
        'caseIdentities':dict(aero_only='aero640_'+aero_token,structure_full_drive='structure640_'+struct_token),
        'plannedComponentOutputs':{k:str(v) for k,v in paths.items() if k!='output'}}
    write(short/'ownership.json',dict(identity=identity,output=str(output),createdUtc=utc(),driverPid=os.getpid(),sourceBindings=bindings))
    write(output/'execution_receipt.json',receipt)
    owned=[];safe=True;exitcode=1;structural_attempted=False
    try:
        owned=acquire(identity);receipt.update(status='running',nativeLaunched=True);write(output/'execution_receipt.json',receipt)
        verify_bindings(prerequisite['bindings']);verify_bindings(bindings)
        print(json.dumps(dict(identity=identity,output=str(output),phase='aerodynamic_component_started')),flush=True)
        with (output/'aero.stdout.log').open('w',encoding='utf-8') as out,(output/'aero.stderr.log').open('w',encoding='utf-8') as err,redirect_stdout(out),redirect_stderr(err):
            result=aero.run(paths['aero'],640,12,wall_budget_s=budgets['aero_only'])
        receipt['components'].append(dict(component='aero_only',caseIdentity=receipt['caseIdentities']['aero_only'],**result))
        write(output/'execution_receipt.json',receipt);verify_bindings(bindings)
        print(json.dumps(dict(phase='aerodynamic_component_exited',**result)),flush=True)
        if result['status']!='completed':raise RuntimeError('Aerodynamic component failed; preserve and diagnose before structural replay')
        admit();structure=module(ROOT/'structure_component/run_replay.py','component640_structure');structural_attempted=True
        print(json.dumps(dict(phase='structural_endpoint_ramp_replay_started')),flush=True)
        with (output/'structure.stdout.log').open('w',encoding='utf-8') as out,(output/'structure.stderr.log').open('w',encoding='utf-8') as err,redirect_stdout(out),redirect_stderr(err):
            replay=structure.run(paths['structure'],paths['aero'],'full_drive',wall_budget_s=budgets['structure_full_drive'])
        receipt['components'].append(dict(component='structure_full_drive',caseIdentity=receipt['caseIdentities']['structure_full_drive'],**replay))
        write(output/'execution_receipt.json',receipt)
        print(json.dumps(dict(phase='structural_endpoint_ramp_replay_exited',**replay)),flush=True)
        verify_bindings(bindings);verify_bindings(prerequisite['bindings'])
        if replay['status']!='completed':raise RuntimeError('Structural replay failed; no automatic retry/control or parameter change')
        exitcode=0;receipt['status']='completed'
    except Exception as exc:
        receipt.update(status='failed',failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
    finally:
        ownership_path=paths['structure']/'worker_ownership.json'
        if ownership_path.exists():
            own=load(ownership_path)
            safe=own.get('actualDockerClientExitCode')==0 and own.get('nativeClosed',False) and own.get('ownedContainerFinalCheck',{}).get('confirmedAbsent',False)
        elif structural_attempted:safe=False
        if safe:release(owned,identity)
        else:receipt['retainedOwnershipLocks']=[str(p) for p in owned]
        receipt.update(endedUtc=utc(),actualDriverExitCode=exitcode,ownershipReleased=safe,resourcesAtExit=resources(),
            algorithmAccepted=False,nativeFSIStabilityEstablished=False,fullCoupledSecondOrderEstablished=False)
        write(output/'execution_receipt.json',receipt)
    print(json.dumps(dict(identity=identity,status=receipt['status'],actualDriverExitCode=exitcode,ownershipReleased=safe,output=str(output))),flush=True)
    return exitcode


if __name__=='__main__':raise SystemExit(main())
