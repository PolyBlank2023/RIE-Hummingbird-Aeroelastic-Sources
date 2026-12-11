"""Static native-source identities and low-frequency signed nodal diagnostics."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json
import numpy as np

HERE=Path(__file__).resolve().parent
FRESH=HERE.parents[2]
SOURCE=HERE.parents[1]/'analysis_independent/spectral_review20261017/closed640_native_motion'
INSTALLED=FRESH/'modal_component_probe/installed_image_sources'
IDENTITY=FRESH/'modal_component_probe/installed_image_source_identity.json'

def binding(path):return {'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}
def cpair(z):return {'real':float(z.real),'imag':float(z.imag),'magnitude':float(abs(z)),'phaseDeg':float(np.degrees(np.angle(z)))}

def main():
    target=HERE/'native_basis_verification.json'
    if target.exists():raise ValueError('Append-only native-source review output already exists.')
    identity=json.loads(IDENTITY.read_text());verified={}
    for relative in ['sharpy/solvers/nonlineardynamicprescribedstep.py','sharpy/structure/utils/xbeamlib.py','sharpy/structure/models/beam.py']:
        source=INSTALLED/relative;item=binding(source)
        assert item['sha256']==identity['files'][relative]['installedSha256']
        assert identity['files'][relative]['identical']
        verified[relative]=item
    extraction=json.loads((SOURCE/'extraction_receipt.json').read_text())
    semantics=[]
    for expected in extraction['sourceSemantics']:
        if Path(expected['path']).name in ['sharpy_worker.py','fixed_rig_interface.py']:
            actual=binding(Path(expected['path']));assert actual==expected;semantics.append(actual)
    rows=[]
    with np.load(SOURCE/'actual_native_endpoint_arrays.npz',allow_pickle=False) as z:
        for side in ('left','right'):
            disp=z[side+'_nodesAM'][:,:,2]-z[side+'_referenceNodesAM'][:,:,2]
            vel=z[side+'_velocityAMps'][:,:,2]
            acc=z[side+'_accelerationAMps2'][:,:,2]
            frame=z[side+'_frameVelocityA']
            sl=slice(7040,7680)
            cz=np.fft.rfft(disp[sl,-1])/640
            cv=np.fft.rfft(vel[sl,-1])/640
            ca=np.fft.rfft(acc[sl,-1])/640
            for f in [25.,50.,100.,7700.]:
                k=int(f/25)
                rows.append({'side':side,'cycle':12,'node':20,'frequencyHz':f,
                    'zCoefficientM':cpair(cz[k]),'nativeVCoefficientMps':cpair(cv[k]),'nativeACoefficientMps2':cpair(ca[k]),
                    'nativeVOverZ_per_s':cpair(cv[k]/cz[k]),'nativeAOverZ_per_s2':cpair(ca[k]/cz[k]),
                    'nativeAOverV_per_s':cpair(ca[k]/cv[k]),
                    'nativeVOverPositiveContinuousDerivativeZ':cpair(cv[k]/(2j*np.pi*f*cz[k]))})
            rows.append({'side':side,'cycle':12,'nativeTipVZMaxAbsMps':float(np.max(np.abs(vel[sl,-1]))),
                         'nativeFrameLinearVelocityMaxAbs':float(np.max(np.abs(frame[sl,:3]))),
                         'nativeFrameAngularVelocityMaxAbs':float(np.max(np.abs(frame[sl,3:]))),
                         'scope':'Magnitude observations only; no absolute WORLD or convective velocity reconstruction.'})
    report={'schema':'independent-closed640-native-basis-source-review-1','createdUtc':datetime.now(timezone.utc).isoformat(),
        'source':binding(Path(__file__)),'installedSourceIdentity':binding(IDENTITY),'installedSourceBindings':verified,
        'workerAndRetainedMapSourceBindings':semantics,'observations':rows,
        'installedAeroGridSourceAvailable':False,
        'sourceMeaning':'Worker snapshot exports native step.pos/pos_dot/pos_ddot directly. Prescribed solver supplies for_vel/for_acc separately to cbeam3; cbeam3 state2disp updates pos/pos_dot from q/dqdt without explicit for_vel input, and beam.integrate_position separately updates for_pos. These are material-A structural nodal fields, not a packed-dqdt or WORLD-velocity relabeling.',
        'qualification':'Copied source set contains no AeroGrid assembly, so its rigid transport addition was not independently checked. Python/native interface exposes separate nodal and prescribed-frame quantities; no full continuous derivative identity at finite timestep or correct complete aerodynamic mesh-velocity candidate is asserted.',
        'rawArchiveReads':0,'activeComponentHistoryReads':0,'nativeProcessOrEnvironmentActions':0,
        'aliasOrPhysicalModeIdentified':False}
    target.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'output':str(target),'observations':rows},indent=2))

if __name__=='__main__':main()
