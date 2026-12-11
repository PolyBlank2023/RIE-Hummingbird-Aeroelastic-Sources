"""Puregeometry/source/statistics/I/O checks; no nativeintegration or solverlaunch."""
from __future__ import annotations
import copy,gzip,hashlib,importlib.util,io,json,math,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import temporal_support as support
import analyze_temporal as analysis
from evidence_io_guard import ScopedGzipProxy,GuardedWriter,EvidenceReserveError,MAX_WRITE_BYTES
ROOT=Path(__file__).resolve().parent

class TemporalContract(unittest.TestCase):
    def test_actualresolved_configs_differ_only_the_six_temporal_derived_keys(self):
        c=support.configuration_contract()
        self.assertEqual(set(c["differences"]),{"steps_per_cycle","resolved_native_dt_s","resolved_structural_dt_s","num_intervals","num_frames","max_wake_rows"})
        self.assertTrue(c["allOtherResolvedInputsIdentical"])
        self.assertEqual(c["coarse"]["resolved_duration_s"],.48);self.assertEqual(c["fine"]["resolved_duration_s"],.48)
    def test_actual_interface_nativequarterclock_and_physicalwake_periods(self):
        backend=support.frozen.load_backend();rawc,c=support.resolved(320);rawf,f=support.resolved(640)
        a=backend.ElasticRigInterface(rawc);b=backend.ElasticRigInterface(rawf)
        ra,rb=a.initialize_request(),b.initialize_request()
        for side in ("left","right"):
            for k in set(ra[side])|set(rb[side]):
                if k not in ("dtS","numSteps"):self.assertEqual(ra[side][k],rb[side][k],k)
            self.assertEqual(ra[side]["dtS"],.00003125);self.assertEqual(ra[side]["numSteps"],15360)
        np.testing.assert_array_equal(np.arange(15361)*(.000125/4),(np.arange(30721)*(.0000625/4))[::2])
        self.assertEqual(c["max_wake_rows"]*.000125,.08);self.assertEqual(f["max_wake_rows"]*.0000625,.08)
        self.assertEqual(c["wake_periods"],f["wake_periods"])
    def test_nativephysics_sourceclosure_and_fine_actualreplays_are_existing_exact_identity(self):
        m,r,t,p=support.fine_closed();self.assertEqual(r["identity"],support.load(ROOT/"study.json")["fineReferenceIdentity"])
        self.assertEqual(t["exit_code"],0);self.assertEqual(len(p),6)
        backend=support.frozen.load_backend();self.assertEqual(backend.source_bindings(support.CPL/"v3/coupling_policy.json"),m["sourceBindings"])
        self.assertEqual(support.sha(support.EV/"coupled_backend_elastic.py"),support.PINS[support.EV/"coupled_backend_elastic.py"])
    def test_frozen_rules_are_unchanged(self):
        stats=support.shared.statistics();p=stats.criteria_from(support.shared.CRITERIA_PATH)
        self.assertEqual(p["refinement"],dict(relativeMeanTolerance=.02,relativePhaseWaveformRmsTolerance=.05,absoluteLiftToleranceN=.0001,absoluteWaveformRmsToleranceN=.0001,phaseSamplesPerCycle=160))
        self.assertEqual(p["periodicCycleMean"]["finalCompleteCycles"],3)
        self.assertEqual(p["periodicCycleMean"]["completeCycles"],[4,6,8,12])
    def test_generatedpaths_short_and_not_in_frozen_sourcefiles(self):
        backend=support.frozen.load_backend();p=support.EV/"runs/t_123456789abc/c_123456789abc"
        self.assertLessEqual(backend.validate_generated_output_paths(p),240)
        self.assertNotEqual(ROOT,support.EV)

