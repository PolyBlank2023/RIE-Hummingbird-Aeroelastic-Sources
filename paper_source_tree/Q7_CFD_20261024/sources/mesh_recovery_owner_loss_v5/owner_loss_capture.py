"""Operational retry after lost prior execution evidence; dry imports only.

Absence admits a wholly fresh attempt. It never establishes the old exit,
normal closure, ownership release, preparation success or scientific result.
No process, port, lock mutation, compiler, engine or RPC operation exists here.
"""
from pathlib import Path
from datetime import datetime, timezone
import json, math, socket, sys
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
Q = HERE.parents[1]
V4 = HERE.parent / 'mesh_recovery_precompiled_v4'
sys.path.insert(0, str(V4))
import precompiled_capture as v4
from precompiled_capture import recovery, legacy, encoding_compat, binding, require
read, verified = v4.read, v4.verified
READY = HERE / 'SOURCE_READY.json'
CANDIDATE = v4.CANDIDATE
# Exact reviewed generic-byte copy, including its honest V4 copy provenance.
copy_serial_capture = v4.copy_serial_capture
FIRST_STOP = Q / 'analysis/compiler_cancellation_protocol_20261024_v1/evidence/actual_child_interruption_20261024_01.json'
FIRST_STOP_SHA = '46c9bcb786893f51a6180c8e710f692c2c03fea97c7299d00aa75c11626ea304'
OLD_READINESS = v4.BLOCKED_OUTPUT / 'root_actual_serial_readiness_observation.json'
OLD_READINESS_SHA = '90a8165e478fbcf7c7682a93a12d7ab9175966bf58292c5461662eb4928a23df'


def same_path(value, expected):
    return str(Path(value).resolve()).casefold() == str(Path(expected).resolve()).casefold()


def fresh_same_host(p, seconds=300):
    stamp = datetime.fromisoformat(p['checkedUtc'].replace('Z', '+00:00'))
    require(stamp.tzinfo is not None and 0 <= (datetime.now(timezone.utc)-stamp).total_seconds() <= seconds,
            'Fresh root observation within300seconds required')
    require(p.get('computerName', '').casefold() == socket.gethostname().casefold(), 'Root evidence belongs to another host')
    require(isinstance(p.get('windowsBootUtc'), str) and bool(p['windowsBootUtc']), 'Root boot identity required')


def validate_loss_documents(p, original, stop, tool):
    """Pure validation: bound root observations, never reconstructed old exits."""
    require(p.get('schema') == 'root-observed-q7-execution-loss-current-ownership-clear-v5' and p.get('retainedSessionId') == 92903,
            'Distinct original execution-loss proof required')
    require(p.get('priorOwnerToken') == v4.BLOCKED_TOKEN and same_path(p.get('priorOutput', ''), v4.BLOCKED_OUTPUT)
            and same_path(p.get('priorRuntime', ''), v4.BLOCKED_RUNTIME), 'Original attempt identity differs')
    require(original.get('retainedToolSession') == 92903 and same_path(original.get('ownerDirectory', ''), v4.BLOCKED_OUTPUT)
            and original.get('launcher', {}).get('pid') == 45680
            and original['launcher'].get('rawCreationFILETIME') == 134373280472941265
            and original.get('actualCortexPID') == 41136 and original.get('actualRPCPort') == 54449,
            'Actual original readiness identity differs')
    require('unknown process id' in json.dumps(tool).lower(), 'Bound actual retained-tool loss observation required')
    h = p.get('historicalOutcome', {})
    require(all(k in h and h[k] is None for k in ('actualToolExitCode', 'actualOwnerExitCode')),
            'Lost prior exit codes must remain explicitly unknown')
    require(all(h.get(k) is False for k in ('actualOwnerExitReceiptPresent', 'actualPreparationReceiptPresent',
            'normalClosureEstablished', 'scientificCompletionEstablished', 'secondCompilerActionApproved', 'secondCompilerActionPerformed'))
            and h.get('attemptIncomplete') is True, 'Incomplete historical attempt or second-action scope was relabelled')
    require(stop.get('schema') == 'actual-exact-child-compiler-interruption-observation-v1'
            and stop.get('actualRetainedRootToolSession') == 92903 and stop.get('actualTargetExitCode') == 1
            and stop.get('targetActuallyExited') is True and stop.get('parentSolverOrWrapperTerminated') is False
            and stop.get('normalCompileExitZeroClaimed') is False, 'Preserve only the genuine first approved compiler interruption1')
    c = p.get('currentOwnership', {})
    require(all(c.get(k) is True for k in ('allOriginalIdentitiesAbsent', 'noFluentOrPrimeProcesses', 'oldPort54449Absent',
            'primePort63415Absent', 'noNativeOverlap', 'noPriorLaunchCapableController'))
            and c.get('unexpectedRecoveryControllers') == [] and c.get('processMutationPerformed') is False,
            'Actual engine, ports, original identities and launch-capable controller absence required')
    lock = p.get('sharedLock', {})
    require(same_path(lock.get('path', ''), Q/'.fresh_fluent16.lock') and lock.get('token') == v4.BLOCKED_TOKEN
            and lock.get('currentAbsent') is True and lock.get('handling') in ('originally-absent', 'root-verified-orphan-preserved'),
            'Root must establish exact shared-lock absence without claiming old normal closure')
    require(isinstance(p.get('windowsBootUtc'), str) and bool(p['windowsBootUtc']) and bool(p.get('checkedUtc'))
            and p.get('computerName', '').casefold() == socket.gethostname().casefold(), 'Root host/boot observation required')
    return p


