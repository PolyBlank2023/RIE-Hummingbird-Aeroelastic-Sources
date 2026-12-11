# Fresh short gate after the exact preserved V3 host timeout

The original V3 command exited 1. Its 641-endpoint transaction proof and six
interval prefix completed; the three-cycle run stopped at 933/960 accepted
intervals solely because the 3600-second host guard expired before a new
physical interval. Its final returned endpoint converged in four iterations;
the owned worker exited 0 and was confirmed absent. The failed V3 result stays
failed and unchanged.

Old operations source/readiness files are preserved in
`provenance_before_timeout_gate_20261016`, with a source preservation receipt.
The old `source_readiness.json` is retained. Current readiness is separately
recorded in `source_readiness_timeout_gate_v2.json`.

`run_short_gate.py` schedules exactly one **fresh** 320-step, three-cycle case
with a 7200-second operational guard using the existing unchanged operations
backend. It initializes new states and ownership; it cannot resume interval
933. It does not repeat the 641-frame native proof solely for the host guard.
The original configuration still records `wall_budget_s=3600`; the separate
effective guard is 7200. Physics, numerical policy, all native kernels and
acceptance conditions remain unchanged.

Before admission the launcher verifies the actual ended V3 exit-1 receipt,
released ownership, all canonical source bindings, both completed native gates,
the exact `TimeoutError` type/message, 933/934/960 counts, final four-iteration
converged endpoint and native observation guards, saved worker exit-0/absence,
the preserved components' actual exit-0 closure and full source bindings. Any
other native failure or incomplete ownership rejects this operational exception.
Read-only validation against the actual closed V3 evidence passed (exit 0,
tool chunk `cb91b4`); no native work ran during that validation.

Fresh short-gate command, root-owned retained execution only:

```powershell
& 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/run_short_gate.py' `
  --component-sequence '<preserved closed v1 component campaign>' `
  --proof-campaign '<preserved timeout-only V3 proof campaign>' `
  --wall-budget-s 7200 --launch
```

Without `--launch` it prints a plan. The root must wait for the actual exit and
save the actual retained terminal. Only a new successful closed gate containing
960 accepted intervals/961 frames qualifies the replacement horizon.

The family command additionally requires `--short-gate-campaign` pointing to
that actual successful closed run. Its prerequisite metadata preserves the
original V3 failure and separately identifies `replacementShortGate`. Family
operational budgets remain explicit CLI arguments chosen by the root. No family
launch occurs here and completion is not silently equated to FSI stability.

Twelve source/mock tests passed, process exit 0, tool chunk `aa438a`: operational
guard/source equivalence, exact timeout-only exception, rejection of native
failure/unconverged endpoint/open worker/wrong terminal, and a separately closed
complete fresh replacement gate. No native solver ran during preparation.
All root runtime Python files are finalized before source admission; later
analysis may be written only beneath the excluded `analysis` directory.
