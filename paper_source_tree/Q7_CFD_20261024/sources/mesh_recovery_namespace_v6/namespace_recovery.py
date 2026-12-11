"""Narrow private-module construction repair; all frozen V5 gates are reused."""
from pathlib import Path
import sys, types
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
Q = HERE.parents[1]
V5 = HERE.parent/'mesh_recovery_owner_loss_v5'
sys.path.insert(0, str(V5))
import owner_loss_capture as v5
from owner_loss_capture import recovery, legacy, encoding_compat, binding, require
v4 = v5.v4
read, verified = v5.read, v5.verified
READY = HERE/'SOURCE_READY.json'
CANDIDATE = v5.CANDIDATE
copy_serial_capture = v5.copy_serial_capture
PRIVATE_MODULE_NAME = 'q7_owner_loss_capture_exact_v2_recipe_namespace_v6'
FAILURE = Q/'analysis/actual_V5_pre_engine_startup_failure_20261025.json'


def validate_failure(p):
    require(p.get('schema') == 'actual-root-V5-registration-pre-engine-startup-failure-v1', 'Actual V5 source failure proof required')
    result = p.get('actualToolResult', {})
    require(result.get('exit_code') == 1 and result.get('chunk_id') == '4185b1' and result.get('session_id') is None
            and 'Fresh private V5 helper namespace required' in result.get('output', ''), 'Preserve the actual V5 early exit1/trace')
    require(all(p.get(k) is False for k in ('legacyRecipeDispatched', 'newFluentOwnerInstantiated', 'newFluentEngineLaunched',
            'newNumericalResultCreated', 'frozenSourcesModified')) and p.get('oldOutcomeUnknown') is True,
            'V5 source failure is not a numerical result, owner exit or old historical repair')
    require(Path(p.get('source', '')).resolve() == (V5/'register_owner_loss.py').resolve()
            and p.get('sourceSha256') == binding(V5/'register_owner_loss.py')['sha256'], 'Actual V5 failure source differs')
    require(binding(p['admission'])['sha256'] == p.get('admissionSha256'), 'Preserved actual V5 failed admission changed')
    return p


def verify_ready():
    v5.verify_ready(); ready = read(READY)
    require(ready.get('schema') == 'q7-private-namespace-recovery-source-readiness-v6'
            and ready.get('sourceFixtureChecksPassed') is True and ready.get('engineLaunched') is False,
            'Frozen source-only V6 readiness required')
    for b in ready['sourceBindings'] + ready['immutableDependencies']:
        require(binding(b['path']) == b, 'V6 source/dependency changed')
    validate_failure(verified(binding(FAILURE)))
    return ready


def pre_admission(a, driver, schema):
    verify_ready()
    require(a.get('namespaceSourceReadiness') == binding(READY) and a.get('priorV5NamespaceFailure') == binding(FAILURE),
            'V6 readiness and actual unchanged V5 early-failure evidence required')
    review = verified(a['namespaceIndependentReview'])
    require(review.get('schema') == 'q7-private-namespace-recovery-source-review-v6' and review.get('passed') is True
            and review.get('sourceReadiness') == binding(READY) and review.get('engineLaunched') is False,
            'Independent V6 source review required')
    require(a.get('namespaceRepairIsProceduralOnly') is True and a.get('priorV5FailureIsNotNumerical') is True,
            'Namespace repair cannot relabel the actual V5 source failure')
    # Includes every unchanged V2/V3/V4/V5 review, actual old loss proof, current
    # same-host/boot300s clearance, exact Prime/baseline and resource predicate.
    return v5.pre_admission(a, driver, schema)


def build_recipe(admission_function, owner_factory):
    """Construct the exact V2 function with a stable registered helper name.

    legacy globals contain their own __name__; the stable constant must be
    restored after copying and used as the sys.modules key independently of
    any attribute that the copied dictionary can overwrite.
    """
    name = PRIVATE_MODULE_NAME
    require(name not in sys.modules, 'Fresh private V6 helper namespace required')
    recipe = types.ModuleType(name)
    namespace = recipe.__dict__
    namespace.update(legacy.run.__globals__)
    namespace.update(__name__=name, admission=admission_function, owner_class=owner_factory,
        run_cli=encoding_compat.run_cli, compile_serial_capture=copy_serial_capture)
    require(recipe.__name__ == name, 'Stable V6 private name differs after legacy-global copy')
    sys.modules[name] = recipe
    require(sys.modules[name] is recipe and namespace['__name__'] == name, 'V6 helper registry/name disagree')
    return types.FunctionType(legacy.run.__code__, namespace, legacy.run.__name__, legacy.run.__defaults__, legacy.run.__closure__)
