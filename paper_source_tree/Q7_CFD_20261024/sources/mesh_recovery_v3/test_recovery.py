"""Source/fixture and read-only export checks only; no engines or fake results."""
from pathlib import Path
import ast,copy,json,subprocess,sys,tempfile,types,unittest
from unittest.mock import patch
import mesh_export_recovery as recovery
import register_recovered_mesh as registration
import recovered_fluid_runner as fluid
import encoding_compat

class OutcomeTests(unittest.TestCase):
    def setUp(self):
        self.m=recovery.read(recovery.PRIME);self.w=recovery.read(recovery.PRIME.parent/'root_actual_command_exit.json')
    def test_actual_nonzero_outcome_is_preserved(self):
        recovery.validate_outcome(self.m,self.w);self.assertFalse(self.m['success']);self.assertEqual(self.w['actualToolExitCode'],1)
    def test_unfinished_generation_rejected(self):
        self.m['meshGenerationReturned']=False
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_missing_retained_exit_rejected(self):
        self.m['actualRetainedWaitReturned']=False
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_unknown_exit_rejected(self):
        self.m['actualLauncherExitCode']=1
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_fabricated_zero_rejected(self):
        self.m['actualLauncherExitCode']=0;self.m['normalEngineClosure']=True
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_numerical_or_generation_error_rejected(self):
        self.m['error']=dict(message='generation failed')
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_parent_exit_relabel_rejected(self):
        self.w['actualToolExitCode']=0
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_live_owned_process_rejected(self):
        self.m['actualPostHostInventory']=[dict(pid=41684)]
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_missing_sdk_shutdown_witness_rejected(self):
        self.w['sdkExitTerminatesOwnedServer']=False
        with self.assertRaises(ValueError):recovery.validate_outcome(self.m,self.w)
    def test_actual_raw_carrier_arrays_reverify(self):
        m,p=recovery.original_export_checks();self.assertEqual(len(p['carrierChecksRecomputedFromActualBinaryArrays']),3)
        self.assertEqual(m['actualPartSummaries'][0]['nCells'],501813);self.assertFalse(p['CFDAllowed'])

class DeltaTests(unittest.TestCase):
    def test_exact_two_admission_deltas(self):
        function,changes=fluid.inherited_admission();self.assertEqual(changes,dict(schema=1,prime=1));self.assertTrue(callable(function))
    def test_old_used_readiness_remains_original(self):
        recovery.legacy.verify_ready();self.assertEqual(recovery.binding(recovery.V2/'SOURCE_READY.json')['sha256'],recovery.V2_READY_SHA)
    def test_no_native_launch_on_import(self):
        self.assertFalse(any(x.startswith('ansys.') for x in sys.modules))
    def test_no_process_termination_in_recovery(self):
        for file in (recovery.__file__,registration.__file__,fluid.__file__):
            tree=ast.parse(Path(file).read_text())
            for n in ast.walk(tree):
                if isinstance(n,ast.Call):self.assertNotIn(ast.unparse(n.func),('terminate_process','os.kill','subprocess.Popen'))
    def test_only_old_recipe_owner_metadata_changes(self):
        text=Path(registration.__file__).read_text();self.assertIn('legacy.run.__code__',text);self.assertIn('admission=admission,owner_class=owner_factory',text)
    def test_fluid_reuses_exact_old_numerical_loop(self):
        text=Path(fluid.__file__).read_text();self.assertIn('original.execute_fluid(o,profile,mods,final)',text);self.assertNotIn('dual_time_iterate',text)
    def test_old_nonzero_guard_is_still_present(self):
        text=Path(fluid.original.__file__).read_text();self.assertIn('Actual normal retained Prime exit0 required',text)
    def test_missing_recovery_admission_rejects(self):
        with patch.object(recovery,'verify_ready',return_value={}):
            with self.assertRaises(ValueError):recovery.pre_admission({},registration.__file__,'authorized-q7-recovered-mesh-registration-v3')

class CodecTests(unittest.TestCase):
    def test_original_csv_reader_actual_utf8_bom(self):
        import register_refined_serial as original
        encoding_compat.install()
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'capture.csv';p.write_text('side,node_id\n0,123\n',encoding='utf-8-sig')
            self.assertEqual(original.rows(p),[dict(side='0',node_id='123')])
    def test_decoder_preserves_unicode_and_removes_only_initial_bom(self):
        encoding_compat.install();self.assertEqual(b'\xef\xbb\xbf'+ 'wing μ'.encode(), 'wing μ'.encode('utf-8-sig'))
        self.assertEqual(('\ufeffwing μ').encode().decode('utf8-sig'),'wing μ')
    def test_independent_child_original_csv_reader(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'capture.csv';p.write_text('side,node_id\n1,234\n',encoding='utf-8-sig')
            source="import sys;sys.path.insert(0,"+repr(str(recovery.HERE))+");import encoding_compat;encoding_compat.install();import mesh_export_recovery;import register_refined_serial as r;assert r.rows("+repr(str(p))+")==[dict(side='1',node_id='234')]"
            result=subprocess.run([sys.executable,'-B','-c',source],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
    def test_unregistered_child_reader_rejected(self):
        with self.assertRaises(ValueError):encoding_compat.run_cli('other.py',[],Path('must-not-exist.json'))

class AbsenceTests(unittest.TestCase):
    def test_actual_empty_listener_table_and_absent_processes(self):
        m=recovery.read(recovery.PRIME);process=types.SimpleNamespace(returncode=0,stdout='[]');tcp=types.SimpleNamespace(returncode=0,stdout=json.dumps(dict(querySucceeded=True,listeners=[])))
        with patch.object(recovery.subprocess,'run',side_effect=[process,tcp]):
            p=recovery.fresh_prime_absence(m);self.assertTrue(p['originalOwnedIdentityAbsent']);self.assertFalse(p['processTerminationPerformed'])
    def test_listener_query_failure_is_not_absence(self):
        m=recovery.read(recovery.PRIME);process=types.SimpleNamespace(returncode=0,stdout='[]');tcp=types.SimpleNamespace(returncode=1,stdout='')
        with patch.object(recovery.subprocess,'run',side_effect=[process,tcp]):
            with self.assertRaises(ValueError):recovery.fresh_prime_absence(m)
    def test_existing_listener_is_not_absence(self):
        m=recovery.read(recovery.PRIME);process=types.SimpleNamespace(returncode=0,stdout='[]');tcp=types.SimpleNamespace(returncode=0,stdout=json.dumps(dict(querySucceeded=True,listeners=[dict(LocalPort=63415)])))
        with patch.object(recovery.subprocess,'run',side_effect=[process,tcp]):
            with self.assertRaises(ValueError):recovery.fresh_prime_absence(m)
    def test_actual_owner_still_present_rejected(self):
        m=recovery.read(recovery.PRIME);process=types.SimpleNamespace(returncode=0,stdout=json.dumps([dict(ProcessId=5064,Name='cmd.exe',CreationFileTimeUtc=m['retainedIdentity']['rawCreationFILETIME'])]))
        with patch.object(recovery.subprocess,'run',return_value=process):
            with self.assertRaises(ValueError):recovery.fresh_prime_absence(m)
    def test_observation_failure_not_absence(self):
        m=recovery.read(recovery.PRIME)
        with patch.object(recovery.subprocess,'run',return_value=types.SimpleNamespace(returncode=1,stdout='')):
            with self.assertRaises(ValueError):recovery.fresh_prime_absence(m)
if __name__=='__main__':unittest.main(verbosity=2)
