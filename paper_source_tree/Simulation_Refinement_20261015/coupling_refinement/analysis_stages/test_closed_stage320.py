"""Only changed320-step schema/Nyquist analytical tests; no native data reads."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
import numpy as np

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import analyze_closed_stage320 as stage


class Closed320StageTests(unittest.TestCase):
    def test_exact_closed320_counts_and_clock_reject_other_resolution_or_prefix(self):
        # In-memory metadata only, never a manufactured recording/receipt.
        m={'schema':stage.CASE_SCHEMA,'status':'completed','failure':None,'endedUtc':'ANALYTICAL_TEST_ONLY',
           'explicitLimitedPrefix':False,
           'resolvedConfig':{'steps_per_cycle':320,'cycle_count':12,'num_intervals':3840,'num_frames':3841},
           'metrics':{'acceptedPhysicalIntervals':3840,'acceptedRecordedFrames':3841,
                      'completeRequestedExecutedHorizon':True,'completeFullResearchHorizon':True},
           'workerOwnership':{'nativeClosed':True,'actualDockerClientExitCode':0,
                              'ownedContainerFinalCheck':{'confirmedAbsent':True}}}
        stage.validate_stage_metadata(m)
        self.assertEqual((3841-1)/(320*25),.48)
        for section,key,value in [('resolvedConfig','steps_per_cycle',160),('resolvedConfig','steps_per_cycle',640),
                                  ('resolvedConfig','num_intervals',1920),('resolvedConfig','num_frames',1921),
                                  ('metrics','acceptedPhysicalIntervals',3839),('metrics','acceptedRecordedFrames',3840),
                                  ('workerOwnership','nativeClosed',False),('workerOwnership','actualDockerClientExitCode',None)]:
            x=deepcopy(m);x[section][key]=value
            with self.assertRaises(ValueError):stage.validate_stage_metadata(x)

    def test_native320_nyquist4000_resolves_halfopen_and_inclusive3500_distinctly(self):
        n=np.arange(320)
        #3250Hz negative sine;3500Hz cosine;4000Hz Nyquist alternating sequence.
        samples=-.7*np.sin(2*np.pi*130*n/320)+.2*np.cos(2*np.pi*140*n/320)+.1*(-1.)**n
        f,c,p=stage.shared.resolved_spectrum(samples,8000.)
        bands=stage.shared.spectral_bands(f,p,4000.)
        self.assertEqual(f[-1],4000.)
        self.assertAlmostEqual(c[130].imag,.35,places=14)
        self.assertAlmostEqual(c[140].real,.1,places=14)
        self.assertAlmostEqual(p[-1],.1**2,places=14)
        self.assertAlmostEqual(sum(x['rms']**2 for x in bands['disjoint500HzBands']),(.7**2+.2**2)/2+.1**2,places=14)
        self.assertAlmostEqual(bands['legacy3000to3500HzHalfOpenRms'],.7/np.sqrt(2),places=14)
        self.assertAlmostEqual(bands['diagnostic3000to3500HzClosedRms'],np.sqrt((.7**2+.2**2)/2),places=14)
        self.assertTrue(bands['legacy3000to3500BandFullyResolved'])
        self.assertEqual(bands['disjoint500HzBands'][-1]['highHz'],4000.)
        self.assertTrue(bands['disjoint500HzBands'][-1]['highInclusive'])
        self.assertEqual(len(bands['disjoint500HzBands']),8)
        self.assertFalse(any(x=='pterasoftware' or x.startswith('pterasoftware.')
                             or x=='sharpy' or x.startswith('sharpy.') for x in sys.modules))


if __name__=='__main__':unittest.main(verbosity=2)
