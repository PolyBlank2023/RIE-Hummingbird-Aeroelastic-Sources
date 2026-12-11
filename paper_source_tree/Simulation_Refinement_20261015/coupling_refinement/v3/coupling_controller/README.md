# Prospective same-time interval controller

`implicit_interval.solve_interval(interval, aero, interface, acceptedStates,
startLoads, on_trial=None)` contains no native engine import or execution code.
It coordinates the supplied structural and aerodynamic objects under the
unchanged prospective `../coupling_policy.json`, SHA256
`2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f`.

This independent v3 copy chooses its endpoint clock with the single native
quarter-step product `(accepted_native_step+4)*(dt/4)`, matching the structural
frame and its native worker clock. V2 sources, failed recordings and receipts
are preserved. No old native result qualifies this new clock arithmetic.

The caller constructs one fresh checkpointed `FixedStructuralInterval` at the
accepted physical time. The aerodynamic transaction must still be **accepted**
at entry. This helper owns `aero.begin_endpoint(frame)` once, after the first
structural trial returns the endpoint frame. It then calls `evaluate_trial` for
each trial geometry at that same pending endpoint. It never calls `aero.accept`.

The first endpoint guess is the exact accepted-start nodal load. Four structural
quarters and linearly interpolated interval loads belong to the supplied interval
implementation. Their requests/states are recorded without substitution.

Both convergence gates must pass:

- Every material generalized Z-load component satisfies
  `abs(Qnew-Qguess) <= 1e-9 N + 1e-6*max(abs(Qnew),abs(Qguess))`.
- Every coordinate of both actual complete wing meshes satisfies
  `abs(Xtrial-XpreviousTrial) <= 1e-9 m + 1e-6*max(abs(Xtrial-CG),abs(XpreviousTrial-CG))`.
  The first trial has no previous mesh and always fails this geometry gate.

The relative geometry scale uses the fixed reference CG, so a common world
translation of the wing and CG does not change the criterion. Absolute residuals
remain differences of the actual WORLD mesh coordinates. The CG must be a finite
three-vector and remain exactly fixed across same-endpoint trials; this is checked
before each native aerodynamic evaluation. Numerical tolerances remain unchanged.
The earlier unexecuted controller, policy, tests, README and test receipt remain
preserved in the original v2 `provenance_before_origin_fix` directory; historical
provenance was not copied into this independent runtime.

Vector Aitken uses the concatenated independent left/right material Z residual
vectors. Initial numerical relaxation is 0.2, bounded to [0.01,1.0]. If two
residual vectors are identical, the previous relaxation is retained because the
Aitken denominator is zero. A nonfinite dot product/proposal terminates the
interval. Relaxation changes only the **next input guess**. It does not alter
accepted native aerodynamic forces, material damping, solver settings or loads
reported as a result. Nonzero nodal load components outside retained Z are
rejected exactly; they are never silently dropped.

The callback receives JSON-safe events:

1. `trial_start`: the guess, accepted-start loads/states, endpoint clock/phase.
2. `structural_trial_returned`: every actual quarter request/state plus endpoint
   mesh, persisted before the next native aerodynamic call.
3. `trial_complete`: actual structural record, untouched native aero snapshot,
   exact mapped loads/transfer evidence, full residual vectors/meshes and gates.
4. `interval_failed`: all available partial trial data and exception evidence.

Persist callback events immediately. Callback write errors terminate the interval.
`CouplingFailure.evidence` also carries the last preserved partial/completed
record. On any failure or 40-trial exhaustion, the helper marks the structural
interval/session unusable and aborts the aerodynamic transaction. It makes no
further native evaluation or structural restore after that failure.

On success it returns `finalTrial`, `nativeStates`, `Qnew`, `QguessUsed`, `raw`,
`transferProof`, `iterations` and `diagnostics`. `Qnew` is the unchanged final
native-aero-derived generalized load; `raw` is the original final native snapshot
object. The caller must preserve that evidence, call `aero.accept()` exactly once
and retain the final structural endpoint before constructing the next interval.
The native structural endpoint was calculated with `QguessUsed`; the reported
residual proves its declared agreement with `Qnew`, without snapping state.

The executed source/mock tests use an independent algebraic FSI problem
`x=Q`, `Q=b+A*x` and compare against `(I-A)^-1*b`, including a case for which
ordinary unrelaxed Picard diverges. They also check force signs, same-endpoint
replays, first-trial rejection, whole-mesh drift, terminal 40-iteration exhaustion,
partial native failures, evidence persistence failures and prohibited non-Z loads.
Independent translated-world/CG tests check matching residual scales and iteration
counts; invalid or changing CG references are rejected before aerodynamic calls.
They import no PteraSoftware or SHARPy engine. These tests do not establish native
transaction equivalence, native stability, full coupled temporal order or
physical PI/CFRP-wing accuracy.
