"""Freeze bounded source-only phase2 readiness; never runs native aerodynamics."""
from pathlib import Path
import ast
import json
import aerodynamic_replay as core

HERE=Path(__file__).resolve().parent


def main():
    previous=json.loads((HERE/'batch_readiness.json').read_text())
    core.verify_bindings(previous['bindings'])
    uniform=json.loads((HERE/'factor_provider_source_checks_v2.json').read_text())
    legacy=json.loads((HERE/'phase2_provider_source_checks.json').read_text())
    assert uniform['checksPassed'] and legacy['checksPassed']
    core.verify_bindings(uniform['sources']);core.verify_bindings(legacy['sources'])
    names=['aerodynamic_replay.py','run_witness_v2.py','run_current_batch_v2.py',
        'current_factor_matrix_v2.json','factor_providers.py','factor_providers_v2.py',
        'check_factor_providers_v2.py','check_phase2_providers.py',
        'factor_provider_source_checks_v2.json','phase2_provider_source_checks.json',
        'reference_four_cycles_stride4/prefix_manifest.json',
        'witness_runs/w_ce6a274b2e/case/metrics.json',
        'witness_runs/w_ce6a274b2e/execution_receipt.json','freeze_phase2_readiness.py',
        '../old_engine/legacy_geometry_provider.py',
        '../old_engine/geometry_reference/airfoil_samples.json',
        '../old_engine/geometry_reference_v2/readiness.json']
    for name in names:
        if name.endswith('.py'):ast.parse((HERE/name).read_text())
    readiness={'schema':'phase2-current-aerodynamic-source-readiness-v1',
        'sourceChecksPassed':True,'sourceChecks':{'uniform':uniform,'legacyBridge':legacy},
        'bindings':[core.bind(HERE/name) for name in names],
        'actualClosedExactWitness':previous['actualClosedExactWitness'],
        'nativeBatchExecuted':False,'frozenCoreNotModified':True,
        'phase1BindingsUnchanged':True,'sourceNativeEngineExecuted':False,
        'scope':'Prospective phase2 only. Wait for phase1 ownership closure. Current beam response fixed for uniform; legacy geometry is a compound prescribed reconstruction. No physical/numerical qualification.'}
    core.write(HERE/'batch_readiness_v2.json',readiness)
    print(json.dumps({'sourceChecksPassed':True,'readiness':core.bind(HERE/'batch_readiness_v2.json')}))


if __name__=='__main__':main()
