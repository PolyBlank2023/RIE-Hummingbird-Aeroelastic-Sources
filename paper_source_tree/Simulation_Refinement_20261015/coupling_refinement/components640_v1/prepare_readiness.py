"""Record source/mock readiness only; never imports or launches native solvers."""
from pathlib import Path
import common


def main():
    output=common.ROOT/'source_readiness.json'
    if output.exists():
        raise ValueError('Readiness is append-only; preserve any earlier version before a source change')
    copied=common.load(common.ROOT/'source_copy_manifest.json')
    deltas=[]
    for row in copied['sourceFiles']:
        if common.sha(row['sourcePath'])!=row['sourceSha256']:
            raise ValueError('Preserved V1 source changed: '+row['sourcePath'])
        target=common.ROOT/row['relativePath'];current=common.sha(target)
        deltas.append({**row,'currentCopySha256':current,'copyChangedProspectively':current!=row['initialCopySha256']})
    for name in ('guard_utils.py','guarded_session.py','guarded_worker.py'):
        row=next(r for r in deltas if r['relativePath']=='structure_component/'+name)
        if row['copyChangedProspectively']:
            raise ValueError('Native worker/session/guard source must remain an exact V1 copy')
    common.write(common.ROOT/'source_delta.json',dict(schema='components640-source-delta-v1',
        createdUtc=common.utc(),nativeLaunched=False,originalV1SourcesUnchanged=True,files=deltas,
        prospectiveChanges=['Host640 horizon and canonical integer-quarter clocks',
            'Actual generalized Q0 and adjacent endpoint four-quarter ramp matching V3; replaces V1 held-load isolation',
            'Cheap actual signed tip-Z/velocity/acceleration telemetry; native state unchanged',
            'Host-only finite operational wall guards, short unique path labels and fresh ownership',
            'Closed-family prerequisite and read-only exact runtime binding; no automatic failure retry']))
    plan=common.load(common.ROOT/'dry_plan_prospective_10800s.json')
    bindings=common.source_bindings()
    if plan['nativeLaunched'] is not False or plan['sourceBindings']!=bindings:
        raise ValueError('Regenerate source-only dry plan after the final source edits')
    common.verify_bindings(bindings)
    prerequisite=common.closed_family_prerequisite(common.EXPECTED_FAMILY)
    maximum=max(len(str(p.resolve())) for q in ('aero','structure') for p in common.generated_paths(common.fresh_layout('a'*32,'b'*32,'c'*32)[q]))
    common.write(output,dict(schema='components640-source-mock-readiness-v1',createdUtc=common.utc(),
        nativeLaunched=False,nativeResultClaimed=False,sourceMockOnly=True,sourceBindings=bindings,
        sourceCopyManifest=dict(path=str(common.ROOT/'source_copy_manifest.json'),sha256=common.sha(common.ROOT/'source_copy_manifest.json')),
        sourceDelta=dict(path=str(common.ROOT/'source_delta.json'),sha256=common.sha(common.ROOT/'source_delta.json')),
        closedFamilyPrerequisite=prerequisite,
        checks=[dict(name='640 source/geometry and frozen donor closure',actualExitCode=0,toolChunk='39bf34',assertionGroups=6),
                dict(name='host/config/ramp/actual-V3-request/closure/path contract',actualExitCode=0,toolChunk='3becda',testsPassed=9),
                dict(name='unchanged copied guard utility tests',actualExitCode=0,toolChunk='3b9326',testsPassed=10,testsSkipped=1,skipReason='Linux native fd capture is not exercised on Windows source-only tests')],
        maximumGeneratedWindowsPathCharacters=maximum,maximumAllowedWindowsPathCharacters=240,
        resolvedHorizon=dict(stepsPerCycle=640,cycles=12,aeroIntervals=7680,aeroFrames=7681,
            pairedStructuralQuarterAdvances=30720,aeroDtS=.0000625,structuralDtS=.000015625,
            aeroSampleRateHz=16000,aeroNyquistHz=8000,structuralSampleRateHz=64000,structuralNyquistHz=32000),
        originalConfigurationWallBudgetS=3600,wallBudgetsProspectiveOnly=True,
        numericalOrPhysicalParametersChanged=False,
        limitations=['This is source/mock readiness, not a new native result',
            'Fresh zero-feedback aero drives the fresh structural replay; it is not the old coupled load history',
            'Component outcomes alone cannot uniquely attribute the coupled high-frequency response',
            'Effective beam/native convergence/physical PI-CFRP and viscous CFD qualifications remain absent']))
    print(str(output))


if __name__=='__main__':main()
