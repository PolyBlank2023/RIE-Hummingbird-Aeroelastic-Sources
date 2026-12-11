"""Pure-NumPy prescribed geometry reconstruction; no solver or Ptera imports.

Available legacy three-section Ptera construction, with archived absolute tip24deg
instead of the older available wrapper's cumulative36deg. This is NOT recovery
of the missing executed historical S6 code/mesh. SI, root->tip, U/LE->L/TE.
"""
from pathlib import Path
import hashlib, json, math
import numpy as np

HERE=Path(__file__).resolve().parent
_SAMPLES=None
def _samples():
    global _SAMPLES
    if _SAMPLES is None:
        _SAMPLES=json.loads((HERE/'geometry_reference/airfoil_samples.json').read_text())
    return _SAMPLES
def _rx(a):
    c,s=math.cos(a),math.sin(a)
    return np.array([[1.,0.,0.],[0.,c,-s],[0.,s,c]])
def _ry(a):
    c,s=math.cos(a),math.sin(a)
    return np.array([[c,0.,s],[0.,1.,0.],[-s,0.,c]])
def parameter_coordinates(span_panels,chord_panels):
    if span_panels not in (12,20) or chord_panels not in (6,8):
        raise ValueError('Only declared12/20 span and6/8 chord counts are supported')
    q=.5*(1.-np.cos(np.pi*np.arange(span_panels//2+1)/(span_panels//2)))
    return np.r_[.5*q,.5+.5*q[1:]],.5*(1.-np.cos(np.pi*np.arange(chord_panels+1)/chord_panels))
def frame(timestamp_s,*,span_panels=12,chord_panels=6,overrides=None):
    if not math.isfinite(timestamp_s) or timestamp_s<0:raise ValueError('Finite nonnegative SI time required')
    p={'frequency_hz':25.,'flap_amplitude_deg':55.,'twist_amplitude_deg':24.,'twist_phase_deg':90.,'camber_scale':1.,'translation_world_m':(0.,0.,0.)}
    overrides={} if overrides is None else dict(overrides)
    if set(overrides)-set(p):raise ValueError('Undeclared geometry override')
    p.update(overrides)
    for k in p:
        if k!='translation_world_m' and not math.isfinite(float(p[k])):raise ValueError(k)
    if p['frequency_hz']<=0:raise ValueError('Positivefrequencyrequired')
    s,eta=parameter_coordinates(span_panels,chord_panels)
    theta=math.radians(p['twist_amplitude_deg'])*math.sin(2*math.pi*p['frequency_hz']*timestamp_s+math.radians(p['twist_phase_deg']))
    flap=math.radians(p['flap_amplitude_deg'])*math.sin(2*math.pi*p['frequency_hz']*timestamp_s)
    raw=[];samples=_samples()['chordPanels'][str(chord_panels)]
    for station,chord in [(0.,.0194),(.5,.0151),(1.,.0108)]:
        mcl=np.array(samples[str(station)],dtype=float)
        local=np.stack([mcl[:,0]*chord,np.zeros_like(eta),mcl[:,1]*chord*p['camber_scale']],axis=1)
        raw.append(local@_ry(station*theta).T+np.array([0.,.07*station,0.]))
    base=np.empty((span_panels+1,chord_panels+1,3))
    for i,si in enumerate(s):
        half=min(int(si>=.5),1);v=(si-.5*half)*2
        base[i]=(1-v)*raw[half]+v*raw[half+1]
    translation=np.array(p['translation_world_m'],dtype=float)
    if translation.shape!=(3,) or not np.isfinite(translation).all():raise ValueError('translation shape/finite')
    output={};raw_output={}
    for side,sign in [('right',1.),('left',-1.)]:
        gp=base.copy();gp[:,:,1]*=sign
        gp=gp@_rx(sign*flap).T+np.array([0.,sign*.015,0.])
        world=gp*np.array([-1.,1.,1.])+np.array([.0097,0.,0.])+translation
        assert world.shape==(span_panels+1,chord_panels+1,3) and np.isfinite(world).all()
        output[side]=world;raw_output[side]=gp
    zeros={side:np.zeros_like(output[side])for side in output}
    return {'left_world_m':output['left'],'right_world_m':output['right'],
        'cg_world_m':tuple(np.array([.0097,0.,0.])+translation),
        'elastic_mesh_world_m':zeros,'elastic_rate_world_mps':{k:v.copy()for k,v in zeros.items()},
        'legacy_gp_m':raw_output,'span_fraction':s,'chord_fraction':eta,
        'provenance':{'method':'available-legacy-three-section-prescribed-reconstruction-tip24',
        'exactHistoricalSourceOrGeometryRecovered':False,'solverExecuted':False,'sharpyExecuted':False,
        'coordinates':'SI; WORLD viewer x reflected from GP plusrootUpper .0097m;Y unchanged;Zup',
        'gridOrder':'spanroot-to-tip;chordU/LE-to-L/TE','legacyAvailableTwistCorrection':'right relative[0,12,12];left whole-wingY24 plus tip-to-rootrelative[0,-12,-12]degrees times sine,matchingarchivedabsolute24degrequest/notes',
        'rigTranslationM':translation.tolist(),'physicalAmbientWorldMps':[-.45,0.,0.],
        'physicalAmbientLegacyGPMps':[.45,0.,0.], 'parameters':p}}

def positions_and_rates(timestamp_s,*,span_panels=12,chord_panels=6,overrides=None,rate_step_s=1e-7):
    """Passive centered-difference prescribed rates; not solver velocity authority."""
    x=frame(timestamp_s,span_panels=span_panels,chord_panels=chord_panels,overrides=overrides)
    h=float(rate_step_s)
    if not h>0:raise ValueError('positive rate step')
    # Use the exact periodic law across negative mathematical phases without
    # presenting negative simulation clocks to frame().
    f=25. if not overrides else float(overrides.get('frequency_hz',25.));period=1/f
    before=frame((timestamp_s-h)%period,span_panels=span_panels,chord_panels=chord_panels,overrides=overrides)
    after=frame((timestamp_s+h)%period,span_panels=span_panels,chord_panels=chord_panels,overrides=overrides)
    return x,{side:(after[side+'_world_m']-before[side+'_world_m'])/(2*h)for side in ('left','right')}
