# Closed twelve-cycle diagnostic analysis

`assess_long.py` is an independent analysis variant. Its exact original short
analyzer is preserved under `provenance_original`, with the source/copy hashes in
`source_copy_receipt.json`. The original runtime and analyzer are unchanged.
Analysis files are excluded from the native wrapper's runtime source bindings.

After the retained native command has actually exited zero and its terminal has
been saved, run the analyzer with the actual sole case path:

```powershell
& 'D:\RIE_runtime_20261014_235156\native_venv\Scripts\python.exe' `
  'D:\A_paper_revision_RIE\Simulation_Refinement_20261015\coupling_refinement\elastic_long_v1\analysis\assess_long.py' `
  'D:\A_paper_revision_RIE\Simulation_Refinement_20261015\coupling_refinement\elastic_velocity_v1\runs\l_ACTUAL16HEX\c_ACTUAL16HEX'
```

The loader requires the long campaign schema and stage, actual terminal exit 0,
released ownership, sole child, worker exit 0 and recorded container absence,
all original/runtime/wrapper source bindings, and all 7680 physical intervals,
7681 recorded endpoints and 30721 native quarter rows. It verifies the actual
four-quarter replay proofs at 0/320 and rate A/B/A proofs at 1/2/1280/1281,
once-only native point/Gamma/motion commits, small-output hashes, canonical
clocks and exact quarter-to-endpoint signed tip agreement before analysis.
Raw recordings are checked only for existence and size; no raw archive is read.

`analysis_long` is created exclusively once. It contains complete complex FFT
coefficients and one-sided Parseval power for all six total and independent
left/right signed native loads across all twelve cycles. The same endpoint
channels from the closed OPS640 baseline use exactly matched 16 kHz clocks.
Actual signed displacement, velocity and acceleration of both native wing tips
use the candidate's real 64 kHz quarter rows, resolving through 32 kHz. All
resolved 500 Hz bands and selected explicitly closed bands retain descriptive
cycle-3 to cycle-12 growth, including small total-load cancellation residuals.
No smoothing, filtering, phase fitting or new empirical threshold is used.

The old coupled baseline has no recorded structural quarter tip history. Its
16 kHz endpoints cannot provide spectra above 8 kHz, and a separate structural
replay is not substituted for that missing coupled baseline. This unavailable
comparison is explicit in the assessment and native-quarter plot.

Frozen signed piecewise-linear means/RMS, final-three-cycle periodicity and
mean/waveform numeric limits are reused exactly. Applying these limits to a
same-resolution method comparison does **not** establish temporal refinement.
Recording completion, numeric screens and descriptive growth are separate.
General FSI stability, full coupled order, physical PI/CFRP mechanics and viscous
CFD remain unqualified.

Seven engine-free tests cover closure/count/worker/commit rejection, actual
clock and signed-sum contracts, signed quarter-to-endpoint agreement, a known
8300 Hz mode and growth, native Nyquist/unresolved semantics, zero/tiny reference
ratios and frozen numeric formulas. They create no native recording or receipt.
The analyzer has not yet been executed on native long-run data.
