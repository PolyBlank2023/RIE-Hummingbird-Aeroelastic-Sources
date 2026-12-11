"""Bounded import/config/path/inverse checks; no Docker or solver calls."""
from pathlib import Path
import ast
import json
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import aerodynamic_replay as core
import run_owned_confirmation as driver


def main():
    module=driver.backend()
    provenance=json.loads((HERE/'copy_provenance.json').read_text())
    assert provenance['exactSourceInversePassed']
    core.verify_bindings([provenance['original'],provenance['copy']])
    original=Path(provenance['original']['path']).read_text();recovered=Path(provenance['copy']['path']).read_text()
    for change in reversed(provenance['replacements']):
        assert recovered.count(change['after'])==1
        recovered=recovered.replace(change['after'],change['before'])
    assert recovered==original
    closure_checks=[]
    with tempfile.TemporaryDirectory(prefix='closure_fixture_',dir=HERE) as temporary:
        fixture=Path(temporary)
        for label,closed,exit_code,absent,inventory_code,names,expected in [
            ('absent-native-before-init',None,None,None,0,'',True),
            ('closed-success',True,0,True,0,'',True),
            ('closed-failed-worker',True,137,True,0,'',True),
            ('unclosed-worker',False,None,False,0,'',False),
            ('uncertain-inventory',True,0,True,1,'',False),
            ('active-native-remains',True,0,True,0,'v5-coupling-guard-unknown\n',False)]:
            for row in driver.CASES:
                path=fixture/row['label']/'worker_ownership.json';path.parent.mkdir(exist_ok=True)
                if closed is None:
                    if path.exists():path.unlink()
                else:core.write(path,{'nativeClosed':closed,'actualDockerClientExitCode':exit_code,
                    'ownedContainerFinalCheck':{'confirmedAbsent':absent}})
            with patch.object(driver.subprocess,'run',return_value=SimpleNamespace(
                    returncode=inventory_code,stdout=names,stderr='')):
                actual=driver.closure_evidence(fixture)['safeToReleaseOwnLease']
            assert actual is expected
            closure_checks.append({'scenario':label,'safeToReleaseOwnLease':actual})
    config=module.V4/'03_cases/configs/bdf2_time_320_12cycles_bounded.json'
    configs=[]
    for row in driver.CASES:
        values=json.loads(config.read_text(encoding='utf-8-sig'));values.update(steps_per_cycle=80,cycle_count=4)
        values.update(row['overrides']);cfg=module.FixedWingConfig.from_dict(values);resolved=cfg.resolved()
        interface=module.ElasticRigInterface(cfg,resolved)
        request=interface.initialize_request(320)
        assert resolved['num_intervals']==320 and abs(interface.dt-.0005)<1e-16
        assert abs(interface.dt/4-.000125)<1e-16
        longest=module.validate_generated_output_paths(HERE/'runs/c_12345678'/row['label'])
        configs.append({'label':row['label'],'resolvedConfig':resolved,'maximumGeneratedPathLength':longest,
                        'initializationRequestKeys':sorted(request),'nativeDtS':interface.dt,'structuralQuarterDtS':interface.dt/4})
    bindings=module.source_bindings(module.POLICY_PATH)
    assert all(Path(path).exists() for path in bindings)
    for path,meta in bindings.items():
        assert module.sha(path)==meta['sha256']
    from v5_app.sharpy_bridge import SHARPY_IMAGE,SHARPY_EXECUTION_THREADS
    assert '@sha256:' in SHARPY_IMAGE and SHARPY_EXECUTION_THREADS==1
    source_paths=[HERE/'backend_preserved.py',HERE/'copy_provenance.json',HERE/'prepare_preserved_backend.py',
                  HERE/'run_owned_confirmation.py',HERE/'check_and_freeze.py',HERE.parent/'aerodynamic_replay.py',
                  HERE.parent/'run_witness_v2.py']+[Path(p) for p in bindings]
    unique=list(dict.fromkeys(str(p.resolve()) for p in source_paths))
    for path in [HERE/'run_owned_confirmation.py',HERE/'check_and_freeze.py']:ast.parse(path.read_text())
    result={'schema':'fresh-coupled-confirmation-source-readiness-v1','sourceChecksPassed':True,
        'exactOriginalSourceInversePassed':True,'nativeDockerOrSHARPyExecuted':False,
        'kernelsInterfacesPolicyUnchanged':True,'configs':configs,'bindings':[core.bind(p) for p in unique],
        'operationalClosureScenarioChecks':closure_checks,
        'pinnedSHARPyImage':SHARPY_IMAGE,'nativeThreadsPerWorker':SHARPY_EXECUTION_THREADS,
        'initializationRequestsPreparedNotSent':True,'actualNativeResultAvailable':False}
    core.write(HERE/'readiness.json',result)
    print(json.dumps({'sourceChecksPassed':True,'readiness':core.bind(HERE/'readiness.json'),
                      'configs':[{'label':x['label'],'pathLength':x['maximumGeneratedPathLength']}for x in configs]}))


if __name__=='__main__':main()
