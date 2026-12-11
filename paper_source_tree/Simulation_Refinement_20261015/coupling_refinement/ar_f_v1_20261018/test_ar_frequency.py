"""Actualsource geometry/clock/constructor-wiring tests; no native engine launch."""
from __future__ import annotations
import ast,copy,importlib.util,json,math,sys,unittest
from pathlib import Path
from types import SimpleNamespace,ModuleType
from unittest.mock import patch
import numpy as np
import ar_support as support
import ar_interface as ai
from ar_configuration import ARFrequencyConfig
ROOT=Path(__file__).resolve().parent
STUDY=support.load(ROOT/"study.json")
ROWS=STUDY["caseMatrix"]
spec=importlib.util.spec_from_file_location("arf_frozen_test_fixtures",support.EV/"test_elastic_interface.py")
fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)

def config(row):
    values=fixtures.config();values.update(cycle_count=3,case_dat=row["caseDat"],frequency_hz=row["frequencyHz"])
    return ARFrequencyConfig.from_dict(values)
def interface(row):return ai.ARFrequencyRigInterface(config(row))

class SourceGeometry(unittest.TestCase):
    def setUp(self):
        self.p=patch.dict(sys.modules,{"modern_external_bridge":SimpleNamespace(MeshFrame=fixtures.Mesh)})
        self.p.start();self.addCleanup(self.p.stop)
    def test_baseline_dat_byte_identical_and_all_native_geometry_channels_exact(self):
        source=support.load(ROOT/"source_copy_receipt.json")["originals"]
        olddat=next(Path(p) for p in source if p.endswith("case.dat"))
        self.assertEqual(Path(ROWS[0]["caseDat"]).read_bytes(),olddat.read_bytes())
        values=fixtures.config();values["cycle_count"]=3
        old=ai.frozen.ElasticRigInterface(values);new=interface(ROWS[0])
        self.assertEqual(old.initialize_request(),new.initialize_request())
        for step in (0,1,137,829,1703,2560,5117,7680):
            for scale in (0.,1.):
                time,states=fixtures.state_at(new,step,scale);a,b=old.frame_at(time,states),new.frame_at(time,states)
                for side in ("left","right"):
                    np.testing.assert_array_equal(getattr(a,side+"_world_m"),getattr(b,side+"_world_m"))
                    np.testing.assert_array_equal(a.elastic_mesh_world_m[side],b.elastic_mesh_world_m[side])
                    np.testing.assert_array_equal(a.elastic_rate_world_mps[side],b.elastic_rate_world_mps[side])
                    for x,y in zip(old.elastic_jacobians_at(side,time),new.elastic_jacobians_at(side,time)):np.testing.assert_array_equal(x,y)
                raw=fixtures.actual_raw(a);before=copy.deepcopy(raw["wings"])
                q,proof=old.loads_from_raw(raw,states,time);w,wproof=new.loads_from_raw(raw,states,time)
                self.assertEqual(raw["wings"],before)
                for side in ("left","right"):np.testing.assert_array_equal(q[side],w[side]);self.assertEqual(proof[side],wproof[side])
    def test_nine_actual_polygons_constant_area_taper_and_native_span_chord(self):
        for row in ROWS:
            i=interface(row);case=i.case;R=row["semiSpanM"]
            self.assertAlmostEqual(case.semi_span_m,R,places=15)
            self.assertAlmostEqual(case.root_chord_m,.0194*.07/R,places=15)
            self.assertAlmostEqual(case.tip_chord_m,.0108*.07/R,places=15)
            self.assertAlmostEqual(ai.frozen._frozen.material_geometry.planform_area(case),.001057,places=15)
            self.assertAlmostEqual(case.tip_chord_m/case.root_chord_m,.0108/.0194,places=14)
            for side in ("left","right"):
                beam=i.initialize_request()[side]
                self.assertEqual(beam["spanM"],R)
                self.assertAlmostEqual(beam["meanChordM"],.001057/R,places=15)
            self.assertEqual(case.flapping_rate_hz,row["frequencyHz"])
            self.assertEqual(case.flapping_angle_deg,55.);self.assertEqual(case.twist_angle_deg,24.)
            self.assertEqual(case.camber_angle_deg,16.);self.assertEqual(case.wing_gap_m,.03)
    def test_every_frequency_consumes_native_and_structural_clocks_wake_and_cycles(self):
        for row in ROWS:
            i=interface(row);cfg=i.resolved;f=row["frequencyHz"]
            self.assertEqual(i.dt,1/(f*640));self.assertEqual(i.phase_rate,2*math.pi*f)
            self.assertEqual(cfg["num_intervals"],1920);self.assertEqual(cfg["max_wake_rows"],1280)
            self.assertEqual(cfg["resolved_duration_s"],3/f)
            for side in ("left","right"):
                beam=i.initialize_request()[side];self.assertEqual(beam["dtS"],1/(f*2560));self.assertEqual(beam["numSteps"],7680)
            end=7680*(i.dt/4);self.assertAlmostEqual(i.phase_rate*end,6*math.pi,places=13)
    def test_frequency_enters_analytic_native_frame_and_jdot_not_just_labels(self):
        byfreq={x["frequencyHz"]:interface(x) for x in ROWS if x["semiSpanM"]==.07}
        phase=.83
        for f,i in byfreq.items():
            ref=byfreq[25.];t=phase/i.phase_rate;u=phase/ref.phase_rate
            for side in ("left","right"):
                a,b=i.moving_frame(side,phase,t),ref.moving_frame(side,phase,u)
                np.testing.assert_allclose(a["frameVelocityA"],np.asarray(b["frameVelocityA"])*f/25.,rtol=1e-14,atol=1e-14)
                aa=np.asarray(a["frameAccelerationA"]);bb=np.asarray(b["frameAccelerationA"])
                aa[:3]-=a["gravityEquivalentAccelerationA"];bb[:3]-=b["gravityEquivalentAccelerationA"]
                np.testing.assert_allclose(aa,bb*(f/25.)**2,rtol=2e-14,atol=2e-13)
                ja,jda=i.elastic_jacobians_at(side,t);jb,jdb=ref.elastic_jacobians_at(side,u)
                np.testing.assert_allclose(ja,jb,rtol=1e-14,atol=1e-14)
                np.testing.assert_allclose(jda,jdb*f/25.,rtol=2e-14,atol=2e-13)
    def test_new_spans_change_real_mesh_and_clamp_boundaries_remain_finite(self):
        reference=interface(ROWS[0]);t,st=fixtures.state_at(reference,829);ref=reference.frame_at(t,st)
        for row in ROWS:
            i=interface(row);t,states=fixtures.state_at(i,829);frame=i.frame_at(t,states)
            for side in ("left","right"):
                a=getattr(frame,side+"_world_m");self.assertEqual(a.shape,(21,9,3));self.assertTrue(np.isfinite(a).all())
                if row["semiSpanM"]!=.07:self.assertGreater(np.max(np.abs(a-getattr(ref,side+"_world_m"))),0)
    def test_unrelated_physical_settings_and_undeclared_case_rejected(self):
        values=fixtures.config();values.update(cycle_count=3,case_dat=ROWS[0]["caseDat"])
        for k,v in (("stiffness_scale",1.),("membrane_flexibility",.2),("span_panels",12),("shared_root_x_mm",1.),("frequency_hz",21.)):
            with self.assertRaises(ValueError):ARFrequencyConfig.from_dict({**values,k:v})
        with self.assertRaises(ValueError):ARFrequencyConfig.from_dict({**values,"case_dat":str(ROOT/"../outside/case.dat")})

