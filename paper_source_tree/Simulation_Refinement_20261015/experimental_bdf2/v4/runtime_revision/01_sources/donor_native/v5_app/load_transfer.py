"""Work-conjugate load transfer for the explicitly reduced beam-Z membrane.

Each panel wrench is distributed to its four corners by a minimum-norm
equilibrated force map. The transpose of the *actual geometry Jacobian* then
maps corner forces to the beam's retained Z coordinates. Unrepresented loads
are reported as reactions of the prescribed membrane constraints, not applied
as incompatible free beam DOFs. This is not a validated shell formulation.
"""

import math
import numpy as np

from .frames import stroke_rotation, wing_point_to_body, wing_to_body


def skew(v):
    x, y, z = v
    return np.array([[0., -z, y], [z, 0., -x], [-y, x, 0.]])


def equilibrated_corner_forces(points, force, moment_about_cg, cg):
    points = np.asarray(points, dtype=float)
    centre = points.mean(axis=0)
    length = max(np.linalg.norm(points-centre, axis=1).max(), 1e-12)
    matrix = np.vstack((np.tile(np.eye(3), (1, 4)),
                        np.hstack([skew(p-centre)/length for p in points])))
    local_moment = np.asarray(moment_about_cg)-np.cross(centre-cg, force)
    target = np.r_[force, local_moment/length]
    corners, _, rank, _ = np.linalg.lstsq(matrix, target, rcond=1e-12)
    if rank != 6 or not np.isfinite(corners).all():
        raise ValueError("Degenerate panel cannot support a conservative wrench transfer.")
    residual = np.linalg.norm(matrix@corners-target)
    if residual > 1e-9*max(np.linalg.norm(target), 1e-12):
        raise ValueError("Panel-to-corner wrench conservation failed.")
    return corners.reshape(4, 3)


def reduced_mesh_jacobian(case, side, root, phase, rows, columns, node_count,
                          membrane_flexibility, cg_below_m):
    """Analytic derivative of ReferenceMembraneAdapter's retained beam Z.

    That reconstruction is affine: beam Z is linearly interpolated in span,
    multiplied by soft_chord, then feathered and rigidly mounted. Initial
    camber, constrained-L0 offsets and CG translation have zero derivative.
    The authoritative point reconstruction and panel-wrench map are unchanged.
    """
    jacobian = np.zeros((rows, columns, 3, node_count))
    if node_count < 2:
        return jacobian  # Preserve the empty/free-root-only coordinate result.
    if side != root.side:
        raise ValueError("Structural and endpoint sides must agree.")
    if rows < 2 or columns < 2:
        raise ValueError("Wing mesh requires at least two span and chord stations.")
    if not 0 < membrane_flexibility <= 1:
        raise ValueError("Membrane flexibility and leading-edge lock are invalid.")
    if not all(math.isfinite(value) for value in (phase, case.flapping_angle_deg,
               case.twist_angle_deg, case.twist_phase_deg, *root.endpoint_delta_m)):
        raise ValueError("Kinematics inputs must be finite.")
    # Retain placement checks without rebuilding every point for each DOF.
    wing_point_to_body(side, (0., 0., 0.), case.wing_gap_m, cg_below_m, case.root_upper_m)
    span = np.arange(rows, dtype=float) / (rows - 1)
    chord = np.arange(columns, dtype=float) / (columns - 1)
    coordinate = span * (node_count - 1)
    start = np.minimum(coordinate.astype(int), node_count - 2)
    fraction = coordinate - start
    interpolation = np.zeros((rows, node_count))
    interpolation[np.arange(rows), start] = 1 - fraction
    interpolation[np.arange(rows), start + 1] = fraction
    interpolation[:, 0] = 0  # q0 is the clamped root, not a free virtual DOF.
    soft_chord = chord * (1 - (1 - chord)**2)  # Existing leading_edge_lock=1.
    theta = (math.radians(case.twist_angle_deg) * span[:, None]
             * (.20 + .80 * chord[None, :])
             * math.sin(phase + math.radians(case.twist_phase_deg)))
    material_derivative = np.stack((-np.sin(theta), np.zeros_like(theta), np.cos(theta)), axis=-1)
    sign = 1 if side == "right" else -1
    flap = math.radians(case.flapping_angle_deg) * math.sin(phase)
    # robot_phase_point fixes material stroke inclination to zero and uses the
    # same material-twist sign for both sides. Its outward-positive y return is
    # followed by the named side-specific mirror and vertical membrane mount.
    rotation = (np.asarray(wing_to_body(side).matrix) @ np.diag([1, sign, 1])
                @ np.asarray(stroke_rotation(0, sign * flap)))
    direction = np.einsum("ab,ijb->ija", rotation, material_derivative)
    return direction[..., None] * soft_chord[None, :, None, None] * interpolation[:, None, None, :]


def transfer_reduced_loads(panels, mesh_world, jacobian, nodes_a, a_to_world, cg_world):
    mesh = np.asarray(mesh_world)
    corner_loads = np.zeros_like(mesh)
    expected_force = np.zeros(3)
    expected_moment = np.zeros(3)
    for panel in panels:
        s, c = panel["spanIndex"], panel["chordIndex"]
        indices = ((s, c), (s+1, c), (s+1, c+1), (s, c+1))
        force = np.asarray(panel["forceWorldN"])
        moment = np.asarray(panel["momentAboutCgWorldNm"])
        distributed = equilibrated_corner_forces([mesh[i] for i in indices], force, moment, cg_world)
        for index, load in zip(indices, distributed):
            corner_loads[index] += load
        expected_force += force
        expected_moment += moment
    generalized = np.einsum("ijcn,ijc->n", jacobian, corner_loads)
    loads_a = np.zeros((len(nodes_a), 6))
    loads_a[:, 2] = generalized
    force = corner_loads.sum(axis=(0, 1))
    moment = np.cross(mesh-cg_world, corner_loads).sum(axis=(0, 1))
    represented_force = np.asarray(a_to_world.polar(loads_a[:, :3].sum(axis=0)))
    represented_moment = np.asarray(a_to_world.axial(np.cross(nodes_a, loads_a[:, :3]).sum(axis=0)))
    represented_moment += np.cross(np.asarray(a_to_world.translation)-cg_world, represented_force)
    return loads_a, {
        "method": "equilibrated panel corners -> geometry Jacobian transpose -> retained beam Z",
        "forceResidualN": (force-expected_force).tolist(),
        "momentResidualNm": (moment-expected_moment).tolist(),
        "prescribedConstraintForceWorldN": (expected_force-represented_force).tolist(),
        "prescribedConstraintMomentWorldNm": (expected_moment-represented_moment).tolist(),
        "retainedGeneralizedForceN": generalized.tolist(),
        "cornerForcesWorldN": corner_loads.tolist(),
        "modelQualified": False,
    }
