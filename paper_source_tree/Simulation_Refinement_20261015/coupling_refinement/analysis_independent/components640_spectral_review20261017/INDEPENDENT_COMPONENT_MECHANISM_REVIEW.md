# Independent closed640 component spectral review

The actual new640 component recordings completed. All18 aerodynamic4–8kHz RMS values are lower at cycle12 than cycle3. The structural64kHz recording resolves an8.3kHz branch that decays in the fresh open-loop replay. It also has nonmonotonic upper-frequency tails; neither component completion nor selected-band decay establishes general coupled stability.

Only small closed derived NPZ/FFTCSVgz/JSON files were used. All161568 signed complex FFT rows were independently recomputed from the derived histories; actual first-sample offsets were checked. No native/archive/source edits or native launches occurred.

## All18 aerodynamic observations

|Group|Component|C3 upper-band RMS|C12 upper-band RMS|C12/C3|Unit|
|---|---|---:|---:|---:|---|
|total|Fx_N|2.5459275e-07|1.29950997e-07|0.5104269|N|
|total|Fy_N|3.03563434e-14|2.77237924e-14|0.9132784|N|
|total|Fz_N|5.82447529e-07|1.28994683e-08|0.022147|N|
|total|Mx_Nm|5.35967134e-16|4.89045276e-16|0.9124539|N m|
|total|My_Nm|4.61570594e-09|2.63966119e-09|0.5718868|N m|
|total|Mz_Nm|1.6952858e-15|1.51575814e-15|0.8941018|N m|
|left|Fx_N|1.27296376e-07|6.49754988e-08|0.5104269|N|
|left|Fy_N|1.50587485e-08|1.45664002e-09|0.09673048|N|
|left|Fz_N|2.91223765e-07|6.44973415e-09|0.022147|N|
|left|Mx_Nm|1.58806242e-08|3.83536058e-10|0.0241512|N m|
|left|My_Nm|2.30785298e-09|1.3198306e-09|0.5718868|N m|
|left|Mz_Nm|4.6760038e-09|3.36861285e-09|0.7204042|N m|
|right|Fx_N|1.27296374e-07|6.49754984e-08|0.5104269|N|
|right|Fy_N|1.50587483e-08|1.45663776e-09|0.09673033|N|
|right|Fz_N|2.91223765e-07|6.44973419e-09|0.02214701|N|
|right|Mx_Nm|1.58806242e-08|3.8353605e-10|0.02415119|N m|
|right|My_Nm|2.30785296e-09|1.31983059e-09|0.5718868|N m|
|right|Mz_Nm|4.67600373e-09|3.36861284e-09|0.7204042|N m|

This is a cycle3-to12 comparison, not strict monotonic decay. By approximately cycle6 the major aerodynamic channels settle near small repeating values. Tiny total Fy/Mx/Mz are cancelling opposite-wing residuals: their absolute magnitudes accompany ratios and do not quantify the per-wing response.

## Actual native-quarter frequencies

Leading local tip peaks above500Hz occur near575,3350 and8300Hz. These are observed FFT peaks in an effective-beam replay, not measured material eigenfrequencies. The8300Hz bin values below use the original64kHz samples (Nyquist32kHz):

|Side|Channel|C3|C6|C8|C10|C12|C12/C3|
|---|---|---:|---:|---:|---:|---:|---:|
|left|tip_displacement_z_m (µm)|0.027447231|0.029226664|0.011052088|0.026124463|0.0090230744|0.3287426|
|left|tip_velocity_z_mps (mm/s)|1.1803977|0.9023351|0.74298139|0.64833199|0.52717019|0.4466039|
|left|tip_acceleration_z_mps2 (m/s²)|63.615093|49.842127|42.909501|36.17343|31.200619|0.4904594|
|right|tip_displacement_z_m (µm)|0.027447231|0.029226664|0.011052088|0.026124463|0.0090230743|0.3287426|
|right|tip_velocity_z_mps (mm/s)|1.1803977|0.9023351|0.74298139|0.64833198|0.52717018|0.4466039|
|right|tip_acceleration_z_mps2 (m/s²)|63.615093|49.842127|42.909501|36.17343|31.200619|0.4904594|