class ActualWorkerConstructor(unittest.TestCase):
    def test_actual_sharpy_worker_constructor_consumes_changed_mass_inertia_stiffness_and_dt(self):
        """Execute actual BeamState.__init__ arithmetic/API wiring with SHARPy classes mocked; no native matrices solved."""
        captures=[]
        class Generated:
            def generate_uniform_beam(self,nodes,m,Ix,Iy,Iz,cg,ea,gay,gaz,gj,eiy,eiz,**kw):
                captures.append(dict(nodes=nodes.copy(),m=m,inertia=(Ix,Iy,Iz),stiffness=(ea,gay,gaz,gj,eiy,eiz),kwargs=kw))
                self.coordinates=nodes;self.num_node=len(nodes);self.stiffness_db=np.diag((ea,gay,gaz,gj,eiy,eiz))[None,:,:]
                self.boundary_conditions=np.zeros(len(nodes),dtype=int)
            def __getattr__(self,name):return np.zeros(1)
        class Beam:
            def generate(self,data,settings):
                self.num_node=len(data["coordinates"]);self.ini_info=SimpleNamespace(pos=data["coordinates"].copy(),for_vel=np.zeros(6),for_acc=np.zeros(6));self.timestep_info=[SimpleNamespace(for_vel=np.zeros(6),for_acc=np.zeros(6))]
        class Solver:
            def initialise(self,data,settings):self.settings=settings
        modules={}
        names=("sharpy","sharpy.structure","sharpy.structure.models","sharpy.structure.models.beam","sharpy.solvers","sharpy.solvers.nonlineardynamicprescribedstep","sharpy.solvers.beamloader","sharpy.utils")
        for name in names:modules[name]=ModuleType(name)
        modules["sharpy.structure.models.beam"].Beam=Beam
        modules["sharpy.solvers.nonlineardynamicprescribedstep"].NonLinearDynamicPrescribedStep=Solver
        modules["sharpy.solvers.beamloader"].BeamLoader=SimpleNamespace(settings_default={})
        modules["sharpy.utils"].algebra=SimpleNamespace();modules["sharpy.utils"].generate_cases=SimpleNamespace(StructuralInformation=Generated)
        worker=support.frozen.V4/"01_sources/donor_native/v5_app/sharpy_worker.py"
        with patch.dict(sys.modules,modules):
            spec=importlib.util.spec_from_file_location("arf_actual_worker_constructor",worker);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            values={}
            for row in ROWS:
                i=interface(row);req=i.initialize_request()["right"];state=module.BeamState(req);last=captures[-1];R=row["semiSpanM"];C=.001057/R
                self.assertEqual(state.dt,1/(row["frequencyHz"]*2560));self.assertEqual(state.steps,7680)
                np.testing.assert_allclose(state.reference[:,1],np.linspace(0,R,21),rtol=0,atol=0)
                self.assertAlmostEqual(last["m"],1200*.001*C,places=15)
                self.assertAlmostEqual(last["inertia"][0],max(last["m"]*C*C/12,1e-8),places=18)
                self.assertAlmostEqual(last["stiffness"][0],1e8*req["stiffnessScale"]*C,places=8)
                self.assertEqual(state.solver.settings["dt"],req["dtS"])
                self.assertFalse(state.solver.settings["gravity_on"])
                self.assertEqual(last["kwargs"]["num_node_elem"],3)
                values[row["name"]]=(last["m"],last["inertia"][0],last["stiffness"][0])
            self.assertNotEqual(values["r060_f25"],values["r080_f25"])
            self.assertEqual(values["r070_f20"],values["r070_f30"])

