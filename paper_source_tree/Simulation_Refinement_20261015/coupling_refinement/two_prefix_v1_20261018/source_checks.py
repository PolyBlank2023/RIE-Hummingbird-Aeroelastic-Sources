"""Focused ownership/cleanup/source contracts; no engines or real subprocesses."""
from __future__ import annotations
import ast,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import owner_support as s

class Contracts(unittest.TestCase):
    def ticket(self):
        campaign=s.baseline.EV/"runs/p12_synthetic"
        return {"schema":s.SCHEMA,"identity":"synthetic_parent","parentPid":100,"allowlist":{"a":{"token":"synthetic_token","campaign":str(campaign),"case":str(campaign/"c_synthetic")}}}
    def test_direct_retained_child(self):self.assertEqual(s.authorize_child(self.ticket(),"a","synthetic_token",101,pid=101,ppid=100)["token"],"synthetic_token")
    def test_venv_stub_lineage(self):self.assertIsInstance(s.authorize_child(self.ticket(),"a","synthetic_token",101,pid=102,ppid=101),dict)
    def test_foreign_pid_rejected(self):
        with self.assertRaises(ValueError):s.authorize_child(self.ticket(),"a","synthetic_token",101,pid=999,ppid=998)
    def test_foreign_token_rejected(self):
        with self.assertRaises(ValueError):s.authorize_child(self.ticket(),"a","bad",101,pid=101,ppid=100)
    def test_unlisted_slot_rejected(self):
        with self.assertRaises(ValueError):s.authorize_child(self.ticket(),"b","synthetic_token",101,pid=101,ppid=100)
    def test_escaped_case_rejected(self):
        t=self.ticket();t["allowlist"]["a"]["case"]="D:/elsewhere"
        with self.assertRaises(ValueError):s.authorize_child(t,"a","synthetic_token",101,pid=101,ppid=100)
    def test_resources_aggregate(self):self.assertEqual(s.resource_admission({"availablePhysicalGiB":24,"commitHeadroomGiB":20,"DfreeGiB":50})["maximumConcurrentKernelWorkers"],18)
    def test_resource_floor_each_dimension(self):
        for key,minimum in s.LIMITS.items():
            values=dict(s.LIMITS);values[key]=minimum-.01
            with self.assertRaises(RuntimeError):s.resource_admission(values)
    def test_foreign_driver_rejected(self):
        with self.assertRaises(RuntimeError):s.reject_foreign({"hostProcesses":[{"ProcessId":5,"ParentProcessId":4,"Name":"python.exe","CommandLine":"D:/coupling_refinement/run_temporal.py"}]},{1,2})
    def test_parent_child_lineage_allowed(self):s.reject_foreign({"hostProcesses":[{"ProcessId":6,"ParentProcessId":5,"Name":"python.exe","CommandLine":"D:/coupling_refinement/run_pair.py --child-ticket synthetic"}]},{5})
    def test_original_acquire_partial_releases_only_owned(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as d:
            p1,p2=Path(d)/"a.lock",Path(d)/"b.lock";p2.write_text('{"identity":"foreign"}')
            with patch.object(s,"LOCKS",(p1,p2)),patch.object(s.baseline,"FOREIGN_LOCKS",()):
                with self.assertRaises(FileExistsError):s.acquire("synthetic")
            self.assertFalse(p1.exists());self.assertEqual(s.load(p2)["identity"],"foreign")
    def test_parent_foreign_lock_not_adopted(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as d:
            p=Path(d)/"lock";p.write_text('{"identity":"foreign","pid":9}')
            with patch.object(s,"LOCKS",(p,)),patch.object(s.baseline,"FOREIGN_LOCKS",()):
                with self.assertRaises(RuntimeError):s.parent_owned({"identity":"synthetic_parent","parentPid":100})
    def test_missing_worker_closure_unproven(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as d:self.assertFalse(s.native_closure(Path(d))["proven"])
    def test_missing_receipt_cleanup_never_proves_engine_absence(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as d:
            proc=Mock(pid=700);proc.poll.return_value=1;proc.wait.return_value=1;proc.returncode=1
            with patch.object(s.subprocess,"run",side_effect=AssertionError("No engine or process should be queried")):
                result=s.owned_cleanup(proc,Path(d),"2026-10-18T00:00:00+00:00")
            self.assertFalse(result["closureProven"]);self.assertFalse(result["containerRemovalAttempted"])
    def test_unowned_container_not_removed(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as d:
            s.write(Path(d)/"worker_ownership.json",{"containerName":"some_foreign_container","createdByThisFreshBackend":False})
            proc=Mock(pid=700);proc.poll.return_value=1
            with patch.object(s.subprocess,"run",side_effect=AssertionError("Unowned process/container must not be touched")):
                result=s.owned_cleanup(proc,Path(d),"2026-10-18T00:00:00+00:00")
            self.assertFalse(result["closureProven"]);self.assertFalse(result["containerRemovalAttempted"])
    def test_bad_container_proof_still_stops_retained_child(self):
        with tempfile.TemporaryDirectory(dir=s.ROOT) as d:
            s.write(Path(d)/"worker_ownership.json",{"containerName":"foreign","createdByThisFreshBackend":False})
            proc=Mock(pid=700);proc.poll.side_effect=[None,1];proc.wait.return_value=1;proc.returncode=1
            with patch.object(s.subprocess,"run",return_value=Mock(returncode=0)) as mocked:
                result=s.owned_cleanup(proc,Path(d),"2026-10-18T00:00:00+00:00")
            self.assertTrue(result["processTreeStopAttempted"]);self.assertFalse(result["containerRemovalAttempted"]);self.assertFalse(result["closureProven"])
            self.assertEqual(mocked.call_args.args[0],["taskkill","/PID","700","/T","/F"])
    def test_native_backend_call_and_barrier(self):
        tree=ast.parse((s.ROOT/"run_pair.py").read_text());calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=="backend" and n.func.attr=="run"]
        self.assertEqual(len(calls),1);kw={n.arg:ast.literal_eval(n.value) for n in calls[0].keywords if n.arg!="policy_path"};self.assertEqual(kw,{"steps_per_cycle":640,"cycles":3,"interval_limit":32,"wall_budget_s":600.})
        text=(s.ROOT/"run_pair.py").read_text();self.assertLess(text.index('while not gate.exists()'),text.index('result=backend.run'))
        self.assertIn('launch_attempts!=len(workers)',text);self.assertNotIn('actual_retained_tool_terminal.json',text)
    def test_only_evidence_adapter_numeric_analyzer_immutable(self):
        baseline=s.CPL/"parallel12_v1_20261018/analyze_prefix.py";self.assertEqual(s.sha(baseline),"55c5eceab53edd4bfe6c051409792bc6618bdadde3db89fd3fc67d50e7b04f21")
        text=(s.ROOT/"analyze_pair.py").read_text();self.assertIn('terminal.get("session_id") is not None',text);self.assertIn('actual_subprocess_exit.json',text)
    def test_exact_pool12_environment_copy(self):self.assertTrue(s.baseline.environment_ast_proof()["astMatchExcludingOneConstant"])
    def two_ticket(self):
        rows={}
        for slot in ("a","b"):
            rows[slot]={"token":"synthetic_"+slot,"campaign":"D:/synthetic/"+slot,"case":"D:/synthetic/"+slot+"/case","environment":{k:"D:/synthetic/"+slot+"/"+k for k in ("TEMP","TMP","NUMBA_CACHE_DIR","MPLCONFIGDIR")}}
            rows[slot]["environment"].update(NUMBA_NUM_THREADS="12",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
        return {"allowlist":rows}
    def test_separate_caches_required(self):
        t=self.two_ticket();self.assertTrue(s.isolation_ticket(t));t["allowlist"]["b"]["environment"]["NUMBA_CACHE_DIR"]=t["allowlist"]["a"]["environment"]["NUMBA_CACHE_DIR"]
        with self.assertRaises(ValueError):s.isolation_ticket(t)
    def test_extra_child_and_wrong_pool_rejected(self):
        t=self.two_ticket();t["allowlist"]["c"]=dict(t["allowlist"]["a"])
        with self.assertRaises(ValueError):s.isolation_ticket(t)
        t=self.two_ticket();t["allowlist"]["b"]["environment"]["NUMBA_NUM_THREADS"]="4"
        with self.assertRaises(ValueError):s.isolation_ticket(t)
    def test_closure_reader_error_does_not_skip_owned_child_cleanup(self):
        proc=Mock(pid=700);proc.poll.return_value=None
        with patch.object(s,"native_closure",side_effect=ValueError("malformed actual ownership")),patch.object(s,"owned_cleanup",return_value={"closureProven":False,"processTreeStopAttempted":True}) as cleanup:
            result=s.cleanup_child(proc,"D:/synthetic_case","2026-10-18T00:00:00+00:00",barrier_released=True)
        cleanup.assert_called_once();self.assertFalse(result["closureProven"]);self.assertEqual(result["precedingClosureQuery"]["queryError"]["type"],"ValueError")
    def test_cortex_is_foreign_engine(self):
        with self.assertRaises(RuntimeError):s.reject_foreign({"hostProcesses":[{"ProcessId":5,"ParentProcessId":4,"Name":"cortex.exe","CommandLine":"synthetic Fluent Cortex"}]},{1,2})
        with patch.object(s.baseline,"native_inventory",return_value={}),patch.object(s.subprocess,"run",return_value=Mock(returncode=0,stdout="[]")) as mocked:s.inventory()
        self.assertIn("cortex",mocked.call_args.args[0][-1])
    def test_host_engine_never_inherits_parent_allowlist(self):
        for name in ("cortex.exe","fluent.exe","prime.exe","mapdl.exe"):
            with self.assertRaises(RuntimeError):s.reject_foreign({"hostProcesses":[{"ProcessId":5,"ParentProcessId":1,"Name":name,"CommandLine":"synthetic hostengine"}]},{1,5})
    def test_live_d_guard_is_postwrite_observation(self):
        self.assertEqual(s.live_d_guard({"DfreeGiB":16.})["DfreeGiB"],16.)
        with self.assertRaises(RuntimeError):s.live_d_guard({"DfreeGiB":15.999})
        self.assertIn('s.live_d_guard()', (s.ROOT/"run_pair.py").read_text())
    def test_backend_call_overlap_and_serial_windows(self):
        import analyze_pair
        a={"startedUtc":"2026-10-18T00:00:00+00:00","endedUtc":"2026-10-18T00:00:10+00:00"}
        b={"startedUtc":"2026-10-18T00:00:05+00:00","endedUtc":"2026-10-18T00:00:15+00:00"}
        self.assertEqual(analyze_pair.backend_window_overlap([a,b]),5.)
        b["startedUtc"]="2026-10-18T00:00:11+00:00";self.assertEqual(analyze_pair.backend_window_overlap([a,b]),0.)

if __name__=="__main__":
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Contracts);result=unittest.TextTestRunner(verbosity=2).run(suite)
    s.write(s.ROOT/"source_checks.json",{"schema":"two-prefix-source-mock-checks-v1","checksRun":result.testsRun,"checksPassed":result.testsRun-len(result.errors)-len(result.failures),"sourceMockChecksPassed":result.wasSuccessful(),"nativeLaunched":False,"realSubprocessLaunched":False,"numbaImported":__import__("sys").modules.get("numba") is not None,"failures":[str(x) for x in result.failures+result.errors]})
    raise SystemExit(0 if result.wasSuccessful() else 1)