def loss_proof(a):
    p = verified(a['oldExecutionLossProof'])
    require(p.get('originalReadiness') == binding(OLD_READINESS) and binding(OLD_READINESS)['sha256'] == OLD_READINESS_SHA,
            'Original readiness bytes changed')
    require(p.get('actualFirstCompilerInterruption') == binding(FIRST_STOP) and binding(FIRST_STOP)['sha256'] == FIRST_STOP_SHA,
            'Actual first authorized interruption bytes changed')
    validate_loss_documents(p, verified(p['originalReadiness']), verified(p['actualFirstCompilerInterruption']), verified(p['retainedToolObservation']))
    verified(p['currentOwnershipAudit'])
    lock = p['sharedLock']
    if lock['handling'] == 'root-verified-orphan-preserved':
        verified(lock['orphanAudit'])
        preserved = lock['preservedOriginal']; require(binding(preserved['path']) == preserved, 'Preserved original lock bytes changed')
        old = lock['originalBinding']
        require(same_path(old.get('path', ''), Q/'.fresh_fluent16.lock')
                and all(old.get(k) == preserved.get(k) for k in ('bytes', 'sha256')),
                'Preserved lock must retain exact original-path byte provenance')
        require(Path(preserved['path']).read_text(encoding='utf-8-sig').strip() == v4.BLOCKED_TOKEN, 'Preserved lock belongs to a different owner')
        require(not same_path(preserved['path'], Q/'.fresh_fluent16.lock'), 'Original lock must be preserved separately')
        moved = verified(lock['relocationReceipt'])
        require(moved.get('rootVerifiedExactOrphanProof') is True and moved.get('processMutationPerformed') is False
                and moved.get('historicalOwnerClosureClaimed') is False and moved.get('preservedOriginal') == preserved
                and moved.get('originalBinding') == old and same_path(moved.get('originalPath', ''), Q/'.fresh_fluent16.lock')
                and moved.get('token') == v4.BLOCKED_TOKEN,
                'Only root-audited exact orphan preservation is permitted')
    # A later appearance of either receipt invalidates this historical premise.
    require(not (v4.BLOCKED_OUTPUT/'actual_owner_exit.json').exists()
            and not (v4.BLOCKED_OUTPUT/'actual_refined_preparation_receipt.json').exists(),
            'New historical evidence appeared: preserve and review it before admission')
    return p


