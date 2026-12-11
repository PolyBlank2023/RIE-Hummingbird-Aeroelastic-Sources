"""Exact donor moving-frame equations evaluated on an immutable supported rig.

No rigid-body dynamics are integrated. Formula ancestry: donor modern_kinematics
and quaternion_matrix. Native frame velocity/acceleration retain flap inertia.
"""
from dataclasses import dataclass
import math
import numpy as np
from v5_app.frames import Frame, NamedTransform, sharpy_a_to_body

@dataclass(frozen=True)
class FixedRigState:
    time_s: float
    position_world_m: tuple
    quaternion_body_to_world: tuple
    velocity_world_mps: tuple = (0.,0.,0.)
    acceleration_world_mps2: tuple = (0.,0.,0.)
    angular_velocity_body_radps: tuple = (0.,0.,0.)
    angular_acceleration_body_radps2: tuple = (0.,0.,0.)

def state_rotation(state):
    magnitude=math.sqrt(sum(c*c for c in state.quaternion_body_to_world))
    w,x,y,z=tuple(c/magnitude for c in state.quaternion_body_to_world)
    return np.asarray(((1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)),
                       (2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)),
                       (2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y))))

def moving_material_transform(case,side,phase,state,cg_offset,cg_below_m=.025):
    local=sharpy_a_to_body(side,0.,math.radians(case.flapping_angle_deg)*math.sin(phase),
                         case.root_upper_m,case.wing_gap_m,cg_below_m)
    rotation=state_rotation(state)
    matrix=rotation@np.asarray(local.matrix)
    origin=np.asarray(state.position_world_m)+rotation@(np.asarray(local.translation)-cg_offset)
    return NamedTransform(f'moving_{side}_A_to_world',local.source,Frame.WORLD,
                          tuple(map(tuple,matrix)),tuple(origin))

def rig_points_in_world(points,state,cg_offset):
    values=np.asarray(points,float)
    return (values-np.asarray(cg_offset))@state_rotation(state).T+state.position_world_m

def moving_hinge_motion(case,side,phase,phase_rate,phase_acceleration,state,
                        cg_offset,cg_below_m=.025,gravity_mps2=9.80665):
    amplitude=math.radians(case.flapping_angle_deg)
    flap=amplitude*math.sin(phase)
    flap_rate=amplitude*phase_rate*math.cos(phase)
    flap_acc=amplitude*(phase_acceleration*math.cos(phase)-phase_rate**2*math.sin(phase))
    def local(angle):return sharpy_a_to_body(side,0.,angle,case.root_upper_m,case.wing_gap_m,cg_below_m)
    base=local(flap);epsilon=1e-6
    derivative=(np.asarray(local(flap+epsilon).matrix)-np.asarray(local(flap-epsilon).matrix))/(2*epsilon)
    generator=derivative@np.asarray(base.matrix).T
    axis=np.array([generator[2,1],generator[0,2],generator[1,0]])
    rotation=state_rotation(state);omega=np.asarray(state.angular_velocity_body_radps)
    alpha=np.asarray(state.angular_acceleration_body_radps2);relative=axis*flap_rate
    arm=np.asarray(base.translation)-cg_offset
    velocity_world=np.asarray(state.velocity_world_mps)+rotation@np.cross(omega,arm)
    acceleration_world=np.asarray(state.acceleration_world_mps2)+rotation@(
        np.cross(alpha,arm)+np.cross(omega,np.cross(omega,arm)))
    total_omega_world=rotation@(omega+relative)
    total_alpha_world=rotation@(alpha+axis*flap_acc+np.cross(omega,relative))
    transform=moving_material_transform(case,side,phase,state,cg_offset,cg_below_m)
    inverse=transform.inverse();velocity_a=np.asarray(inverse.polar(velocity_world))
    omega_a=np.asarray(inverse.axial(total_omega_world))
    physical_a=np.asarray(inverse.polar(acceleration_world))
    gravity_a=np.asarray(inverse.polar((0.,0.,-gravity_mps2)))
    velocity_derivative=physical_a-np.cross(omega_a,velocity_a)
    return {'frameVelocityA':np.r_[velocity_a,omega_a].tolist(),
            'frameAccelerationA':np.r_[velocity_derivative-gravity_a,inverse.axial(total_alpha_world)].tolist(),
            'physicalHingeAccelerationWorldMps2':acceleration_world.tolist(),
            'physicalVelocityDerivativeA':velocity_derivative.tolist(),
            'gravityEquivalentAccelerationA':(-gravity_a).tolist(),
            'phaseRad':phase,'phaseRateRadps':phase_rate,'phaseAccelerationRadps2':phase_acceleration,
            'accelerationConvention':'d(v_A)/dt=Q^-1*a_world-omega_A cross v_A; worker gravity disabled, subtract Q^-1*g',
            'gravityAppliedToBodyHere':False,'vehicleFixed':True}

