# Elastic-only structural velocity interface

`ElasticRigInterface(cfg,resolved=None)` subclasses the pinned frozenV3
FixedRigInterface. It inherits initialization, moving-frame gravity/inertia,
Jacobian load transfer and the exact four-quarter interval class. It executes no
native solve on import or in these source tests.

`frame_at(timestamp,native_states)` first calls exact `super().frame_at`. The
ordinary mesh/clock/CG values are retained bit-for-bit. It adds actual WORLD
vertex arrays `elastic_mesh_world_m[side]` and `elastic_rate_world_mps[side]`,
e=J_world z and rate=J_world velocityAMps[:,2]+Jdot_world z. The native retained
z is nodesAM[:,2]-referenceNodesAM[:,2]. These arrays isolate the existing affine
beam-Z contribution; prescribed camber/root/feather/flap remain in the ordinary
geometry and are not silently replaced by raw nodal velocity.

J is the exact frozen reduced_mesh_jacobian, rotated by the unchanged fixed body
orientation. Its material direction uses Ry(-theta)ez, with the actual frozen
theta(span,chord,phase). Jdot analytically differentiates theta and the signed
Rx(flap) mount. It contains no finite-difference derivative or alternate geometry
law. The fixed rig must retain zero body velocity/angular velocity. Nonidentity
fixed body orientations are supported and covered by tests.

The root displacement uses the existing1e-12m frozenG clamp screen; a separate
1e-12m/s input-consistency screen rejects moving root rates. The frozenJ already
zeros the clamped native root virtual coordinate and leading-edge contribution.
No returned state is snapped or corrected. Missing/malformed/nonfinite native
velocity is rejected. All frame arrays are detached float64 views of immutable
bytes (even re-enabling their writable flag fails); per-side dictionaries and
metadata are mapping proxies. The frozen dataclass retains __dict__.

For recording, use `frame.motion_evidence(include_arrays=True)`. This returns
plain JSON-safe arrays and mapping diagnostics, without modifying frozen
json_ready or its ordinary MeshFrame serialization. Adapter code should access
mapping fields by side/key rather than require isinstance(dict).

`loads_from_raw` invokes the exact frozen implementation, leaves all native
signed loads and mappedQ arrays unchanged, then appends observational
`elasticVelocityAlgebraicWork` to each wing proof. It compares
Q.dot(native retained rate) with cornerF.dot(J native retained rate). The
cornerF.dot(Jdot z) contribution is separate prescribed-basis transport. This is
an algebraic Jacobian-transpose identity, not a full physical energy closure or
a membrane constitutive qualification. All six raw signed loads remain intact.

Eight source/geometry tests passed via actual terminal9b37bd, exit0:
- zero and nonzero elasticity leave ordinary meshes bitwise unchanged;
- actual frozenG affinity and analyticJdot checked independently;
- full elastic-rate derivative compared with finite differences of actualG;
- exact frozen loads and all-six proof retained; virtual-work identities checked;
- both sides, several nonzero phases and nonidentity fixed body rotation covered;
- root/leading-edge clamp, genuinely immutable detached payloads and JSON export;
- malformed/missing/nonfinite/root-moving native velocity rejected;
- initialization/moving-frame/interval class remain inherited unchanged.

Only the aerodynamic frame CONTAINER is mocked in tests. Actual frozen geometry,
kinematics, Jacobians and load-transfer formulas execute; no Ptera/SHARPy solver
module is imported and no native integration is run. These are source/mock
results, not native evidence. The represented1mm effective beam is not measured
25micrometre PI film/carbon-rod mechanics. Connected membrane inertia, hardware
flight and generalFSI stability remain unqualified.
