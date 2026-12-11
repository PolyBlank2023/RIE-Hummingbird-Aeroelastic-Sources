"""Geometry/work manufactured checks only; no aerodynamic/structural integration."""
from copy import deepcopy
from dataclasses import FrozenInstanceError,replace
import json,math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import elastic_interface as elastic

sys.dont_write_bytecode=True


class Mesh:
    def __init__(self,t,p,left,right,cg_world_m):
        self.timestamp_s,self.phase_rad=t,p
        self.left_world_m,self.right_world_m=np.asarray(left),np.asarray(right)
        self.cg_world_m=cg_world_m


def config(rotated=False):
    values=json.loads((elastic.V4/"03_cases/configs/bdf2_time_320_12cycles_bounded.json").read_text())
    values.update(steps_per_cycle=640,cycle_count=12)
    if rotated:
        q=np.asarray((.91,.17,-.29,.23));q=q/np.linalg.norm(q)
        values.update(quaternion_body_to_world=q.tolist(),position_world_m=[.13,-.08,.22],
                      rig_origin_to_reference_body_m=[.001,-.002,.003])
    return values


def state_at(interface,quarter_step,scale=1.):
    t=quarter_step*(interface.dt/4)
    span=np.linspace(0,1,interface.node_count)
    reference=np.zeros((interface.node_count,3));reference[:,1]=span*interface.case.semi_span_m
    result={}
    for si,side in enumerate(elastic.SIDES):
        z=scale*(1+si*.2)*3e-5*span**2*(1+.2*np.sin(span*math.pi))
        v=scale*(1-si*.1)*.012*span**2
        nodes=reference.copy();nodes[:,2]+=z
        velocity=np.zeros_like(nodes);velocity[:,2]=v
        result[side]=dict(step=quarter_step,timestampS=t,nodesAM=nodes.tolist(),
            referenceNodesAM=reference.tolist(),velocityAMps=velocity.tolist())
    return t,result


def authoritative_world(interface,side,t,z):
    """Actual unchanged G, independently evaluated with continuous-time inputs."""
    phase=interface.phase_rate*t
    shape=interface.reconstruction.solve(interface.case,side,interface.root_at(side,phase),phase,None,
        beam_delta_z_m=tuple(z),membrane_flexibility=interface.cfg.membrane_flexibility)
    points=[[elastic._frozen.wing_point_to_body(side,p,interface.case.wing_gap_m,
        interface.cfg.rig_mount_height_m,interface.case.root_upper_m) for p in row] for row in shape.mesh.points]
    return elastic._frozen.rig_points_in_world(points,interface.rig_at(t),interface.cg)


def actual_raw(frame):
    wings={}
    for si,side in enumerate(elastic.SIDES):
        mesh=getattr(frame,side+"_world_m");panels=[]
        for i,j in ((2,1),(11,4),(18,6)):
            points=mesh[[i,i+1,i+1,i],[j,j,j+1,j+1]]
            force=np.asarray((.007,-.003,.011))*(1+si*.3+i*.01)
            moment=np.cross(points.mean(axis=0)-frame.cg_world_m,force)+np.asarray((2e-6,-3e-6,1e-6))
            panels.append(dict(spanIndex=i,chordIndex=j,forceWorldN=force.tolist(),momentAboutCgWorldNm=moment.tolist()))
        wings[side]=dict(panels=panels,forceWorldN=np.sum([p["forceWorldN"] for p in panels],axis=0).tolist(),
            momentAboutCgWorldNm=np.sum([p["momentAboutCgWorldNm"] for p in panels],axis=0).tolist())
    return dict(timestampS=frame.timestamp_s,unwrappedPhaseRad=frame.phase_rad,wings=wings,
        meshesWorldM={s:getattr(frame,s+"_world_m") for s in elastic.SIDES})


