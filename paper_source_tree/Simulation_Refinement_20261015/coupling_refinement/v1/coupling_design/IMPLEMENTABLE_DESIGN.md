# Same-time fixed-rig coupling design, 2026-10-15

Status: source review and an engine-free transaction-ordering prototype only. No
native execution, no edits to frozen runtime, and no claim of improved stability.
Native component tests and checkpoint replay proof must determine admission.

## Exact current behavior and usable seams

All paths below are relative to
`experimental_bdf2/v4/runtime_revision/01_sources/donor_native` unless stated.

- `experiments/ptera_mujoco/upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py:608`
  `_evaluate_step_aerodynamics()` explicitly supports repeated aerodynamic
  evaluation at the same step. It resets current working arrays, collapses
  current/previous geometry, assembles the full interacting influence matrix,
  solves circulation and computes native dimensional signed panel wrenches.
  It does not shed a successor wake, shift Gamma history, or capture BDF2 points.
- The same file `:541` onward currently evaluates, captures accepted BDF2 points,
  invokes the next-geometry callback, sheds the wake, then shifts Gamma histories.
  Thus the streaming callback is too late to iterate its *current* accepted
  geometry. Repeatedly calling the existing `run()` is not a restart API.
- `_initialize_panel_vortices_at(step)` at `:3341` writes current bound corner
  arrays from the current problem and reads previous accepted geometry for the
  trailing-edge ring extension. It can rebuild a fixed-step candidate.
- `modern_external_finite_core_prescribed_transport.py:48` onward overrides only
  wake-marker transport. Its native predecessor-based `_populate_next_airplanes_wake()`
  builds an endpoint wake from accepted predecessor Gamma and old wake. The new
  wake's front point row follows candidate endpoint bound trailing-edge geometry.
  Older point rows are predecessor points translated once by constant marker
  velocity times dt. Gamma, core radius, ages and truncation retain native rules.
- `native_bounded_transport_runtime_20261003.py:137` onward forbids any backward
  authoritative `_current_step`, including n+1 -> n -> n+1. Its adjacent problem
  and mesh histories are append-only. Replacing them with unrestricted lists or
  disabling the guards is not an acceptable implementation.
- Upstream `free_flight_unsteady_ring_vortex_lattice_method.py:182-325` has useful
  `freeze_substep`, `evaluate_trial_aero_loads`, `restore_substep` APIs. They rewind
  step context and target body/OperatingPoint changes. They cannot be installed
  unchanged into this bounded BDF2 external two-wing geometry branch.
- `scripts/experimental_bounded_beam_state.py` supports last-step checkpoint and
  restore. Its timestep object is copied, but dynamic-input slots are not copied;
  each subsequent advance must overwrite the corresponding slot. Equivalence of
  hidden solver/native working state after restore requires real native proof.
- `scripts/experimental_bounded_sharpy_worker.py` invalidates the complete worker
  after a failed paired update, correctly preventing restoration/reuse after one
  wing advances and the other fails. No exception recovery may bypass that rule.
- `v5_app/load_transfer.py:86` distributes all six signed panel wrench components
  into equilibrated corner forces, then uses the actual geometry-Jacobian
  transpose. Only work-conjugate generalized beam-Z loads are applied; other
  components remain reported prescribed-constraint reactions. Preserve this map.

## Minimal new adapter: monotonic endpoint transactions

Create a fresh source branch, new method ID, exact copied-source hashes and new
output identities. Do not relabel a new interval discretization as the old model.

1. Initialize and solve step 0 as the pinned cold start. Publish it once. Freeze
   its geometry, point sets, Gamma and zero wake. Checkpoint both beams.
2. For interval n -> n+1, freeze accepted n structure, both panel/mesh geometries,
   Gamma_n, Gamma_(n-1), the two accepted BDF2 point sets, wake point grids, wake
   circulation/core arrays and physical OperatingPoint. These are read-only
   transaction sources; hash/assert their values around every trial.
3. Expose one *pending* n+1 problem and mesh slot. Advance the authoritative aero
   index to n+1 exactly once. Add an explicit replacement operation valid only
   for that pending slot. Preserve ordinary native arrays and the existing
   monotonic access guard. Record accepted-prefix and pending-slot counts
   separately; never call a pending endpoint an accepted recording.
4. Restore the structural checkpoint before every iteration. For a guessed
   endpoint generalized load Q_end, advance four real SHARPy quarter steps from
   n to n+1. At quarter j use Q_j=(1-j/4) Q_n+(j/4) Q_end. These quantities are
   work-conjugate loads for the same material beam-Z coordinates, so interpolate
   those scalars, not world force magnitudes or differently rotated vectors.
   Actual frame velocity/acceleration is evaluated at each quarter timestamp.
   This declared time-varying interval load differs from the old held-load rule.
   Do not claim full second-order coupled accuracy from interpolation alone.