class SourceAndOperation(unittest.TestCase):
    def test_numerical_advance_loops_unchanged_except_declared_precommit_operational_guard(self):
        old=ast.parse((support.EV/"coupled_backend_elastic.py").read_text(encoding="utf-8"));new=ast.parse((ROOT/"coupled_backend_ar.py").read_text(encoding="utf-8"))
        a={n.name:n for n in old.body if isinstance(n,ast.FunctionDef)};b={n.name:n for n in new.body if isinstance(n,ast.FunctionDef)}
        for name in a.keys()-{"source_bindings","run"}:self.assertEqual(ast.dump(a[name]),ast.dump(b[name]),name)
        class StripGuard(ast.NodeTransformer):
            def visit_Expr(self,node):
                if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=="budget" and node.value.args and isinstance(node.value.args[0],ast.Constant) and node.value.args[0].value=="immediately before endpoint commit":return None
                return self.generic_visit(node)
        StripGuard().visit(b["run"])
        loops=lambda n:[ast.dump(x) for x in ast.walk(n) if isinstance(x,(ast.For,ast.While))]
        self.assertEqual(loops(a["run"]),loops(b["run"]))
    def test_percase_admission_preserves50floor_but_does_not_require458gib_preallocation(self):
        with patch.object(support,"resources",return_value=dict(availablePhysicalGiB=40.,commitHeadroomGiB=25.,DfreeGiB=51.)):
            self.assertEqual(support.admit(9)["DfreeRequiredGiB"],50.)
        with patch.object(support,"resources",return_value=dict(availablePhysicalGiB=40.,commitHeadroomGiB=25.,DfreeGiB=49.)):
            with self.assertRaises(RuntimeError):support.admit(1)
    def test_actual_storage_guard_before_trial_aero_and_commit_without_scientific_change(self):
        s=(ROOT/"coupled_backend_ar.py").read_text(encoding="utf-8")
        self.assertIn('budget("during endpoint trial evidence")',s)
        self.assertIn('budget("immediately before endpoint commit")\n                    committed = aero.accept()',s)
        self.assertIn('reserveGiB',s)
    def test_all_generated_case_paths_and_sources_protected(self):
        self.assertTrue(support.baseline_closed()["allPhysicalInputsIdentical"])
        self.assertGreater(len(support.source_bindings()),1700)
    def test_hostpaths_stay_below240(self):
        import coupled_backend_ar as m
        self.assertLessEqual(m.validate_generated_output_paths(ROOT/"runs/s_123456789abc/r070_f25_12345678"),240)
    def test_actual_record_analyzer_schema_and_phase_aligned_summary_without_writes(self):
        import analyze_study as a
        result=a.summarize(support.BASELINE);self.assertEqual(len(result["cycles"]),3);self.assertFalse(result["periodicityOrStabilityEstablished"])
    def test_untrusted_or_running_registry_not_consumed(self):
        import run_study
        with self.assertRaises(ValueError):run_study.completed_registry([ROOT.parent/"elastic_velocity_v1/runs"],STUDY)
    def test_dry_import_does_not_start_any_native_worker(self):
        with patch("subprocess.Popen",side_effect=AssertionError("no native")):
            import run_study;self.assertTrue(callable(run_study.main))
if __name__=="__main__":unittest.main()