The8250–8350Hz neighborhood also decreases from cycle3 to12: left native velocity1.2033887→0.5522923mm/s and acceleration64.89251→31.80967m/s². This is evidence of decay for this open-loop branch over this horizon, not unconditional structural stability. Full-resolution displacement/velocity/acceleration spectra through32kHz remain preserved.

##23.7/24.3kHz tails are retained

Their cycle3-to12 velocity-bin ratios are approximately1.98/1.97 and acceleration ratios1.82/3.19, so 'every native spectral bin decays' is false. They are not leading local peaks and fluctuate strongly: the23–25kHz velocity-band RMS is0.112066,0.00107284,0.204495,0.0347960,0.221413mm/s at cycles3,6,8,10,12. This pattern cannot be presented as monotonic exponential modal growth.

The unmodified finite-cycle DFT was decomposed by an exact first-difference identity: X_k=[D_interior,k+(x_first−x_last)/N]/[1−exp(−iθ_k)]. At cycle12 the23.7/24.3kHz velocity coefficients have boundary-term magnitude/original approximately1.00543/1.00546; the remaining complex interior-difference term is0.02506/0.02326 of the original. This supports finite-cycle nonperiodicity/leakage as a major contribution to those tails. It does not erase the original tail, apply a window/filter, or prove that no high-frequency response exists. All complex terms and exact identity residuals are retained inCSV.

## Alias and clock evidence

The new structural FFT starts ath_s=1/64000. Its actual16kHz endpoint decimation selects quarter indices3,7,... and therefore starts ath=1/16000. Coefficients were separately corrected to the zero time origin with their recorded offsets, never a fitted shift. For an apparent7700Hz endpoint coefficient the exact signed quarter branches are+7700,+23700,−24300,−8300Hz. Analogous8300±25Hz branches alias to7700∓25Hz. The four complex contributions exactly reproduce the actual decimated endpoint coefficient to floating precision; positive-frequency magnitudes alone cannot be added.

`new_component_vs_original_coupled_endpoint_bins.csv` compares that clock-corrected new decimation with the previously extracted original coupled endpoint coefficients at7675/7700/7725Hz. The original coupled record has only16kHz endpoint samples: its specific above8kHz branch remains unresolved, despite this concrete demonstration of how a decaying8.3kHz component appears near7.7kHz after sampling. New open-loop and old coupled load histories differ and were not force-matched. Their phase difference is an observation, not a transfer-function estimate or proof of unique cause.

## Practical next step

These data support testing a controlled geometry-velocity-contract candidate: the zero-feedback native aero branch settles, the dominant resolved8.3kHz open-loop branch decays, while the original loop's near7.7kHz force/native-derivative response grows. The current coarse endpoint BDF2 geometry derivative has a large near-Nyquist phase discrepancy from actual native motion; an above-Nyquist fold is demonstrated in the new replay. Together this is a justified diagnostic hypothesis, not a completed fix.

Before admitting that candidate, source/mock verification must show its vertex velocity is the derivative of the actual mapG(q_z,m): native beam-Z velocity plus prescribed camber/root/flap/feathering motion and correct body/material-frame transforms, with zero/rigid cases recovering the existing kinematics. Do not substitute raw native nodal velocity for complete vertex velocity or edit a force sign. Preserve Gamma/unsteady-force derivative and aerodynamic kernels unless separately identified as changed; declare each changed movement-velocity site. Use the same initial native state, all six signed loads, four quarters, physical/inertial/gravity settings, panel/wake/time resolutions and fixed coupling policy. Prospectively record actual structural-quarter clocks/arrays and actual aerodynamic movement velocities at every accepted endpoint in fresh paired baseline/candidate diagnostics. Judge mean, waveform and the full resolved spectra separately, including upper branches; no damping/material retuning or new threshold should hide growth.

Alternative explanation checks remain open: mode participation, native integration dispersion, finite-window transient leakage, load interpolation and nonlinear geometry/load coupling can all affect these observations. No physical PI/carbon-rod qualification, native positive convergence certificate, energy balance or universal FSI stability is established.
