"""Small exclusive-admission and provenance helpers for the diagnostic sequence."""
from datetime import datetime, timezone
import ctypes
from ctypes import wintypes
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent
FRESH = ROOT.parents[1]
BASE = Path('D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156')
V4 = FRESH / 'experimental_bdf2/v4/runtime_revision'
LOCKS = (FRESH/'native_campaigns/.campaign.lock', BASE/'04_runs/.native_run.lock',
         V4/'04_runs/.native_run.lock', ROOT/'.native_sequence.lock')
FOREIGN_LOCKS = (ROOT.parent/'v1/.native_sequence.lock', ROOT.parent/'v3/.native_experiment.lock',
                 ROOT.parent/'family_ops_v1/.native_family.lock')
EXPECTED_FAMILY = ROOT.parent/'family_ops_v1/runs/f_810927821fe14190'
EXPECTED_FAMILY_REPORT_SHA = 'a822fb77a9019446e3791d0b842051d4be8d9bc585b7628b82f734b98089bff0'
MATCHED_INTERVAL = ROOT.parent/'v3/structural_interface/fixed_rig_interface.py'
MAX_HOST_PATH = 240
IMAGE = 'ghcr.io/imperialcollegelondon/sharpy@sha256:638f4ef8764a0f5e189f992ad18053b9390f53b093836bb3ad7884372e547c2f'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text(encoding='utf-8-sig'))
utc = lambda: datetime.now(timezone.utc).isoformat()

def write(path, value):
    from structure_component.guard_utils import json_safe
    Path(path).write_text(json.dumps(json_safe(value), indent=2, allow_nan=False)+'\n', encoding='utf-8')


def wall_budget(value):
    value=float(value)
    if not math.isfinite(value) or value<=0:
        raise ValueError('A finite positive operational wall budget is required')
    return value


def generated_paths(output):
    names=('run_manifest.json','resolved_config.json','drive_metadata.json','actual_imports.json',
        'aerodynamic_provenance.json','native_component_frames.jsonl.gz','structural_drive.jsonl.gz',
        'native_structure_states.jsonl.gz','worker_ownership.json','initial_native_state.json',
        'checkpoint_probe_02561.json','failure.json','history.csv',
        'native_diagnostics/initialization_native_fd_capture.log','native_diagnostics/left_native_fd_capture.log',
        'native_diagnostics/right_native_fd_capture.log','native_diagnostics/last_request.json',
        'native_diagnostics/failure_999999.json')
    return [Path(output)/n for n in names]


def fresh_layout(token, aero_token, structural_token):
    if any(len(t)!=32 or any(c not in '0123456789abcdef' for c in t) for t in (token,aero_token,structural_token)):
        raise ValueError('Fresh full UUIDhex identities required')
    suite=ROOT/'runs'/('s_'+token[:16])
    paths=dict(output=suite,aero=suite/('a_'+aero_token[:16]),structure=suite/('q_'+structural_token[:16]))
    generated=[suite/'execution_receipt.json',suite/'aero.stdout.log',suite/'structure.stderr.log']
    generated+=generated_paths(paths['aero'])+generated_paths(paths['structure'])
    if max(len(str(p.resolve())) for p in generated)>MAX_HOST_PATH:
        raise ValueError('Generated host path exceeds240characters')
    return paths


def closed_family_prerequisite(campaign):
    campaign=Path(campaign).resolve()
    if campaign!=EXPECTED_FAMILY.resolve():
        raise ValueError('Require the actual closed original same-time family')
    report_path=campaign/'analysis_closed_family/closed_family_assessment.json'
    if sha(report_path)!=EXPECTED_FAMILY_REPORT_SHA:
        raise ValueError('Closed family assessment differs from the reviewed immutable result')
    report=load(report_path)
    terminal_path=Path(report['actualClosedTerminal']['path'])
    if sha(terminal_path)!=report['actualClosedTerminal']['sha256'] or load(terminal_path)['exit_code']!=0:
        raise ValueError('Closed retained native command must have actualexit0')
    receipt_path=campaign/'execution_receipt.json';receipt=load(receipt_path)
    if receipt['status']!='completed' or receipt['actualDriverExitCode']!=0 or receipt['ownershipReleased'] is not True:
        raise ValueError('Original family ownership/actual completion is unresolved')
    if report['bothOwnRefinementPairsPassed'] is not True or report['allFinalPeriodicityScreensPassed'] is not True:
        raise ValueError('Use the actual completed numerical assessment, not an active prefix')
    paths=[report_path,terminal_path,receipt_path]
    for resolution,case in report['cases'].items():
        manifest_path=Path(case['manifestBinding']['path'])
        if sha(manifest_path)!=case['manifestBinding']['sha256']:
            raise ValueError('Closed native child manifest changed')
        manifest=load(manifest_path)
        if manifest['status']!='completed' or case['completeCycles']!=12:
            raise ValueError('Native child did not complete its requested12cycles')
        own=manifest['workerOwnership']
        if own['actualDockerClientExitCode']!=0 or own['nativeClosed'] is not True or own['ownedContainerFinalCheck']['confirmedAbsent'] is not True:
            raise ValueError('Native child worker closure is unresolved')
        for p,b in manifest['sourceBindings'].items():
            if sha(p)!=b['sha256']:
                raise ValueError('Original numerical source binding changed: '+p)
        paths.append(manifest_path)
    return dict(campaign=str(campaign),actualDriverExitCode=0,bothOwnRefinementPairsPassed=True,
        allFinalPeriodicityScreensPassed=True,highFrequencyConcernRemains=True,
        bindings={str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in paths})

