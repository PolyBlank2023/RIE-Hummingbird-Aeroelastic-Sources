"""Freeze narrow V3 recovery source with actual source/fixture checks only."""
from datetime import datetime,timezone
from pathlib import Path
import ast,json,subprocess,sys
import mesh_export_recovery as recovery

def main():
    require=recovery.require;require(not recovery.READY.exists(),'Preserve prior frozen recovery source')
    for path in recovery.HERE.glob('*.py'):ast.parse(path.read_text())
    recovery.legacy.verify_ready()
    command=[sys.executable,'-B','-m','unittest','-v','test_recovery']
    p=subprocess.run(command,cwd=recovery.HERE,capture_output=True,text=True)
    receipt=recovery.HERE/'source_fixture_test_receipt.json'
    recovery.save(receipt,dict(command=command,actualExitCode=p.returncode,stdout=p.stdout,stderr=p.stderr,fixtureOnly=True,readOnlyActualExportChecks=True,engineLaunched=False,originalSourcesChanged=False))
    require(p.returncode==0,'Recovery source/fixture checks failed')
    deps=[recovery.V2/'SOURCE_READY.json',recovery.PRIME,recovery.PRIME.parent/'root_actual_command_exit.json',recovery.SDK,recovery.SDK.with_name('utils.py')]
    recovery.save(recovery.READY,dict(schema='q7-completed-mesh-export-recovery-source-readiness-v3',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceFixtureChecksPassed=True,fixtureTestReceipt=recovery.binding(receipt),engineLaunched=False,
        sourceBindings=[recovery.binding(p) for p in sorted(recovery.HERE.glob('*.py'))],immutableDependencies=[recovery.binding(p) for p in deps],
        originalV2Readiness=recovery.binding(recovery.V2/'SOURCE_READY.json'),originalParentExit1Preserved=True,originalServerExit3221225786Preserved=True,
        recoveryScope='Existing completed export may enter independent Fluent import/quality/material/100stepmotion qualification only; actual Fluent normal closures remain mandatory before any fluid.',
        geometryChanged=False,scientificThresholdsChanged=False,fluidSolverSourceChanged=False,CFDAllowed=False))
    print(json.dumps(dict(readiness=recovery.binding(recovery.READY),tests=recovery.binding(receipt),actualTestExitCode=0,engineLaunched=False)))
if __name__=='__main__':main()
