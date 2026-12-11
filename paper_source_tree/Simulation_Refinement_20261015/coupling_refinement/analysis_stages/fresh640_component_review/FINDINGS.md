# Fresh640 component isolation: independent compact review

The fresh prescribed-aerodynamic upper band decreases, and the one-way
structural **8300 Hz feature decreases from cycle 3 to 12**. This differs from
the increasing 7700 Hz feature in the separate closed coupled recording.
It narrows the investigation toward the live coupling/kinematic path; it does
not establish a unique cause, validate a proposed correction, or qualify full
FSI stability. No physical material or damping change follows from this review.

Actual native command exit 0: `c36d22`; actual strict analysis exit 0: `3c60ac`.
The fresh suite completed 7681 aerodynamic frames and 30720 structural quarter
steps, released ownership and recorded native worker exit 0/confirmed absence.
Source readiness, direct runtime source bindings, output bindings, exact endpoint
ramp and cold-start load convention agree. Original sources/results were not
edited. This independent review used compact derived arrays/reports only and
actually exited 0, chunk `b9bcdc`; no native run or huge archive read occurred.

## Fresh aerodynamic results

Inclusive 4–8 kHz RMS decreases from cycle 3 to 12 in all 18 signed
total/left/right force/moment channels. The exact values and units are in
`all18_aero_upper_band_growth.csv`; the C12/C3 ratios are:

| Component | Total | Left | Right |
| --- | ---: | ---: | ---: |
| Fx | 0.510427 | 0.510427 | 0.510427 |
| Fy | 0.913278 | 0.0967305 | 0.0967303 |
| Fz | 0.0221470 | 0.0221470 | 0.0221470 |
| Mx | 0.912454 | 0.0241512 | 0.0241512 |
| My | 0.571887 | 0.571887 | 0.571887 |
| Mz | 0.894102 | 0.720404 | 0.720404 |

Cancelled net Fy/Mx/Mz remain tiny; their ratios should be read with their
absolute magnitudes. Total Fz band RMS is `5.82447529e-7 → 1.28994683e-8 N`.

## Signed native structural spectra through 32 kHz

These are actual signed material-A tip Z, velocity and acceleration, not maxima
used as surrogate signed signals. Full spectra use 2560 actual quarter samples
per cycle, 64 kHz sampling and 32 kHz Nyquist. The recorded first sample offset
is **h_s = 1/64000 s** and was preserved. Both wings closely agree; left values:

| Quantity | Full 0–32 kHz RMS, C3→C12 | Largest full-spectrum bin | Largest bin at/above 8 kHz |
| --- | --- | --- | --- |
| Tip Z | 105.8083→105.7925 µm | 25 Hz:105.3813→105.3726 µm | 8300 Hz:27.4472→9.02307 nm |
| Tip velocity Z | 39.6480→38.9182 mm/s | 575 Hz:26.4756→26.7288 mm/s | 8300 Hz:1.18040→0.527170 mm/s |
| Tip acceleration Z | 287.518→255.610 m/s² | 3350 Hz:196.704→174.378 m/s² | 8300 Hz:63.6151→31.2006 m/s² |

The 8300 Hz bin C12/C3 ratios are **0.328743 / 0.446604 / 0.490459** for Z/V/A.
The 8.0–8.5 kHz band ratios are **0.147728 / 0.497615 / 0.490554**. The
acceleration band decreases across all twelve recorded cycles; displacement
contains strong beating/window sensitivity, so it should not be called a
monotonic modal envelope. Bins at 8275 and 8325 Hz also decrease from C3 to C12;
all exact Z/V/A values are retained in `all6_structural_selected_bin_growth.csv`.

**Not every structural band decreases.** The 4–8 kHz velocity band increases
1.54047× and acceleration band 1.09546×, while Z decreases to 0.118961×. Thus
an 8 kHz cutoff alone gives an incomplete account of this quarter-rate signal.
The review JSON preserves every complete cycle, the full-band peaks and the
broader 0–32 kHz / ≥500 Hz / 8.0–8.5 kHz observations without a pass threshold.

## Exact decimation check and comparison with coupled endpoints

A separate diagnostic uses the actual preceding quarter endpoint to form
phase-zero windows `[cycle start, cycle end)`. It does not fit a phase shift or
alter the original h_s-first analysis. Decimating these actual 64 kHz samples by
four reproduces the 16 kHz coefficients algebraically. For 7700 Hz:

`C_16k(7700) = C_64k(7700) + C_64k(23700) + C_64k(-24300) + C_64k(-8300)`.

The checked identities at 7675/7700/7725 Hz, both wings, Z/V/A and cycles 3/12
agree to at most `1.47e-14` in their respective coefficient units. The adjacent
reflection branches are 8325/8300/8275 Hz. All four complex contributions are
retained; the result is not silently attributed to one branch alone.

At the left-tip 7700 Hz endpoint bin:

| Signal | Fresh one-way, actual decimated C3→C12 | Separate closed coupled C3→C12 |
| --- | --- | --- |
| Z | 44.8837→9.67949 nm (0.215657×) | 36.1937→77.5370 nm (2.142277×) |
| V | 1.12213→0.670195 mm/s (0.597251×) | 1.76114→3.73320 mm/s (2.119769×) |
| A | 63.4738→31.1447 m/s² (0.490671×) | 96.5528→203.7384 m/s² (2.110124×) |

This verifies how the resolved fresh quarter-rate content folds into a 7700 Hz
endpoint coefficient. It does **not** recover unrecorded quarter states of the
coupled trajectory or prove that its increasing endpoint coefficient is exactly
the same physical mode. The changed aerodynamic feedback means the two
recordings have different load histories. The evidence supports testing the
coupled velocity/geometry transfer carefully, while preserving native kernels,
forces, structural parameters and the distinction between numerical screens and
stability qualification.

`review.json` binds the native/analysis terminal receipts, original assessment,
derived outputs and compared coupled NPZ. It retains all numerical observations,
complex alias branches and limitations. The sealed component analysis remains
at `components640_v1/runs/s_e311cb4dec62484b/analysis640`.
