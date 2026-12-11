Purpose and scope
A bounded time-step control compares 100 x 100 microseconds against the existing
40 x 250 microsecond SIMPLE reference over the SAME startup interval, 0–10 ms.
The saved initial case/data, prescribed wing motion, fluid domain/materials,
SIMPLE/second-order methods, pressure flags, URFs and inner cap300 are unchanged.
The old reference passed26/40 strict residual+marker screens, not40/40.
No original case, failed field, source or result is overwritten.

Commands (Ansys bundled Python3.10, always -B)
  run_time100_pilot.py                      source/input hash preflight only
  run_time100_pilot.py --prepare            fresh16 owner; mesh-only preview; close
  run_time100_pilot.py --run-pilot --production-admission-json ROOT_AUTH.json
                                           requires separately bound root approval
The last command is NOT authorized by completing preparation alone.

Admission and reporting
At launch require available physical>=20GiB, commit>=18GiB, Dfree>=50GiB;
during fluid require commit>=12GiB. Exactly16ranks and one Fluent session.
Fresh actual IDs are recaptured and all64 rank-local wall/shadow routes proven.
One hundred mesh-only advances end at10ms; all callback/clock/positive-volume/
quality>=0.01 checks stay unchanged. Ten independent node captures include the
100us off-knot interpolation and exact2/4/6/8/10ms comparison checkpoints;
maximum nodal position error must be<=1e-12m. Own pristineT0 is reloaded and
fresh IDs/routes rebuilt before fluid. Mesh preview is not elapsed fluid time.
All four scaled residuals must be<=1e-5 AND the explicit final-global-iteration
convergence marker must occur. Finite residual misses are retained as failures
and may continue only within this bounded diagnostic; fatal/nonfinite, wrong
clock/count, mesh or settings mismatch stops immediately. Never infer full
12-cycle admission, periodic convergence, force accuracy or physical validation.
All six signed forces/moments and pressure/viscous components are recorded.
Matched physical windows, residual pass counts and unshifted loads will be
compared; no calibration or sign/threshold change is allowed.

Measured cost and constraints
The completed16rank SIMPLE40 fluid work took870.434855s (~14.5min).
A linear100step estimate is ~36.3min plus preparation/report/checkpoint overhead;
this is an estimate, not a speed measurement for100us. Actual resources are saved.
R1-06 still needs independent robot measurements for experimental mean CIs.
A short startup pilot cannot establish grid/time/domain/near-wall independence.
Historical overset scheme/order/transfer evidence remains unrecovered. The
old FFF-1.set contains sg-overset? #f, but that unlinked setup does not establish
the historical paper method. Current conformal ALE cannot close that question.

License
Fresh cfd_solve_level1/cfd_base checkout exited0 on2026-10-24; exact receipt is
under evidence/license_checkout_20261024T030950Z_277c9d. A separate fresh Fluent
session must still establish its actual license, rank count and normal closure.
