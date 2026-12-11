"""Admit and retain one sequential native component experiment; dry plan by default."""
import argparse
from contextlib import redirect_stdout,redirect_stderr
from datetime import datetime,timezone
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback
import uuid

from common import ROOT,V4,LOCKS,admit,resources,acquire,release,source_bindings,verify_bindings,utc,write,sha,load

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--launch',action='store_true');args=parser.parse_args()
    bindings=source_bindings()
    plan=dict(schema='coupling-components-sequence-v1',nativeLaunched=False,createdUtc=utc(),
        sourceBindings=bindings,resources=resources(),existingLocks=[str(p) for p in LOCKS if p.exists()],
        queue=['aero_only_320_12cycles','structure_full_aero_drive_320_12cycles'],
        onStructuralFailure='Run a separate zero-aerodynamic-load structural control; preserve all failures.',
        limitations=['No positive SHARPy prescribed-step convergence flag','Effective beam and hardware material not qualified','No coupled-method success from component completion'])
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    if plan['existingLocks']:raise RuntimeError('Native ownership is active/unresolved; no resumption of previous processes')
    plan['resources']=admit()
    identity='components_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex
    output=ROOT/'runs'/identity;output.mkdir(parents=True,exist_ok=False)
    short=Path('D:/RIE_coupling_runtime')/('run_'+uuid.uuid4().hex[:12]);short.mkdir(parents=True,exist_ok=False)
    for child in ('temp','numba_cache','mpl'): (short/child).mkdir()
    overrides=dict(TEMP=str(short/'temp'),TMP=str(short/'temp'),NUMBA_CACHE_DIR=str(short/'numba_cache'),
        MPLCONFIGDIR=str(short/'mpl'),PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONUNBUFFERED='1',
        NUMBA_NUM_THREADS='4',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
    os.environ.update(overrides);sys.dont_write_bytecode=True
    receipt={**plan,'identity':identity,'output':str(output),'status':'admitting','startedUtc':utc(),
        'environmentOverrides':overrides,'driverPid':os.getpid(),'components':[],
        'runtimeStorage':str(short),'staleRuntimeStorageReused':False}
    write(short/'ownership.json',dict(identity=identity,output=str(output),createdUtc=utc(),driverPid=os.getpid(),sourceBindings=bindings))
    write(output/'execution_receipt.json',receipt)
    owned=[];safe=True;exitcode=1
    try:
        owned=acquire(identity);receipt.update(status='running',nativeLaunched=True);write(output/'execution_receipt.json',receipt)
        print(json.dumps(dict(identity=identity,output=str(output),phase='aerodynamic_component_started')),flush=True)
        aero=module(ROOT/'aero_component/run_aero_component.py','isolated_aerodynamic_component')
        with (output/'aero.stdout.log').open('w',encoding='utf-8') as out,(output/'aero.stderr.log').open('w',encoding='utf-8') as err,redirect_stdout(out),redirect_stderr(err):
            result=aero.run(output/'aero_only_320',320,12)
        receipt['components'].append(dict(component='aero_only',**result));write(output/'execution_receipt.json',receipt)
        verify_bindings(bindings)
        print(json.dumps(dict(phase='aerodynamic_component_exited',**result)),flush=True)
        if result['status']!='completed':raise RuntimeError('Aerodynamic component failed; inspect its preserved failure before prescribing its full drive')
        admit()
        structure=module(ROOT/'structure_component/run_replay.py','isolated_structural_component')
        print(json.dumps(dict(phase='structural_full_drive_started')),flush=True)
        with (output/'structure.stdout.log').open('w',encoding='utf-8') as out,(output/'structure.stderr.log').open('w',encoding='utf-8') as err,redirect_stdout(out),redirect_stderr(err):
            replay=structure.run(output/'structure_full_drive_320',output/'aero_only_320','full_drive')
        receipt['components'].append(dict(component='structure_full_drive',**replay));write(output/'execution_receipt.json',receipt)
        print(json.dumps(dict(phase='structural_full_drive_exited',**replay)),flush=True)
        if replay['status']!='completed':
            own=load(output/'structure_full_drive_320/worker_ownership.json')
            if not own['nativeClosed'] or not own['ownedContainerFinalCheck']['confirmedAbsent']:
                safe=False;raise RuntimeError('Structural worker ownership unresolved; no further native action')
            admit();print(json.dumps(dict(phase='zero_aerodynamic_load_structural_control_started')),flush=True)
            with (output/'zero_control.stdout.log').open('w',encoding='utf-8') as out,(output/'zero_control.stderr.log').open('w',encoding='utf-8') as err,redirect_stdout(out),redirect_stderr(err):
                control=structure.run(output/'structure_zero_aero_320',output/'aero_only_320','zero_aerodynamic_load')
            receipt['components'].append(dict(component='structure_zero_aerodynamic_load',**control))
            print(json.dumps(dict(phase='zero_aerodynamic_load_structural_control_exited',**control)),flush=True)
        verify_bindings(bindings)
        exitcode=0 if all(c['status']=='completed' for c in receipt['components']) else 1
        receipt['status']='completed' if exitcode==0 else 'component_failure_preserved'
    except Exception as exc:
        receipt.update(status='failed',failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
    finally:
        for p in output.glob('structure_*/worker_ownership.json'):
            own=load(p);safe=safe and own.get('nativeClosed',False) and own.get('ownedContainerFinalCheck',{}).get('confirmedAbsent',False)
        if safe:release(owned,identity)
        else:receipt['retainedOwnershipLocks']=[str(p) for p in owned]
        receipt.update(endedUtc=utc(),actualDriverExitCode=exitcode,ownershipReleased=safe,resourcesAtExit=resources(),
            algorithmAccepted=False,fullCoupledSecondOrderEstablished=False)
        write(output/'execution_receipt.json',receipt)
    print(json.dumps(dict(identity=identity,status=receipt['status'],actualDriverExitCode=exitcode,ownershipReleased=safe,output=str(output))),flush=True)
    return exitcode

if __name__=='__main__':raise SystemExit(main())
