"""Actual geometry/source comparisons and manufactured checks only; no native engines."""
from __future__ import annotations
import ast,copy,importlib.util,json,math,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
import camber_support as support
import camber_interface as ci
from camber_membrane import membrane_bulge,neutral_wing_mesh
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("camber_frozen_test_fixtures",support.EV/"test_elastic_interface.py")
fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)

class CamberGeometry(unittest.TestCase):
    def setUp(self):
        self.patch=patch.dict(sys.modules,{"modern_external_bridge":SimpleNamespace(MeshFrame=fixtures.Mesh)})
        self.patch.start();self.addCleanup(self.patch.stop)
    def test_control_all_geometry_elastic_rates_j_jdot_and_six_signed_loads_exact(self):
        for rotated in (False,True):
            values=fixtures.config(rotated);values["cycle_count"]=3
            old=ci.frozen.ElasticRigInterface(values);new=ci.CamberRigInterface(values,camber_exponent=.85)
            self.assertEqual(old.initialize_request(),new.initialize_request())
            for step in (0,1,137,829,1703,2560,5117,7680):
                for scale in (0.,1.):
                    t,states=fixtures.state_at(new,step,scale)
                    a,b=old.frame_at(t,states),new.frame_at(t,states)
                    for side in ci.frozen.SIDES:
                        np.testing.assert_array_equal(getattr(a,side+"_world_m"),getattr(b,side+"_world_m"))
                        np.testing.assert_array_equal(a.elastic_mesh_world_m[side],b.elastic_mesh_world_m[side])
                        np.testing.assert_array_equal(a.elastic_rate_world_mps[side],b.elastic_rate_world_mps[side])
                        for x,y in zip(old.elastic_jacobians_at(side,t),new.elastic_jacobians_at(side,t)):np.testing.assert_array_equal(x,y)
                    raw=fixtures.actual_raw(a)
                    before=copy.deepcopy(raw["wings"])
                    q,proof=old.loads_from_raw(raw,states,t);r,rproof=new.loads_from_raw(raw,states,t)
                    self.assertEqual(before,raw["wings"])
                    for side in ci.frozen.SIDES:
                        np.testing.assert_array_equal(q[side],r[side])
                        self.assertEqual(proof[side],rproof[side])
    def test_perturbation_changes_only_camber_geometry_not_native_elastic_map(self):
        values=fixtures.config();base=ci.CamberRigInterface(values,camber_exponent=.85)
        for p in (.75,.95):
            new=ci.CamberRigInterface(values,camber_exponent=p)
            self.assertEqual(base.initialize_request(),new.initialize_request())
            t,states=fixtures.state_at(base,829)
            a,b=base.frame_at(t,states),new.frame_at(t,states)
            self.assertGreater(np.max(np.abs(a.right_world_m-b.right_world_m)),0.)
            for side in ci.frozen.SIDES:
                np.testing.assert_array_equal(a.elastic_mesh_world_m[side],b.elastic_mesh_world_m[side])
                np.testing.assert_array_equal(a.elastic_rate_world_mps[side],b.elastic_rate_world_mps[side])
                for x,y in zip(base.elastic_jacobians_at(side,t),new.elastic_jacobians_at(side,t)):np.testing.assert_array_equal(x,y)
                # Entire root/leading/trailing/tip boundaries have pinned initial bulge.
                x,y=getattr(a,side+"_world_m"),getattr(b,side+"_world_m")
                for idx in ((0,slice(None)),(-1,slice(None)),(slice(None),0),(slice(None),-1)):np.testing.assert_array_equal(x[idx],y[idx])
    def test_exact_frozen_point_envelope_and_neutral_mesh_at_control(self):
        old=ci.frozen.ElasticRigInterface(fixtures.config());g=ci.frozen._frozen.material_geometry
        for side in ("left","right"):
            np.testing.assert_array_equal(neutral_wing_mesh(old.case,side,21,9,exponent=.85).points,g.neutral_wing_mesh(old.case,side,21,9).points)
        for x in np.linspace(0,1,101):
            for y in np.linspace(0,1,101):self.assertEqual(membrane_bulge(old.case,float(x),float(y),.85),g.membrane_bulge(old.case,float(x),float(y)))
    def test_no_silent_exponent_clamping_or_unknown_cases(self):
        for p in (None,0,1.,float("nan"),True,.8500000001):
            with self.assertRaises(ValueError):ci.CamberRigInterface(fixtures.config(),camber_exponent=p)

