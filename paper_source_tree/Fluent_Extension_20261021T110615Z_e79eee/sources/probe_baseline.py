from pathlib import Path
import json,sys
from owned_fluent import Owner,BASE_CASE,BASE_DATA,save,bind
with Owner('baseline_setup_probe')as o:
 s=o.session;s.settings.file.read(file_type='case-data',file_name=str(BASE_CASE))
 p=s.settings.parallel
 if p.load_balance.dynamic_mesh.auto.is_active():p.load_balance.dynamic_mesh.auto=False
 p.load_balance.dynamic_mesh.use=False;p.load_balance.mesh_adaption.use=False;p.partition.auto.case_file=False
 info=s.fields.field_info.get_surfaces_info()
 setup=dict(sourceCase=bind(BASE_CASE),sourceData=bind(BASE_DATA),flowTime=s.scheme.eval("(rpgetvar 'flow-time)"),surfaces=info,solver=s.settings.setup.general.solver.get_state(),models=s.settings.setup.models.get_state(),air=s.settings.setup.materials.fluid['air'].get_state(),methods=s.settings.solution.methods.get_state(),controls=s.settings.solution.controls.get_state(),parameters=s.settings.solution.run_calculation.parameters.get_state(),transient=s.settings.solution.run_calculation.transient_controls.get_state(),dynamicMesh=s.settings.setup.dynamic_mesh.get_state(),residuals=s.settings.solution.monitor.residual.get_state(),boundaryConditions=s.settings.setup.boundary_conditions.get_state())
 save(o.out/'actual_baseline_setup.json',setup)
 save(Path(__file__).resolve().parents[1]/'analysis/baseline_probe_location.json',dict(output=str(o.out),runtime=str(o.runtime),setup=bind(o.out/'actual_baseline_setup.json')))
 print(json.dumps(dict(event='baseline_probe_returned',case=str(BASE_CASE),flowTime=setup['flowTime'],viscous=setup['models'].get('viscous'),output=str(o.out))),flush=True)
