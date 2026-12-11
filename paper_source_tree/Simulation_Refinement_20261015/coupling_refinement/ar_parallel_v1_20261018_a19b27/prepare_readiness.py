"""Source readiness preparation only; no engines and no native admission claim."""
from pathlib import Path
import json
import study_support as s
checks=s.load(s.ROOT/'source_checks.json')
assert checks['sourceMockChecksPassed'] and not checks['nativeLaunched'] and not checks['numbaImported']
sources=s.source_bindings(include_readiness=False)
originals={}
for p in [*s.AR.glob('*.py'),s.AR/'study.json',s.AR/'source_readiness.json',*s.PAIR.glob('*.py'),s.PAIR/'README.md',s.PAIR/'source_readiness.json',s.PAIR/'static_bindings.json',s.PAIR/'source_checks.json']:
    originals[str(p.resolve())]=s.binding(p)
for row in s.rows():
    p=Path(row['caseDat']);assert s.sha(p)==row['sha256'];originals[str(p.resolve())]=s.binding(p)
s.write(s.ROOT/'source_copy_receipt.json',{'schema':'new-ar-batch-frozen-original-bindings-v1','originals':originals,'protectedSourcesEdited':False,'numericalBackendCopiedOrModified':False,'newImplementationScope':'Orchestration, actual-evidence gates and resource/ownership only'})
for p in [s.ROOT/'source_checks.json',s.ROOT/'source_checks_actual_terminal.json',s.ROOT/'source_copy_receipt.json']:sources[str(p)]=s.binding(p)
# Avoid recursive inclusion of an older readiness when deliberately regenerated.
sources.pop(str(s.ROOT/'source_readiness.json'),None)
ready={'schema':'source-only-full-ar-frequency-batch-readiness-v1','sourceMockChecksPassed':True,'sourceMockChecks':checks['run'],'sourceBindings':sources,'nativeLaunched':False,'numbaImported':False,'sourcePhysicsOrScientificCriteriaChanged':False,'actualPrefixProofAvailable':False,'actualFullThreeCycleControlAvailable':False,'productionAdmissionGranted':False,'maxConcurrentChangedCases':2,'automaticFollowingStage':False,'remainingActualGates':['Actual retained47550closure and fresh host/Docker/resource ownership admission','Actual reviewed2x32prefix numeric+positive-call-window-overlap proof and genuine root terminal','Fresh NEW full3cycle70mm25Hz control all-field/quarter assessment and its genuine root terminal before perturbations','Independent review of this new orchestration before launch','Per-selected-batch24/20/50 paired or20/18/50 single incremental admission;16GiB live observation; no all9cases-fit claim']}
s.write(s.ROOT/'source_readiness.json',ready)
print(json.dumps({'readiness':str(s.ROOT/'source_readiness.json'),'sha256':s.sha(s.ROOT/'source_readiness.json'),'bindings':len(sources),'checks':checks['run'],'nativeLaunched':False,'productionAdmissionGranted':False}))