class SourceAndAnalyzer(unittest.TestCase):
    def test_numerical_functions_exact_copies_except_provenance_and_explicit_parameter(self):
        old=ast.parse((support.EV/"coupled_backend_elastic.py").read_text(encoding="utf-8"));new=ast.parse((ROOT/"coupled_backend_camber.py").read_text(encoding="utf-8"))
        a={n.name:n for n in old.body if isinstance(n,ast.FunctionDef)};b={n.name:n for n in new.body if isinstance(n,ast.FunctionDef)}
        for k in a.keys()-{"source_bindings","run"}:self.assertEqual(ast.dump(a[k]),ast.dump(b[k]),k)
        # Actual physical advancement/trial/controller/commit loops are unchanged.
        loops=lambda n:[ast.dump(x) for x in ast.walk(n) if isinstance(x,(ast.For,ast.While))]
        self.assertEqual(loops(a["run"]),loops(b["run"]))
    def test_protected_sources_and_exact_closed_baseline(self):
        self.assertTrue(support.baseline_closed()["allPhysicalInputsIdentical"])
        self.assertGreater(len(support.source_bindings()),50)
    def test_frozen_absolute_and_relative_control_tolerances(self):
        p=support.load(support.CRITERIA)["sourceEquivalence"]
        self.assertEqual(p["absoluteTolerance"],1e-12);self.assertEqual(p["relativeTolerance"],1e-10)
    def test_numeric_extractor_preserves_all_array_values_and_rejects_nonfinite(self):
        from analyze_sensitivity import numeric
        self.assertEqual(numeric({"z":[[1,2],[3,4]],"a":{"x":5},"name":"x","structuralGuard":{"bytes":999}}),[5.,1.,2.,3.,4.])
        for v in ([1,float("inf")],{"x":float("nan")}):
            with self.assertRaises(ValueError):numeric(v)
    def test_invalid_geometry_or_load_topology_not_accepted(self):
        with self.assertRaises(ValueError):ci.CamberRigInterface({**fixtures.config(),"structural_substeps":3},camber_exponent=.85)
        with self.assertRaises(ValueError):ci.CamberRigInterface({**fixtures.config(),"geometry_branch":"prescribed_rigid_comparison"},camber_exponent=.85)
    def test_new_host_output_paths_under_limit(self):
        import coupled_backend_camber as b
        p=ROOT/"runs/s_123456789abc/p85_12345678"
        self.assertLessEqual(b.validate_generated_output_paths(p),240)
    def test_analyzer_actual_closed_record_schema_and_summary_without_writes(self):
        import gzip
        import analyze_sensitivity as a
        with gzip.open(support.BASELINE/"raw_outputs/accepted_frames.jsonl.gz","rt",encoding="utf-8") as f:
            for _ in range(2):
                row=json.loads(next(f))
                for k,v in a.frame_fields(row).items():
                    values=np.asarray(a.numeric(v));self.assertTrue(np.isfinite(values).all(),k)
                    np.testing.assert_array_equal(values,np.asarray(a.numeric(copy.deepcopy(v))))
        result=a.summarize(support.BASELINE)
        self.assertEqual(len(result["cycles"]),3);self.assertFalse(result["periodicityOrStabilityEstablished"])
        self.assertAlmostEqual(result["cycles"][2]["signedMeanLiftN"],.05768428824543412,places=14)
    def test_actual_process_guard_rejects_owned_or_foreign_sharpy_containers(self):
        from types import SimpleNamespace
        for output in ("v5-coupling-guard-other\timage\n","someone-else\tghcr.io/sharpy:latest\n"):
            with patch("subprocess.run",return_value=SimpleNamespace(returncode=0,stdout=output,stderr="")):
                with self.assertRaises(RuntimeError):support.native_inventory()
        with patch("subprocess.run",return_value=SimpleNamespace(returncode=0,stdout="other-web\tnginx\n",stderr="")):
            self.assertEqual(support.native_inventory()["activeNativeOwners"],[])
    def test_driver_dry_import_does_not_start_worker(self):
        with patch("subprocess.Popen",side_effect=AssertionError("native launch forbidden")):
            import run_study
            self.assertTrue(callable(run_study.main))
if __name__=="__main__":unittest.main()
