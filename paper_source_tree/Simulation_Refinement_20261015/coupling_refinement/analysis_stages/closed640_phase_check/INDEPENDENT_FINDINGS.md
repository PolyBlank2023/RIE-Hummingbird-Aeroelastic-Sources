# Independent check of the closed640 phase observations

The reported negative-quadrature phase is reproduced from the signed actual
derived arrays. No coefficient ordering, conjugation, tip index, sign reversal
or relative sample-offset error was found. This supports an observation to
investigate, not an identified alias, mode, cause or native kinematic failure.

Only the source-bound derived NPZ/CSVs and static source copies were read.
The original extraction and analysis were not edited or rerun; no raw archive,
active component history, native process or environment action was used.

## Independent arithmetic

The check uses an explicit forward DFT sum with kernel `exp(-i 2πkn/N)`,
independently of NumPy's rFFT implementation. It computes `arg(V/Z)` and
`arg(V/DcausalZ)` directly from signed complex ratios. Both arrays use node 20,
material-A Z, and the same cycle-12 indices `[7040,7680)` / times
`0.44…0.4799375 s`; the repeated endpoint is excluded. Native quarter indices
equal four times the endpoint index for both wings. Stored beamZ equals
`nodesAM[:,:,2] - referenceNodesAM[:,:,2]` exactly, with constant reference.

At left tip, cycle 12, 7700 Hz:

| Quantity | Independently recomputed result |
| --- | --- |
| Z coefficient (m) | `5.482031777303649e-8 + 8.507311493341795e-10 i` |
| V coefficient (m/s) | `9.331122071210922e-5 - 0.0026381238138060772 i` |
| V/Z (s⁻¹) | `955.0982295320218 - 48137.925003393204 i` |
| Phase V minus Z | **−88.86335112079546°** |
| Phase V minus direct causal BDF2(Z) | **−94.61829104484636°** |

Both wings and cycles 3/12 at 7675, 7700 and 7725 Hz agree with the existing
phase CSV to at most `9.70e-10°`. Explicit-DFT versus rFFT differences are retained
in `verification.json`, rather than silently treated as exact bitwise equality.

The positive-frequency causal BDF2 symbol is
`H=(3-4 exp(-iθ)+exp(-2iθ))/(2h)`. At 7700 Hz with `h=1/16000 s`, its phase is
**+5.061034914795°** and gain relative to `iω` is **1.318834558134**.
Its phase *error relative to iω* is **−84.938965085205°**; those are different
reference phases.

The actual causal finite-window coefficient has `arg(DcausalZ/Z)=+5.754939924051°`,
not the periodic-symbol value. The first two cycle-12 stencil samples use the
actual preceding-cycle endpoints. Periodically wrapping cycle 12 instead gives
the symbol phase. Their boundary correction is **+0.693905009144°** and is saved
as an actual complex coefficient. Thus `−94.618291°` is consistent with the
causal operation that was reported; it is not evidence of a conjugation mistake.

For reference, FD1 gain at 7700 Hz is `0.660275974564`, phase `+3.375°`, phase
error versus `iω` `−86.625°`. The separate positive-frequency symbol calculation
also covers 25/7675/7725 Hz without changing any solver derivative.

## Native field and moving-frame qualification

The frozen worker exports native `step.pos`, `step.pos_dot`, `step.pos_ddot`
directly as `nodesAM`, `velocityAMps`, `accelerationAMps2` at one native timestamp
([worker lines 105–115](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/v5_app/sharpy_worker.py:105>)).
The retained geometry takes nodewise A-frame Z displacement relative to the
constant reference ([interface lines 148–164](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v3/structural_interface/fixed_rig_interface.py:148>)).
The reported velocity therefore selects the corresponding native nodal A-frame
Z field; it is not a relabeled packed `dqdt` component or WORLD velocity.

The copied installed solver assigns prescribed `for_vel/for_acc` separately,
passes them alongside nodal `pos/pos_dot/pos_ddot` to native Cbeam3, then calls
`state2disp(cbeam3=True)`; the latter's nodal mapping receives `q/dqdt` without an
explicit frame-velocity input. Separately, `beam.integrate_position` updates
`for_pos` from `Cga @ for_vel[:3]`. These Python wrappers keep nodal structural
fields and prescribed-frame quantities distinct:
[prescribed solver lines 50–69](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/modal_component_probe/installed_image_sources/sharpy/solvers/nonlineardynamicprescribedstep.py:50>),
[native wrapper lines 325–343](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/modal_component_probe/installed_image_sources/sharpy/structure/utils/xbeamlib.py:325>),
[state mapping lines 622–662](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/modal_component_probe/installed_image_sources/sharpy/structure/utils/xbeamlib.py:622>),
[rigid position integration lines 415–423](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/modal_component_probe/installed_image_sources/sharpy/structure/models/beam.py:415>).
Those copies match their recorded installed-image SHA identities.

Native integration velocity is a returned state, not a BDF2 reconstruction of
the coarser saved endpoint positions. No exact finite-step equality to that
stencil should be assumed. At the strong 25 Hz left-tip bin, `arg(V/Z)=+89.98496749°`
and `|V/(iωZ)|=0.97903778`; the 7700 Hz negative quadrature is therefore not a
global sign reversal of every sampled bin. The 7700 Hz native A/V ratio is
`−382.6458491 - 54573.3317482 i s⁻¹`, phase `−90.40172795°`, retained separately
for conditional harmonic/integrator analysis.

The copied installed source set has no AeroGrid file, so its rigid-transport
velocity assembly was **not** independently checked here. No claim is made that
native nodal velocity alone is the complete aerodynamic mesh velocity, or that
a `J*qdot` / `Jdot*q` candidate has already been validated. Prescribed motion,
moving-frame transport, deformation reconstruction and native discrete kinematics
must remain distinguished. Endpoint sampling cannot determine an above-8-kHz
frequency or uniquely select 8300 Hz; the fresh matched quarter-clock experiment
remains the relevant next evidence.

## Execution evidence

`check_phase.py` actually exited 0, chunk `5f01fa`; `check_native_basis.py` actually
exited 0, chunk `917e79`. Their bound inputs, static-source identities, actual
complex coefficients and limits are in `verification.json` and
`native_basis_verification.json`. No original source/output was changed.
