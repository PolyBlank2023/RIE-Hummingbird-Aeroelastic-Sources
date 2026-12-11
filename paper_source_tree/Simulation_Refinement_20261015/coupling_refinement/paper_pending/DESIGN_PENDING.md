# Pending design: structural and aerodynamic derivative consistency

17 October 2026. **Read-only technical proposal; no candidate has been implemented or run.** The fresh 640-step component diagnostic and closed-coupled phase/work extraction must inform the next decision. This note does not identify a unique cause of the growing high-frequency response, change a threshold, or add an environment-repair prerequisite.

## Actual current contracts

The OPS family uses the private frozen V4 Ptera overlay through V3's transactional facade. At an aerodynamic endpoint, the actual five point sets are collocation and right/front/left/back bound-vortex leg centres. Apparent motion is the **negative** grid-point velocity in native GP1 axes. The native boundary-condition solve and native Joukowski leg forces both consume it. With accepted point positions p:

- n=0: apparent point motion is exactly zero.
- n=1: `v_apparent=-(p_n-p_(n-1))/h` (FD1 starter).
- n≥2: `v_apparent=-(3*p_n-4*p_(n-1)+p_(n-2))/(2*h)` (BDF2).

Circulation rate is separate: the native unsteady force uses `-rho*A*normal*Gamma_dot`, with FD1 numerator at n<2 and BDF2 thereafter. These are actual native force expressions, not postprocessed lift corrections. Accepted geometry and Gamma histories shift once; repeated endpoint trials must not become accepted predecessors. See [point/Gamma helpers](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py:3010>), [unsteady force](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py:1773>) and [transaction acceptance](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v3/transactional_aero/transactional_aero.py:438>).

