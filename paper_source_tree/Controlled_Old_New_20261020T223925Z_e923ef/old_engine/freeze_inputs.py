"""Freeze original C1 evidence and available legacy geometry code; no solver import/run."""
from pathlib import Path
import ast, csv, hashlib, json, shutil
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
CAMPAIGN=HERE.parent
RELEASE=Path('D:/A_paper_revision_RIE/complete_version_interactcadlatex_v8 Elsevier/Elsevier_Tamplate/els-cas-templates/revision_output/data_release/release_v1.0')
LEGACY=Path('D:/Hummingbird_Robot_Wing_Simulator_UDF_Fix')
def bind(p):
    p=Path(p);h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
    return {'path':str(p),'bytes':p.stat().st_size,'sha256':h.hexdigest()}
def main():
    inputs=HERE/'inputs';stage=HERE/'available_legacy';inputs.mkdir(exist_ok=False);stage.mkdir(exist_ok=False)
    rels=['case_definitions/s6_payloads/C1_baseline.json','uvlm_results/s6/C1_baseline.json','uvlm_results/s6/C1_baseline_frames.json','scripts/critical_case_uvlm_study.py','scripts/paper_simulation_presets.py']
    bindings=[]
    for rel in rels:
        src=RELEASE/rel;dst=inputs/src.name
        # Case request and result share a basename; retain separate explicit names.
        if rel.startswith('case_definitions/'):dst=inputs/'C1_baseline_request.json'
        shutil.copy2(src,dst);assert bind(src)['sha256']==bind(dst)['sha256']
        bindings.append({'role':rel,'original':bind(src),'copy':bind(dst)})
    service=LEGACY/'hummingbird_simulator/aero_service.py'
    shutil.copy2(service,stage/'aero_service_original.py')
    src=service.read_text(encoding='utf-8-sig');tree=ast.parse(src)
    names={'_make_membrane_bulge_airfoil','_membrane_bulge_height_ratio','_membrane_bulge_span_envelope','_membrane_bulge_label','_serialize_official_wing_grid','_transform_solver_vector'}
    selected=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in names]
    assert {n.name for n in selected}==names
    helper='from __future__ import annotations\nfrom typing import Any\nimport math\n\n'+'\n\n'.join(ast.get_source_segment(src,n) for n in selected)+'\n'
    (stage/'legacy_geometry_helpers.py').write_text(helper,encoding='utf-8')
    ptera_src=LEGACY/'PteraSoftware-main/PteraSoftware-main/pterasoftware'
    ptera_dst=stage/'pterasoftware'
    shutil.copytree(ptera_src,ptera_dst,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.nbc','*.nbi'))
    staged=[]
    for p in sorted(ptera_dst.rglob('*')):
        if p.is_file():
            original=ptera_src/p.relative_to(ptera_dst)
            ob=bind(original);cb=bind(p);assert ob['sha256']==cb['sha256']
            staged.append({'original':ob,'copy':cb})
    ref=json.loads((inputs/'C1_baseline_frames.json').read_text())
    request=json.loads((inputs/'C1_baseline_request.json').read_text())
    result=json.loads((inputs/'C1_baseline.json').read_text())
    assert len(ref)==81 and [x['step'] for x in ref]==list(range(81))
    assert all(abs(x['timeS']-.002*i)<1e-14 for i,x in enumerate(ref))
    assert result['forceFrame']=='legacy-ptera-wind' and result['flightCondition']['freestreamDirection']==[-1.,0.,0.]
    # Available OperatingPoint source proves wind->GP=diag(-1,1,-1) at alpha=beta=0.
    # Available viewer map WORLD=(cr/2-GPx,GPy,GPz) proves GP->WORLD=diag(-1,1,1).
    # Their composition maps archived polar wind force to WORLD=(Fwx,Fwy,-Fwz).
    out=HERE/'archived_C1_signed_forces_SI.csv'
    with out.open('w',newline='',encoding='utf-8')as f:
        w=csv.writer(f);w.writerow(['step','time_s','Fx_legacy_wind_N','Fy_legacy_wind_N','Fz_legacy_wind_N','Fx_common_WORLD_N','Fy_common_WORLD_N','Fz_common_WORLD_N','signed_pair_lift_N'])
        for i,row in enumerate(ref):
            force=list(map(float,row['forceW']));lift=float(row['signedLiftN'])
            assert abs(lift+force[2])<1e-13
            w.writerow([i,row['timeS'],*force,force[0],force[1],-force[2],lift])
    last=ref[60:81]
    mean=sum((b['timeS']-a['timeS'])*(a['signedLiftN']+b['signedLiftN'])/2 for a,b in zip(last,last[1:]))/.04
    assert abs(mean-result['finalMeanSignedLiftN'])<1e-14
    manifest={'schema':'controlled-old-C1-evidence-and-available-geometry-source-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'originalInputs':bindings,'availableLegacyService':{'original':bind(service),'copy':bind(stage/'aero_service_original.py')},'geometryHelperExtraction':{'copy':bind(stage/'legacy_geometry_helpers.py'),'functions':sorted(names),'method':'verbatim complete AST function source segments; only standard-library imports added'},'availableLegacyPteraFiles':staged,'archivedForceExport':bind(out),'archivedSignedFinalCycleMeanN':mean,'archivedCycleWindowS':[.12,.16],'originalMatchingFullGeometryRecovered':False,'exactHistoricalExecutedSourceRecovered':False,'excludedOtherBranch':{'path':str(RELEASE/'uvlm_results/baseline/article_baseline_payload.json'),'reason':'Different81-frame hybrid/reprojection branch; mean0.0030966052492583953N and force component max difference0.4572444664226559N; never substituted for prescribed C1 geometry.'},'commonFrame':{'legacyForceSourceFrame':'legacy-ptera-wind','availableOperatingPointAlphaBetaDeg':[0,0],'windToGP':[[-1,0,0],[0,1,0],[0,0,-1]],'GPToWorldPolar':[[-1,0,0],[0,1,0],[0,0,1]],'windToWorldPolar':[[1,0,0],[0,1,0],[0,0,-1]],'geometryWorldTranslationM':[request['metrics']['rootChordM']/2,0,0],'commonLift':'WORLD+Z','scope':'Coordinate convention reconstruction from archived label/flow and available source; not proof of exact historical executed code.'},'geometryProviderScope':'Available legacy Ptera constructors plus archived requested absolute tip24deg correction; no recovery claim for missing original S6 mesh','nativeOrCFDExecuted':False}
    mpath=CAMPAIGN/'source/legacy_manifest_v1.json';mpath.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'manifest':bind(mpath),'forceExport':bind(out),'archivedMeanN':mean,'sourceFiles':len(staged),'nativeExecuted':False}))
if __name__=='__main__':main()
