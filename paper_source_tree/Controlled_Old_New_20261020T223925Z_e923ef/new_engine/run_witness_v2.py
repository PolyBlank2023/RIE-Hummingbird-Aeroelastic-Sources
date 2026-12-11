"""Freshly owned 33-frame current-engine aerodynamic witness; explicit --launch.

No SHARPy process is started. Source and frozen reference are read only. The
parent retains this single process to its real exit and independently records
that terminal. A completed witness is not an OAT or physical qualification.
"""
from __future__ import annotations

import argparse
import ctypes
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import traceback
import uuid

HERE=Path(__file__).resolve().parent
CORE=HERE/'aerodynamic_replay.py'
PREFIX=HERE/'reference_prefix32/prefix_manifest.json'
READY=HERE/'witness_readiness_v2.json'
LEASE=HERE/'.aerodynamic_witness.lock'
FROZEN=Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement')


def utc():return datetime.now(timezone.utc).isoformat()


def memory():
    class M(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),
          ('totalPhysical',ctypes.c_ulonglong),('availablePhysical',ctypes.c_ulonglong),
          ('totalPage',ctypes.c_ulonglong),('availablePage',ctypes.c_ulonglong),
          ('totalVirtual',ctypes.c_ulonglong),('availableVirtual',ctypes.c_ulonglong),
          ('extended',ctypes.c_ulonglong)]
    m=M();m.length=ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise OSError('Cannot read actual Windows memory admission')
    return {'availablePhysicalGiB':m.availablePhysical/2**30,
            'commitHeadroomGiB':m.availablePage/2**30,
            'DfreeGiB':shutil.disk_usage('D:/').free/2**30}


def old_locks():
    # Read only: do not remove, adopt, resume or signal any old owner.
    roots=[FROZEN,FROZEN.parent/'experimental_bdf2',
           Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156')]
    found=[]
    for root in roots:
        for pattern in ('.native*.lock','*/.native*.lock','*/*/.native*.lock'):
            found.extend(str(p) for p in root.glob(pattern) if p.is_file())
    return sorted(set(found))


def load_core():
    spec=importlib.util.spec_from_file_location('controlled_current_aero_frozen_witness',CORE)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module);return module


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launch',action='store_true')
    args=parser.parse_args(argv)
    sys.dont_write_bytecode=True
    core=load_core()
    readiness=json.loads(READY.read_text(encoding='utf-8-sig'))
    core.verify_bindings(readiness['requiredBindings'])
    if not readiness.get('actual33FrameGeometryAndElasticRateCheckPassed'):
        raise RuntimeError('Actual source-only readiness absent')
    plan={'schema':'current640-33frame-aerodynamic-witness-plan-v1','stepsPerCycle':640,
          'cyclesConfigured':1,'intervalLimit':32,'nativeAeroFrames':33,
          'factor':'baseline','SHARPyWillBeLaunched':False,
          'sourceBindings':readiness['requiredBindings'],'resources':memory(),
          'existingOldOwnershipLocks':old_locks(),
          'standaloneLeaseExists':LEASE.exists(),
          'nativeAeroExecuted':False}
    if not args.launch:
        print(json.dumps(plan,indent=2));return 0
    identity='current_aero_witness_'+uuid.uuid4().hex
    campaign=HERE/'witness_runs'/('w_'+uuid.uuid4().hex[:10])
    resources=memory()
    for key,minimum in [('availablePhysicalGiB',8.),('commitHeadroomGiB',6.),('DfreeGiB',2.)]:
        if resources[key]<minimum:raise RuntimeError('Resource admission failed: '+json.dumps(resources))
    if plan['existingOldOwnershipLocks']:
        raise RuntimeError('Existing native ownership must be resolved by its actual owner')
    lease={'identity':identity,'pid':os.getpid(),'createdUtc':utc(),'purpose':'33-frame aerodynamic witness'}
    with LEASE.open('x',encoding='utf-8') as handle:json.dump(lease,handle)
    campaign.mkdir(parents=True,exist_ok=False)
    envroot=Path('D:/RIE_CN_e923ef')/('w_'+uuid.uuid4().hex[:10])
    for var,relative in [('TEMP','temp'),('TMP','temp'),('NUMBA_CACHE_DIR','numba'),('MPLCONFIGDIR','mpl')]:
        destination=envroot/relative;destination.mkdir(parents=True,exist_ok=True);os.environ[var]=str(destination)
    for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS'):
        os.environ[name]='1'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    protocol={**plan,'identity':identity,'createdUtc':utc(),
              'resourcesAtAdmission':resources,'ownership':lease,
              'comparison':'actual same-clock per-wing six signed loads; record exact maximum component difference',
              'physicalOrNumericalAccuracyQualified':False,'automaticFollowingCase':False}
    protocol_path=campaign/'PROTOCOL_BEFORE_AERO.json';core.write(protocol_path,protocol)
    receipt={'schema':'actual-owned-current-aero-witness-command-v1','identity':identity,
             'pid':os.getpid(),'startedUtc':utc(),'campaign':str(campaign),
             'status':'admitted','nativeAeroExecuted':False,'ownershipReleased':False,
             'sourceBindings':readiness['requiredBindings'],'protocol':core.bind(protocol_path)}
    receipt_path=campaign/'execution_receipt.json';core.write(receipt_path,receipt)
    code=1
    def guard(stage):
        own=json.loads(LEASE.read_text())
        if own!=lease:raise RuntimeError('Fresh witness ownership token changed')
        res=memory()
        if res['availablePhysicalGiB']<8 or res['commitHeadroomGiB']<6 or res['DfreeGiB']<2:
            raise RuntimeError('Resource guard failed at '+stage+': '+json.dumps(res))
        if old_locks():raise RuntimeError('Another native ownership appeared during witness')
    try:
        receipt.update(status='running',nativeAeroCallEntered=True);core.write(receipt_path,receipt)
        result=core.run_replay(campaign/'case',prefix_manifest=PREFIX,owner_guard=guard,
             protocol_path=protocol_path,factor='baseline',steps_per_cycle=640,cycles=1,
             interval_limit=32,wall_budget_s=1800.)
        receipt['result']=result
        receipt['nativeAeroExecuted']=result.get('acceptedAerodynamicFrames',0)>0
        if result['status']!='completed':raise RuntimeError('Actual aerodynamic witness failed')
        receipt['status']='completed';code=0
    except Exception as exc:
        receipt.update(status='failed',failure={'type':type(exc).__name__,'message':str(exc),
                       'traceback':traceback.format_exc()})
    finally:
        if LEASE.exists() and json.loads(LEASE.read_text())==lease:
            LEASE.unlink();receipt['ownershipReleased']=True
        receipt.update(finishedUtc=utc(),driverReturnCode=code,
                       retainedToolTerminalRequiredForActualExit=True)
        core.write(receipt_path,receipt)
    print(json.dumps({'status':receipt['status'],'campaign':str(campaign),
                      'driverReturnCode':code,'ownershipReleased':receipt['ownershipReleased'],
                      'actualResult':receipt.get('result')}),flush=True)
    return code


if __name__=='__main__':raise SystemExit(main())