class ElasticGeometryContract(unittest.TestCase):
    def setUp(self):
        # Mock only the immutable aerodynamic frame CONTAINER; all geometry,
        # kinematics, Jacobians and load transfer below are real frozen source.
        self.bridge=patch.dict(sys.modules,{"modern_external_bridge":SimpleNamespace(MeshFrame=Mesh)})
        self.bridge.start();self.addCleanup(self.bridge.stop)

    def test_ordinary_mesh_bitwise_unchanged_at_zero_and_nonzero_elasticity(self):
        for rotated in (False,True):
            values=config(rotated);normal=elastic.FixedRigInterface(values);new=elastic.ElasticRigInterface(values)
            for step in (0,137,829,1703):
                for scale in (0.,1.):
                    t,states=state_at(new,step,scale)
                    ordinary=normal.frame_at(t,states);frame=new.frame_at(t,states)
                    self.assertEqual(frame.timestamp_s,ordinary.timestamp_s)
                    self.assertEqual(frame.phase_rad,ordinary.phase_rad)
                    self.assertEqual(frame.cg_world_m,tuple(ordinary.cg_world_m))
                    for side in elastic.SIDES:
                        np.testing.assert_array_equal(getattr(frame,side+"_world_m"),getattr(ordinary,side+"_world_m"))
                        if scale==0:
                            np.testing.assert_array_equal(frame.elastic_mesh_world_m[side],np.zeros((21,9,3)))
                            np.testing.assert_array_equal(frame.elastic_rate_world_mps[side],np.zeros((21,9,3)))

    def test_actual_G_affinity_both_sides_and_nonidentity_body_rotation(self):
        for rotated in (False,True):
            interface=elastic.ElasticRigInterface(config(rotated))
            for step in (173,683,1201,2167):
                t,states=state_at(interface,step)
                frame=interface.frame_at(t,states)
                for side in elastic.SIDES:
                    value=np.asarray(states[side]["nodesAM"])[:,2]-np.asarray(states[side]["referenceNodesAM"])[:,2]
                    actual=getattr(frame,side+"_world_m")
                    zero=authoritative_world(interface,side,t,np.zeros(21))
                    np.testing.assert_allclose(actual-zero,frame.elastic_mesh_world_m[side],rtol=2e-8,atol=8e-17)
                    np.testing.assert_allclose(actual,authoritative_world(interface,side,t,value),rtol=0,atol=0)

    def test_analytic_Jdot_matches_time_finite_difference_of_frozen_J(self):
        epsilon=1e-7
        for rotated in (False,True):
            interface=elastic.ElasticRigInterface(config(rotated))
            for step in (173,683,1201,2167):
                t=step*(interface.dt/4)
                for side in elastic.SIDES:
                    j,jdot=interface.elastic_jacobians_at(side,t)
                    plus=interface.elastic_jacobians_at(side,t+epsilon)[0]
                    minus=interface.elastic_jacobians_at(side,t-epsilon)[0]
                    np.testing.assert_allclose(jdot,(plus-minus)/(2*epsilon),rtol=1e-7,atol=3e-7)
                    expected=np.einsum("ab,ijbn->ijan",elastic._frozen.state_rotation(interface.rig_at(t)),
                        interface.jacobian_at(side,interface.phase_rate*t))
                    np.testing.assert_array_equal(j,expected)

    def test_rate_is_derivative_of_actual_elastic_G_with_time_varying_z(self):
        epsilon=1e-7
        for rotated in (False,True):
            interface=elastic.ElasticRigInterface(config(rotated))
            for step in (173,683,1201,2167):
                t,states=state_at(interface,step)
                frame=interface.frame_at(t,states)
                for side in elastic.SIDES:
                    z=np.asarray(states[side]["nodesAM"])[:,2]
                    zdot=np.asarray(states[side]["velocityAMps"])[:,2]
                    plus=authoritative_world(interface,side,t+epsilon,z+epsilon*zdot)-authoritative_world(interface,side,t+epsilon,np.zeros(21))
                    minus=authoritative_world(interface,side,t-epsilon,z-epsilon*zdot)-authoritative_world(interface,side,t-epsilon,np.zeros(21))
                    np.testing.assert_allclose(frame.elastic_rate_world_mps[side],(plus-minus)/(2*epsilon),rtol=2e-5,atol=2e-9)

    def test_frozen_load_map_bitwise_and_retained_virtual_work_identity(self):
        rng=np.random.default_rng(330175)
        for rotated in (False,True):
            normal=elastic.FixedRigInterface(config(rotated));interface=elastic.ElasticRigInterface(config(rotated))
            for step in (173,683,1201):
                t,states=state_at(interface,step);frame=interface.frame_at(t,states);raw=actual_raw(frame)
                before=deepcopy(raw["wings"])
                baseline,baseproof=normal.loads_from_raw(raw,states,t)
                loads,proof=interface.loads_from_raw(raw,states,t)
                mapping=interface.elastic_mapping_at(t,states)
                self.assertEqual(raw["wings"],before)
                for side in elastic.SIDES:
                    np.testing.assert_array_equal(loads[side],baseline[side])
                    self.assertEqual({k:v for k,v in proof[side].items() if k!="elasticVelocityAlgebraicWork"},baseproof[side])
                    corners=np.asarray(proof[side]["cornerForcesWorldN"])
                    virtual=rng.normal(size=21)*.01;virtual[0]=0
                    virtual_mesh=np.einsum("ijcn,n->ijc",mapping[side]["jacobianWorld"],virtual)
                    np.testing.assert_allclose(np.sum(corners*virtual_mesh),np.dot(loads[side][:,2],virtual),rtol=5e-13,atol=1e-17)
                    diagnostics=proof[side]["elasticVelocityAlgebraicWork"]
                    self.assertLess(abs(diagnostics["retainedTransposeWorkDifferenceW"]),1e-17)
                    self.assertLess(abs(diagnostics["completeMinusRetainedAndBasisDifferenceW"]),1e-17)
                    self.assertFalse(diagnostics["nativeLoadsChanged"])
                    self.assertFalse(diagnostics["physicalEnergyClosureClaim"])

    def test_clamped_root_and_leading_edge_are_exact_and_payloads_immutable(self):
        interface=elastic.ElasticRigInterface(config(True));t,states=state_at(interface,927)
        frame=interface.frame_at(t,states)
        original=frame.left_world_m.copy()
        states["left"]["nodesAM"][-1][2]+=.01
        np.testing.assert_array_equal(frame.left_world_m,original)
        for side in elastic.SIDES:
            for value in (frame.elastic_mesh_world_m[side],frame.elastic_rate_world_mps[side]):
                self.assertFalse(value.flags.writeable)
                np.testing.assert_array_equal(value[0],np.zeros((9,3)))
                np.testing.assert_array_equal(value[:,0],np.zeros((21,3)))
                with self.assertRaises(ValueError):value.setflags(write=True)
        with self.assertRaises(TypeError):frame.elastic_mesh_world_m["left"]=np.zeros((21,9,3))
        with self.assertRaises(FrozenInstanceError):frame.phase_rad=0.
        json.dumps(frame.motion_evidence(),allow_nan=False)
        self.assertIn("__dict__",dir(frame))

    def test_bad_native_velocity_root_and_topology_are_rejected(self):
        interface=elastic.ElasticRigInterface(config());t,states=state_at(interface,927)
        for bad in ("missing","shape","nan","moving_root"):
            broken=deepcopy(states)
            if bad=="missing":del broken["right"]["velocityAMps"]
            elif bad=="shape":broken["right"]["velocityAMps"]=[[0,0,0]]
            elif bad=="nan":broken["right"]["velocityAMps"][-1][2]=float("nan")
            else:broken["right"]["velocityAMps"][0][2]=1e-4
            with self.assertRaises((KeyError,ValueError)):interface.frame_at(t,broken)
        broken=deepcopy(states);broken["left"]["nodesAM"][0][2]=1e-4
        with self.assertRaises(ValueError):interface.frame_at(t,broken)
        with self.assertRaises(ValueError):interface.frame_at(t+1e-5,states)

    def test_initialization_moving_frame_and_step_class_are_inherited_unchanged(self):
        normal=elastic.FixedRigInterface(config(True));interface=elastic.ElasticRigInterface(config(True))
        self.assertEqual(normal.initialize_request(7680),interface.initialize_request(7680))
        for side in elastic.SIDES:
            for step in (137,683,1201):
                t=step*(interface.dt/4);phase=interface.phase_rate*t
                self.assertEqual(normal.moving_frame(side,phase,t),interface.moving_frame(side,phase,t))
        self.assertIs(elastic.ElasticRigInterface.initialize_request,elastic.FixedRigInterface.initialize_request)
        self.assertIs(elastic.ElasticRigInterface.moving_frame,elastic.FixedRigInterface.moving_frame)
        self.assertIs(elastic.FixedStructuralInterval,elastic._frozen.FixedStructuralInterval)
        self.assertFalse(any(x=="sharpy" or x.startswith("sharpy.") for x in sys.modules))
        self.assertNotIn("pterasoftware.unsteady_ring_vortex_lattice_method",sys.modules)


if __name__=="__main__":unittest.main()
