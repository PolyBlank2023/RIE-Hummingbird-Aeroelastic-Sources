"""Retain the exact new driver Popen through actual exit. Dry by default."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
from study_common import ROOT, NATIVE_PYTHON, binding, read, write_new, utc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('prefix', 'full'), default='prefix')
    parser.add_argument('--prefix-campaign', type=Path)
    parser.add_argument('--numba-threads', type=int, choices=(4, 8), default=8)
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args(argv)
    if args.phase == 'full' and args.prefix_campaign is None:
        parser.error('Full variants require the closed prefix campaign')
    campaign = ROOT / 'runs' / ('s_' + uuid.uuid4().hex[:8])
    command = [str(NATIVE_PYTHON), '-B', str(ROOT / 'run_stiffness.py'),
        '--phase', args.phase, '--numba-threads', str(args.numba_threads),
        '--campaign-output', str(campaign)]
    if args.prefix_campaign:
        command += ['--prefix-campaign', str(args.prefix_campaign.resolve())]
    if not args.launch:
        print(json.dumps({'nativeLaunched': False, 'commandIfExplicitlyLaunched': command + ['--launch'],
                          'campaign': str(campaign)})); return 0
    if Path(sys.executable).resolve() != NATIVE_PYTHON.resolve():
        raise ValueError('Use the exact pinned Native Python')
    command += ['--launch']
    evidence = ROOT / 'evidence' / ('supervisor_' + uuid.uuid4().hex[:12])
    evidence.mkdir(parents=True, exist_ok=False)
    receipt = {'schema': 'retained-effective-stiffness-supervisor-v1', 'startedUtc': utc(),
        'phase': args.phase, 'command': command, 'campaign': str(campaign),
        'actualRetainedPopenWaitReturned': False, 'actualExitCode': None,
        'supervisorSourceBinding': {'path': str(Path(__file__).resolve()), **binding(__file__)}}
    write_new(evidence / 'registration.json', receipt)
    environment = dict(os.environ, OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
        OMP_NUM_THREADS='1', NUMBA_NUM_THREADS=str(args.numba_threads), PYTHONDONTWRITEBYTECODE='1')
    with (evidence / 'driver_stdout.log').open('w', encoding='utf-8') as out, \
         (evidence / 'driver_stderr.log').open('w', encoding='utf-8') as err:
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            env=environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        receipt['actualPopenPid'] = child.pid
        while True:
            try: actual_code = child.wait(timeout=50); break
            except subprocess.TimeoutExpired: pass
    receipt.update(endedUtc=utc(), actualExitCode=actual_code, actualRetainedPopenWaitReturned=True)
    if (campaign / 'campaign_owner.json').exists():
        owner = read(campaign / 'campaign_owner.json')
        receipt.update(campaignToken=owner['campaignToken'], coordinatorIdentity=owner['coordinatorIdentity'])
    write_new(evidence / 'actual_exit.json', receipt)
    if campaign.exists(): write_new(campaign / 'actual_retained_driver_exit.json', receipt)
    print(json.dumps({'actualDriverExitCode': actual_code, 'campaign': str(campaign), 'evidence': str(evidence)}), flush=True)
    return actual_code


if __name__ == '__main__': raise SystemExit(main())
