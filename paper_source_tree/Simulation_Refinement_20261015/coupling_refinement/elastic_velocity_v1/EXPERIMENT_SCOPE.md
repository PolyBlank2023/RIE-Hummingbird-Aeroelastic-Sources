# Elastic velocity coupling experiment

This is a separate numerical candidate. No native result exists until its fresh retained command actually exits and its records are inspected. The frozen V3/OPS runtimes and their completed or failed evidence remain unchanged.

## Reason for this experiment

The closed 640-interval coupled case showed increasing near-7.7 kHz load and native tip velocity/acceleration content. The fresh one-way component experiment completed 12 cycles: all 18 aerodynamic 4–8 kHz channel RMS values decreased between cycles 3 and 12, and the resolved structural 8.3 kHz feature decreased. Exact quarter-to-endpoint sampling explains how content above the aerodynamic Nyquist frequency can appear below it. Some other structural bands were nonmonotonic. These observations support testing the geometry/velocity exchange; they do not identify a unique instability mechanism or establish unconditional component stability.

## One controlled change

The current retained geometry is affine in the native beam-Z coordinates:

`X(t,z) = X0(t) + J(t) z`.

The candidate uses the actual native nodal Z velocity to form the elastic contribution

`e = J z`, `e_dot = J z_dot_native + J_dot z`.

It replaces only the elastic portion of the existing aerodynamic apparent point velocity:

`v_apparent_candidate = v_apparent_existing + D_h(e_point) - e_dot_point`.

Prescribed motion keeps its existing native finite difference. The ordinary actual geometry, force and moment kernels, circulation derivative, wake transport, material parameters, gravity, frame inertia and coupling tolerances remain inherited. The native cold-start zero and exactly zero elastic histories return the original velocity array directly. All five native point sets follow their actual panel ordering and geometry. Trailing-edge bound back vertices retain their two-time map, including `0.75` current and `0.25` accepted previous elastic displacement and rate.

This is a mixed temporal experiment: circulation-rate BDF2 remains unchanged. There is no claim that substituting an elastic rate establishes second-order coupled accuracy, energy stability or physical wing fidelity.

## Execution sequence

1. Verify analytic mapping, body/left-right transforms, actual native point interpolation, exact zero/startup behavior and immutable accepted histories with source/mock checks.
2. Run one fresh 32-interval native prefix at 640 intervals/cycle. Inspect its actual exit, all six signed loads, structural quarters, native force assembly, and same-endpoint rate-only A/B/A replay evidence.
3. Only after that inspection, admit a separate fresh three-cycle native gate. Preserve failures and diagnose them before changing another numerical contract.
4. If the short gate completes and observations support it, define the next full-horizon comparison. Retain the frozen mean/waveform criteria and inspect full signed spectra independently. Do not equate passing a short gate or a mean screen with removal of the oscillation.

The accepted quarter-step CSV records cold state 0 followed by the four native quarters of the final accepted trial, once each. It therefore exposes structural frequencies through 32 kHz at this declared time resolution. Trial archives retain the separate rejected and repeated trials.

## Limits

This remains a fixed-body effective 1 mm beam and reduced membrane map. It is not a measured 25 µm polyimide/carbon-rod constitutive model. Its aerodynamic wake is inviscid UVLM with imposed marker transport, not a viscous Fluent result. No whole-aircraft, PID, path-planning or hardware-flight functionality is added. The paper's larger case matrix and physical validation remain unfinished.
