"""Bounded CPU/file-only checks. All synthetic observations are test fixtures."""
from pathlib import Path
from datetime import datetime, timezone
import ast, copy, io, json, socket, sys, unittest
from contextlib import redirect_stdout
from unittest.mock import patch
import owner_loss_capture as p
import register_owner_loss as registration
import owner_loss_fluid_runner as fluid


def fixture():
    now = datetime.now(timezone.utc).isoformat()
    value = dict(schema='root-observed-q7-execution-loss-current-ownership-clear-v5', retainedSessionId=92903,
        priorOwnerToken=p.v4.BLOCKED_TOKEN, priorOutput=str(p.v4.BLOCKED_OUTPUT), priorRuntime=str(p.v4.BLOCKED_RUNTIME),
        checkedUtc=now, computerName=socket.gethostname(), windowsBootUtc='TEST_BOOT',
        historicalOutcome=dict(actualToolExitCode=None, actualOwnerExitCode=None, actualOwnerExitReceiptPresent=False,
            actualPreparationReceiptPresent=False, normalClosureEstablished=False, scientificCompletionEstablished=False,
            attemptIncomplete=True, secondCompilerActionApproved=False, secondCompilerActionPerformed=False),
        currentOwnership=dict(allOriginalIdentitiesAbsent=True, noFluentOrPrimeProcesses=True, oldPort54449Absent=True,
            primePort63415Absent=True, noNativeOverlap=True, noPriorLaunchCapableController=True,
            unexpectedRecoveryControllers=[], processMutationPerformed=False),
        sharedLock=dict(path=str(p.Q/'.fresh_fluent16.lock'), token=p.v4.BLOCKED_TOKEN, currentAbsent=True, handling='originally-absent'))
    original = p.read(p.OLD_READINESS)
    stop = p.read(p.FIRST_STOP)
    return value, original, stop, {'TEST_ONLY': True, 'error': 'Unknown process id 92903'}


class LossProof(unittest.TestCase):
    def test_explicit_unknown_incomplete_attempt_allowed(self):
        v = fixture(); self.assertIsNone(p.validate_loss_documents(*v)['historicalOutcome']['actualToolExitCode'])

    def test_fabricated_exit_or_closure_rejected(self):
        for key, value in (('actualToolExitCode', 0), ('actualOwnerExitCode', 1), ('normalClosureEstablished', True),
                ('scientificCompletionEstablished', True), ('attemptIncomplete', False), ('actualOwnerExitReceiptPresent', True),
                ('secondCompilerActionApproved', True), ('secondCompilerActionPerformed', True)):
            with self.subTest(key=key):
                v = fixture(); v[0]['historicalOutcome'][key] = value
                with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_missing_unknown_is_not_explicit_unknown(self):
        v = fixture(); del v[0]['historicalOutcome']['actualOwnerExitCode']
        with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_incomplete_current_absence_rejected(self):
        for key in ('allOriginalIdentitiesAbsent', 'noFluentOrPrimeProcesses', 'oldPort54449Absent',
                'primePort63415Absent', 'noNativeOverlap', 'noPriorLaunchCapableController'):
            with self.subTest(key=key):
                v = fixture(); v[0]['currentOwnership'][key] = False
                with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_surviving_controller_rejected(self):
        v = fixture(); v[0]['currentOwnership']['unexpectedRecoveryControllers'] = ['TEST_CONTROLLER']
        with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_missing_tool_observation_rejected(self):
        v = list(fixture()); v[3] = {'TEST_ONLY': True, 'no_terminal_result': True}
        with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_different_original_attempt_rejected(self):
        for key, val in (('priorOwnerToken', 'wrong'), ('priorOutput', str(p.Q/'runs/other')), ('retainedSessionId', 1)):
            with self.subTest(key=key):
                v = fixture(); v[0][key] = val
                with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_first_actual_interruption_never_compile_zero(self):
        v = fixture(); v[2]['actualTargetExitCode'] = 0
        with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def test_arbitrary_lock_removal_rejected(self):
        v = fixture(); v[0]['sharedLock']['handling'] = 'delete-stale-lock'
        with self.assertRaises(ValueError): p.validate_loss_documents(*v)

    def archive_check(self, corrupt=None):
        value, original, stop, tool = fixture(); actual_binding = p.binding
        value.update(originalReadiness=actual_binding(p.OLD_READINESS), actualFirstCompilerInterruption=actual_binding(p.FIRST_STOP),
            retainedToolObservation={'path': 'TEST_TOOL'}, currentOwnershipAudit={'path': 'TEST_AUDIT'})
        preserved = dict(path=str(p.HERE/'TEST_ONLY_ARCHIVE'), bytes=32, sha256='TEST_SHA')
        old = dict(preserved, path=str(p.Q/'.fresh_fluent16.lock'))
        lock = value['sharedLock']; lock.update(handling='root-verified-orphan-preserved', originalBinding=old,
            preservedOriginal=preserved, orphanAudit={'path': 'TEST_ORPHAN'}, relocationReceipt={'path': 'TEST_MOVE'})
        moved = dict(rootVerifiedExactOrphanProof=True, processMutationPerformed=False, historicalOwnerClosureClaimed=False,
            originalBinding=copy.deepcopy(old), originalPath=str(p.Q/'.fresh_fluent16.lock'), token=p.v4.BLOCKED_TOKEN, preservedOriginal=preserved)
        docs = {'TEST_LOSS': value, str(p.OLD_READINESS): original, str(p.FIRST_STOP): stop, 'TEST_TOOL': tool,
            'TEST_AUDIT': {}, 'TEST_ORPHAN': {}, 'TEST_MOVE': moved}
        if corrupt: corrupt(lock, moved)
        def bound(path): return preserved if str(path)==preserved['path'] else actual_binding(path)
        with patch.object(p, 'verified', side_effect=lambda b: docs[b['path']]), patch.object(p, 'binding', side_effect=bound), \
                patch.object(Path, 'read_text', return_value=p.v4.BLOCKED_TOKEN), patch.object(Path, 'exists', return_value=False):
            return p.loss_proof({'oldExecutionLossProof': {'path': 'TEST_LOSS'}})

    def test_exact_orphan_preservation_allowed(self): self.archive_check()

    def test_recreated_or_other_original_lock_rejected(self):
        for corrupt in (lambda lock, moved: lock['originalBinding'].update(sha256='OTHER_BYTES'),
                lambda lock, moved: lock['originalBinding'].update(path=str(p.Q/'OTHER_LOCK')),
                lambda lock, moved: moved.update(originalBinding={'path': 'OTHER_LOCK'}),
                lambda lock, moved: moved.update(historicalOwnerClosureClaimed=True)):
            with self.subTest(corrupt=corrupt):
                with self.assertRaises(ValueError): self.archive_check(corrupt)


