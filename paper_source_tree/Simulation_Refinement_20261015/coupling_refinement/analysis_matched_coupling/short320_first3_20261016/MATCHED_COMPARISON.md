# Matched three-cycle coupling comparison

Closed native histories use the same physical configuration, 0.125 ms aerodynamic step, four 0.03125 ms structural quarters, 20×8 panels per wing and 640 retained wake rows. The same pinned SHARPy image and frozen donor aerodynamic/geometry/load-transfer kernels are source-bound. Resolved configuration differences are confined to requested run horizon (12 versus 3 cycles). The coupling policy, canonical endpoint-clock handling and observation/export machinery differ.

| Cycle | Held-load coupling, later failed (mN RMS) | Same-time iterative coupling (mN RMS) | Old / new |
|---|---:|---:|---:|
| 1 | 7.727870 | 7.753501 | 0.997 |
| 2 | 1.042018 | 0.076049 | 13.702 |
| 3 | 2.387248 | 0.036887 | 64.718 |

For cycle 3, inclusive 3.0–3.5 kHz vertical-force RMS is **64.7 times lower** in the iterative run. Both endpoints of the frequency band are included: the same 21 native bins from 3000 through 3500 Hz in 25 Hz increments. Each spectrum uses 320 original samples per cycle with the repeated endpoint excluded; no filtering, window, detrending, resampling or sign modification. All six signed total-load traces and complex spectra are retained in CSV.

The old recording failed later at approximately 0.34225 s; it had not failed during the first three cycles shown. The new three-cycle recording completed, but neither this comparison nor its smaller cycle-3 band establishes twelve-cycle stability, a unique cause of the original instability, physical wing flutter or a validated polyimide/carbon-rod membrane. The new cycle-1 band is slightly larger, so the improvement is not uniform across every cycle. No new acceptance threshold is introduced.

![Matched coupling comparison](matched_coupling_first_three_cycles.png)
