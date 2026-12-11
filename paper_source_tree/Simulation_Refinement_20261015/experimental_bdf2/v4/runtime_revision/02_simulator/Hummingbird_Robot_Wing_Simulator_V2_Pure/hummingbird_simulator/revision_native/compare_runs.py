"""Compare actual donor-oracle/port raw fields without native imports.

All scientifically compared arrays retain signed values. Elapsed wall clocks,
source-mode labels and implementation-only metadata are not physics observables.
Default horizon .4s enforces full reference evidence, rather than smoke closure.
"""
import argparse
import gzip
import json
import math
from pathlib import Path

FIELDS=('step','timestampS','unwrappedPhaseRad','cgWorldM','meshesWorldM',
        'surfaceVelocityWorldMps','forceWorldN','momentAboutCgWorldNm','wings')
BEAM_FIELDS=('step','timestampS','referenceNodesAM','nodesAM','velocityAMps',
             'accelerationAMps2','rotationCRV','rotationRate','q','dqdt','dqddt',
             'frameVelocityA','frameAccelerationA','frameQuaternion',
             'appliedNodalWrenchA','massPerLengthKgM','stiffnessDiagonal')

def frames(root):
    with gzip.open(root/'raw_outputs/frames.jsonl.gz','rt',encoding='utf-8') as stream:
        for line in stream:yield json.loads(line)

def compare(left,right,*,atol=1e-12,rtol=1e-10,minimum_duration=.4):
    left,right=Path(left),Path(right)
    report={'schema':'rineng-native-donor-port-equivalence-1','left':str(left),'right':str(right),
            'absoluteTolerance':atol,'relativeTolerance':rtol,'minimumDurationS':minimum_duration,
            'evidenceCategory':'implementation_test','framesCompared':0,'numericLeavesCompared':0,
            'maxAbsoluteDifference':0.,'mismatches':[],'passed':False}
    manifests=[json.loads((p/'run_manifest.json').read_text(encoding='utf-8')) for p in (left,right)]
    if any(v['status']!='completed' for v in manifests):
        report['mismatches'].append('Both native runs must have completed their requested horizon.');return report
    configs=[json.loads((p/'resolved_config.json').read_text(encoding='utf-8')) for p in (left,right)]
    ignored={'implementation_branch','storage_branch'}
    if {k:v for k,v in configs[0].items() if k not in ignored}!={k:v for k,v in configs[1].items() if k not in ignored}:
        report['mismatches'].append('Physical/resolved numerical input configurations differ.');return report
    if configs[0]['resolved_duration_s']<minimum_duration-1e-12:
        report['mismatches'].append('Requested horizon does not meet this declared comparison minimum.');return report
    def mismatch(path,message):
        if len(report['mismatches'])<40:report['mismatches'].append(path+': '+message)
    def tree(a,b,path):
        if isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)) and not isinstance(b,bool):
            if not math.isfinite(a) or not math.isfinite(b):mismatch(path,'nonfinite');return
            delta=abs(a-b);report['numericLeavesCompared']+=1
            report['maxAbsoluteDifference']=max(report['maxAbsoluteDifference'],delta)
            if delta>atol+rtol*max(abs(a),abs(b)):mismatch(path,f'{a} != {b}, difference={delta}')
        elif isinstance(a,dict) and isinstance(b,dict):
            if a.keys()!=b.keys():mismatch(path,'dictionary keys differ');return
            for k in a:tree(a[k],b[k],path+'.'+k)
        elif isinstance(a,list) and isinstance(b,list):
            if len(a)!=len(b):mismatch(path,'array length differs');return
            for j,(x,y) in enumerate(zip(a,b)):tree(x,y,f'{path}[{j}]')
        elif a!=b:mismatch(path,'typed value differs')
    lf,rf=frames(left),frames(right)
    while True:
        a=next(lf,None);b=next(rf,None)
        if a is None or b is None:
            if a is not None or b is not None:mismatch('recording','native frame counts differ')
            break
        i=report['framesCompared']
        for field in FIELDS:tree(a[field],b[field],f'frame[{i}].'+field)
        for side in ('left','right'):
            for field in BEAM_FIELDS:
                tree(a['liveStructuralStates'][side][field],b['liveStructuralStates'][side][field],f'frame[{i}].beam.{side}.'+field)
        report['framesCompared']+=1
    report['passed']=not report['mismatches'] and report['framesCompared']==configs[0]['num_frames']
    report['completeReferenceGateEvidence']=report['passed'] and minimum_duration>=.4
    report['physicalValidation']=False
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('donor',type=Path);p.add_argument('port',type=Path)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--minimum-duration',type=float,default=.4)
    p.add_argument('--atol',type=float,default=1e-12);p.add_argument('--rtol',type=float,default=1e-10)
    args=p.parse_args();result=compare(args.donor,args.port,atol=args.atol,rtol=args.rtol,minimum_duration=args.minimum_duration)
    if args.output.exists():raise FileExistsError('Preserve prior comparison report; choose a fresh path.')
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
