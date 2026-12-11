# Fresh 640-step component isolation — prepared, not executed

This independent copy diagnoses the unresolved 4–8 kHz response in the closed
same-time family. It changes no frozen V1/V3/OPS source, native kernel, material,
damping or numerical acceptance threshold. Source/mock checks do not establish
native success. Root review and one retained native command are still required.

The serial driver first runs a **new aerodynamic-only** 25 Hz, 640-interval/cycle,
12-cycle computation with 20×8 panels per wing and two physical wake periods
(1280 retained rows). It retains the joint two-wing all-ring interaction matrix,
signed native panel and per-wing six-component loads, local BDF2 diagnostics and
actual geometry. Only live elastic beam-Z feedback is fixed to zero; analytic
flap, feathering and empirical camber remain. This is not a flat rigid-wing model.

The second computation starts a fresh pinned SHARPy worker and replays **that new
computation's actual generalized endpoint loads**. At interval n, its four
requests are exactly `(1-j/4)*Q_n + (j/4)*Q_(n+1)` in the retained material
coordinates. Q_0 comes from native aerodynamic frame 0, as in OPS initialization;
initially zero native-applied structural load is not substituted for Q_0.
No raw aerodynamic force is remapped at intermediate phases. The same load map
has generalized Q=J-transpose*f independent of the beam-node positions; those
positions additionally enter the represented-wrench/reaction diagnostics.

The copied V1 held-load driver was replaced prospectively to match V3's accepted
endpoint load convention and four-quarter ramp. The native beam/forcing kernels,
initial frame motion, gravity/inertia assembly and observation guards remain
unchanged. Native output is invalidated on failure. This open-loop isolation
does not perform fluid/structure iterations or return displacement to the aero
solver. The structural state will differ from the coupled case by design.

Clocks use integer native quarter-step products: aerodynamic time `(4*n)*(h/4)`
and quarter time `(4*n+j)*(h/4)`. Here h=0.0000625 s, structural step=0.000015625 s,
7680 aero intervals/7681 frames, and **30720 paired structural advances** (each
advances both native beams). Aero sampling is16000 Hz/Nyquist8000 Hz; actual
structural sampling is64000 Hz/Nyquist32000 Hz. Checkpoint replay is requested
before native quarter steps1 and2561. No positive native convergence flag is
available; finite output/absence of explicit native errors is a distinct check.

The compact structural CSV preserves existing per-wing maxima and adds actual
signed tip displacement-Z, velocity-Z and acceleration-Z from the returned last
beam node. These fields are not envelope spectra. Full raw states remain stored.
An independent postprocessor lives under `analysis/`, which is excluded from all
runtime source bindings and must require new actual suite exit0/worker closure.

Run a source-only plan with the retained native Python and explicit finite
positive `--aero-wall-budget-s` and `--structure-wall-budget-s`. Add `--launch`
only after root readiness review. The saved10800s dry plan is prospective only;
actual operational wall budgets are chosen explicitly at launch and recorded
separately from the unchanged3600s source defaults. They affect host elapsed-time
abort guards only. The actual CLI argument list is recorded.

Fresh full UUID identities are retained in receipts, while output paths use
`runs/s_<uuid16>/a_<uuid16>` and `q_<uuid16>` so generated logs/archive paths stay
under240 characters. Admission keeps the V1 thresholds20 GiB physical memory,
18 GiB commit headroom and50 GiB D: free, with global exclusive ownership. No
archived PID/lease is reused. On failure the driver stops and preserves evidence;
it does not automatically launch another control or retry.

The original failed recordings remain unchanged. This diagnostic does not qualify
the effective1mm beam against the real25µm PI/CFRP wing, establish viscous CFD,
or add aircraft/PID/path planning.
