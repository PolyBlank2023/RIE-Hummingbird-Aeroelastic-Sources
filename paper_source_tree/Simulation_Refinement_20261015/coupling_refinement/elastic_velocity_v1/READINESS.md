# Elastic-only native-velocity candidate

This independent candidate preserves every prior executed source and recording.
It changes only the elastic contribution to native aerodynamic point movement:
the prescribed-motion finite difference remains exact; the elastic contribution
uses the native nodal Z velocity and analytic moving-basis derivative. Native
circulation derivatives, aerodynamic kernels, four structural quarters, native
checkpoint trials, load transfer, gravity/inertia and coupling policy remain as
in the frozen V3/OPS runtime. Source/mock checks do not establish native fidelity.

`run_candidate.py` admits one stage per command. `prefix` requests 32 intervals
at 640 intervals/cycle using the three-cycle configuration. `gate` requests a
fresh 640 × 3 recording only after the actual prefix command has closed at exit 0,
all case/replay/source guards pass and root supplies a scientific review receipt.
There is no automatic long run, resume, reuse of recording identities, damping or
material change. Operational wall budgets are explicit CLI inputs; the original
3600-second configuration value is retained in receipts.

The gate review JSON has schema `elastic-velocity-prefix-review-v1`, fields
`scientificReviewCompleted: true`, `admitFreshThreeCycleGate: true`, the absolute
`prefixCampaign`, and its exact `prefixExecutionReceiptSha256`. Root writes this
only after inspecting the fresh closed prefix; it belongs outside runtime source
files. A completed prefix is an implementation check, not a physical validation.

`history.csv` preserves the original 27 fields and appends six signed native tip
Z/velocity/acceleration fields. `accepted_quarters.csv` starts with native cold
state 0, then writes each of the four final accepted trial quarter states once.
At 640 resolution these quarter samples are 64 kHz. Each trial retains exact
motion input evidence in addition to the native states and all six signed loads
for both wings. Same-clock rate-only A/B/A probes run before acceptance at
endpoints 1, 2 and, for a sufficiently long gate, 1280/1281 across wake wrap.

Example dry plan (no native launch):

```powershell
& 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B ./run_candidate.py `
  --stage prefix --wall-budget-s 1800 `
  --closed-family-campaign '../family_ops_v1/runs/f_810927821fe14190' `
  --closed-component-campaign '../components640_v1/runs/s_e311cb4dec62484b'
```

Root alone owns `--launch` admission and the retained command. All generated
paths are checked below 240 characters. The global campaign locks, fresh D: cache,
physical-memory/commit/storage admission, full source bindings and actual worker
exit/absence checks remain required. `analysis/` is excluded from runtime bindings.

The effective beam is not a measured PI/CFRP membrane. UVLM wake diagnostics do
not establish viscous CFD accuracy, numerical stability, physical validation or
hardware performance. Native prefix and gate results remain pending until run.
