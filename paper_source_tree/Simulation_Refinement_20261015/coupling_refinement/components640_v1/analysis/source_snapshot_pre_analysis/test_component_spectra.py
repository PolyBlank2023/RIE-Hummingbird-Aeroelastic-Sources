"""Independent analytical FFT/count tests; no native recording or engine."""
from pathlib import Path
import sys
import unittest
import numpy as np
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import component_spectra as spectral
import analyze_new_components as reader


class ComponentSpectrumTests(unittest.TestCase):
    def test_aero640_resolves_4to8k_and_nyquist_once_with_signed_phase(self):
        n=np.arange(640)
        #4k cosine;6k negative sine;8k Nyquist: three independent exact bins.
        values=.2*np.cos(2*np.pi*160*n/640)-.6*np.sin(2*np.pi*240*n/640)+.1*(-1.)**n
        r=spectral.analyze_cycles(np.tile(values,12),640,16000.)
        band=r['cycleBands'][0]
        self.assertEqual(r['nyquistHz'],8000.)
        self.assertAlmostEqual(band['diagnostic4000to8000HzHalfOpenRms'],np.sqrt((.2**2+.6**2)/2),places=13)
        self.assertAlmostEqual(band['diagnostic4000to8000HzClosedRms'],np.sqrt((.2**2+.6**2)/2+.1**2),places=13)
        self.assertAlmostEqual(sum(x['rms']**2 for x in band['disjoint500HzBands']),(.2**2+.6**2)/2+.1**2,places=13)
        f,c,p=spectral.shared.resolved_spectrum(values,16000.)
        self.assertAlmostEqual(c[240].imag,.3,places=13)
        self.assertAlmostEqual(p[-1],.1**2,places=13)

    def test_structural_quarter_clock_preserves_signed_tip_signal_and_full32k(self):
        n=np.arange(1,2561)
        values=-2e-5+3e-6*np.sin(2*np.pi*240*n/2560)
        r=spectral.analyze_cycles(np.tile(values,12),2560,64000.,1/64000.)
        self.assertEqual(r['firstSampleOffsetS'],1/64000.)
        self.assertEqual(r['nyquistHz'],32000.)
        self.assertAlmostEqual(r['cycleBands'][0]['sampledSignedMean'],-2e-5,places=15)
        self.assertAlmostEqual(r['cycleBands'][0]['diagnostic4000to8000HzClosedRms'],3e-6/np.sqrt(2),places=15)
        self.assertAlmostEqual(r['cycle3To12DescriptiveGrowth']['diagnostic4000to8000HzClosedRms']['cycle12OverCycle3'],1.)
        self.assertIsNone(r['cycle3To12DescriptiveGrowth']['diagnostic4000to8000HzClosedRms']['acceptanceThreshold'])

    def test_partial_extra_repeated_endpoint_and_wrong_rate_rejected(self):
        for samples,rate in [(np.zeros(7679),16000.),(np.zeros(7681),16000.),(np.zeros(7680),8000.)]:
            with self.assertRaises(ValueError):spectral.analyze_cycles(samples,640,rate)
        self.assertFalse(any(n=='pterasoftware' or n.startswith('pterasoftware.')
                             or n=='sharpy' or n.startswith('sharpy.') for n in sys.modules))

    def test_new_overall_retained_exit_and_ownership_are_required_before_assessment(self):
        r={'schema':reader.ROOT_SCHEMA,'status':'completed','actualDriverExitCode':0,
           'ownershipReleased':True,'nativeLaunched':True,'endedUtc':'ANALYTICAL_TEST_ONLY','failure':None}
        reader.closed_driver_metadata(r,{'exit_code':0})
        for key,value in [('schema','coupling-components-sequence-v1'),('status','running'),
                          ('actualDriverExitCode',1),('ownershipReleased',False),('failure',{}),('endedUtc',None)]:
            changed=dict(r);changed[key]=value
            with self.assertRaises(ValueError):reader.closed_driver_metadata(changed,{'exit_code':0})
        for terminal in [{'exit_code':1},{'exit_code':0,'session_id':1234}]:
            with self.assertRaises(ValueError):reader.closed_driver_metadata(r,terminal)

    def test_replay_metadata_rejects_old_heldload_and_zero_initial_replacement(self):
        m={'schema':'prescribed-native-aero-structural-drive640-v1','requestedIntervals':7680,
           'stepsPerCycle':640,'structuralSubsteps':4,'frequencyHz':25,'intervalDtS':1/16000,
           'initialLoadSourceNativeStep':0,'endpointLoadPolicy':reader.ENDPOINT_POLICY,
           'initialLoadConvention':reader.INITIAL_CONVENTION}
        r={'endpointLoadPolicy':reader.ENDPOINT_POLICY,'initialLoadConvention':reader.INITIAL_CONVENTION}
        reader.validate_interpolation_metadata(m,r,r)
        for key,value in [('endpointLoadPolicy','V1 held loads'),('initialLoadConvention','zero-load replacement'),
                          ('initialLoadSourceNativeStep',1),('schema','prescribed-native-aero-structural-drive-v1'),
                          ('stepsPerCycle',320)]:
            x=dict(m);x[key]=value
            with self.assertRaises(ValueError):reader.validate_interpolation_metadata(x,r,r)


if __name__=='__main__':unittest.main(verbosity=2)
