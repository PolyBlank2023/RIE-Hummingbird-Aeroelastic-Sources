"""Pure fixtures and read-only frozen bindings; no actual admissions or engines."""
from pathlib import Path
import ast, copy, json, tempfile, unittest
from unittest.mock import patch
import write_root_admission as w

class AdmissionTests(unittest.TestCase):
    def test_actual_frozen_bindings(self):
        self.assertEqual(set(w.pinned_evidence()), set(w.PINS))

    def test_actual_closed_baseline_owner(self):
        path=w.PINS['closedBaselineOwner'][0]
        self.assertEqual(w.normal_owner(path), w.binding(path))

    def test_changed_frozen_hash_rejected(self):
        pins=copy.deepcopy(w.PINS);path,sha=pins['recoverySourceReadiness'];pins['recoverySourceReadiness']=(path,'0'*64)
        with patch.object(w,'PINS',pins),self.assertRaises(ValueError):w.pinned_evidence()

    def test_missing_retained_exit_rejected(self):
        self.bad_owner('actualRetainedPopenWaitReturned',False)

    def test_nonzero_exit_rejected(self):
        self.bad_owner('actualLauncherExitCode',1)

    def test_error_rejected(self):
        self.bad_owner('error',{'message':'unfinished'})

    def test_wrong_output_identity_rejected(self):
        self.bad_owner('output','D:/not-the-owner')

    def test_remaining_host_rejected(self):
        self.bad_owner('actualOtherHostSolversAfterClosure',[{'pid':123}])

    def bad_owner(self,key,value):
        path=w.PINS['closedBaselineOwner'][0];data=w.recovery.read(path);data[key]=value
        with patch.object(w.recovery,'read',return_value=data),self.assertRaises(ValueError):w.normal_owner(path)

    def host_patches(self,host=None,mem=None,lock=False):
        return (patch.object(Path,'exists',return_value=lock),patch.object(w.recovery.legacy,'host_inventory',return_value=host or []),
                patch.object(w.fluid.r,'assert_no_native_overlap',return_value={'fixtureOnly':True}),
                patch.object(w.fluid.r,'resources',return_value=mem or {'availablePhysicalGiB':20,'availableCommitGiB':18,'DfreeGiB':50}))

    def test_exact_floors_accepted_fixture(self):
        a,b,c,d=self.host_patches()
        with a,b,c,d:self.assertFalse(w.current_engine_free()['engineLaunched'])

    def test_current_engine_refused(self):
        a,b,c,d=self.host_patches(host=[{'pid':123}])
        with a,b,c,d,self.assertRaises(ValueError):w.current_engine_free()

    def test_current_lock_refused(self):
        a,b,c,d=self.host_patches(lock=True)
        with a,b,c,d,self.assertRaises(ValueError):w.current_engine_free()

    def test_commit_floor_preserved(self):
        self.bad_floor('availableCommitGiB',17.99)

    def test_physical_floor_preserved(self):
        self.bad_floor('availablePhysicalGiB',19.99)

    def test_disk_floor_preserved(self):
        self.bad_floor('DfreeGiB',49.99)

    def bad_floor(self,key,value):
        data={'availablePhysicalGiB':20,'availableCommitGiB':18,'DfreeGiB':50};data[key]=value
        a,b,c,d=self.host_patches(mem=data)
        with a,b,c,d,self.assertRaises(ValueError):w.current_engine_free()

    def test_query_failure_not_absence(self):
        a,b,c,d=self.host_patches()
        with a,c,d,patch.object(w.recovery.legacy,'host_inventory',side_effect=TimeoutError),self.assertRaises(TimeoutError):w.current_engine_free()

    def test_native_overlap_gate_not_bypassed(self):
        a,b,c,d=self.host_patches()
        with a,b,d,patch.object(w.fluid.r,'assert_no_native_overlap',side_effect=AssertionError),self.assertRaises(AssertionError):w.current_engine_free()

    def fixture_prepare(self,phase,prep=None):
        evidence={k:{'path':str(p),'bytes':1,'sha256':'fixture'} for k,(p,sha) in w.PINS.items()}
        with patch.object(w,'pinned_evidence',return_value=evidence),patch.object(w,'normal_owner',return_value={'fixtureOnly':True}),\
             patch.object(w,'current_engine_free',return_value={'fixtureOnly':True}),patch.object(w.registration,'admission') as reg,\
             patch.object(w.fluid,'admission') as fluid:
            value=w.prepare(phase,prep)
            return value,reg.call_count,fluid.call_count

    def test_registration_exact_consumer_called_fixture(self):
        value,reg,fluid=self.fixture_prepare('registration')
        self.assertEqual((reg,fluid),(1,0));self.assertTrue(value['originalPrimeNonzeroExitAcknowledged'])
        self.assertEqual((value['steps'],value['dtS']),(100,.0001));self.assertFalse(value['fullCycleAdmitted'])

    def test_fluid_missing_actual_preparation_refused(self):
        with self.assertRaises(ValueError):self.fixture_prepare('fluid')

    def test_registration_future_receipt_refused(self):
        with self.assertRaises(ValueError):self.fixture_prepare('registration',Path('not-actual.json'))

    def test_fluid_exact_consumer_called_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture.json';path.write_text(json.dumps({'actualV2RecipePreparation':{'fixtureOnly':True},'actualParallelOwnerExit':{'fixtureOnly':True}}))
            value,reg,fluid=self.fixture_prepare('fluid',path)
            self.assertEqual((reg,fluid),(0,1));self.assertEqual(value['maxInnerIterations'],600)

    def test_no_overwrite_even_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);directory=root/'admissions';directory.mkdir();path=directory/'fixture.json';path.write_text('untouched')
            with patch.object(w,'ROOT',root),self.assertRaises(ValueError):w.write('registration',path)
            self.assertEqual(path.read_text(),'untouched')

    def test_outside_admission_directory_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture.json'
            with self.assertRaises(ValueError):w.write('registration',path)

    def test_no_engine_or_solver_import_calls(self):
        tree=ast.parse(Path(w.__file__).read_text())
        called={ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)}
        self.assertTrue({'registration.admission','fluid.admission'} <= called)
        self.assertFalse(called & {'registration.run','fluid.main','subprocess.Popen','terminate_process','os.kill','w.fluid.r.Owner','fluid.r.Owner'})

if __name__=='__main__':unittest.main(verbosity=2)
