"""Separately versioned geometry providers; frozen witness code is untouched.

Every altered case holds the recorded beam response fixed. These are aerodynamic
diagnostics, not newly coupled structural solutions or exact historical replays.
"""
from __future__ import annotations
from dataclasses import replace
import math
import numpy as np
import aerodynamic_replay as core


def feather_rotation(theta):
    c,s=np.cos(theta),np.sin(theta)
    out=np.zeros((*np.shape(theta),3,3));out[...,0,0]=c;out[...,0,2]=-s
    out[...,1,1]=1.;out[...,2,0]=s;out[...,2,2]=c
    return out


def make_provider(prefix_manifest,factor='baseline',value=None):
    if factor in {'baseline','ambient_world_mps','grid','twist_amplitude_deg',
                  'twist_phase_deg','membrane_flexibility','fixture_quaternion','zero_elastic'}:
        return core.make_provider(prefix_manifest,factor,value)
    if factor=='camber_angle_deg':
        if not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<60:
            raise ValueError('Explicit finite initial camber angle between0 and60degrees required')
        # Same grid as current baseline; the reconstruction is unchanged except
        # the saved case's initial-bulge angle. J and Jdot are camber-independent.
        p=core.make_provider(prefix_manifest,'grid',[20,8])
        interface=p['interface'];old=interface.case.camber_angle_deg
        interface.case=replace(interface.case,camber_angle_deg=float(value))
        p.update(factor=factor,value=value,changes={'case.camber_angle_deg':{'before':old,'after':value}},
                 scope='conditional initial-camber aerodynamic ablation over fixed recorded beam displacement/rate')
        return p
    if factor=='chord_feather_weights':
        if not isinstance(value,(tuple,list)) or len(value)!=2 or not np.isfinite(value).all():
            raise ValueError('Explicit affine chord feather weights[a,b] required')
        p=core.make_provider(prefix_manifest,'twist_amplitude_deg',0.)
        interface=p['interface'];module,_=core.imports()
        original=core.make_provider(prefix_manifest,'baseline',None)
        source_case=original['interface'].case
        source_cfg=original['cfg']
        from v5_app.frames import wing_to_body,stroke_rotation
        from v5_app.geometry import boundary_at_span
        from fixed_kinematics import state_rotation
        ky=np.asarray(((0.,0.,1.),(0.,0.,0.),(-1.,0.,0.)))
        kx=np.asarray(((0.,0.,0.),(0.,0.,-1.),(0.,1.,0.)))
        def frame(source_step):
            zero=p['rows'][source_step]
            f=interface.frame_at(zero['timeS'],zero['liveStructuralStates'])
            t=f.timestamp_s;phase=f.phase_rad;omega=2*math.pi*source_cfg.frequency_hz
            rig=interface.rig_at(t);world=state_rotation(rig)
            positions={};elastic={};rates={}
            for side in core.SIDES:
                sign=1 if side=='right' else -1
                alpha=sign*math.radians(source_case.flapping_angle_deg)*math.sin(phase)
                alphadot=sign*math.radians(source_case.flapping_angle_deg)*omega*math.cos(phase)
                mount=np.asarray(wing_to_body(side).matrix)@np.diag((1.,sign,1.))
                rx=np.asarray(stroke_rotation(0.,alpha))
                b=world@mount@rx;bdot=world@mount@(alphadot*kx@rx)
                points=np.asarray(getattr(f,side+'_world_m'))
                ns,nc=points.shape[:2]
                span=np.arange(ns)/(ns-1);eta=np.arange(nc)/(nc-1)
                weight=float(value[0])+float(value[1])*eta
                theta=math.radians(source_case.twist_angle_deg)*span[:,None]*weight[None,:]*math.sin(phase+math.radians(source_case.twist_phase_deg))
                thetadot=math.radians(source_case.twist_angle_deg)*span[:,None]*weight[None,:]*omega*math.cos(phase+math.radians(source_case.twist_phase_deg))
                rotation=feather_rotation(theta)
                rotationdot=-thetadot[...,None,None]*np.einsum('ab,ijbc->ijac',ky,rotation)
                k=np.einsum('ab,ijbc,dc->ijad',b,rotation,b)
                kdot=(np.einsum('ab,ijbc,dc->ijad',bdot,rotation,b)
                     +np.einsum('ab,ijbc,dc->ijad',b,rotationdot,b)
                     +np.einsum('ab,ijbc,dc->ijad',b,rotation,bdot))
                # Feather axes are the original upper edge at each span station.
                axis=np.zeros((ns,3))
                for i,s in enumerate(span):
                    axis[i]=[boundary_at_span(source_case,float(s))[0]-source_case.root_upper_m,
                             sign*float(s)*source_case.semi_span_m,0.]
                placement=np.asarray((0.,sign*source_case.wing_gap_m/2,source_cfg.rig_mount_height_m))-np.asarray(source_cfg.rig_origin_to_reference_body_m)
                translation=world@placement+np.asarray(source_cfg.position_world_m)
                pivot=np.einsum('ab,ib->ia',b,axis)+translation
                pivot=pivot[:,None,:]
                positions[side]=pivot+np.einsum('ijab,ijb->ija',k,points-pivot)
                e=np.asarray(f.elastic_mesh_world_m[side]);edot=np.asarray(f.elastic_rate_world_mps[side])
                elastic[side]=np.einsum('ijab,ijb->ija',k,e)
                rates[side]=(np.einsum('ijab,ijb->ija',k,edot)+np.einsum('ijab,ijb->ija',kdot,e))
            return module.ElasticMeshFrame(t,phase,positions['left'],positions['right'],f.cg_world_m,
                       elastic,rates,{'provider':'explicit affine chord-feather geometry-only variant',
                                     'weights':list(value),'recordedStructuralResponseFixed':True})
        p.update(frame=frame,cfg=source_cfg,factor=factor,value=value,
                 changes={'featherLaw':'theta=A_twist*s*(a+b*eta)*sin(phi+psi)',
                          'beforeWeights':[.2,.8],'afterWeights':list(value)},
                 scope='conditional chord-feather aerodynamic ablation; current recorded beam q/qdot held fixed; analytic elastic rate transformed consistently')
        return p
    raise ValueError('No reviewed geometry provider for factor '+repr(factor))
