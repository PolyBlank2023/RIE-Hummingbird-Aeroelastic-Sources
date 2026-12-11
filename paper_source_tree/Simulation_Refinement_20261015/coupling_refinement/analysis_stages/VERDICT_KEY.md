# What “pass” and “fail” mean

This is a reading guide for the eventual closed 160/320/640 family assessment,
not a verdict on a running simulation. It changes no criterion.

| Check | Exact unchanged condition for “pass” | Meaning of “fail” |
| --- | --- | --- |
| **Recording completed / native guards observed** | The retained family command actually exits 0, all three twelve-cycle recordings complete, ownership is released, each native worker exits 0 and is confirmed absent, and recorded sources, clocks, replay proofs, finite values and existing native error guards agree. | Required execution/evidence is incomplete or a guard was not satisfied. A timeout or file failure is not automatically aerodynamic instability. |
| **Cycle-mean periodicity** | For each resolution, take the signed total vertical-force mean in cycles 10, 11 and 12. Their **maximum minus minimum** must be ≤ `max(0.0001 N, 2% × |their average|)`. Earlier windows ending at cycles 4, 6 and 8 are also reported. | The final three cycle means vary beyond this allowance. This check does not compare the detailed within-cycle waveform. |
| **Mean-force refinement** | Separately for **160→320** and **320→640**, compare the average signed total vertical force over cycles 10–12. The absolute difference must be ≤ `max(0.0001 N, 2% × |finer result|)`. | Mean vertical force changes too much when the timestep is reduced. |
| **Unshifted waveform refinement** | Compare the **final complete cycle** at the same 160 phase intervals / 161 endpoints, without fitting a phase shift. RMS of the coarse-minus-fine signed vertical-force waveform must be ≤ `max(0.0001 N, 5% × finer waveform RMS)`. | The waveform differs too much in magnitude and/or timing, even if its mean agrees. |
| **Compatible refinement pair** | The two refinement checks above pass **and** actual source bindings, coupling method/policy and physical configuration match, apart from declared time-resolution fields. | Numerical agreement alone cannot qualify an incompatible comparison. |

The absolute floors are **0.0001 N = 0.1 mN**, separately applied to periodicity,
mean error and waveform RMS error. Each limit is the **larger** of its absolute
floor and relative allowance. A small or zero reference is not an automatic pass.
Signed means retain negative forces; they are not averages of absolute lift.
Means and RMS use the unchanged exact piecewise-linear formulas.

Source: [frozen periodicity criteria, lines 9–18](<D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156/03_cases/verification_criteria_frozen.json:9>),
[frozen refinement criteria, lines 20–25](<D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156/03_cases/verification_criteria_frozen.json:20>);
implementation: [periodicity/statistics, lines 461–494](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/analysis/analyze_closed_family.py:461>),
[pair comparison, lines 497–560](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/analysis/analyze_closed_family.py:497>),
[actual family closure, line 103](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/analysis/analyze_closed_family.py:103>) and
[native child evidence, lines 333–443](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/analysis/analyze_closed_family.py:333>).

## Spectra are observations, not extra pass/fail gates

All six signed forces/moments, total and independent left/right, retain their
complete resolved spectra and disjoint 500 Hz bands. Cycle 3→12 changes are
descriptive; no spectral growth threshold was invented. Nyquist is **2000, 4000
and 8000 Hz** for 160, 320 and 640 intervals/cycle at 25 Hz. The 160 case cannot
resolve 3–3.5 kHz: that band is **null/unresolved**, not zero. The half-open
3–3.5 kHz diagnostic and the inclusive variant are separate; neither is added
again to the disjoint bands. [Definitions, lines 583–647](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/analysis/analyze_closed_family.py:583>).

## Reading the final flags

- `bothOwnRefinementPairsPassed` covers both compatible mean/waveform comparisons.
- `allFinalPeriodicityScreensPassed` separately covers final cycle-mean periodicity at all three resolutions. **The first flag does not include the second.**
- Even both flags being true supports only these numerical screens for this effective-beam time-resolution family. It does not establish native FSI stability, a positive native structural convergence flag, full coupled second-order accuracy, panel/beam/wake convergence, measured PI/carbon-rod accuracy, or aircraft flight/control success. Those broader qualification flags remain false.

See [aggregate flags and limits, lines 741–758](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/analysis/analyze_closed_family.py:741>).
The frozen file contains historical method wording; the current analyzer reuses
its numeric thresholds only, not that wording as a description of V3 coupling.
