# Closed640 actual native-motion observations

Actual endpoint arrays were extracted from the accepted recording in one source-bound sequential pass. This analysis reads the small extracted NPZ only, uses16kHz physical endpoint samples and cannot resolve frequencies above8kHz. No trial archive or new simulation is used.

The native materialA-frame signed beamZ, velocity and acceleration are retained separately from WORLD signed aerodynamic wrenches. Packed q/dqdt/dqddt preserve130 raw native coordinates in their original order and mixed coordinate units; they are not relabeled nodal displacement. No physical work or energy is inferred.

## Native signed tip response in4–8kHz

|Side|Channel|Cycle3 RMS|Cycle6 RMS|Cycle8 RMS|Cycle10 RMS|Cycle12 RMS|C12/C3|
|---|---|---:|---:|---:|---:|---:|---:|
|left|beamZ_m|3.322064088e-07|9.068985382e-08|2.254290843e-07|5.943142158e-08|1.746106491e-07|0.5256089|
|left|nativeVelocityA_Z_mps|0.001787767829|0.002396445735|0.002694693878|0.00325852682|0.003741648249|2.092916|
|left|nativeAccelerationA_Z_mps2|96.83816789|123.9434335|146.1928573|172.6931228|203.9829005|2.106431|
|left|mappedAerodynamicQ_Z_N|3.375705661e-06|4.321752991e-06|5.101860054e-06|6.029745907e-06|7.108906021e-06|2.105902|
|left|nativeAppliedQ_Z_N|3.375703732e-06|4.321752249e-06|5.101857736e-06|6.029744886e-06|7.108904243e-06|2.105903|
|right|beamZ_m|3.322064088e-07|9.068985388e-08|2.254290843e-07|5.943142139e-08|1.746106486e-07|0.5256089|
|right|nativeVelocityA_Z_mps|0.001787767832|0.002396445742|0.00269469388|0.0032585268|0.003741648227|2.092916|
|right|nativeAccelerationA_Z_mps2|96.83816802|123.9434341|146.1928576|172.6931218|203.9828992|2.106431|
|right|mappedAerodynamicQ_Z_N|3.375705669e-06|4.321753006e-06|5.101860059e-06|6.029745871e-06|7.108905978e-06|2.105902|
|right|nativeAppliedQ_Z_N|3.375703739e-06|4.321752263e-06|5.101857741e-06|6.029744849e-06|7.1089042e-06|2.105903|

## Force and phase semantics

`same_node_force_displacement_phase.csv` preserves complex signed coefficients and phase differences between actual native beamZ and the same retained material-Z generalized force at7675,7700,7725Hz, all21nodes and cycles3–12. Native velocity/acceleration-to-displacement ratios and phases are also recorded as observed nodal quantities, not converted to a claimed physical mode. These are observed response ratios at FFT bins, not an identified transfer function or an independently validated mode. Near-zero coefficients have no artificial cutoff; an exactly zero denominator remains empty.

`mapped_aero_Q_minus_actual_native_applied_Q.csv` keeps the accepted mapped aerodynamic Qnew separate from actual worker appliedNodalWrenchA. Static source proves the latter is the actual advance loadsA copied by the worker; controller/interval source makes the final-quarter input the final trial guess. Gravity and moving-frame inertial terms enter separately through prescribed frame acceleration, with native gravity disabled. The two arrays are not silently equated. Frame0 native-applied loads are initialized zero while mapped aerodynamic Q0 is retained separately.

## Derivative diagnostic limits

The causal BDF2 operation is evaluated directly from actual adjacent saved q coordinates and separately from signed nodal beamZ. It is compared component-by-component with the actual native dqdt/dqddt or nodal velocity, keeping cycles3–12 and the prior two endpoints. This is an arithmetic comparison between different native/discrete operators, not a pass/fail condition or an assertion that packed-coordinate kinematics obey a scalar Cartesian derivative identity. Nonlinear rotation parameterization, movingA-frame conventions and native integration matter. No derivative is replaced or fitted. Full signed complex spectra for native nodal channels and packed q/dqdt/dqddt remain in the outputNPZ.

The endpoint data do not discriminate a7675Hz sampled response from its8325Hz alias, or7700/7725Hz from8300/8275Hz. The prospective matched640 structural-quarter recording is needed for that comparison. Correlation between force and displacement does not establish which component originated or amplified the response. No new stability threshold, material/damping change or physical qualification follows from these observations.
