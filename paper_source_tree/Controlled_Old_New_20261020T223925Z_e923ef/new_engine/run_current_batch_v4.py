"""Fresh explicit current-engine aerodynamic OAT batch; no SHARPy solves.

Default is a dry plan. --launch starts at most two owned child processes and
waits for their actual exits. It never automatically advances to finer settings.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
import uuid
import aerodynamic_replay as core
import run_witness_v2 as operational

HERE=Path(__file__).resolve().parent
LEASE=HERE/'.current_aero_batch.lock'
PREFIX=HERE/'reference_four_cycles_stride4/prefix_manifest.json'
MATRIX=HERE/'current_factor_matrix_v4.json'
READY=HERE/'batch_readiness_v4.json'
SHORT_ROOT=Path('D:/RIE_CN_e923ef')


def guard_resources(stage):
    r=operational.memory()
    if r['availablePhysicalGiB']<8 or r['commitHeadroomGiB']<6 or r['DfreeGiB']<8:
        raise RuntimeError('Batch resource guard failed at '+stage+': '+json.dumps(r))
    return r


def set_environment(identity,label):
    short=SHORT_ROOT/('b_'+identity[-8:]+'_'+label[:14]+'_'+uuid.uuid4().hex[:6])
    for key,suffix in [('TEMP','tmp'),('TMP','tmp'),('NUMBA_CACHE_DIR','nb'),('MPLCONFIGDIR','mpl')]:
        path=short/suffix;path.mkdir(parents=True,exist_ok=True);os.environ[key]=str(path)
    for key in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS']:
        os.environ[key]='1'
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    return str(short)


def child(campaign,label,identity):
    campaign=Path(campaign).resolve();protocol_path=campaign/'PROTOCOL_BEFORE_BATCH.json'
    protocol=json.loads(protocol_path.read_text());row=next(x for x in protocol['cases'] if x['label']==label)
    environment=set_environment(identity,label)
    expected=protocol['owner'];core.verify_bindings(protocol['sourceBindings'])
    import factor_providers_v4 as factor_providers
    def owned(stage):
        if json.loads(LEASE.read_text())!=expected:raise RuntimeError('Batch ownership changed')
        if operational.old_locks() or operational.LEASE.exists():
            raise RuntimeError('Another native owner appeared')
        guard_resources(stage)
    destination=campaign/label
    result=core.run_replay(destination,prefix_manifest=protocol['prefixManifest']['path'],
        owner_guard=owned,protocol_path=protocol_path,factor=row['factor'],value=row['value'],
        steps_per_cycle=row.get('stepsPerCycle',protocol['stepsPerCycle']),cycles=4,
        wall_budget_s=7200.,provider_factory=factor_providers.make_provider)
    core.write(campaign/(label+'_child_result.json'),{'label':label,'result':result,
          'privateShortCache':environment,'noSHARPySolve':True})
    print(json.dumps({'label':label,'status':result['status'],'elapsedWallS':result['elapsedWallS']}),flush=True)
    return 0 if result['status']=='completed' else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--launch',action='store_true')
    parser.add_argument('--workers',type=int,choices=[1,2],default=2)
    parser.add_argument('--steps-per-cycle',type=int,choices=[20,40,80,160,320],default=80)
    parser.add_argument('--case',action='append',default=[])
    parser.add_argument('--witness-run',type=Path)
    parser.add_argument('--child')
    parser.add_argument('--campaign',type=Path)
    parser.add_argument('--identity')
    args=parser.parse_args();sys.dont_write_bytecode=True
    if args.child:return child(args.campaign,args.child,args.identity)
    readiness=json.loads(READY.read_text());core.verify_bindings(readiness['bindings'])
    if not readiness['sourceChecksPassed']:raise RuntimeError('Frozen source readiness absent')
    matrix=json.loads(MATRIX.read_text());cases=matrix['cases']
    if args.case:
        if set(args.case)-{x['label'] for x in cases}:raise ValueError('Unknown requested case')
        cases=[x for x in cases if x['label'] in args.case]
    if not cases:raise ValueError('No requested cases')
    prefix=json.loads(PREFIX.read_text());core.verify_bindings([prefix['data']])
    plan={'schema':'controlled-current-engine-4cycle-aerodynamic-interaction-cell-v1',
          'cases':cases,'stepsPerCycle':args.steps_per_cycle,'cycles':4,
          'workers':args.workers,'sourceBindings':readiness['bindings'],
          'prefixManifest':core.bind(PREFIX),'sourceReferenceResolution':640,
          'currentResources':guard_resources('planning'),'oldNativeLocks':operational.old_locks(),
          'SHARPyRecomputed':False,'fullHistoricalReproductionClaimed':False,
          'scope':'Conditional aerodynamic diagnostic: recorded beam response fixed for current variants; reconstructed legacy geometry is a compound prescribed bridge, not exact old reproduction. Each case records its own temporal resolution.',
          'automaticFinerOrLongerRun':False,'nativeLaunched':False}
    if not args.launch:print(json.dumps(plan,indent=2));return 0
    if not args.case:raise ValueError('Explicit --case selection required for optional phase3 controls')
    if args.witness_run is None:raise ValueError('Actual closed exact33-frame witness run required')
    witness=args.witness_run.resolve();receipt=json.loads((witness/'execution_receipt.json').read_text())
    metrics=json.loads((witness/'case/metrics.json').read_text())
    if not(receipt['status']=='completed' and receipt['ownershipReleased'] is True
       and receipt['driverReturnCode']==0 and metrics['acceptedAerodynamicFrames']==33
       and metrics['baselineRecordedLoadComparison']['maximumAbsoluteComponentDifferenceSI']==0.):
        raise RuntimeError('Require the actual exact-load33-frame closed witness')
    if plan['oldNativeLocks'] or operational.LEASE.exists():raise RuntimeError('Existing native owner')
    identity='current_oat_'+uuid.uuid4().hex
    owner={'identity':identity,'pid':os.getpid(),'createdUtc':core.utc()}
    with LEASE.open('x',encoding='utf-8') as handle:json.dump(owner,handle)
    campaign=HERE/'batch_runs'/('b_'+uuid.uuid4().hex[:10]);campaign.mkdir(parents=True,exist_ok=False)
    protocol={**plan,'owner':owner,'createdUtc':core.utc(),'witnessReceipt':core.bind(witness/'execution_receipt.json'),
              'witnessMetrics':core.bind(witness/'case/metrics.json'),'sourceRefinementIsNotPhysicalCI':True}
    core.write(campaign/'PROTOCOL_BEFORE_BATCH.json',protocol)
    result={**plan,'identity':identity,'campaign':str(campaign),'startedUtc':core.utc(),
            'status':'running','nativeLaunched':True,'ownershipReleased':False,'cases':[]}
    receipt_path=campaign/'execution_receipt.json';core.write(receipt_path,result)
    def execute(row):
        guard_resources('before-child-'+row['label'])
        command=[sys.executable,'-X','utf8','-B',str(Path(__file__).resolve()),'--child',row['label'],
                 '--campaign',str(campaign),'--identity',identity]
        with (campaign/(row['label']+'.stdout.log')).open('w',encoding='utf-8') as stdout,\
             (campaign/(row['label']+'.stderr.log')).open('w',encoding='utf-8') as stderr:
            run=subprocess.run(command,stdout=stdout,stderr=stderr)
        return {'label':row['label'],'factor':row['factor'],'value':row['value'],
                'stepsPerCycle':row.get('stepsPerCycle',protocol['stepsPerCycle']),
                'output':str(campaign/row['label']),'actualChildExitCode':run.returncode,
                'command':command,'resultFile':str(campaign/(row['label']+'_child_result.json'))}
    code=1
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(execute,row) for row in cases]
            for future in as_completed(futures):
                item=future.result();result['cases'].append(item);core.write(receipt_path,result)
                print(json.dumps({'closedCase':item['label'],'actualChildExitCode':item['actualChildExitCode']}),flush=True)
        code=0 if all(x['actualChildExitCode']==0 for x in result['cases']) else 1
        result['status']='completed' if code==0 else 'failed'
        core.verify_bindings(readiness['bindings'])
    except Exception as exc:
        code=1
        result.update(status='failed',failure={'type':type(exc).__name__,'message':str(exc),
                                             'traceback':traceback.format_exc()})
    finally:
        if LEASE.exists() and json.loads(LEASE.read_text())==owner:
            LEASE.unlink();result['ownershipReleased']=True
        result.update(finishedUtc=core.utc(),driverReturnCode=code,
                      parentRetainedToolTerminalRequiredForExitEvidence=True)
        core.write(receipt_path,result)
    print(json.dumps({'status':result['status'],'driverReturnCode':code,'campaign':str(campaign),
                      'ownershipReleased':result['ownershipReleased']}),flush=True)
    return code


if __name__=='__main__':raise SystemExit(main())