class Clearance(unittest.TestCase):
    def fixture(self):
        loss = fixture()[0]; a = {'oldExecutionLossProof': {'path': 'TEST_LOSS'}, 'rootCurrentOwnershipClearance': {'path': 'TEST_CLEAR'}}
        clear = dict(schema='root-current-q7-engine-free-clearance-v5', checkedUtc=loss['checkedUtc'], computerName=socket.gethostname(),
            windowsBootUtc='TEST_BOOT', oldExecutionLossProof=a['oldExecutionLossProof'], sharedOwnerLockAbsent=True, hostEngines=[],
            nativeOverlapAbsent=True, dockerOverlapAbsent=True, oldPort54449Absent=True, primePort63415Absent=True,
            noPriorLaunchCapableController=True, unexpectedRecoveryControllers=[], processMutationPerformed=False,
            resources=dict(availablePhysicalGiB=20, availableCommitGiB=18, DfreeGiB=50), actualEvidence={'path': 'TEST_RAW'})
        return a, loss, clear

    def check(self, a, loss, clear, exists=False):
        with patch.object(p, 'verified', side_effect=lambda b: clear if b['path']=='TEST_CLEAR' else {'TEST_ONLY': True}), \
                patch.object(Path, 'exists', return_value=exists):
            return p.current_clearance(a, loss)

    def test_exact_floors_allowed(self):
        a, loss, clear = self.fixture(); self.check(a, loss, clear)

    def test_fresh_lock_presence_rejected(self):
        a, loss, clear = self.fixture()
        with self.assertRaises(ValueError): self.check(a, loss, clear, exists=True)

    def test_all_fresh_guards_required(self):
        for key in ('sharedOwnerLockAbsent', 'nativeOverlapAbsent', 'dockerOverlapAbsent', 'oldPort54449Absent',
                'primePort63415Absent', 'noPriorLaunchCapableController'):
            with self.subTest(key=key):
                a, loss, clear = self.fixture(); clear[key] = False
                with self.assertRaises(ValueError): self.check(a, loss, clear)

    def test_stale_wrong_boot_wrong_host_rejected(self):
        for key, val in (('checkedUtc', '2000-01-01T00:00:00+00:00'), ('windowsBootUtc', 'OTHER_BOOT'), ('computerName', 'OTHER_HOST')):
            with self.subTest(key=key):
                a, loss, clear = self.fixture(); clear[key] = val
                with self.assertRaises(ValueError): self.check(a, loss, clear)

    def test_resource_floors_and_nonfinite_rejected(self):
        for key in ('availablePhysicalGiB', 'availableCommitGiB', 'DfreeGiB'):
            for val in (0, float('nan'), float('inf'), True):
                with self.subTest(key=key, val=val):
                    a, loss, clear = self.fixture(); clear['resources'][key] = val
                    with self.assertRaises(ValueError): self.check(a, loss, clear)


class ScientificInvariance(unittest.TestCase):
    def test_copy_is_exact_reviewed_v4_function(self):
        self.assertIs(p.copy_serial_capture, p.v4.copy_serial_capture)

    def test_fluid_body_is_exact_original_function(self):
        self.assertIs(fluid.original.execute_fluid, __import__('refined_fluid_runner').execute_fluid)
        self.assertEqual(Path(fluid.original.execute_fluid.__code__.co_filename).resolve(), (p.Q/'sources/refined_fluid_runner.py').resolve())

    def test_only_existing_schema_and_prime_ast_deltas(self):
        _, changes = fluid.inherited_admission(); self.assertEqual(changes, {'schema': 1, 'prime': 1})

    def test_exact_v2_recipe_lifecycle_is_reused(self):
        text = Path(registration.__file__).read_text()
        self.assertIn('types.FunctionType(legacy.run.__code__,namespace', text)
        self.assertIn('compile_serial_capture=pc.copy_serial_capture', text)
        self.assertNotIn('compiled_udf(', text)

    def test_no_process_api_in_new_operational_module(self):
        tree = ast.parse(Path(p.__file__).read_text())
        calls = {ast.unparse(x.func) for x in ast.walk(tree) if isinstance(x, ast.Call)}
        self.assertFalse(any(x.startswith(('subprocess.', 'ctypes.', 'os.system', 'socket.socket', 'socket.create_connection')) for x in calls))


if __name__ == '__main__': unittest.main(verbosity=2)
