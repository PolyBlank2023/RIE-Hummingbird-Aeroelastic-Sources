# Closed own-family analysis

This analysis is prepared and source-tested. It has not analyzed a native v2
family yet. It executes no solver and reads no live history or gigabyte native
frame/trial archive.

API: `analyze_closed_family.analyze_closed_family(campaign)`.

Run once after the retained **family** command actually exits zero and root has
saved its real tool result as `actual_retained_tool_terminal.json`:

```powershell
& 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v2/analysis/analyze_closed_family.py' `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v2/runs/ACTUAL_CLOSED_FAMILY_ID'
```

The strict explicit v2 loader requires all of the following before reading any
native CSV or making an output directory:

- Root's actual retained tool exit 0, terminal session closed, completed family
  driver receipt and released fresh ownership.
- Exactly the own 160/320/640 family, all completed for 12 cycles, no proof prefix.
- Completed new-schema manifest/metrics/history agreement, actual independent
  native worker close/absence, structural initialization and replay-proof records.
- Exact accepted frame clocks, iteration ledger and one aerodynamic capture/Gamma
  commit per physical frame; all six signed totals agree with independent wings.
- Preserved configuration matches the frozen stdlib schema; source/policy hashes
  match retained execution bindings and current preserved sources. The source
  check also verifies the frozen donor closure without opening result archives.

It reuses the exact mathematical functions `criteria_from`, `exact_linear_mean`
and `exact_linear_rms` from the preserved
`FRESH/analysis/assess_explicit_refinement.py`, SHA256
`8136e53e9290806cafbf136c5521143c0cab6180763ab52a4b268f121dfdc056`.
It does not use that script's old-schema run loader, alter any input receipt, or
relabel the historical schema. Results use an explicit new v2 assessment schema.

The own 160→320 and 320→640 comparisons preserve the frozen signed Fz criteria:
2% final-three-cycle mean and 5% unshifted final-cycle waveform RMS, each with its
separate 0.0001 N absolute floor. The waveform uses 160 phase intervals and 161
inclusive endpoints. Its RMS is the exact piecewise-linear second moment; no
phase fitting is applied. Only declared time-resolution fields may differ in the
configurations. Actual coupling method, policy, source bindings and all physical
inputs must match. Other signed force/moment differences are descriptive.

Each case's original numeric CSV columns are preserved in compressed NPZ arrays.
Total, left and right six-component loads receive complete-cycle signed complex
FFT coefficients and one-sided Parseval power for every native resolved bin.
Native Nyquist is 2/4/8 kHz at 160/320/640 intervals per cycle. Disjoint 500-Hz
bands are half-open except the final band, which includes Nyquist once. The old
3–3.5 kHz half-open band is retained alongside an explicitly closed-interval
variant; these overlap and are never added to the disjoint partition. An
unresolved band is null, never zero.

Cycle-3→12 spectral ratios/differences have **no new acceptance threshold**.
Mean/waveform screen passes do not prove bounded high-frequency response,
physical wing validity or full coupled temporal order. The backend also lacks a
positive prescribed-step structural convergence boolean; its observed finite/
native-error guards remain explicitly limited.

Only after all input gates pass, a new append-only `analysis_closed_family`
directory receives the comparisons, all numeric arrays, full FFT CSVs, band/
growth ledgers and actual-native-only mean, waveform, FFT and growth plots.
Declared raw archives are checked for existence/byte size; their prior manifest
hashes are retained without rereading their contents.

Executed `test_closed_family_analysis.py`: 12 analytical/evidence-gate tests
passed with actual exit 0. They test affine/negative means and exact RMS,
analytic signed sine/cosine/DC/Nyquist FFTs, disjoint partitions and unresolved
bands, signed lift/frozen floors, no fitted phase shift, and strict metadata/
method/source compatibility, plus explicit FFT second-moment overflow rejection.
Tests create no native-result files or figures and
import neither PteraSoftware nor SHARPy.
