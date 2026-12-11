"""Bind actual closed subprocess evidence; no solver or data rewriting."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, hashlib, json

def bind(path):
    path=Path(path).resolve()
    return dict(path=str(path),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path)
    args=parser.parse_args()
    root=args.batch.resolve()
    target=root/'closed_campaign_receipt.json'
    if target.exists(): raise RuntimeError('Closed receipts are not overwritten')
    receipt=json.loads((root/'execution_receipt.json').read_text(encoding='utf-8-sig'))
    terminal_path=root/'actual_retained_tool_terminal.json'
    terminal=json.loads(terminal_path.read_text(encoding='utf-8-sig'))
    if terminal.get('session_id') is not None or terminal['exit_code']!=receipt['driverReturnCode']:
        raise RuntimeError('Require actual completed terminal and matching driver exit')
    if not receipt['ownershipReleased'] or receipt['status']=='running':
        raise RuntimeError('Batch ownership has not closed')
    completed=0;case_records=[];bindings=[bind(root/'execution_receipt.json'),bind(root/'PROTOCOL_BEFORE_BATCH.json')]
    for item in receipt['cases']:
        folder=Path(item['output']).resolve()
        if folder.parent!=root: raise RuntimeError('Foreign case directory')
        manifest_path=folder/'run_manifest.json'
        manifest=json.loads(manifest_path.read_text()) if manifest_path.exists() else None
        metrics_path=folder/'metrics.json'
        metrics=json.loads(metrics_path.read_text()) if metrics_path.exists() else None
        is_complete=(item['actualChildExitCode']==0 and manifest is not None and metrics is not None
                     and manifest['status']=='completed' and metrics['status']=='completed'
                     and metrics['acceptedAerodynamicFrames']==manifest['requestedIntervals']+1)
        completed+=int(is_complete)
        for path in folder.iterdir() if folder.exists() else []:
            if path.is_file(): bindings.append(bind(path))
        result=Path(item['resultFile'])
        if result.exists(): bindings.append(bind(result))
        case_records.append(dict(label=item['label'],factor=item['factor'],value=item['value'],
            output=str(folder),actualChildExitCode=item['actualChildExitCode'],completed=is_complete,
            diagnosticClass='compound legacy reconstruction' if 'legacy_geometry' in item['label'] else 'conditional single-factor aerodynamic diagnostic'))
    if not completed: raise RuntimeError('No actual completed native aerodynamic cases')
    status='completed' if terminal['exit_code']==0 and completed==len(case_records) else 'completed_with_failures'
    result=dict(schema='controlled-old-new-closed-campaign-v1',createdUtc=datetime.now(timezone.utc).isoformat(),
        status=status,campaign=str(root),parentActualExitCode=terminal['exit_code'],ownershipReleased=True,
        newNativeAerodynamicRunsCompleted=completed,fullyCoupledSHARPyRerun=False,
        physicalValidationEstablished=False,terminal=bind(terminal_path),resultBindings=bindings,
        cases=case_records,allRequestedCasesCompleted=completed==len(case_records),
        scope='Actual native Ptera aerodynamic replay over fixed recorded structural response; no altered-load structural re-solve',
        originalHistoricalResultsModified=False,newCFDRun=False)
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(dict(receipt=bind(target),completed=completed,status=status)))

if __name__=='__main__':main()
