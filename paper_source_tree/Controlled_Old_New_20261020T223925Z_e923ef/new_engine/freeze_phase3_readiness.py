"""Freeze optional phase3 source readiness; does not launch a native engine."""
from pathlib import Path
import json
import aerodynamic_replay as core

HERE=Path(__file__).resolve().parent


def main():
    previous=json.loads((HERE/'batch_readiness_v2.json').read_text())
    checks=json.loads((HERE/'phase3_source_checks.json').read_text())
    core.verify_bindings(previous['bindings']);core.verify_bindings(checks['sources'])
    assert previous['sourceChecksPassed'] and checks['sourceChecksPassed']
    additions=['factor_providers_v3.py','run_current_batch_v3.py','current_factor_matrix_v3.json',
        'check_phase3_sources.py','phase3_source_checks.json','freeze_phase3_readiness.py']
    result={'schema':'optional-phase3-current-aerodynamic-source-readiness-v1',
        'sourceChecksPassed':True,'sourceChecks':checks,
        'bindings':previous['bindings']+[core.bind(HERE/name) for name in additions],
        'actualClosedExactWitness':previous['actualClosedExactWitness'],
        'nativeBatchExecuted':False,'frozenCoreAndEarlierPhaseBindingsUnchanged':True,
        'explicitCaseSelectionRequired':True,
        'scope':'Baseline20 or explicitly selected160 control; optional co-rotated prescribed-wake covariance diagnostic. No force change/kernel changes, no new SHARPy solve, no qualification claim.'}
    core.write(HERE/'batch_readiness_v3.json',result)
    print(json.dumps(core.bind(HERE/'batch_readiness_v3.json')))


if __name__=='__main__':main()
