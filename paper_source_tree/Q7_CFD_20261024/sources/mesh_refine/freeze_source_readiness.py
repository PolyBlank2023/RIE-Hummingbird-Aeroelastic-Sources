"""Run pure guard fixtures and freeze source readiness. Never starts an engine."""
from pathlib import Path
from datetime import datetime,timezone
import ast,json,subprocess,sys
from refined_geometry import HERE,BASE,COARSE,PACKET,binding,verify_sources

def main():
    if (HERE/'SOURCE_READY.json').exists():raise FileExistsError('Preserve frozen readiness; review changes explicitly')
    local=sorted(HERE.glob('*.py'))
    for p in local:ast.parse(p.read_text(encoding='utf8'))
    command=[sys.executable,'-B','-m','unittest','-v','test_refined_mesh','test_refined_fluid_guards']
    proc=subprocess.run(command,cwd=HERE,capture_output=True,text=True)
    receipt=HERE/'source_fixture_test_receipt.json'
    report=dict(schema='q7-refined-material-source-fixture-tests-v1',createdUtc=datetime.now(timezone.utc).isoformat(),
        command=command,actualExitCode=proc.returncode,
        stdout=proc.stdout,stderr=proc.stderr,fixtureOnly=True,engineLaunched=False,CFDResultProduced=False)
    with receipt.open('x',encoding='utf8') as f:json.dump(report,f,indent=2);f.write('\n')
    if proc.returncode:raise RuntimeError('Actual source fixture test command failed')
    root=BASE/'Reviewer_Remaining_Evidence_20261018'
    external=[
        HERE.parents[1]/'sources/runner.py',
        HERE.parents[1]/'sources/refined_fluid_runner.py',
        HERE.parents[1]/'sources/wall_fields.py',
        root/'current_baffle_volume_candidate_20261018T002627Z_f8fc45/current_baffle_builder.py',
        root/'current_volume_default_all_raw_v4_20261018T223300Z_53e714/default_all_api_adapter.py',
        root/'current_volume_default_all_raw_v4_20261018T223300Z_53e714/observed_communicator.py',
        root/'current_volume_scope_v1_20261018/scope_api_adapter.py',
        root/'current_volume_binary_v1_20261018/binary_api_adapter.py',
        root/'current_import_transport_v1_20261018/capture_import.py',
        root/'baffle_registration_candidate_20261018T003000Z/check_baffle_eligibility.py',
        root/'baffle_registration_candidate_20261018T003000Z/capture_baffle_membership_candidate.c']
    old=BASE/'CFD_UVLM_Discrepancy_20261020'
    external += [old/'fluent_parallel16_source_20261020T014336Z'/name for name in
        ('prepare_parallel16_routes.py','capture_parallel16.c','recorded_surface_baffle_motion_parallel16_v1.c','recorded_surface_table.h')]
    profile=BASE/'Computational_Completion_20261024T030356Z_8e8107/fluent/pilot100_profile.json'
    p=json.loads(profile.read_text());external += [profile,PACKET/'recorded_surface_table.h']
    external += [Path(b['path']) for b in p['unchangedSourceDependencies'].values()]
    external += [old/'fluent16_runtime_source_20261020T015053Z_fee4f4/closed_predecessors.py',
                 BASE/'Fluent_Continuation_20261019T165849Z_a2529a/console_20261019T175321Z_fb4f5b46/0020_actual_parallel4_dynamic_motion_setup.json']
    external=sorted(set(x.resolve() for x in external))
    data=dict(schema='q7-refined-material-mesh-source-readiness-v2',createdUtc=datetime.now(timezone.utc).isoformat(),
        sourceFixtureChecksPassed=True,fixtureTestReceipt=binding(receipt),engineLaunched=False,
        sourceBindings=[binding(p) for p in local],externalSourceBindings=[binding(p) for p in external],
        recordedSourceBindings=verify_sources(),geometryBindings=[binding(HERE/n) for n in
            ('current_boundaries_GEOMETRY_ONLY.inp','material_reference.json','candidate_input.json')],
        actualExecutedScope='Offline geometry preparation from actual unchanged recorded arrays; pure guard/partition fixtures only.',
        nextRequired='Independent source review bound to these bytes; fresh root diagnostic admission after finite100-step baseline normal closure; actual Prime mesh; actual serial+16rank capture/physics/initialization/preview/trueT0 restoration/newroutes; separately admitted100-step fluid diagnostic.',
        retainedBaselineResidualMissesAllowedOnlyForBoundedDiagnostics=True,residualThresholdUnchanged=1e-5,fullCycleAdmitted=False,
        priorUnlaunchedSourceReadiness=binding(HERE/'source_snapshot_v1_489ab966/SOURCE_READY.json'),
        freshFluentIdsAvailable=False,meshExecuted=False,flowExecuted=False,CFDAllowed=False,
        minimumOrthogonalQuality=.01,positionToleranceM=1e-12,wallNormalOffsetLimitM=1e-10,
        sourcePanelResolution=[20,8],CFDSurfaceResolution=[40,16],physicalWingTriangles=2560,
        modelChanged=False,triangularSurfaceDiscretizationChanged=True,prismLayers=0,combinedSurfaceAndLocalVolumeRefinement=True,isolatedWallNormalControl=False,
        sourceOnlyReadyForIndependentReview=True)
    with (HERE/'SOURCE_READY.json').open('x',encoding='utf8') as f:json.dump(data,f,indent=2);f.write('\n')
    print(json.dumps(dict(readiness=binding(HERE/'SOURCE_READY.json'),tests=binding(receipt),actualTestExitCode=0,engineLaunched=False)))

if __name__=='__main__':main()
