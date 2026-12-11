# Independent v3 canonical-clock repair

Status: source/mock readiness only. No v3 native execution has been launched.
V2 sources, native recordings, failed recordings and audit receipts remain
unchanged. Only runtime Python sources, the unchanged numerical policy and the
three runtime component source/docs/tests were copied. Large outputs, analysis,
old receipts, caches and nested provenance folders were excluded.

The preserved v2 failure was an exact-check false positive at aerodynamic
endpoint 10. Its actual recorded clock was `0.0012500000000000002`, while the
postcommit map was recomputed at `0.00125`. The former is one ULP later, with a
two-ULP phase difference. Independent reconstruction of the same saved raw
panels and structural states at the recorded clock reproduced both generalized
loads and the complete transfer proof bit-for-bit. Recomputing at the product
clock changed two generalized components per wing by at most
`1.0842021724855044e-19 N`. This does not show a native force change.

The independent diagnosis remains in
`v2/failure_diagnosis/commit_timestamp_ulp_20261016/diagnosis.json`, SHA256
`7c90efa045786eafc1f0edd84449e24713a9917acb19a1cd45c9dcda660d2556`.

V3 changes only implementation clock consistency, evidence serialization and
independent runtime path/version metadata:

- The authoritative accepted native integer quarter step determines each
  quarter timestamp `(native_step+j)*(dt/4)` and endpoint
  `(native_step+4)*(dt/4)`.
- Structural endpoint mesh, analytic phase, controller residual map and backend
  clock validation use that same product. The postcommit map uses the actual
  committed `timestampS`, keeping its phase/Jacobian clock identical to the
  accepted geometry.
- All root-driver receipt/lease writes sanitize MeshFrame and NumPy evidence
  with `implicit_interval.json_ready` before the unchanged common writer.
  Original failure evidence can therefore be preserved without a secondary
  serialization exception masking it.
- Paths, output restrictions, cache directory and fresh identity follow v3.
  Frozen v4 and guarded v1 dependencies are still imported from their original
  source-bound locations.

The numerical coupling policy bytes remain exactly SHA256
`2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f`.
The generalized-load and full-mesh tolerances, 40-iteration limit, Aitken bounds,
physical parameters, native aerodynamic/structural kernels, 640-row default
internal wake, all signed forces/moments and model limitations are unchanged.
The exact postcommit equality check remains exact.

Actual separate test processes passed 52 source/mock tests:

- Structural interface: 14, tool chunk `7b8ee9`.
- Controller: 16, tool chunk `6779e8`.
- Transactional aero: 12, tool chunk `edd481`.
- Backend orchestration: 8, tool chunk `d15d08`.
- Root receipt serialization: 2, tool chunk `d1352b`.

Tests include an independent manufactured endpoint-10 reproduction using the
real geometry/Jacobian/load map, multiple native-product quarter clocks,
unchanged signed-load and reaction bookkeeping, transactional guards/failures,
and serialized failure MeshFrame/NumPy evidence. No native aerodynamic or
structural solver ran in those tests. A first new manufactured test used start
index 10 instead of endpoint 10; that test assertion failed and was corrected to
start index 9. The failed tool chunk `1a3053` remains identifiable.

Next admission belongs to the root: fresh native transaction/reference A/B/A
proof, short coupled prefix, then three complete cycles and actual spectral
inspection. No earlier v2 native result is relabelled as v3 success. Full
12-cycle refinement, FSI stability, measured PI/CFRP constitutive behavior and
physical/hardware flight qualification remain unestablished.