5. Reconstruct both endpoint meshes from the returned native beam-Z coordinates
   and analytic endpoint phase. Replace only the pending n+1 problem/mesh.
   Call `_initialize_panel_vortices_at(n+1)` directly to overwrite all current
   bound corners; do not let `initialized_steps` suppress candidate rebuilding.
6. Rebase the endpoint wake from the frozen accepted predecessor. A feasible
   implementation is a separate predecessor wake-builder context with explicit
   accepted-n attributes, sharing only the native histories owned by the main
   solver. The helper remains at n; authoritative history owner remains n+1, so
   accesses to n/n+1 are legal without rewinding the authoritative clock.
   Call the existing native prescribed-marker `_populate_next_airplanes_wake()`
   on this helper. Its destination is the candidate n+1 problem/arrays. The
   helper must have accepted n airplanes, bound Gamma, wake Gamma, bound/wake
   core/age arrays, physical op and ambient, reference metadata and zero body
   rotation. A blind `copy.copy` without auditing these fields is insufficient.
   Every trial must derive from the *same* frozen n input. It must never age an
   earlier trial's wake or use trial Gamma to seed its own newly shed row.
7. At fixed n+1, main solver sets last Gamma=Gamma_n, second-last=Gamma_(n-1).
   Leave BDF2 last-capture step n and accepted point cache unchanged. Invoke
   `_evaluate_step_aerodynamics()` and transfer actual full signed endpoint
   panel wrenches to generalized Q_new. Read diagnostics without the existing
   session's accepted-frame recorder, whose cache-capture assertion is premature.
8. Compute componentwise load residual Q_new-Q_end and interface geometry change
   from the previous iteration. Use explicit absolute+relative tolerances fixed
   before native tests. Keep left/right and signed components separate. Record
   every trial and residual. Numerical relaxation changes the *guess* for the
   next iteration, never the accepted final native forces or material damping.
9. On convergence, keep the successful structural endpoint, current geometry,
   and current actual native panel outputs. Capture BDF2 current points exactly
   once, publish one accepted frame, then shift accepted Gamma once. The n+1
   wake generated from n is committed as the new accepted wake; do not run an
   additional n+1 wake advance until preparing the next physical interval.
10. On exhaustion or any native failure, preserve all attempted substeps and
    residuals, mark the interval unaccepted and end the run. If the worker is
    invalidated, close it; do not attempt rollback and continue. Do not publish a
    partly converged endpoint or use it as later BDF2 history.

## Structural solve success is an independent requirement

Finite returned arrays and correct timestamps are necessary, not sufficient.
The existing BeamState checks pos, pos_dot, psi, q and dqdt for finiteness but
does not inspect a positive native convergence result. A new branch must bind
the actual pinned SHARPy/Fortran success mechanism and fail the protocol if
native nonlinear convergence or linear factorization fails. Do not infer
success from Docker exit 0 or silence on stdout, and do not add an arbitrary
physical-state cutoff as a substitute. A captured explicit native failure
message/status can invalidate the worker immediately; incomplete positive
status instrumentation must remain labelled unqualified.

## Required short proofs before a coupled native campaign

- Native structural replay at startup and after a complete flapping cycle:
  checkpoint, one interval, restore, identical interval; compare all returned
  positions, rotations, q/dq/dqddt, frame motion and applied nodal loads; ensure
  later state remains identical. Include paired-failure invalidation.
- Aero transaction at startup, three-level BDF2 use, and wake-cap wrap: repeat
  identical n+1 geometry three times from identical n; identical Gamma, all six
  panel/wing wrenches, wake coordinates/Gamma/cores/ages and derivative arrays.
  Accepted predecessor input hashes must stay unchanged.
- Distinct candidate geometry A -> B -> A at fixed n+1: A outputs reproduce
  exactly and trial B leaves no history. One final accepted point capture and
  one Gamma shift only. Existing finite-core and marker-transport checks remain.
- One-iteration prescribed-geometry reference against the frozen original native
  output for the same time discretization: isolates adapter implementation from
  the intentionally changed structural interval integration rule.
- A short coupled gate first; fresh complete 12-cycle runs and unchanged mean/
  waveform comparisons only after component and transaction evidence passes.
  Report spectral growth separately; completion or average-force agreement
  alone does not qualify numerical stability or physical membrane accuracy.

## Prototype delivered here

`transaction_ordering_prototype.py` is intentionally engine-free. It enforces
restore-before-trial, one fixed endpoint index, explicit native convergence,
signed component residuals, convergence-before-commit and abort-on-failure.
Five tests passed with actual process exit 0 (tool chunk 049fc0). It is not a
native adapter and supplies no physical stability evidence or tuned tolerances.
