"""Independent closed640 phase arithmetic; derived NPZ/CSVs and static source only."""
from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,json,math
import numpy as np

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parents[1]/'analysis_independent/spectral_review20261017/closed640_native_motion'
FS,N=16000.,640

def bind(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        while chunk:=stream.read(1024*1024):h.update(chunk)
    return {'path':str(path),'sha256':h.hexdigest(),'bytes':path.stat().st_size}

def angle(z):return float(np.degrees(np.angle(z)))
def coefficient(x,k):
    # Independent direct forwardDFT: negative exponential, no conjugation.
    return np.sum(x*np.exp(-2j*np.pi*k*np.arange(N)/N))/N
def pair(z):return {'real':float(z.real),'imag':float(z.imag)}
def circular_difference(a,b):return angle(np.exp(1j*np.radians(a-b)))

def main():
    output=HERE/'verification.json'
    if output.exists():raise ValueError('Append-only independent review output already exists.')
    receipt=json.loads((SOURCE/'extraction_receipt.json').read_text())
    binding=bind(SOURCE/'actual_native_endpoint_arrays.npz')
    assert binding==receipt['outputs']['actual_native_endpoint_arrays.npz']
    expected={}
    with (SOURCE/'analysis_offline/same_node_force_displacement_phase.csv').open(newline='',encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            if int(row['node'])==20:expected[(row['side'],int(row['cycle']),float(row['frequencyHz']))]=row
    results=[];clock={}
    with np.load(SOURCE/'actual_native_endpoint_arrays.npz',allow_pickle=False) as z:
        times=z['timestamps_s'];steps=z['native_endpoint_step'];quarters=z['native_quarter_steps']
        assert np.array_equal(steps,np.arange(7681))
        assert np.array_equal(quarters,np.tile(4*steps[:,None],(1,2)))
        clock={'nativeFrames':len(times),'firstTimeS':float(times[0]),'lastTimeS':float(times[-1]),
               'maximumTimeMinusCanonicalS':float(np.max(np.abs(times-np.arange(7681)/FS))),
               'nativeQuarterStepsEqualFourTimesEndpointIndex':True}
        for side in ('left','right'):
            raw=z[side+'_nodesAM'];reference=z[side+'_referenceNodesAM']
            displacement=raw[:,:,2]-reference[:,:,2]
            assert np.array_equal(displacement,z[side+'_derived_beamZ_m'])
            assert np.array_equal(reference,np.repeat(reference[:1],7681,axis=0))
            tip=displacement[:,-1]
            velocity=z[side+'_velocityAMps'][:,-1,2]
            causal=np.full(len(tip),np.nan)
            causal[2:]=(3*tip[2:]-4*tip[1:-1]+tip[:-2])*FS/2
            for cycle in (3,12):
                sl=slice((cycle-1)*N,cycle*N)
                zp,vp,dp=tip[sl],velocity[sl],causal[sl]
                periodic=(3*zp-4*np.roll(zp,1)+np.roll(zp,2))*FS/2
                for f in (7675.,7700.,7725.):
                    k=int(f/25);theta=2*np.pi*f/FS
                    symbol=(3-4*np.exp(-1j*theta)+np.exp(-2j*theta))*FS/2
                    cz,cv,cd=coefficient(zp,k),coefficient(vp,k),coefficient(dp,k)
                    cp=coefficient(periodic,k)
                    row=expected[(side,cycle,f)]
                    zfft=np.fft.rfft(zp)[k]/N;vfft=np.fft.rfft(vp)[k]/N;dfft=np.fft.rfft(dp)[k]/N
                    results.append({'side':side,'cycle':cycle,'node':20,'frequencyHz':f,
                        'windowStartIndex':sl.start,'windowEndIndexExclusive':sl.stop,
                        'firstSampleTimeS':float(times[sl.start]),'lastSampleTimeS':float(times[sl.stop-1]),
                        'zCoefficientM':pair(cz),'nativeVelocityCoefficientMps':pair(cv),
                        'directCausalBDF2CoefficientMps':pair(cd),'periodicBDF2CoefficientMps':pair(cp),
                        'nativeVelocityOverZ_per_s':pair(cv/cz),
                        'nativeVelocityOverDirectCausalBDF2Z':pair(cv/cd),
                        'nativeVelocityMinusZPhaseDeg':angle(cv/cz),
                        'nativeVelocityMinusDirectCausalBDF2ZPhaseDeg':angle(cv/cd),
                        'sourceCSVVelocityMinusZPhaseDeg':float(row['nativeVelocity_phase_minus_beamZ_deg']),
                        'sourceCSVVelocityMinusBDF2PhaseDeg':float(row['nativeVelocity_phase_minus_BDF2beamZ_deg']),
                        'independentPhaseMinusCSV_Z_Deg':circular_difference(angle(cv/cz),float(row['nativeVelocity_phase_minus_beamZ_deg'])),
                        'independentPhaseMinusCSV_BDF2_Deg':circular_difference(angle(cv/cd),float(row['nativeVelocity_phase_minus_BDF2beamZ_deg'])),
                        'numpyRFFTMinusDirectDFTAbs':{'Z':float(abs(zfft-cz)),'V':float(abs(vfft-cv)),'BDF2Z':float(abs(dfft-cd))},
                        'positiveFrequencyBDF2Symbol_per_s':pair(symbol),'positiveFrequencyBDF2SymbolPhaseDeg':angle(symbol),
                        'BDF2GainRelativeToContinuousDerivative':float(abs(symbol)/(2*np.pi*f)),
                        'BDF2RelativePhaseErrorToPositiveDerivativeDeg':angle(symbol/(2j*np.pi*f)),
                        'directCausalBDF2MinusZPhaseDeg':angle(cd/cz),
                        'periodicBDF2MinusZPhaseDeg':angle(cp/cz),
                        'periodicBDF2CoefficientMinusSymbolZAbs':float(abs(cp-symbol*cz)),
                        'actualPriorCycleBoundaryCorrectionCoefficientMps':pair(cd-cp),
                        'causalMinusPeriodicBDF2PhaseDeg':angle(cd/cp),
                        'reportedComplexCoefficientDifferenceAbs':{
                            'Z':float(abs(cz-complex(float(row['beamZ_fft_real_m']),float(row['beamZ_fft_imag_m'])))),
                            'V':float(abs(cv-complex(float(row['nativeVelocity_fft_real_mps']),float(row['nativeVelocity_fft_imag_mps']))))}})
    symbols=[]
    for f in (25.,7675.,7700.,7725.):
        theta=2*np.pi*f/FS
        fd1=(1-np.exp(-1j*theta))*FS
        bd=(3-4*np.exp(-1j*theta)+np.exp(-2j*theta))*FS/2
        symbols.append({'frequencyHz':f,'FD1GainRelativeToContinuous':float(abs(fd1)/(2*np.pi*f)),
                        'FD1PhaseDeg':angle(fd1),'FD1RelativePhaseErrorDeg':angle(fd1/(2j*np.pi*f)),
                        'BDF2GainRelativeToContinuous':float(abs(bd)/(2*np.pi*f)),
                        'BDF2PhaseDeg':angle(bd),'BDF2RelativePhaseErrorDeg':angle(bd/(2j*np.pi*f))})
    report={'schema':'independent-derived-closed640-complex-phase-check-1','createdUtc':datetime.now(timezone.utc).isoformat(),
            'source':bind(Path(__file__)),'inputNPZ':binding,'extractionReceipt':bind(SOURCE/'extraction_receipt.json'),
            'comparisonCSV':bind(SOURCE/'analysis_offline/same_node_force_displacement_phase.csv'),
            'clock':clock,'fourierConvention':'Forward coefficient=sum x[n]*exp(-i2*pi*k*n/N)/N. Positive-frequency continuous derivative is+iomega. Phase is arg(V/Z), not reversed/conjugated.',
            'tipDefinition':'Node20 materialA Z: nodesAM[:,20,2]-referenceNodesAM[:,20,2]; reference constant. Velocity is actual velocityAMps[:,20,2], not packed dqdt.',
            'results':results,'pureStencilSymbols':symbols,
            'rawArchiveReads':0,'activeComponentHistoryReads':0,'nativeEnginesImportedOrLaunched':False,
            'identifiedAliasOrMode':False,'nativeKinematicInconsistencyEstablished':False,
            'limitation':'Finite-window causal BDF2 uses actual two preceding endpoints, whereas symbol multiplication implies periodic continuation. Native nodal material-A velocity is distinct from WORLD convective velocity and packed-coordinate derivatives.'}
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(output),'cycle12_7700':[r for r in results if r['cycle']==12 and r['frequencyHz']==7700.],
                      'maxPhaseDifferenceDeg':max(abs(r[k]) for r in results for k in ['independentPhaseMinusCSV_Z_Deg','independentPhaseMinusCSV_BDF2_Deg']),
                      'symbols':symbols},indent=2))

if __name__=='__main__':main()
