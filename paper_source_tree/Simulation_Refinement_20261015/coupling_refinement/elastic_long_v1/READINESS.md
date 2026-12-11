# Conditional twelve-cycle diagnostic

`run_long.py` calls the exact frozen `elastic_velocity_v1/coupled_backend_elastic.py`
with 640 intervals/cycle and 12 cycles. It does not copy or modify numerical
components. Outputs remain under that original backend's permitted D: directory:
`elastic_velocity_v1/runs/l_<fresh UUID16>/c_<fresh UUID16>`; receipts retain full
UUID identities. Existing recordings and active source files remain unchanged.

No dry plan or launch is admitted until the fresh three-cycle gate has actually
exited zero, released ownership, recorded 1920 intervals/1921 endpoints/7681
quarter rows, closed its native worker at exit zero with absence confirmed, and
completed both checkpoint and rate-only replay ledgers. Root must then supply a
review JSON with schema `elastic-velocity-three-cycle-review-v1`,
`scientificReviewCompleted: true`, `admitFreshTwelveCycleDiagnostic: true`, the
absolute `gateCampaign`, and its exact `gateExecutionReceiptSha256`.

Once that evidence exists, root can invoke `run_long.py --gate-campaign <path>
--gate-review <review.json>` for a dry plan. Adding `--launch` admits one fresh
retained command, with no automatic next case or resume. This source preparation
does not supply a review or claim the three-cycle gate has passed.

The wrapper records an 86400-second operational abort guard; the original
configuration value remains 3600 seconds. Admission requires at least 8 GiB
available physical memory, 6 GiB commit headroom and 50 GiB D: storage. It holds
the existing global and candidate ownership locks plus its own long-run lock,
uses fresh D: cache/temp folders, and verifies both original and wrapper source
bindings before and after the call. Numerical policy, physics, materials,
native kernels and all recorded signed-load/quarter columns remain unchanged.
Final binding verification also covers unexpected backend exceptions and saves
an explicit source-change failure. Unconfirmed worker closure forces exit 1,
a failed receipt and retention of only this command's freshly owned locks.

Source-only operational tests do not rerun the numerical tests or native solvers.
The separate analysis directory requires actual closed long-run evidence before
opening compact histories. It compares all signed aerodynamic channels with the
closed baseline and reports actual quarter-step spectra; a 64 kHz structural
baseline is unavailable unless separately recorded. Completion, numerical
screens, spectral growth and physical validation remain distinct.
