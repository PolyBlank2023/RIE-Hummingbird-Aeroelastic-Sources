"""Create isolated backend plumbing copy and prove exact source inverse."""
from pathlib import Path
import ast
import hashlib
import json

HERE=Path(__file__).resolve().parent
ORIGINAL=Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1/coupled_backend_elastic.py')


def binding(path):
    b=Path(path).read_bytes();return {'path':str(Path(path).resolve()),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def main():
    raw=ORIGINAL.read_bytes();text=raw.decode('utf-8');changes=[]
    def change(old,new):
        nonlocal text
        if text.count(old)!=1:raise RuntimeError('Exact plumbing source pattern absent or ambiguous: '+old[:60])
        text=text.replace(old,new);changes.append((old,new))
    change('NUMERICAL_RUNTIME = HERE.parent / "v3"',
        'ORIGINAL_RUNTIME = Path('+repr(str(ORIGINAL.parent))+')\nNUMERICAL_RUNTIME = ORIGINAL_RUNTIME.parent / "v3"')
    change('sys.path.insert(0, str(HERE))','sys.path.insert(0, str(ORIGINAL_RUNTIME))')
    change('files = sorted(HERE.glob("*.py")) + [Path(policy_path),',
        'files = sorted(ORIGINAL_RUNTIME.glob("*.py")) + [Path(__file__), HERE / "copy_provenance.json", Path(policy_path),')
    change('HERE / "source_copy_receipt.json",\n                  HERE.parent / "family_ops_v1/coupled_backend_ops.py"',
        'ORIGINAL_RUNTIME / "source_copy_receipt.json",\n                  ORIGINAL_RUNTIME.parent / "family_ops_v1/coupled_backend_ops.py"')
    change('HERE.parent / "v1/structure_component"','ORIGINAL_RUNTIME.parent / "v1/structure_component"')
    change('wall_budget_s=None):','wall_budget_s=None, config_overrides=None, owner_guard=None):')
    change('policy_path = Path(policy_path).resolve()',
        'if not callable(owner_guard):\n        raise ValueError("Fresh explicit parent ownership/resource guard required.")\n    owner_guard("before-coupled-config")\n    config_overrides = {} if config_overrides is None else dict(config_overrides)\n    if set(config_overrides) - {"quaternion_body_to_world"}:\n        raise ValueError("Only explicit fixture quaternion override admitted.")\n    policy_path = Path(policy_path).resolve()')
    change('inputs.update(steps_per_cycle=steps_per_cycle, cycle_count=cycles)',
        'inputs.update(steps_per_cycle=steps_per_cycle, cycle_count=cycles)\n    inputs.update(config_overrides)')
    change('"physicalModelParametersChanged": False, "nativePositiveStructuralConvergenceFlagAvailable": False,',
        '"physicalModelParametersChanged": bool(config_overrides), "explicitConfigOverrides": config_overrides,\n        "preservedOriginalBackend": str(ORIGINAL_RUNTIME / "coupled_backend_elastic.py"),\n        "controlledConfirmationScope": "Coarse four-cycle newly coupled confirmation; no old-source reproduction, convergence or physical qualification.",\n        "nativePositiveStructuralConvergenceFlagAvailable": False,')
    change('def budget(stage):\n        if time.perf_counter()',
        'def budget(stage):\n        owner_guard(stage)\n        if time.perf_counter()')
    ast.parse(text)
    reconstructed=text
    for old,new in reversed(changes):
        if reconstructed.count(new)!=1:raise RuntimeError('Source inverse ambiguous')
        reconstructed=reconstructed.replace(new,old)
    assert reconstructed.encode('utf-8')==raw
    target=HERE/'backend_preserved.py';target.write_bytes(text.encode('utf-8'))
    result={'schema':'controlled-coupled-backend-plumbing-copy-v1','original':binding(ORIGINAL),
        'copy':binding(target),'exactSourceInversePassed':True,
        'numericalKernelsInterfacesCouplingPolicyChanged':False,
        'changedScope':['original source/import/output path plumbing','restricted fixture-quaternion config override',
            'explicit provenance','operational parent ownership/resource callback'],
        'replacements':[{'before':a,'after':b} for a,b in changes],
        'nativeOrSHARPyExecuted':False}
    (HERE/'copy_provenance.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'inversePassed':True,'copy':binding(target),'provenance':binding(HERE/'copy_provenance.json')}))


if __name__=='__main__':main()
