# Independent coupled backend readiness

`coupled_backend.run(output, steps_per_cycle=320, cycles=12,
interval_limit=None, policy_path=...)` executes the new prospective endpoint
coupling implementation. It does not acquire locks, set caches, admit resources
or retain a controlling process: the external driver owns those responsibilities.
New output must stay within `coupling_refinement/v2` on D: and must not exist.
Only the source-bound prospective policy is accepted. The frozen configuration
is reused with only the requested steps-per-cycle/cycle-count time fields changed.
An explicitly limited prefix is labeled separately from a full research horizon.

The backend initializes both unchanged native structural beams, initializes and
accepts aerodynamic frame zero once, and maps its exact native panel loads into
the accepted generalized starting loads. For each later interval it constructs
one checkpointed structural interval and delegates same-time convergence to the
independent `solve_interval` helper. That helper owns one `begin_endpoint`, does
not accept, and supplies the final unchanged native aerodynamic loads. The
backend calls `aero.accept()` once after successful declared residual gates.
It checks that commit leaves both signed wing wrenches and mapped generalized
loads bit-for-bit unchanged.

At physical interval indices 0 and 320, when included in the requested horizon,
the backend repeats the same actual four-quarter structural trial twice from
the interval's single checkpoint. It compares every returned top-level numeric
snapshot array and the native step/time per wing at all four quarters. It then
restores and compares every returned state array against the accepted starting
state. Guard/log metadata is excluded because the native output byte offsets
identify distinct real calls. No `checkpoint_probe` command is used and no
accepted physical time advances during the proof. Any failure terminates the
experiment and preserves the failed trial; it does not restore and continue.

All accepted raw aerodynamic snapshots, native structural states and load-transfer
evidence are streamed to gzip. All controller callback evidence is separately
streamed to gzip, including structural requests/returns before an aerodynamic
evaluation can fail. Trial snapshots export no wake geometry. Every twentieth
accepted endpoint exports wake geometry; every internal solve still retains all
configured native wake rows. `history.csv` preserves all six signed total and
per-wing loads, actual beam-Z response and maximum acceleration per wing,
coupling iterations and native linear backward error. No surrogate force or
pressure field is created.

The owned worker context is closed before its actual exit and container-absence
receipt are recorded. Failures preserve the last controller result, last native
states, generalized loads and partial trial. Counts distinguish committed native
intervals from successfully recorded frames. Completion means the requested
execution horizon returned under these observation checks; it does not certify
positive native structural convergence, temporal refinement, bounded full FSI
response or physical PI/CFRP membrane accuracy.

Executed import check: actual exit 0 (`facaee`), no solver launch. Executed
`test_coupled_backend.py`: eight manufactured orchestration tests passed, actual
exit 0 (`7b2e1a`, repeated after the prospective origin-invariant controller policy
update), no Docker or native numerical engine used. The tests cover
single commit and signed-load preservation, explicit prefix labeling, wake-export
cadence with unchanged internal wake count, failure closure without acceptance,
commit-force mutation detection, four-quarter replay at interval 320, detection
of an acceleration-only mismatch, invalid-prefix rejection before launch and
engine-free import. These are source/mock results, not a native simulation.
