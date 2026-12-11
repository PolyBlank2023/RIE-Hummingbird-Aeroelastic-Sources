"""Engine-free complete-cycle FFTs for prospective fresh640 component evidence.

Same native-sample, unfiltered one-sided Parseval method as V1 isolation;
canonical shared helper additionally enforces finite/Parseval/band partition.
No numerical acceptance or causal conclusion is assigned by this module.
"""
from pathlib import Path
import hashlib
import math
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
CPL=HERE.parents[1]
SHARED_PATH=CPL/'family_ops_v1/analysis/analyze_closed_family.py'
SHARED_SHA='3efc2a1da10661e6de8d137e82587bd1353bb842878BDE08103bd64a4a0e543e'.lower()
if hashlib.sha256(SHARED_PATH.read_bytes()).hexdigest()!=SHARED_SHA:
    raise ValueError('Pinned canonical scalar/spectral source changed.')
sys.path.insert(0,str(SHARED_PATH.parent))
import analyze_closed_family as shared


def interval_band(f,p,nyquist,lo,hi,include_high):
    if nyquist<hi:return None
    mask=(f>=lo)&((f<=hi) if include_high else (f<hi))
    return float(np.sqrt(p[mask].sum()))


def analyze_cycles(values,samples_per_cycle,sample_rate,first_sample_offset_s=0.,writer=None,identity=None):
    """Require exactly12 complete native-cycle windows, without shifting samples.

    Aero starts at0 with its repeated final endpoint removed by the caller;
    structural windows start at the actual first quarter endpoint h_s. The
    latter constant phase offset is recorded, never corrected or fitted.
    """
    values=np.asarray(values,dtype=float)
    shared.require(type(samples_per_cycle) is int and samples_per_cycle>0
                   and len(values)==12*samples_per_cycle and np.isfinite(values).all(),
                   'Exactly twelve finite complete native-cycle sample windows required.')
    shared.require(math.isfinite(sample_rate) and sample_rate>0
                   and math.isclose(sample_rate/samples_per_cycle,25.,rel_tol=0,abs_tol=1e-12),
                   'Native sample rate/phase counts differ from the declared25Hz component.')
    shared.require(math.isfinite(first_sample_offset_s) and first_sample_offset_s>=0,
                   'Actual first native-sample phase offset must be recorded.')
    ledger=[]
    for cycle in range(1,13):
        v=values[(cycle-1)*samples_per_cycle:cycle*samples_per_cycle]
        f,c,p=shared.resolved_spectrum(v,sample_rate)
        bands=shared.spectral_bands(f,p,sample_rate/2)
        bands.update({'cycle':cycle,'sampledSignedMean':float(np.mean(v)),
                      'legacyV1Above500HzStrictRms':float(np.sqrt(p[f>500.].sum())),
                      'diagnostic4000to8000HzHalfOpenRms':interval_band(f,p,sample_rate/2,4000.,8000.,False),
                      'diagnostic4000to8000HzClosedRms':interval_band(f,p,sample_rate/2,4000.,8000.,True),
                      'diagnostic4000to8000BandFullyResolved':sample_rate/2>=8000.})
        ledger.append(bands)
        if writer is not None:
            shared.require(identity is not None,'FFT row identity is required.')
            writer.writerows([*identity,cycle,samples_per_cycle,first_sample_offset_s,float(fi),
                              float(ci.real),float(ci.imag),float(pi),sample_rate/2]
                             for fi,ci,pi in zip(f,c,p))
    keys=['fullResolvedRms','above500HzInclusiveRms','legacyV1Above500HzStrictRms','legacy3000to3500HzHalfOpenRms',
          'diagnostic3000to3500HzClosedRms','diagnostic4000to8000HzHalfOpenRms','diagnostic4000to8000HzClosedRms']
    growth={key:shared._growth(ledger[2][key],ledger[11][key]) for key in keys}
    return {'nativeSamplesPerCycle':samples_per_cycle,'sampleRateHz':sample_rate,'nyquistHz':sample_rate/2,
            'firstSampleOffsetS':first_sample_offset_s,'cycleBands':ledger,'cycle3To12DescriptiveGrowth':growth,
            'newAcceptanceThresholdAdded':False,'nativeFSIStabilityEstablished':False}