def resources():
    class Mem(ctypes.Structure):
        _fields_ = [('length',wintypes.DWORD),('load',wintypes.DWORD)]+[(n,ctypes.c_ulonglong) for n in ('totalPhysical','availablePhysical','totalPageFile','availablePageFile','totalVirtual','availableVirtual','availableExtendedVirtual')]
    class Perf(ctypes.Structure):
        _fields_ = [('cb',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('commitTotal','commitLimit','commitPeak','physicalTotal','physicalAvailable','systemCache','kernelTotal','kernelPaged','kernelNonpaged','pageSize')]+[(n,wintypes.DWORD) for n in ('handleCount','processCount','threadCount')]
    m=Mem();m.length=ctypes.sizeof(m);p=Perf();p.cb=ctypes.sizeof(p)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): raise ctypes.WinError()
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(p),p.cb): raise ctypes.WinError()
    return dict(availablePhysicalGiB=m.availablePhysical/2**30,
                commitHeadroomGiB=(p.commitLimit-p.commitTotal)*p.pageSize/2**30,
                DfreeGiB=shutil.disk_usage(ROOT).free/2**30)

def admit():
    r=resources()
    if r['availablePhysicalGiB']<20 or r['commitHeadroomGiB']<18 or r['DfreeGiB']<50:
        raise RuntimeError('Component resource admission failed: '+json.dumps(r))
    return r

def acquire(identity):
    owned=[]
    try:
        for p in LOCKS:
            with p.open('x',encoding='utf-8') as f:
                json.dump(dict(identity=identity,pid=os.getpid(),createdUtc=utc(),folder=str(ROOT),purpose='fresh sequential coupling component tests'),f)
            owned.append(p)
        return owned
    except BaseException:
        release(owned,identity)
        raise

def release(paths,identity):
    for p in reversed(paths):
        if p.exists() and load(p).get('identity')==identity: p.unlink()

def absent(name):
    if not name.startswith('v5-coupling-guard-'):
        raise ValueError('Only a fresh owned coupling worker may be queried')
    r=subprocess.run(['docker','inspect','--format','{{json .State}}',name],capture_output=True,text=True,
        encoding='utf-8',timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    ok=r.returncode==1 and any(s+name in r.stderr.lower() for s in ('no such object: ','no such container: '))
    return dict(command=['docker','inspect','--format','{{json .State}}',name],exitCode=r.returncode,
                stdout=r.stdout,stderr=r.stderr,confirmedAbsent=ok)

def source_bindings():
    paths=[V4/'branch_manifest.json', V4/'01_sources/donor_native/snapshot_manifest.json',
           V4/'03_cases/configs/bdf2_time_320_12cycles_bounded.json',
           BASE/'03_cases/verification_criteria_frozen.json']
    paths += [ROOT/'source_copy_manifest.json', MATCHED_INTERVAL,
              ROOT.parent/'family_ops_v1/coupled_backend_ops.py']
    paths += sorted(ROOT.glob('*.py'))
    for component in ('aero_component','structure_component'):
        paths += sorted((ROOT/component).glob('*.py'))
    manifest=load(V4/'branch_manifest.json')
    paths += [V4/p for p in manifest['runtimeSourceBindings']]
    paths += [V4/'01_sources/donor_native'/r['path'] for r in load(V4/'01_sources/donor_native/snapshot_manifest.json')['rows']]
    paths=list(dict.fromkeys(paths))
    return {str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in paths}

def verify_bindings(bindings):
    for p,b in bindings.items():
        if sha(p)!=b['sha256']: raise RuntimeError('Source changed during admitted sequence: '+p)
