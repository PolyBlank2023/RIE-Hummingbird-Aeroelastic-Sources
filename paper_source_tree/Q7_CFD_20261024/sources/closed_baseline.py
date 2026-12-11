"""Admit a closed finite baseline to same-horizon diagnostics only.

The original convergence criterion is recomputed; a residual miss remains a miss.
This does not admit a longer cycle or establish CFD qualification.
"""
from pathlib import Path
import json,math
import runner as r

def validate(end_binding,owner_binding):
    r.verify(end_binding);r.verify(owner_binding)
    end=r.read(end_binding['path']);owner=r.read(owner_binding['path'])
    assert end['source']==r.bind(r.__file__)
    assert end['requestedSteps']==100 and end['completedSteps']==100 and end['actualEndS']==.01 and end['maxInnerIterations']==600
    assert end['CFDQualified'] is False and end['physicalAccuracyQualified'] is False and end['settledPeriodicityQualified'] is False
    assert owner['normalNativeClosurePassed'] is True and owner['actualLauncherExitCode']==0 and owner['actualRetainedPopenWaitReturned'] is True
    assert owner['ownershipReleased'] is True and owner['allFreshHostSolversConfirmedAbsent'] is True
    assert Path(end_binding['path']).parent==Path(owner['output']).resolve()
    r.verify(end['history']);rows=[json.loads(x) for x in Path(end['history']['path']).read_text(encoding='utf-8').splitlines()]
    assert len(rows)==101 and rows[0]['step']==0 and rows[0]['timeS']==0
    strict=0
    for step,row in enumerate(rows):
        assert row['step']==step and abs(row['timeS']-step*.0001)<=1e-12
        for kind in ['forces','moments']:
            assert set(row['signedLoads'][kind])=={'left','right','pair'}
            for wing in row['signedLoads'][kind].values():
                assert len(wing)==3 and all(len(part)==3 for part in wing)
                assert all(math.isfinite(value) for part in wing for value in part)
        if not step:continue
        assert row['minimumVolumeM3']>0 and row['minimumQuality']>=.01
        a=row['actualResidual'];last=a['lastResidualRow']
        assert a['timeStep']==step and abs(a['flowTimeS']-step*.0001)<=1e-12 and a['lastResidualsFinite'] is True
        vals=last['residuals'];assert len(vals)==4 and all(math.isfinite(v) and v>=0 for v in vals.values())
        marker=any(m['globalIteration']==last['globalIteration'] for m in a['actualConvergedMarkers'])
        passed=all(v<=1e-5 for v in vals.values()) and marker
        assert row['strictResidualAndMarkerPassed']==passed and a['strictResidualAndExplicitMarkerPassed']==passed
        strict+=passed
    assert end['strictPassedSteps']==strict
    return dict(actualCompletedSteps=100,strictPassedSteps=strict,allFinite=True,normalOwnerExit=0,
        baselineShortResidualScreenPassed=(strict==100),CFDQualified=False,diagnosticWindowS=[0,.01],longerHorizonAdmitted=False,
        interpretation='Same-horizon mesh/model diagnostic admission only. Original 1e-5+final-marker failures are preserved; no physical or independence claim.')