def current_clearance(a, loss):
    p = verified(a['rootCurrentOwnershipClearance']); fresh_same_host(p)
    require(p.get('schema') == 'root-current-q7-engine-free-clearance-v5' and p.get('oldExecutionLossProof') == a['oldExecutionLossProof']
            and p.get('windowsBootUtc') == loss['windowsBootUtc'], 'Fresh clearance must bind this same-host/boot loss proof')
    require(p.get('sharedOwnerLockAbsent') is True and p.get('hostEngines') == []
            and all(p.get(k) is True for k in ('nativeOverlapAbsent', 'dockerOverlapAbsent', 'oldPort54449Absent',
                    'primePort63415Absent', 'noPriorLaunchCapableController'))
            and p.get('unexpectedRecoveryControllers') == [] and p.get('processMutationPerformed') is False,
            'Fresh root engine, ports, controller, Native/Docker and exclusive-lock clearance required')
    resources = p.get('resources', {})
    require(all(type(resources.get(k)) in (int, float) and math.isfinite(resources[k]) and resources[k] >= v for k, v in
            (('availablePhysicalGiB', 20), ('availableCommitGiB', 18), ('DfreeGiB', 50))), 'Unchanged launch resource floors failed')
    verified(p['actualEvidence'])
    require(not (Q/'.fresh_fluent16.lock').exists(), 'Shared lock is present; no removal or automatic repair is allowed')
    return p


def verify_ready():
    v4.verify_ready(); ready = read(READY)
    require(ready.get('schema') == 'q7-owner-loss-operational-recovery-source-readiness-v5'
            and ready.get('sourceFixtureChecksPassed') is True and ready.get('engineLaunched') is False,
            'Frozen V5 source-only readiness required')
    for b in ready['sourceBindings'] + ready['immutableDependencies']:
        require(binding(b['path']) == b, 'V5 source/dependency changed')
    return ready


def pre_admission(a, driver, schema):
    verify_ready()
    require(a.get('schema') == schema and a.get('driverSource') == binding(driver), 'Wrong V5 driver/schema')
    require(a.get('sourceReadiness') == binding(recovery.V2/'SOURCE_READY.json')
            and a.get('recoverySourceReadiness') == binding(recovery.READY)
            and a.get('precompiledSourceReadiness') == binding(v4.READY)
            and a.get('ownerLossSourceReadiness') == binding(READY), 'All unchanged V2/V3/V4 plus new V5 envelopes required')
    # Admission has the same300second host scope, with boot bound by clearance.
    stamp = datetime.fromisoformat(a['checkedUtc'].replace('Z', '+00:00'))
    require(stamp.tzinfo is not None and 0 <= (datetime.now(timezone.utc)-stamp).total_seconds() <= 300
            and a.get('computerName', '').casefold() == socket.gethostname().casefold(), 'Fresh same-host V5 admission required')
    for key, schema0, source in (
            ('recoveryIndependentReview', 'q7-mesh-export-recovery-source-review-v3', recovery.READY),
            ('precompiledIndependentReview', 'q7-precompiled-serial-capture-source-review-v4', v4.READY),
            ('ownerLossIndependentReview', 'q7-owner-loss-operational-recovery-source-review-v5', READY)):
        review = verified(a[key])
        require(review.get('schema') == schema0 and review.get('passed') is True and review.get('sourceReadiness') == binding(source)
                and review.get('engineLaunched') is False, 'Independent source review required')
    legacy.check_independent_review(a); recovery.refined_physical.closed_baseline(a)
    p = loss_proof(a); current_clearance(a, p)
    require(a.get('oldExecutionLossIsOperationalOnly') is True and a.get('oldAttemptScientificCompletionClaimed') is False
            and a.get('originalPrimeNonzeroExitAcknowledged') is True and a.get('recoveryForIndependentFluentQualificationOnly') is True
            and a.get('precompiledCaptureReuseAcknowledged') is True and a.get('historicalNormalCaptureRuntimeZeroClaimed') is False,
            'Explicit operational-only loss, capture reuse and Prime-failure scope required')
    return recovery.check_recovery(a['meshExportRecoveryAudit'], a['primeReceipt'], live=True)
