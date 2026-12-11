"""Small exclusive-admission and provenance helpers for the diagnostic sequence."""
from datetime import datetime, timezone
import ctypes
from ctypes import wintypes
import hashlib
import json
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
IMAGE = 'ghcr.io/imperialcollegelondon/sharpy@sha256:638f4ef8764a0f5e189f992ad18053b9390f53b093836bb3ad7884372e547c2f'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text(encoding='utf-8-sig'))
utc = lambda: datetime.now(timezone.utc).isoformat()

def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')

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
    paths += sorted(ROOT.glob('*.py'))
    for component in ('aero_component','structure_component'):
        paths += sorted((ROOT/component).glob('*.py'))
    return {str(p):dict(sha256=sha(p),bytes=p.stat().st_size) for p in paths}

def verify_bindings(bindings):
    for p,b in bindings.items():
        if sha(p)!=b['sha256']: raise RuntimeError('Source changed during admitted sequence: '+p)
