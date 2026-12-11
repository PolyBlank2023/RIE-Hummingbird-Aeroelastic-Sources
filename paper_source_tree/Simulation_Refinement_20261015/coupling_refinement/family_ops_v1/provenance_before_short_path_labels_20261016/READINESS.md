# Host-only operational family overlay

This independent directory preserves executed V3 sources. It copies only the
host backend and directly imports the exact V3 structural interface, aerodynamic
transaction and fixed-point controller. It uses the unchanged V3 coupling
policy, SHA256 `2e17d39cd0922a8ece62ea0dc1fc73b03f971d50207b46b3d4df3a34f843830f`.
No numerical component, physical configuration or historical result is copied
or rewritten. No native run has been launched during preparation.

`coupled_backend_ops.run(..., wall_budget_s=None)` keeps the original configured
budget as its default. A supplied value must be a finite positive number of
seconds. It changes only the host elapsed-wall abort comparison. Real
`time.perf_counter()` durations, native per-request timeouts, native numerical
kernels, physical timesteps, four structural quarters, canonical clocks,
material parameters, wake history, signed loads and numerical acceptance
criteria remain unchanged. The original resolved configuration still records
`wall_budget_s=3600`; a separate manifest field records the effective limit.

The source test normalizes only the new host argument, effective-budget
assignment, elapsed comparison and operational metadata, then requires the
complete backend `run()` AST to equal executed V3. Native replay comparisons,
load/wrench checks and closure helpers are independently exact AST matches.
Eight source/mock operational tests passed, actual process exit 0, tool chunk
`55ccb2`. They include guard boundaries on unscaled elapsed time, invalid budget
rejection, preserved source bindings, incomplete/open proof rejection and actual
retained-terminal requirements. They perform no native solve or ownership
acquisition.

`run_family.py` requires explicit CLI budgets and schedules exactly one serial
160/320/640 steps-per-cycle family, twelve cycles each. It schedules no extra
641-frame proof solely for this observational wall guard. Before admission it
requires the actual closed successful V3 proof campaign with all three gates,
the preserved closed full component campaign, exact source hashes from both
campaigns and their case manifests, actual retained exit-0 terminal receipts,
the unchanged numerical policy, the recorded V3 host-source hash and the full
frozen V4 donor/runtime closure. Guard worker/session/utility and common
admission sources are explicitly bound too.

The root must inspect the closed three-cycle native gate and actual spectral
evidence before launch. Completion is not treated as proof of FSI stability.
The root chooses operational budgets using that evidence. The following values
are prospective examples, not physical acceptance thresholds:

```powershell
& 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/run_family.py' `
  --component-sequence '<closed v1 component campaign>' `
  --proof-campaign '<closed successful V3 proof campaign>' `
  --wall-budget-160-s 10800 --wall-budget-320-s 21600 --wall-budget-640-s 43200
```

Without `--launch` this prints a plan and performs no native execution. After
closure and scientific inspection, the root supplies the chosen budgets and
adds `--launch` in one retained command, waiting for its actual exit. Each case
gets a fresh identity, independent output beneath this directory and fresh
short D: cache/temp directories. Existing global locks prevent concurrency;
the V3 lock is checked read-only and is never created or modified here.
Only locks created by the fresh family identity may be released. Any native
case failure prevents admission of the next case, preserves the failure and
requires owned worker closure before ownership release.

New backend manifest schema:
`native-same-time-coupled-family-host-operations-v1`. New metadata fields:
`numericalRuntimeRoot`, `originalConfigurationWallBudgetS`,
`effectiveOperationalWallBudgetS`, `operationalWallBudgetOverrideS` and
`operationalOverrideScope`. Existing resolved configuration, native raw records,
CSV columns and metrics remain structurally unchanged. The analyzer owner has
been informed of these fields. No prior native recording is republished.