class FrozenStatistics(unittest.TestCase):
    def make(self,n,scale=1.):
        stats=support.shared.statistics();criteria=stats.criteria_from(support.shared.CRITERIA_PATH)
        _,cfg=support.resolved(n);m=copy.deepcopy(support.fine_closed()[0]);m["resolvedConfig"]=cfg
        t=np.arange(12*n+1)/(25*n);phase=2*np.pi*25*t
        lift=.05-.08*np.sin(phase)+.003*np.cos(2*phase)
        # Large startupbiasmustnotenterfinalthreecyclemeans.
        lift[t<.32]+=.3
        w=np.column_stack((.02*np.cos(phase),.01*np.sin(phase),lift,1e-4*np.sin(phase),2e-4*np.cos(phase),-1e-4*np.sin(phase))) * scale
        groups={"total":w,"left":w*.5,"right":w*.5}
        return dict(directory="manufactured"+str(n),config=cfg,manifest=m,times=t,wrenches=groups,summary=support.shared.summarize_signed_history(t,groups,25.,stats,criteria)),stats,criteria
    def test_identical_signed_analyticresponse_passes_frozen_pair_with_startup_excluded(self):
        a,s,c=self.make(320);b,_,_=self.make(640);p=analysis.pair_statistics(a,b,s,c)
        self.assertEqual(a["summary"]["finalCycleIndices"],[10,11,12]);self.assertAlmostEqual(a["summary"]["finalThreeCycleSignedMeans"]["total"]["Fz_N"],.05,places=13)
        self.assertTrue(p["compatibleRefinementPairPassed"]);self.assertTrue(p["bothFinalPeriodicityScreensPassed"])
        self.assertFalse(p["nativeFSIStabilityEstablished"])
        self.assertLess(a["summary"]["waveforms"]["total"][:,2].min(),0.)
        self.assertEqual(set(p["allGroupsSixSignedLoadsDescriptive"]),{"total","left","right"})
    def test_nontrivial_error_fails_without_changing_limits(self):
        a,s,c=self.make(320,1.2);b,_,_=self.make(640);p=analysis.pair_statistics(a,b,s,c)
        self.assertFalse(p["meanPassed"]);self.assertFalse(p["waveformPassed"])
        self.assertAlmostEqual(p["meanLimitN"],.001,places=13)
    def test_common_endpoint_cutoff_excludes_coarse4khz_nyquist(self):
        for n,fs in ((320,8000.),(640,16000.)):
            x=np.cos(2*np.pi*4000*np.arange(n)/fs);v=analysis.common_bands(x,fs,4000.)
            self.assertLess(v["commonResolvedRms"],1e-12)
            self.assertEqual(v["disjointCommon500HzBands"][-1]["highHzExclusive"],4000.)
            self.assertTrue(v["unresolvedCoarseFrequenciesAreNotZero"])
        high=analysis.common_bands(np.cos(2*np.pi*6000*np.arange(640)/16000.),16000.,4000.)
        self.assertLess(high["commonResolvedRms"],1e-12);self.assertGreater(high["nativeAboveCommonRangeRmsSeparatelyReported"],.7)
    def test_fine_only_fullrange_bands_preserved_but_not_compared_to_unresolved_coarse(self):
        fs=64000.;n=2560;x=np.cos(2*np.pi*24000*np.arange(n)/fs)
        result=analysis.common_bands(x,fs,16000.)
        high=[b for b in result["nativeFullDisjoint500HzBands"] if b["lowHzInclusive"]==24000.][0]
        self.assertGreater(high["rms"],.7);self.assertLess(result["commonResolvedRms"],1e-12)
    def test_common_quarter_cutoff_does_not_claim_coarseabove16khz(self):
        x=np.cos(2*np.pi*16000*np.arange(1280)/32000.);v=analysis.common_bands(x,32000.,16000.)
        self.assertLess(v["commonResolvedRms"],1e-12)
        with self.assertRaises(ValueError):analysis.common_bands(x,32000.,17000.)

class ScopedEvidenceIO(unittest.TestCase):
    def test_stdlib_readthrough_and_validgzip_bytes_identical_with_fixed_timestamp(self):
        original=gzip.open
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root=Path(tmp);(root/"a").mkdir();(root/"b").mkdir();text="exact recorded JSON\n"*100
            with patch("gzip.time.time",return_value=1234567890):
                with gzip.open(root/"a/data.gz","wt",encoding="utf-8",compresslevel=1) as f:f.write(text)
                proxy=ScopedGzipProxy(gzip,root/"b",16.,usage=lambda _:SimpleNamespace(free=20*2**30))
                with proxy.open(root/"b/data.gz","wt",encoding="utf-8",compresslevel=1) as f:f.write(text)
            self.assertIs(gzip.open,original)
            self.assertEqual((root/"a/data.gz").read_bytes(),(root/"b/data.gz").read_bytes())
            # Readthroughisunchanged evenatbelowreserve.
            proxy.usage=lambda _:SimpleNamespace(free=0)
            with proxy.open(root/"b/data.gz","rt",encoding="utf-8") as f:self.assertEqual(f.read(),text)
    def test_resourceabort_allows_finally_close_and_preserves_validprefix(self):
        original=gzip.open
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root=Path(tmp);available=[20.];proxy=ScopedGzipProxy(gzip,root,16.,usage=lambda _:SimpleNamespace(free=available[0]*2**30));closed=[]
            try:
                with proxy.open(root/"evidence.gz","wt",encoding="utf-8",compresslevel=1) as f:
                    f.write("accepted prefix\n");available[0]=15.
                    try:f.write("must not appear\n")
                    finally:closed.append("finally reached")
            except EvidenceReserveError:pass
            self.assertEqual(closed,["finally reached"]);self.assertTrue(f.closed)
            with gzip.open(root/"evidence.gz","rt",encoding="utf-8") as f:self.assertEqual(f.read(),"accepted prefix\n")
            self.assertIs(gzip.open,original)
    def test_unchecked_write_bound_and_escaped_output_rejected(self):
        inner=io.StringIO();w=GuardedWriter(inner,lambda _:None,max_write=8)
        with self.assertRaises(EvidenceReserveError):w.write("123456789")
        self.assertEqual(inner.getvalue(),"");self.assertLess(MAX_WRITE_BYTES,16*2**30/60)
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            p=ScopedGzipProxy(gzip,tmp,16.,usage=lambda _:SimpleNamespace(free=20*2**30))
            with self.assertRaises(ValueError):p.open(Path(tmp).parent/"foreign.gz","wt")
    def test_module_local_assignment_does_not_mutate_stdlib_and_can_restore(self):
        original=gzip.open;backend=support.frozen.load_backend();old=backend.gzip
        try:
            backend.gzip=ScopedGzipProxy(old,ROOT,16.)
            self.assertIs(gzip.open,original);self.assertIsNot(backend.gzip,gzip)
        finally:backend.gzip=old
        self.assertIs(backend.gzip,gzip);self.assertIs(gzip.open,original)
    def test_driver_import_does_not_launch_solver(self):
        with patch("subprocess.Popen",side_effect=AssertionError("native forbidden")):
            import run_temporal320;self.assertTrue(callable(run_temporal320.main))
if __name__=="__main__":unittest.main()
