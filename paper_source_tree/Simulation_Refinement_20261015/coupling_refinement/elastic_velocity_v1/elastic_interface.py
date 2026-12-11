"""Elastic-only WORLD vertex velocity over the unchanged frozen affine geometry.

The native beam, gravity/frame inertia, generalized load map and four-quarter
integrator remain inherited. No aerodynamic or structural solve runs on import.
This is the effective beam-Z membrane map, not a PI/carbon-rod constitutive law.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib.util
import math
from pathlib import Path
import sys
from types import MappingProxyType
from typing import Mapping

import numpy as np

FROZEN_INTERFACE_PATH=Path(__file__).resolve().parents[1]/"v3/structural_interface/fixed_rig_interface.py"
FROZEN_INTERFACE_SHA256="fe865a14f246b934d425db41cd74a1902fefbe0651d274ce7388bf9021b6f4f1"
if hashlib.sha256(FROZEN_INTERFACE_PATH.read_bytes()).hexdigest()!=FROZEN_INTERFACE_SHA256:
    raise ValueError("The frozen V3 structural interface changed")
_name="elastic_velocity_frozen_v3_interface"
if _name not in sys.modules:
    _spec=importlib.util.spec_from_file_location(_name,FROZEN_INTERFACE_PATH)
    _frozen=importlib.util.module_from_spec(_spec)
    sys.modules[_name]=_frozen
    _spec.loader.exec_module(_frozen)
else:
    _frozen=sys.modules[_name]

FixedRigInterface=_frozen.FixedRigInterface
FixedStructuralInterval=_frozen.FixedStructuralInterval
FixedWingConfig=_frozen.FixedWingConfig
SIDES=_frozen.SIDES
V4,DONOR=_frozen.V4,_frozen.DONOR
GuardedSharpySession=_frozen.GuardedSharpySession
from v5_app.frames import stroke_rotation,wing_to_body

SCHEMA="effective-beam-z-elastic-world-velocity-1"
ROOT_RATE_SCREEN_MPS=1e-12
_KX=np.asarray(((0.,0.,0.),(0.,0.,-1.),(0.,1.,0.)))
_KY=np.asarray(((0.,0.,1.),(0.,0.,0.),(-1.,0.,0.)))


def immutable_array(value):
    """Detached float64 array backed by immutable bytes, not a mutable owner."""
    v=np.asarray(value,dtype=float)
    if not np.isfinite(v).all():raise ValueError("Finite elastic/geometry array required")
    return np.frombuffer(np.ascontiguousarray(v).tobytes(),dtype=np.float64).reshape(v.shape)


def _freeze(value):
    if isinstance(value,np.ndarray):return immutable_array(value)
    if isinstance(value,Mapping):return MappingProxyType({k:_freeze(v) for k,v in value.items()})
    if isinstance(value,(tuple,list)):return tuple(_freeze(v) for v in value)
    return value


def _json(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,Mapping):return {k:_json(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [_json(v) for v in value]
    if isinstance(value,np.generic):return value.item()
    return value


@dataclass(frozen=True)
class ElasticMeshFrame:
    timestamp_s: float
    phase_rad: float
    left_world_m: np.ndarray
    right_world_m: np.ndarray
    cg_world_m: tuple
    elastic_mesh_world_m: Mapping[str,np.ndarray]
    elastic_rate_world_mps: Mapping[str,np.ndarray]
    elastic_mapping_diagnostics: Mapping

    def __post_init__(self):
        if not math.isfinite(self.timestamp_s) or not math.isfinite(self.phase_rad):
            raise ValueError("Finite native timestamp/phase required")
        cg=tuple(float(x) for x in self.cg_world_m)
        if len(cg)!=3 or not all(math.isfinite(x) for x in cg):raise ValueError("Finite WORLD reference CG required")
        object.__setattr__(self,"cg_world_m",cg)
        for field in ("left_world_m","right_world_m"):
            arr=immutable_array(getattr(self,field))
            if arr.ndim!=3 or arr.shape[-1]!=3:raise ValueError("Actual vertex topology required")
            object.__setattr__(self,field,arr)
        for field in ("elastic_mesh_world_m","elastic_rate_world_mps"):
            value=getattr(self,field)
            if set(value)!=set(SIDES):raise ValueError("Independent left/right elastic fields required")
            arrays={s:immutable_array(value[s]) for s in SIDES}
            for side in SIDES:
                if arrays[side].shape!=getattr(self,side+"_world_m").shape:
                    raise ValueError("Elastic field differs from actual vertex topology")
            object.__setattr__(self,field,MappingProxyType(arrays))
        object.__setattr__(self,"elastic_mapping_diagnostics",_freeze(self.elastic_mapping_diagnostics))

    def motion_evidence(self,include_arrays=True):
        """Explicit JSON-safe observer payload; frozen json_ready is unchanged."""
        result={"schema":SCHEMA,"timestampS":self.timestamp_s,"phaseRad":self.phase_rad,
                "elasticMappingDiagnostics":_json(self.elastic_mapping_diagnostics)}
        if include_arrays:
            result.update(elasticMeshWorldM=_json(self.elastic_mesh_world_m),
                          elasticRateWorldMps=_json(self.elastic_rate_world_mps))
        return result


class ElasticRigInterface(FixedRigInterface):
    """Adds e=Jz and e_dot=J z_dot+J_dot z; authoritative geometry unchanged."""
    def __init__(self,cfg,resolved=None):
        super().__init__(cfg,resolved)
        self._elastic_phase_key=None
        self._elastic_maps={}

    def elastic_jacobians_at(self,side,timestamp):
        """Exact frozen J plus analytic time derivative of its feather/flap basis.

        The map is affine in native beam Z. Prescribed camber/L0 offsets have
        no derivative with respect to Z. Fixed body orientation is constant.
        J_dot includes actual analytic theta_dot and signed flap_dot; no finite
        difference, approximation, integration change or stale native state.
        """
        rig=self.rig_at(timestamp)
        if any(rig.angular_velocity_body_radps) or any(rig.velocity_world_mps):
            raise ValueError("This elastic velocity interface requires the unchanged fixed rig")
        phase=self.phase_rate*timestamp
        key=(self._configuration_identity,float(phase),tuple(rig.quaternion_body_to_world))
        if key!=self._elastic_phase_key:
            self._elastic_maps.clear();self._elastic_phase_key=key
        if side not in SIDES:raise ValueError("Explicit left/right side required")
        if side not in self._elastic_maps:
            jac=self.jacobian_at(side,phase)
            sign=1 if side=="right" else -1
            alpha=sign*math.radians(self.case.flapping_angle_deg)*math.sin(phase)
            alpha_dot=sign*math.radians(self.case.flapping_angle_deg)*self.phase_rate*math.cos(phase)
            mount=np.asarray(wing_to_body(side).matrix)@np.diag((1.,sign,1.))
            rx=np.asarray(stroke_rotation(0.,alpha))
            rotation=mount@rx
            rotation_dot=mount@(alpha_dot*_KX@rx)
            rows,columns=jac.shape[:2]
            span=np.arange(rows,dtype=float)/(rows-1)
            chord=np.arange(columns,dtype=float)/(columns-1)
            theta_dot=(math.radians(self.case.twist_angle_deg)*span[:,None]*(.20+.80*chord[None,:])
                       *self.phase_rate*math.cos(phase+math.radians(self.case.twist_phase_deg)))
            # Undo the same orthogonal mount/stroke already used by frozen J,
            # differentiate material Ry(-theta), then restore that exact basis.
            material_jac=np.einsum("ab,ijbn->ijan",rotation.T,jac)
            material_rate=-theta_dot[:,:,None,None]*np.einsum("ab,ijbn->ijan",_KY,material_jac)
            body_rate=(np.einsum("ab,ijbn->ijan",rotation_dot,material_jac)
                       +np.einsum("ab,ijbn->ijan",rotation,material_rate))
            body_to_world=_frozen.state_rotation(rig)
            world_j=immutable_array(np.einsum("ab,ijbn->ijan",body_to_world,jac))
            world_jdot=immutable_array(np.einsum("ab,ijbn->ijan",body_to_world,body_rate))
            self._elastic_maps[side]=(world_j,world_jdot)
        return self._elastic_maps[side]

    def elastic_mapping_at(self,timestamp,native_states):
        self.validate_states(native_states,timestamp)
        result={}
        for side in SIDES:
            state=native_states[side]
            velocity=np.asarray(state["velocityAMps"],dtype=float)
            if velocity.shape!=(self.node_count,3) or not np.isfinite(velocity).all():
                raise ValueError(side+" actual native material-A velocity topology/finite guard failed")
            z=np.asarray(state["nodesAM"],dtype=float)[:,2]-np.asarray(state["referenceNodesAM"],dtype=float)[:,2]
            zdot=velocity[:,2]
            if abs(z[0])>1e-12 or abs(zdot[0])>ROOT_RATE_SCREEN_MPS:
                raise ValueError("Clamped native root displacement/rate is inconsistent with frozen G")
            j,jdot=self.elastic_jacobians_at(side,timestamp)
            e=np.einsum("ijcn,n->ijc",j,z)
            retained_rate=np.einsum("ijcn,n->ijc",j,zdot)
            basis_rate=np.einsum("ijcn,n->ijc",jdot,z)
            rate=retained_rate+basis_rate
            if np.any(e[0]) or np.any(e[:,0]) or np.any(rate[0]) or np.any(rate[:,0]):
                raise ValueError("Elastic field violated frozen root/leading-edge clamp")
            result[side]={"z":immutable_array(z),"zdot":immutable_array(zdot),
                "jacobianWorld":j,"jacobianRateWorld":jdot,
                "elasticMeshWorldM":immutable_array(e),"elasticRateWorldMps":immutable_array(rate),
                "retainedRateWorldMps":immutable_array(retained_rate),"basisRateWorldMps":immutable_array(basis_rate)}
        return result

    def frame_at(self,timestamp,native_states):
        ordinary=super().frame_at(timestamp,native_states)
        mapping=self.elastic_mapping_at(timestamp,native_states)
        diagnostics={"schema":SCHEMA,"ordinaryGeometryAuthority":"Exact frozen V3 super.frame_at; no geometry edits",
            "elasticMap":"e=J_world z; rate=J_world native_velocityA_Z+Jdot_world z",
            "derivativeAuthority":"Analytic frozen feather theta and signed flap; fixed body rotation",
            "rootRateInputScreenMps":ROOT_RATE_SCREEN_MPS,"worldUnits":["m","m/s"],
            "physicalMembraneQualification":False,"perWing":{}}
        for side,value in mapping.items():
            diagnostics["perWing"][side]={"nativeQuarterStep":native_states[side]["step"],
                "nativeRootZ_M":float(value["z"][0]),"nativeRootRateZ_Mps":float(value["zdot"][0]),
                "maximumAbsElasticMeshM":float(np.max(np.abs(value["elasticMeshWorldM"]))),
                "maximumAbsElasticRateMps":float(np.max(np.abs(value["elasticRateWorldMps"]))),
                "maximumAbsRetainedRateMps":float(np.max(np.abs(value["retainedRateWorldMps"]))),
                "maximumAbsBasisRateMps":float(np.max(np.abs(value["basisRateWorldMps"]))),
                "vertexTopology":list(value["elasticMeshWorldM"].shape),"clampedRootAndLeadingEdgeExactlyZero":True}
        return ElasticMeshFrame(ordinary.timestamp_s,ordinary.phase_rad,ordinary.left_world_m,ordinary.right_world_m,
            tuple(ordinary.cg_world_m),{s:mapping[s]["elasticMeshWorldM"] for s in SIDES},
            {s:mapping[s]["elasticRateWorldMps"] for s in SIDES},diagnostics)

    def loads_from_raw(self,raw,native_states,timestamp):
        loads,evidence=super().loads_from_raw(raw,native_states,timestamp)
        mapping=self.elastic_mapping_at(timestamp,native_states)
        for side,value in mapping.items():
            corners=np.asarray(evidence[side]["cornerForcesWorldN"],dtype=float)
            if corners.shape!=value["elasticMeshWorldM"].shape or not np.isfinite(corners).all():
                raise ValueError("Actual corner-force topology differs from the unchanged map")
            generalized=float(np.dot(loads[side][:,2],value["zdot"]))
            retained=float(np.sum(corners*value["retainedRateWorldMps"]))
            basis=float(np.sum(corners*value["basisRateWorldMps"]))
            complete=float(np.sum(corners*value["elasticRateWorldMps"]))
            evidence[side]["elasticVelocityAlgebraicWork"]={"schema":SCHEMA,
                "generalizedForceDotNativeRetainedRateW":generalized,"cornerForceDotRetainedRateW":retained,
                "retainedTransposeWorkDifferenceW":retained-generalized,
                "cornerForceDotPrescribedBasisRateW":basis,"cornerForceDotCompleteElasticRateW":complete,
                "completeMinusRetainedAndBasisDifferenceW":complete-retained-basis,
                "nativeLoadsChanged":False,"physicalEnergyClosureClaim":False,
                "meaning":"Algebraic Jacobian-transpose work identity only; prescribed basis transport separate, no full physical energy claim."}
        return loads,evidence
