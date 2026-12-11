"""Independent compact-only review of actual closed fresh640 component evidence."""
from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,json
import numpy as np

HERE=Path(__file__).resolve().parent
CPL=HERE.parents[1]
SUITE=CPL/'components640_v1/runs/s_e311cb4dec62484b'
ANALYSIS=SUITE/'analysis640'
COUPLED=CPL/'analysis_independent/spectral_review20261017/closed640_native_motion'
AXES=('Fx_N','Fy_N','Fz_N','Mx_Nm','My_Nm','Mz_Nm')
TIP=('tip_displacement_z_m','tip_velocity_z_mps','tip_acceleration_z_mps2')

def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def bind(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        while chunk:=stream.read(1024*1024):h.update(chunk)
    return {'path':str(path),'sha256':h.hexdigest(),'bytes':path.stat().st_size}
def verify(binding):assert bind(Path(binding['path']))==binding,binding['path']
def write(path,data):
    with path.open('x',encoding='utf-8') as stream:json.dump(data,stream,indent=2,allow_nan=False);stream.write('\n')
def save_csv(path,rows):
    with path.open('x',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def ratio(a,b):return float(a/b) if b else None
def coeff(z):return {'real':float(z.real),'imag':float(z.imag),'magnitude':float(abs(z)),'phaseDeg':float(np.degrees(np.angle(z)))}
def cycle_spectrum(values,cycle,n,fs):
    v=values[(cycle-1)*n:cycle*n];assert len(v)==n
    c=np.fft.rfft(v)/n;f=np.fft.rfftfreq(n,1/fs)
    w=np.full(len(c),2.);w[[0,-1]]=1.;p=w*abs(c)**2
    assert np.isclose(p.sum(),np.mean(v*v),rtol=1e-12,atol=1e-24)
    return f,c,p
def band(f,p,lo,hi):return float(np.sqrt(p[(f>=lo)&(f<=hi)].sum()))
def peak(f,p,lo):
    selected=np.flatnonzero(f>=lo);k=int(selected[np.argmax(p[selected])])
    return {'frequencyHz':float(f[k]),'binRms':float(np.sqrt(p[k]))}
def load_npz(path):
    with np.load(path,allow_pickle=False) as z:
        h=z['header'].tolist();a=z['all_columns']
    assert np.isfinite(a).all()
    return {key:a[:,i] for i,key in enumerate(h)}

def main():
    assert not (HERE/'review.json').exists(),'Independent review outputs are append-only.'
    report=read(ANALYSIS/'component_assessment.json');receipt=read(SUITE/'execution_receipt.json')
    native=read(SUITE/'actual_retained_tool_terminal.json');analysis=read(SUITE/'actual_analysis_tool_terminal.json')
    assert native['exit_code']==analysis['exit_code']==0 and native.get('session_id') is None and analysis.get('session_id') is None
    assert receipt['status']=='completed' and receipt['actualDriverExitCode']==0 and receipt['ownershipReleased'] and receipt['endedUtc']
    for key in ['actualRetainedTerminal','closedExecutionReceipt','analysisSource','spectralSource','prospectiveRuntimeReadiness']:
        verify(report[key])
    readiness=read(Path(report['prospectiveRuntimeReadiness']['path']))
    assert receipt['sourceBindings']==readiness['sourceBindings']
    runtime_verified=[]
    for path,binding in receipt['sourceBindings'].items():
        if Path(path).is_relative_to(CPL/'components640_v1') or path==report['structuralDriveContract']['matchedIntervalSource']:
            verify({'path':path,**binding});runtime_verified.append(path)
    for name,binding in report['derivedOutputs'].items():verify({'path':str(ANALYSIS/name),**binding})
    for binding in report['componentManifests'].values():verify(binding)
    am,sm=[read(Path(report['componentManifests'][key]['path'])) for key in ['aero','structure']]
    assert am['status']==sm['status']=='completed' and am['failure'] is None and sm['failure'] is None
    assert am['completedNativeFrames']==7681 and sm['acceptedNativeQuarterSteps']==30720
    own_path=Path(report['inputBindings']['structure']['worker_ownership.json']['path']);verify(report['inputBindings']['structure']['worker_ownership.json'])
    own=read(own_path);assert own==sm['ownership'] and own['actualDockerClientExitCode']==0 and own['nativeClosed'] and own['ownedContainerFinalCheck']['confirmedAbsent']
    assert sm['endpointLoadPolicy']==report['structuralDriveContract']['endpointLoadPolicy']==receipt['endpointLoadPolicy']
    assert sm['nativeCheckpointProbeQuarterStepsRequested']==sm['successfulCheckpointProbeQuarterSteps']==[1,2561]
    aero=load_npz(ANALYSIS/'aerodynamics_all_numeric_history.npz')
    structure=load_npz(ANALYSIS/'structure_all_numeric_history.npz')
    assert np.array_equal(aero['step'],np.arange(7681)) and np.array_equal(structure['native_step'],np.arange(1,30721))
    assert np.max(np.abs(aero['time_s']-np.arange(7681)/16000))<=1e-10
    assert np.max(np.abs(structure['time_s']-np.arange(1,30721)/64000))<=1e-10
    original_channels=read(ANALYSIS/'all_native_spectral_channels.json')
    aero_rows=[];struct_rows=[];spectral_details={}
    for group in ['total','left','right']:
        for axis in AXES:
            values=aero[group+'_'+axis][:-1];numbers=[]
            for cycle in [3,12]:
                f,c,p=cycle_spectrum(values,cycle,640,16000)
                numbers.append(band(f,p,4000,8000))
                recorded=original_channels['aerodynamics'][group][axis]['cycleBands'][cycle-1]['diagnostic4000to8000HzClosedRms']
                assert numbers[-1]==recorded
            aero_rows.append({'group':group,'component':axis,'unit':'N' if axis.startswith('F') else 'N m',
                              'cycle3_4000to8000Rms':numbers[0],'cycle12_4000to8000Rms':numbers[1],'cycle12Over3':ratio(numbers[1],numbers[0])})
    for side in ['left','right']:
        spectral_details[side]={}
        for name in TIP:
            values=structure[side+'_'+name];bycycle=[]
            for cycle in range(1,13):
                f,c,p=cycle_spectrum(values,cycle,2560,64000)
                row={'cycle':cycle,'full0to32000Rms':band(f,p,0,32000),'ge500to32000Rms':band(f,p,500,32000),
                     'inclusive4000to8000Rms':band(f,p,4000,8000),'inclusive8000to8500Rms':band(f,p,8000,8500),
                     'inclusive8200to8400Rms':band(f,p,8200,8400),
                     'globalPeakIncludingDC':peak(f,p,0),'peakAbove500Hz':peak(f,p,500),'peakAbove8000Hz':peak(f,p,8000),
                     'selectedBins':{str(freq):{'binRms':float(np.sqrt(p[int(freq/25)])),'coefficient':coeff(c[int(freq/25)])}
                                     for freq in [7675,7700,7725,8275,8300,8325,23700,24300]}}
                recorded=original_channels['structure'][side][name]
                assert recorded['firstSampleOffsetS']==1/64000 and recorded['nyquistHz']==32000
                assert row['inclusive4000to8000Rms']==recorded['cycleBands'][cycle-1]['diagnostic4000to8000HzClosedRms']
                bycycle.append(row)
            growth={key:ratio(bycycle[11][key],bycycle[2][key]) for key in
                    ['full0to32000Rms','ge500to32000Rms','inclusive4000to8000Rms','inclusive8000to8500Rms','inclusive8200to8400Rms']}
            spectral_details[side][name]={'firstSampleOffsetS':1/64000,'nyquistHz':32000,'cycles':bycycle,'cycle12Over3':growth}
            for freq in [7675,7700,7725,8275,8300,8325,23700,24300]:
                a,b=bycycle[2]['selectedBins'][str(freq)]['binRms'],bycycle[11]['selectedBins'][str(freq)]['binRms']
                struct_rows.append({'side':side,'component':name,'frequencyHz':freq,'cycle3BinRms':a,'cycle12BinRms':b,'cycle12Over3':ratio(b,a)})
    # Supplementary alias identity uses an actual phase-zero aligned native
    # quarter window, not a fitted shift of the original h_s-first analysis.
    extraction=read(COUPLED/'extraction_receipt.json');verify(extraction['outputs']['actual_native_endpoint_arrays.npz'])
    alias=[]
    with np.load(COUPLED/'actual_native_endpoint_arrays.npz',allow_pickle=False) as z:
        assert np.array_equal(z['timestamps_s'],np.arange(7681)*(.0000625))
        for side in ['left','right']:
            coupled={TIP[0]:z[side+'_derived_beamZ_m'][:,-1],TIP[1]:z[side+'_velocityAMps'][:,-1,2],TIP[2]:z[side+'_accelerationAMps2'][:,-1,2]}
            for name in TIP:
                values=structure[side+'_'+name]
                for cycle in [3,12]:
                    start=(cycle-1)*2560-1;aligned=values[start:start+2560]
                    assert len(aligned)==2560 and structure['time_s'][start]==(cycle-1)/25
                    fine=np.fft.fft(aligned)/2560
                    coarse=np.fft.rfft(aligned[::4])/640
                    actual=np.fft.rfft(coupled[name][(cycle-1)*640:cycle*640])/640
                    for target in [7675,7700,7725]:
                        k=int(target/25);indices=[k+i*640 for i in range(4)]
                        folded=sum(fine[j] for j in indices)
                        assert np.isclose(coarse[k],folded,rtol=1e-11,atol=1e-18)
                        alias.append({'side':side,'component':name,'cycle':cycle,'endpointFrequencyHz':target,
                            'phaseZeroQuarterWindowStartS':float(structure['time_s'][start]),
                            'fineFrequencyBranchesHz':[int((j if j<=1280 else j-2560)*25) for j in indices],
                            'fineBranchCoefficients':[coeff(fine[j]) for j in indices],
                            'freshOneWayDownsampledCoefficient':coeff(coarse[k]),'freshOneWayFoldedCoefficient':coeff(folded),
                            'decimationIdentityAbsoluteError':float(abs(coarse[k]-folded)),
                            'freshOneWayDownsampledBinRms':float(np.sqrt(2)*abs(coarse[k])),
                            'closedCoupledEndpointCoefficient':coeff(actual[k]),'closedCoupledEndpointBinRms':float(np.sqrt(2)*abs(actual[k])),
                            'scope':'Exact resampling identity within the freshoneway recording; separate coupled trajectory is comparison only, not proven same mode or causal equivalence.'})
    save_csv(HERE/'all18_aero_upper_band_growth.csv',aero_rows)
    save_csv(HERE/'all6_structural_selected_bin_growth.csv',struct_rows)
    output={'schema':'fresh640-components-independent-compact-review-1','createdUtc':datetime.now(timezone.utc).isoformat(),
        'source':bind(Path(__file__)),'closedComponentAssessment':bind(ANALYSIS/'component_assessment.json'),
        'actualNativeTerminal':bind(SUITE/'actual_retained_tool_terminal.json'),'actualAnalysisTerminal':bind(SUITE/'actual_analysis_tool_terminal.json'),
        'nativeTerminalChunk':native['chunk_id'],'analysisTerminalChunk':analysis['chunk_id'],
        'runtimeReadiness':report['prospectiveRuntimeReadiness'],'directRuntimeSourcesRehashed':runtime_verified,
        'allDerivedOutputBindingsVerified':True,'workerActualExitCode':0,'workerConfirmedAbsent':True,
        'sourceBoundEndpointRampPreserved':True,'aeroAll18UpperBandGrowth':aero_rows,
        'allSixSignedStructuralSpectra':spectral_details,'phaseZeroDecimationChecksAndCoupledComparison':alias,
        'coupledDerivedInput':extraction['outputs']['actual_native_endpoint_arrays.npz'],
        'structuralOriginalFirstSampleOffsetS':1/64000,'structuralSamplesPerCycle':2560,'structuralNyquistHz':32000,
        'supplementaryAlignment':'Actual preceding quarter endpoint used at phasezero; no fitted shift. Main analysis h_s-first convention remains unchanged.',
        'newPassFailThresholdAdded':False,'uniqueCauseOrPhysicalModeIdentified':False,'nativeFSIStabilityEstablished':False,
        'rawNativeArchiveReads':0,'nativeReruns':0,'originalSourceOrOutputEdits':False}
    write(HERE/'review.json',output)
    print(json.dumps({'output':str(HERE/'review.json'),'all18Aero4to8kRmsDecreaseC3to12':all(x['cycle12Over3']<1 for x in aero_rows),
                     'leftStructuralGrowth':{name:spectral_details['left'][name]['cycle12Over3'] for name in TIP},
                     'selected8300':[r for r in struct_rows if r['side']=='left' and r['frequencyHz']==8300],
                     'maxDecimationIdentityAbsoluteError':max(r['decimationIdentityAbsoluteError'] for r in alias)},indent=2))

if __name__=='__main__':main()
