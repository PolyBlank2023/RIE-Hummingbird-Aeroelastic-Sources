# Pending analytical check: Newmark kinematics and the 7.7 kHz alias

17 October 2026. **Engine-free algebra and closed derived data only.** No native solver, active component history, raw recording archive, runtime source or parameter was used or changed. This qualifies hypotheses while the fresh 64 kHz structural-quarter diagnostic runs; it does not identify a unique eigenmode or select a correction.

## Exact scalar recurrence and alias signs

For a scalar coordinate obeying Newmark kinematics at structural step `hs=1/64000 s`:

`z_(k+1)=z_k+hs*v_k+hs²*((1/2-beta)*a_k+beta*a_(k+1))`

`v_(k+1)=v_k+hs*((1-gamma)*a_k+gamma*a_(k+1))`.

For a single harmonic with `lambda=exp(i*2*pi*f*hs)`, define `u=1-gamma+gamma*lambda`, `b=1/2-beta+beta*lambda`, `d=u+(lambda-1)*b`. Then

`V/Z=(lambda-1)*u/(hs*d)`, `A/Z=(lambda-1)²/(hs²*d)`, and `A/V=(lambda-1)/(hs*u)`.

The numerical illustration uses `delta=0.0001`, `gamma=0.5+delta`, `beta=(gamma+0.5)²/4`. This is the previously observed pinned-image static default and official Newmark formulation; the production worker inherits, rather than separately logs, that default. The same pinned image/unchanged worker remains the matched-experiment basis. See [source/parameter qualifications](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/paper_pending/DESIGN_PENDING.md>) and the recovered [prescribed native wrapper](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/modal_component_probe/installed_image_sources/sharpy/structure/utils/xbeamlib.py:265>). Applying these scalar identities to nonlinear nodal fields is a conditional model check, not a replacement for their native definitions.

Sampling every fourth structural point gives 16 kHz endpoints. True positive frequencies 7700 and 23700 Hz alias to **+7700 Hz**; 8300 and 24300 Hz alias to **−7700 Hz**. For real signals, the positive-bin V/Z and A/Z ratios for the latter pair are the **complex conjugates** of the true positive-frequency ratios. Omitting that conjugation would reverse the inference.

## Comparison with actual closed data

The [small signed complex-coefficient CSV](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/analysis_independent/spectral_review20261017/closed640_native_motion/analysis_offline/same_node_force_displacement_phase.csv>) gives the following left-tip cycle-12 values at the positive 7700 Hz endpoint bin:

- `V/Z = 955.098 - 48137.925 i s^-1`: magnitude **48147.399**, phase **−88.86335°**.
- `A/Z = -2.6274124e9 - 3.3703115e7 i s^-2`: phase **−179.26508°**.
- `A/V = -382.646 - 54573.332 i s^-1`: magnitude **54574.673**, phase **−90.40173°**.

These values independently agree with the [derived-NPZ phase check](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/analysis_stages/closed640_phase_check/native_basis_verification.json>); no DFT sign/order/sample-offset error was found. At 25 Hz the observed V/Z phase is +89.98497°, so one global velocity sign reversal does not explain the high-frequency phase.

| True scalar harmonic | Predicted positive-bin V/Z magnitude (s^-1) / phase | Predicted A/Z magnitude (s^-2) | Predicted A/V magnitude (s^-1) / phase | A/V complex error relative to observation |
| --- | --- | --- | --- | --- |
| 7700 Hz | 50824.20 / +90° | 2.58310e9 | 50824.20 / +89.99545° | 193.13% |
| 8300 Hz | 55241.41 / −90° | 3.05161e9 | 55241.41 / −89.99505° | **1.415%** |
| 23700 Hz | 296589.09 / +90° | 8.79651e10 | 296589.05 / +89.97345° | 643.45% |
| 24300 Hz | 322366.11 / −90° | 1.03920e11 | 322366.05 / −89.97114° | 490.69% |

**Conditional inference:** an isolated scalar 8300 Hz negative-alias component is much closer in A/V. The positive 7700/23700 Hz single-harmonic interpretations have the wrong velocity quadrature; the 24300 Hz interpretation has much larger derivative magnitudes. These comparisons disfavor those *pure single-harmonic explanations*. They do not exclude their presence in a mixed response or prove an 8300 Hz physical mode. Even 8300 Hz is not an exact fit: its V/Z and A/Z complex errors are about 14.89% and 16.19%; the observed V/Z magnitude changes appreciably from cycle 10 to 12.

Finite rectangular windows, growth, neighbouring/off-bin frequencies, multiple alias branches and nonlinear/moving-frame coordinate conventions prevent an unconditional branch exclusion. Ratios of mixed Fourier coefficients are not individual modal transfer functions. The actual direct-causal BDF2 finite-window phase also differs from its periodic symbol because its first two samples use the preceding cycle. The fresh quarter data can resolve the four alternatives through 32 kHz Nyquist and test the actual consecutive-step kinematic relation; endpoint data cannot do so alone. No extra convergence/stability threshold is assigned here.

## Optional dissipation illustration — not a robot damping choice

For a **manufactured undamped scalar oscillator** `a=-omega0²*z`, with `r=omega0*hs`, the Newmark amplification pair has spectral radius

`rho² = (1+(beta+1/2-gamma)*r²)/(1+beta*r²)`

when its eigenvalues form a complex pair. With the above gamma/beta relation and nonnegative delta, the high-r limit is `rho_inf=|(1-delta)/(1+delta)|`.

| Illustrative delta | rho per step at manufactured r=0.8 | High-r limit |
| --- | --- | --- |
| 0 | 1 | 1 |
| 0.0001 | 0.99997241 | 0.99980002 |
| 0.001 | 0.99972418 | 0.99800200 |
| 0.01 | 0.99724521 | 0.98019802 |

This is algorithmic attenuation of an unforced scalar model, not measured material damping or a prediction of the forced nonlinear wing. Increasing it could suppress a numerical symptom while changing amplitude, phase and accuracy. No listed value is selected, installed or tested; any later change must follow component diagnosis and its own fidelity/low-frequency/refinement evidence.
