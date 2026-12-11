"""Write one fresh ROOT admission; never launch or stop any engine.

Root invokes this only after its currently retained command actually closes.
The final reviewed V3 consumers perform their own checks again at use time.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse, json, socket, sys
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
V3 = HERE.parent / 'mesh_recovery_v3'
sys.path.insert(0, str(V3))
import mesh_export_recovery as recovery
import register_recovered_mesh as registration
import recovered_fluid_runner as fluid
import encoding_compat
from mesh_export_recovery import binding, require

COARSE_OWNER = ROOT / 'coarse_control/runs/p_6dc243ea6870/actual_owner_exit.json'
PINS = {
    'sourceReadiness': (ROOT / 'sources/mesh_refine/SOURCE_READY.json', '409343cd65fde0ec5d6db3a9ef71aa4c4bcdfeca4e2fdd46d8de6c9b5fa6c407'),
    'independentSourceReview': (ROOT / 'analysis/independent_refined_mesh_v2_review_20261024T114022Z_7433e2/independent_review_receipt.json', 'ae476e67d89ad2c0a5b2fc3eb87b1bf866a09970a57a131536eb7221b42a5485'),
    'recoverySourceReadiness': (V3 / 'SOURCE_READY.json', 'df03cc2b404c89f802202bcca86061ca7f6f458b92a78e13517fe186a2bc091e'),
    'recoveryIndependentReview': (ROOT / 'analysis/independent_mesh_recovery_v3_review_20261024T120013Z_bb3500/independent_review_receipt.json', 'e2ead97d214a4957c114cf6b710f96a7382fe62e0f0db11bc964b6a7847e2672'),
    'meshExportRecoveryAudit': (ROOT / 'analysis/actual_completed_mesh_export_recovery_v3.json', '734fd295cf112df07254cf9b0d2dface66432689cb1b63e931f18e1fe878cf60'),
    'primeReceipt': (ROOT / 'runs/refined_prime_ebe0435229ff/execution_receipt.json', '41a3fddf3f8ef5ee6b71d12d708a8d125a5b83d44ca03532e4ad9a9fa295c33d'),
    'closedBaselineOwner': (ROOT / 'runs/p_ee3ed7bba1a1/actual_owner_exit.json', '1914537da499d836eb8a839ed1ecfaab2c7b1aedbc6ccaf6929340948e5ca55d'),
    'closedBaselineEnd': (ROOT / 'runs/p_ee3ed7bba1a1/actual_pilot_end_receipt.json', '4fb4972a2aec179e402e34e12eec42ec7246ab73d306015b0bf01c662825970f'),
}

def pinned_evidence():
    result = {}
    for key, (path, sha) in PINS.items():
        item = binding(path)
        require(item['sha256'] == sha, 'Frozen evidence changed: ' + key)
        result[key] = item
    recovery.verify_ready()
    return result

def normal_owner(path):
    """A closed owner is required, never inferred from a missing process."""
    item = binding(path)
    owner = recovery.read(path)
    require(owner.get('normalNativeClosurePassed') is True and owner.get('success') is True
            and owner.get('actualLauncherExitCode') == 0
            and owner.get('actualRetainedPopenWaitReturned') is True
            and owner.get('ownershipReleased') is True
            and owner.get('processorCount') == 16, 'Actual normal retained 16-rank closure0 required')
    require(owner.get('allFreshHostSolversConfirmedAbsent') is True
            and owner.get('actualOtherHostSolversAfterClosure') == [], 'Actual owner absence evidence required')
    require(Path(path).name == 'actual_owner_exit.json'
            and Path(owner['output']).resolve() == Path(path).resolve().parent,
            'Owner receipt/output identity differs')
    require(owner.get('token') and 'error' not in owner and 'sdkExitError' not in owner,
            'Owner is incomplete or contains a lifecycle error')
    return item

def current_engine_free():
    """Read-only admission check; the actual owner repeats it and acquires lock."""
    require(not (ROOT / '.fresh_fluent16.lock').exists(), 'Shared Fluent owner lock remains; do not delete it')
    host = recovery.legacy.host_inventory()
    require(host == [], 'An actual engine is still active; wait for its real closure')
    native = fluid.r.assert_no_native_overlap()
    resources = fluid.r.resources()
    require(resources['availablePhysicalGiB'] >= 20 and resources['availableCommitGiB'] >= 18
            and resources['DfreeGiB'] >= 50, 'Unchanged launch floors require physical20/commit18/Dfree50GiB')
    return dict(actualHostEngines=host, nativeOverlapCheck=native, actualResources=resources,
                sharedOwnerLockAbsent=True, processStopped=False, engineLaunched=False,
                notAnAtomicLaunchReservation=True)

def prepare(phase, preparation=None, additional_owners=()):
    require(phase in ('registration', 'fluid'), 'Only registration or100-step fluid admission')
    evidence = pinned_evidence()
    owners = [normal_owner(COARSE_OWNER)]
    for path in additional_owners:
        item = normal_owner(path)
        if item not in owners:
            owners.append(item)
    current = current_engine_free()
    value = dict(**evidence, driverSource=binding(registration.__file__ if phase == 'registration' else fluid.__file__),
                 checkedUtc=datetime.now(timezone.utc).isoformat(), computerName=socket.gethostname(),
                 steps=100, dtS=.0001, boundedDiagnosticDespiteResidualMisses=True,
                 originalPrimeNonzeroExitAcknowledged=True, recoveryForIndependentFluentQualificationOnly=True,
                 rootAdmissionWriter=binding(__file__), operationalClosedOwners=owners,
                 rootReadOnlyChecks=current, originalPrimeParentExitCode=1,
                 originalPrimeServerExitCode=3221225786, scientificPassClaimed=False,
                 fullCycleAdmitted=False, physicalValidationEstablished=False)
    if phase == 'registration':
        require(preparation is None, 'Registration cannot consume a future preparation receipt')
        value.update(schema='authorized-q7-recovered-mesh-registration-v3', rootAuthorizedMeshOnly=True)
        registration.admission(value)
    else:
        require(preparation is not None, 'Actual recovered registration receipt required before fluid')
        prep_binding = binding(preparation)
        prep = recovery.verify(prep_binding)
        value.update(schema='authorized-q7-recovered-mesh-fluid-diagnostic-v3', rootAuthorizedFluidPilot=True,
                     maxInnerIterations=600, recoveryPreparationReceipt=prep_binding,
                     preparationReceipt=prep['actualV2RecipePreparation'], preparationOwnerExit=prep['actualParallelOwnerExit'])
        # Exact reviewed consumer rechecks genuine serial+16 exits, all64 routes,
        # complete preview, quality, original source, trueT0 pairs and baseline.
        fluid.admission(value)
    require(pinned_evidence() == evidence, 'Evidence changed during ROOT admission preparation')
    # This records a fresh observation; the real engine consumer still checks
    # every gate again and alone acquires the original shared ownership lock.
    value['rootReadOnlyChecksFinal'] = current_engine_free()
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(value['checkedUtc'])).total_seconds()
    require(0 <= age < 240, 'Preparation took too long for fresh admission; retry read-only helper')
    return value

def write(phase, output, preparation=None, additional_owners=()):
    path = Path(output).resolve()
    require(path.suffix.lower() == '.json' and path.parent.is_dir(), 'Existing output directory and new JSON filename required')
    require(not path.exists(), 'Never overwrite an admission; choose a fresh path')
    allowed = (ROOT / 'admissions').resolve()
    require(path.is_relative_to(allowed), 'ROOT admissions must stay inside the dedicated Q7 admissions directory')
    value = prepare(phase, preparation, additional_owners)
    recovery.save(path, value)
    return binding(path)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write', action='store_true', help='Explicit ROOT admission writing; never launches an engine')
    p.add_argument('--phase', choices=('registration', 'fluid'))
    p.add_argument('--output', type=Path)
    p.add_argument('--preparation', type=Path, help='Actual V3 registration receipt, required only for fluid')
    p.add_argument('--closed-owner', action='append', type=Path, default=[], help='Additional genuinely closed16-rank owner, e.g. a later model control')
    args = p.parse_args()
    if not args.write:
        print(json.dumps(dict(dry=True, engineLaunched=False, admissionWritten=False,
                              source=binding(__file__), fixedCoarseClosure=str(COARSE_OWNER))))
        return
    require(args.phase and args.output, 'Explicit phase and a new output path required')
    result = write(args.phase, args.output, args.preparation, args.closed_owner)
    print(json.dumps(dict(admission=result, engineLaunched=False, originalPrimeExits=[1, 3221225786],
                          validForSecondsFromCheckedUtc=300, scientificPassClaimed=False)))

if __name__ == '__main__':
    main()
