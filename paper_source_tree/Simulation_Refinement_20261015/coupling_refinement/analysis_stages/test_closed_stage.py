"""In-memory schema and analytical formula tests; no native result files."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
import numpy as np

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze_closed_stage as stage


class ClosedStageTests(unittest.TestCase):
    def test_header_rejects_unclosed_partial_failed_or_other_resolution(self):
        # In-memory metadata inputs only; no native recording/receipt is created.
        m={'schema':stage.CASE_SCHEMA,'status':'completed','failure':None,'endedUtc':'ANALYTICAL_TEST_ONLY',
           'explicitLimitedPrefix':False,
           'resolvedConfig':{'steps_per_cycle':160,'cycle_count':12,'num_intervals':1920,'num_frames':1921},
           'metrics':{'acceptedPhysicalIntervals':1920,'acceptedRecordedFrames':1921,
                      'completeRequestedExecutedHorizon':True,'completeFullResearchHorizon':True},
           'workerOwnership':{'nativeClosed':True,'actualDockerClientExitCode':0,
                              'ownedContainerFinalCheck':{'confirmedAbsent':True}}}
        stage.validate_stage_metadata(m)
        for key,value in [('status','running'),('failure',{'type':'TimeoutError'}),('endedUtc',None),('explicitLimitedPrefix',True)]:
            x=deepcopy(m); x[key]=value
            with self.assertRaises(ValueError):stage.validate_stage_metadata(x)
        for section,key,value in [('resolvedConfig','steps_per_cycle',320),('metrics','acceptedPhysicalIntervals',1919),
                                  ('workerOwnership','nativeClosed',False),('workerOwnership','actualDockerClientExitCode',None)]:
            x=deepcopy(m); x[section][key]=value
            with self.assertRaises(ValueError):stage.validate_stage_metadata(x)

    def test_actual160_nyquist_has_unresolved_old_band_and_exact_power_partition(self):
        samples=-.7*np.sin(2*np.pi*40*np.arange(160)/160)
        f,c,p=stage.shared.resolved_spectrum(samples,4000.)
        bands=stage.shared.spectral_bands(f,p,2000.)
        self.assertEqual(f[-1],2000.)
        self.assertAlmostEqual(c[40].imag,.35,places=14)
        self.assertAlmostEqual(sum(x['rms']**2 for x in bands['disjoint500HzBands']),.7**2/2,places=14)
        self.assertAlmostEqual(bands['above500HzInclusiveRms'],.7/np.sqrt(2),places=14)
        self.assertIsNone(bands['legacy3000to3500HzHalfOpenRms'])
        self.assertIsNone(bands['diagnostic3000to3500HzClosedRms'])
        self.assertFalse(bands['legacy3000to3500BandFullyResolved'])

    def test_signed_piecewise_linear_cycle_means_do_not_abs_or_shift(self):
        stats=stage.shared.statistics()
        times=np.arange(1921)/(160*25)
        signed=np.array([-.1,.2,-.3,-.04,.05,-.06])
        wrenches={group:np.tile(factor*signed,(1921,1)) for group,factor in [('total',1.),('left',.4),('right',.6)]}
        summary=stage.shared.summarize_signed_history(times,wrenches,25.,stats,stats.criteria_from(stage.shared.CRITERIA_PATH))
        self.assertEqual(summary['completeCycles'],12)
        for j,name in enumerate(stage.AXES):
            self.assertAlmostEqual(summary['finalThreeCycleSignedMeans']['total'][name],signed[j],places=14)
        self.assertEqual(summary['phase'][0],0.)
        self.assertEqual(summary['phase'][-1],1.)
        self.assertFalse(any(x=='pterasoftware' or x.startswith('pterasoftware.')
                             or x=='sharpy' or x.startswith('sharpy.') for x in sys.modules))


if __name__=='__main__':unittest.main(verbosity=2)
