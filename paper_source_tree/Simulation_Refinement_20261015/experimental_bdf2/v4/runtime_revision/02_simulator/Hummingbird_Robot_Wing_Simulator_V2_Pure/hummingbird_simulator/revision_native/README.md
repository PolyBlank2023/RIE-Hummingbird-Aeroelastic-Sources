# Independent experimental BDF2 native port

Prepared source, no BDF2 native result. This is a real-file copy of the previous fixed-vehicle native port and donor closure. Its new schema, method branch, source manifests and fingerprints distinguish it from the frozen first-order source and all existing recordings. It adds no vehicle/PID/path-planning function.

The actual native PteraSoftware assembly uses the v2 causal BDF2 point/Gamma equations, with native zero/backward startup. Read-only instrumentation captures the actual derivative return arrays and five native force/moment local contributions, including the unchanged unsteady collocation-point moment. The recorder consumes those captured arrays after accepted point capture and before successor geometry. It does not rerun or reconstruct the aerodynamic force law.

The private bounded adapter explicitly accepts a positive caller-declared dt and retained wake-row count, with strict new source hashes, method inventory and import guards. Its ten allocation expressions and native-history read/eviction guards are unchanged. A separate small point cache supplies accepted n−2 positions; no historical native arrays are silently recreated. The copied backend calls this declared adapter directly, without the previous constructor-bypass subclass.

Four held-load real SHARPy substeps, effective beam mass/stiffness/BC, moving-frame/gravity inputs, geometry, load transfer, signed six-component loads and wake/Gamma cancellation are retained. The method is not claimed to be second order as a whole coupled system. The effective beam still does not consume the author's PI-film thickness or saved CFRP rod geometry as a physical constitutive model.

Use only the guarded `runtime_revision/scripts/run_bdf2_case.py`, with an explicit owned config. Its default is a dry plan; `--launch` requires root-coordinated ownership after existing native work exits. A fresh recording is not a successful numerical/physical qualification. See the v3 README and branch manifest for the qualification route.
