# Actual failed v2 commit check: read-only reconstruction

The three-cycle native run remains failed and incomplete. It committed 10
physical intervals but recorded only frames 0–9; the exact generalized-load
comparison rejected the unrecorded endpoint 10. This diagnosis does not turn the
run into a completed result or establish stable coupled physics.

The persisted endpoint trial uses `t_start + dt`, whereas the backend repeats
the map at `step * dt`:

| Quantity | Recorded value | Binary64 hex |
|---|---:|---|
| Trial time / interval start + dt | 0.0012500000000000002 s | `0x1.47ae147ae147cp-10` |
| Backend product / native structural time | 0.00125 s | `0x1.47ae147ae147bp-10` |
| Trial phase | 0.19634954084936213 rad | `0x1.921fb54442d1ap-3` |
| Phase from backend product | 0.19634954084936207 rad | `0x1.921fb54442d18p-3` |

The times differ by one binary64 ULP, `2.168404344971009e-19 s`. The phases differ
by two ULPs. Re-evaluating the unchanged frozen load-transfer map using only the
recorded native panel forces/moments and structural state demonstrates:

- At the recorded trial time, both wings' generalized loads and the entire
  transfer-proof dictionaries reproduce the recorded result bit-for-bit.
- At the backend product time, two generalized Z components differ in each
  wing. The maximum difference is `1.0842021724855044e-19 N`, one ULP at those
  component magnitudes. This reproduces the exact comparison failure without
  initializing or executing any aerodynamic or structural solver.
- All checked original admitted source bindings still match the failed run's
  manifest. No original source, receipt or raw result was edited.

The native dimensional panel-force/moment inputs are identical in these two
map calls. The source's earlier exact per-wing six-signed-wrench comparison had
passed before its later generalized-map exception. A separate committed raw
snapshot of frame 10 was not persisted, so this diagnosis does not claim a direct
comparison between two independently saved trial/committed snapshots.

The supported explanation is an inconsistent floating-point endpoint-time
re-evaluation, rather than evidence that accepting the aerodynamic transaction
changed its native dimensional loads. A separate prospective version should
derive every physical endpoint and quarter time from one integer clock and use
the recorded accepted timestamp when repeating the map. The exact load
comparison can remain unchanged; no relaxed threshold, damping change or load
adjustment is needed for this bookkeeping repair.

`derive_diagnosis.py` executed with actual exit 0, tool chunk `2c99b7`. It imported
only frozen geometry/kinematics/load-transfer helpers; PteraSoftware was not
imported, and no native solver or Docker command was executed. `diagnosis.json`
SHA256 is `7c90efa045786eafc1f0edd84449e24713a9917acb19a1cd45c9dcda660d2556`.
