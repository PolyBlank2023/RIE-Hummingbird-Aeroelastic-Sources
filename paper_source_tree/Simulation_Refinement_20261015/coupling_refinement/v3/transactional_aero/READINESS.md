# Transactional aerodynamic adapter: source readiness only

V3 copy note: the native adapter source and kernels are unchanged from the
copied v2 component, while the surrounding structural/controller clock policy is
new. Old v2 native identity/proof receipts remain in v2 and do not qualify v3.
Fresh root-owned gates are required. This folder contains no copied old test or
native execution receipts; current whole-runtime source readiness is in the
parent directory. The probe's output path restriction follows that parent.

This new adapter imports the frozen V4 donor read-only. No native engine was
executed during implementation. It has **12 passing source/fake-engine tests**,
including the unchanged actual lazy-history guard loaded from frozen source by
AST. These tests establish protocol behavior only. Native identity, repeated
geometry, wake-cap wrapping and coupled stability remain unqualified until the
separate root-owned native probe runs and its actual outputs pass.

## API

```python
from transactional_aero import TransactionalAero

aero = TransactionalAero(
    reference_chord_m={"left": c_left, "right": c_right},
    wake_marker_velocity_world_mps=(0., 0., -2.),
    dt_s=dt, num_steps=frames, max_wake_rows=640,
    ambient_world_mps=(0., 0., 0.), diagnostics_stride=20,
    include_wake=False)
initial_accepted_raw = aero.initialize(initial_mesh_frame)
aero.begin_endpoint(predicted_endpoint_mesh_frame)  # one pending slot; no solve
trial_raw = aero.evaluate_trial(candidate_endpoint_mesh_frame)
# Repeat evaluate_trial at this SAME endpoint, after structural checkpoint replay.
accepted_raw = aero.accept(include_wake=(accepted_step % 20 == 0))
```

`initialize` solves and accepts frame 0 once. `begin_endpoint` creates one
pending problem/mesh slot and advances the authoritative aerodynamic clock by
one. `evaluate_trial` replaces that pending slot, reinitializes current bound
geometry with the native kernel, regenerates endpoint wake from the same
accepted predecessor, then invokes the unchanged native aerodynamic evaluation.
`accept` performs no new aerodynamic solve: it captures accepted BDF2 points,
snapshots native output, shifts accepted Gamma once and commits the pending
prefix. The caller must establish fluid/structure convergence before accepting.
`abort` is terminal and preserves the unaccepted pending data without rewinding
the authoritative clock. `diagnostics()` reports accepted and pending prefix
counts, source bindings and original bounded-array storage diagnostics.

The public `include_wake` property controls exported geometry only; callers can
set it between evaluations/acceptance. The `accept(include_wake=...)` override
does the same. Neither changes internal wake rows, circulation, cores or ages.

Trial output contains native panels under `wings[side]["panels"]`, per-wing and
total six signed loads, actual Gamma, and `trialTemporalDiagnostics` copied from
actual derivative returns. It does not falsely call the accepted-point recorder
before acceptance. Accepted output contains the frozen native
`experimentalTemporalDiagnostics`. Both contain actual native force-part arrays,
core arrays, wake export fields and explicit transaction metadata.

## Implementation restrictions and protections

- No native influence, load, derivative, core or wake numerical method is
  overridden. All existing lazy-array guards remain unchanged.
- A frozen predecessor helper retains its own accepted n context while all
  shared histories remain owned by the authoritative solver at n+1. Its input
  arrays are detached immutable copies; accepted resident source arrays and
  accepted wake grids are read-only. Every trial verifies source hashes.
- Source hashes cover accepted n corner/wake arrays, both accepted BDF2 point
  sets, Gamma_n/Gamma_(n-1), previous/current accepted geometry and prefix counts.
  The irrelevant n-1 native arrays may be evicted by the original history guard
  at n+1; their BDF2 point correspondence is retained in the original point cache.
- The frozen native force-part recorder rejects repeated step IDs. Only
  trial-only force-part and derivative diagnostic buffers are reset before each
  evaluation; this does not change force assembly or accepted histories.
- A failed solve, backward-error guard, source mutation or invalid clock/topology
  aborts the transaction. There is no retry using an invalidated state.
- No SHARPy process, body dynamics, PID, path planning, force clipping, sign
  changes, physical damping change or membrane law is introduced here.

## Root-owned native probe function

`run_native_probe.run(output, reference_aero_output, endpoint_count=641)` is a
function only, with no CLI or import-time execution. The root must complete the
component tests, own serial native admission, and supply fresh D: cache/temp
directories before invoking it with the retained native Python.

It requires a completed fresh aerodynamic component archive and verifies its
digest. It replays the exact recorded meshes, times and phases for frames
0..641. It checks exact accepted native Gamma, per-wing/total six signed loads,
panel fields, derivative telemetry, force-part sums, mutual-induction diagnostics
and backward-error telemetry against the reference. At endpoints 1,2,3,640,641
it evaluates A/B/A using a 1 micrometre right tip trailing-edge perturbation,
requiring identical actual native A outputs including wake coordinates,
circulation, core radii and ages, while accepted source hashes remain unchanged.

All accepted snapshots, attempted A/B/A snapshots, check lists and any failure
are preserved. Prefix identity is a narrowly scoped implementation result and
does not establish coupled stability, material accuracy or flight qualification.
