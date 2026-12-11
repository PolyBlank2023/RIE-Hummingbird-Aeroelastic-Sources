# Actual closed640 native state: observations and viewed figure

The authorized accepted archive was read exactly once:7681 endpoints,3665149658 compressed bytes; same-pass SHA2567e155d0888304ed8cfdb9d36bbdc98ca724e4ff7d070e86692f4a8883962cced. Extraction actual terminal exit0:dd8a13 (retained67569). Subsequent NPZ-only analysis actual exit0:98c554. No trial archive or active component history was read.

All actual native21-node position/velocity/acceleration arrays,130-component packed q/dqdt/dqddt, native frame arrays, appliedA-frame nodal wrenches, mapped aerodynamic generalizedZ loads, reaction wrenches and raw six signed TOTAL/LR loads were preserved. Archive loads/clocks match the compact history bit-for-bit. Missing fields were rejected rather than invented.

## Actual load semantics

Worker source stores the received advance loadsA as appliedNodalWrenchA; it applies a separate A-to-local-follower rotation for native loading. Gravity is disabled in the worker and represented separately in the prescribed frame acceleration together with actual frame inertia. Aerodynamic mapped Qnew is retainedGeneralizedForceN from the accepted load transfer. Final native-applied input is the last structural trial endpoint, not silently replaced by accepted Qnew. Both arrays remain in the extraction. In this actual case, frame0 maxima of both initialized native-applied and mapped cold-startQ0 are zero. Q0 still comes from the actual cold-start aerodynamic solve; it was not forced to zero by the extractor.

## Growing derivatives and a narrower displacement bin

The broad4–8kHz tip displacement band is nonmonotonic: leftC3=0.3322064µm, C12=0.1746106µm. It cannot alone stand in for the force/velocity/acceleration trend. The native tip velocity band grows1.787768→3.741648mm/s (2.09292×), acceleration96.83817→203.9829m/s² (2.10643×), and mapped tip generalized-force band3.375706→7.108906µN (2.10590×). Right-wing values closely agree.

The actual7700Hz displacement bin grows despite the broad-band decrease:

|Left tip7700Hz bin RMS|Cycle3|Cycle12|Ratio|
|---|---:|---:|---:|
|Displacement (µm)|0.0361937196|0.0775369716|2.142277|
|Native velocity (mm/s)|1.76113724|3.73320351|2.119769|
|Native acceleration (m/s²)|96.5527998|203.738362|2.110124|
|Mapped generalized force (µN)|3.36783289|7.09615303|2.107038|

At cycle12/7700Hz the native tip velocity-minus-displacement phase is-88.863351deg, and native velocity-minus-direct-causal-BDF2(beamZ) is-94.618291deg. These are observed signed coefficients on the same clock. The near-negative-quadrature velocity/displacement relation makes an above-Nyquist alias a relevant hypothesis to test with the fresh64kHz structural-quarter recording. It does not identify an8300Hz mode, select a unique cause, or prove native kinematic inconsistency.

At the left tip in cycle12, mapped-minus-actually-applied generalizedZ upper-band RMS is9.82467709e-11N, versus mappedQ upper-band RMS7.10890602e-06N (ratio1.38202377e-05); maximum instantaneous difference is2.13784272e-09N. Thus the finite accepted coupling residual is measured and preserved separately; these data do not establish it as the cause.

## Available diagnostics and limits

`actual_native_endpoint_arrays.npz` retains every requested raw array with native coordinates/units. The offline subfolder contains all-node/native-packed signed complex spectra, same-node generalized-load/motion phases at7675/7700/7725Hz, direct causalBDF2-versus-native derivative comparisons, mapped/applied-load discrepancies and all-cycle upper-band ledgers. Packed-coordinate derivative comparisons are arithmetic, component-wise diagnostics; native nonlinear/moving-frame conventions are not replaced by a scalar Cartesian identity.

Endpoint sampling is16kHz, Nyquist8kHz; no above8kHz frequency is resolved by this archive. The native quarter recording is needed to test the8325/8300/8275Hz alias alternatives. No physical work/energy, eigenmode, unique cause, new acceptance threshold, damping/material adjustment, or stability qualification is claimed. The actual completed mean/waveform/periodicity screens remain distinct from this remaining high-frequency concern.

Use the clean plot in`viewed_render/actual_native_tip_upper_band_clean.png`; the first executed plot remains preserved. The clean figure uses the same derived numbers and shorter labels only.
