# Viewed matched coupling comparison

The closed recordings share the same physical setup and native kernels: 25 Hz, 0.125 ms native step, four 0.03125 ms structural quarters, 20×8 wing panels and 640 wake rows. The requested horizons differ, so this comparison uses only their common first three complete cycles. Coupling policy and endpoint-clock handling also differ.

| Cycle | Held-load coupling, later failed (mN) | Same-time iterative coupling (mN) |
|---|---:|---:|
| 1 | 7.727870 | 7.753501 |
| 2 | 1.042018 | 0.076049 |
| 3 | 2.387248 | 0.036887 |

Values are inclusive 3.0–3.5 kHz total signed-Fz band RMS, using identical 21 native Fourier bins and 320 original samples per cycle; no window, filtering, detrending or resampling.

Cycle 3 RMS is **64.7 times lower** in the iterative recording. Cycle 1 RMS is slightly higher; this is not a uniform improvement across every cycle. The old recording failed later, after the three cycles compared here. This remains a descriptive numerical comparison, not proof of a unique cause, full twelve-cycle stability or physical PI/CFRP wing accuracy.

![Viewed matched coupling comparison](matched_coupling_first_three_cycles_layout2.png)

The vector figure, all six signed total-load traces, complex spectra, detailed basis checks and original-input SHA256 bindings are retained alongside this report.