The structural side advances four native prescribed-motion steps per aerodynamic interval. The [worker](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/v5_app/sharpy_worker.py:69>) explicitly supplies `dt=h/4`, `min_delta=1e-9`, `max_iterations=150`, `gravity_on=False`; moving-frame acceleration already includes the unchanged gravity/inertia treatment. `NonLinearDynamicPrescribedStep` calls native `cbeam3_step_nlndyn`. The recovered installed [xbeam wrapper](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/modal_component_probe/installed_image_sources/sharpy/structure/utils/xbeamlib.py:265>) forwards inherited `newmark_damp` to native Newmark. The worker does not override or export that resolved default. Earlier pinned-image static component records show 0.0001; the [official default](https://raw.githubusercontent.com/ImperialCollegeLondon/sharpy/main/sharpy/solvers/_basestructural.py) agrees. This corroboration is not a new measurement of the production worker's settings. The same pinned image and unchanged worker suffice for the matched diagnostic.

The [official XBeam formulation](https://raw.githubusercontent.com/ImperialCollegeLondon/xbeam/master/src/cbeam3_solv.f90) uses `gamma_N=0.5+delta`, `beta_N=(gamma_N+0.5)^2/4`, with Newmark displacement/velocity/acceleration updates. These external formula references are not a compiled-binary identity claim. For this prescribed path the local wrapper passes q/dqdt and nodal position/velocity/acceleration arrays, but does not pass dqddt to this native call. Prefer the exported **nodal** `velocityAMps[:,2]` for the retained coordinate rate; do not treat the raw generalized dqdt/dqddt vectors as interchangeable nodal arrays.

## What the stencils imply near 7.7 kHz

At 640 intervals per 25 Hz cycle, h=1/16000 s. A 7700 Hz component has only **2.078 aerodynamic samples/period**, versus 8.312 native structural quarter-step samples. For a manufactured harmonic `exp(i*omega*t)`, the exact grid-motion derivative symbols are `D1=(1-exp(-i*theta))/h` and `D2=(3-4*exp(-i*theta)+exp(-2i*theta))/(2*h)`, theta=omega*h:

| Frequency | FD1 gain / exact derivative | FD1 phase error | BDF2 gain / exact derivative | BDF2 phase error |
| --- | --- | --- | --- | --- |
| 25 Hz | 0.999996 | −0.28125° | 1.000032 | −0.0000136° |
| 7700 Hz | 0.660276 | −86.625° | 1.318835 | −84.939° |

These are stencil calculations, not simulation outcomes. The BDF2 low-frequency order does not make its near-Nyquist velocity accurate. Native Newmark velocity is its integrator state, not BDF2 of every fourth position. Even for the undamped trapezoidal Newmark limit its harmonic position/velocity relation is `i*(2/hs)*tan(omega*hs/2)`, hs=h/4, rather than D2 at h. Different derivative phase can affect aerodynamic/structural work; it does not prove energy injection or uniquely explain a peak. A structural frequency above aerodynamic Nyquist may also alias, so signed quarter-step data matter. Native acceleration is not an input to Ptera's present motion API, and growing acceleration alone is not proof of growing displacement.

## Feasible elastic-only velocity proposal

The current reconstructed mesh is affine in retained nodal Z displacement z: `X(t,z)=X0(t)+J(t)*z`. Thus the elastic rate is `J*zdot_native+Jdot*z`; Jdot includes prescribed flap/feathering and every time-dependent part of that map. A fully analytic total velocity would additionally require all prescribed camber/root/frame motion. The narrower proposal preserves the **exact existing prescribed-point FD1/BDF2 return and cold-start zero**, replacing only its elastic contribution:

`v_apparent,new = v_apparent,existing + D_h(elastic_point_offset) - elastic_point_rate_native`.

This needs a new explicit, immutable point-motion input contract; current `MeshFrame` contains positions only. Use the same [mesh Jacobian](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/v5_app/load_transfer.py:38>), retained Z coordinate, world→GP1 transform, left-span reversal and chord-major panel ordering. It must supply all five point sets inside the native boundary-condition/load evaluation, while preserving native circulation, induced velocities, signed force assembly and wake policy. Do not add native frame velocity twice. Return the existing array directly for an exactly zero elastic state/history to protect bitwise baseline/startup equivalence.

**A significant geometry detail:** [native trailing-edge ring-back vertices](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py:3412>) are `0.75*X_TE,n+0.25*X_TE,n-1+0.25*h*Vinf`. The finite-core/marker adapters retain this FD1 geometric extension. Their elastic velocity therefore needs `0.75*e_dot_n+0.25*e_dot_(n-1)` before exact leg-centre averaging. Treating every leg as an instantaneous J_n*zdot_n point would introduce an additional unproved change. Collocation, quarter-chord and interior point maps must likewise follow their actual native affine definitions.

Native beam velocity cannot determine Gamma_dot. A first isolated velocity candidate could retain the existing accepted-history BDF2 Gamma_dot unchanged and explicitly remain a mixed temporal contract. A later circulation-rate change needs its own starters, units, signs, accepted-history rules and native unsteady-force proof. Differentiating `A(X)*Gamma=b(X,V,wake)` would require A_dot, b_dot, normals and wake/shedding derivatives; substituting a beam rate or a smoothed force is not that derivation.

## Two candidates, pending diagnosis

1. **Elastic-only native velocity input**, as above; leave Gamma_dot, force kernels, geometry and wake unchanged. It isolates kinematic consistency and preserves the zero-feedback case. Cost: new velocity/history API, exact trailing-edge treatment and fresh coupling/force evidence. It cannot promise to remove the Gamma-rate or other high-frequency mechanism.
2. **Finer common coupling clock**, retaining the existing four structural quarters and all physical inputs. This tests whether the relevant physical frequency becomes resolved rather than moving with Nyquist. Cost: more native work, wake rows and storage; finer time alone is not a structural/panel/wake or physical validation claim. No new resolution is selected here.

Before either native candidate: prove exact zero-elastic A→B→A/accept history fidelity; check manufactured nonzero elastic motion and analytic prescribed rotations in all five native point sets, including trailing-edge history; preserve `f_corner·J*zdot=(J^T*f_corner)·zdot` and account for prescribed-motion power separately. Then demonstrate low-frequency amplitude/phase consistency, unchanged native signed load assembly, and fresh native short/component/coupled gates before the matched family. Keep the frozen mean/waveform criteria, inspect unaliased signed motion and per-wing spectra/work, and retain failures. No algorithm choice or code change is authorized by this design note alone.
