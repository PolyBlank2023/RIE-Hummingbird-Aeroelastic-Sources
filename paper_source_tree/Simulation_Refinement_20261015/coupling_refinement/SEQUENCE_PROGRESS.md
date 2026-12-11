# Current status: twelve-cycle elastic-rate result CLOSED (18 October2026, China)

Native exit0 and independent frozen analysis exit0. Full7680intervals,7681frames,30721quarters,12cycles/.48s; driver ended00:12:50China. Per-wingcycle12 4–8kHz force/moment RMS95.2–99.7% lower vs matched same-time finite-difference comparator. Candidate C3→12 above500Hz tipZ/V/A RMS ratios0.4985/0.4922/0.3489. Narrow2–2.5kHz V/A and uppervelocity growth remain. Mean57.685306mN; fixedmean/wave/periodicity screens pass descriptively atsameh. GeneralFSIstability/newcandidate refinement/PI-CFRPphysicalqualification not established.

Native71970 andwatch948 CLOSED; no liveownership orautomaticnextstage. Root is completing independent manuscriptRev18; no furthernative needed just to report this bounded finding. Existing refinement/material/Fluent research backlog below remains distinct from the finite-horizon paper result.

---
Preserved previous progress (superseded status headings below):

# Simulation refinement: current status

Updated **17 October 2026, 07:48 China time (UTC+8)**. The elastic-velocity candidate's fresh **three-cycle gate is complete**, with actual native, automatic-analysis and independent-review exits all zero. Its separately admitted **12-cycle diagnostic is running**. The oscillation response improved substantially over the short gate; stability and the full paper research are not yet established.

## Completed short candidate and observed improvement

The fresh gate `g_11513e3f9b054440/c_1925fc0c77fe4237` recorded **1,920 intervals, 1,921 aerodynamic frames and 7,681 accepted native quarter rows**. Actual exit evidence is native `3dbc26`, automatic analysis `783927`, independent review `afc6b3`.

At cycle 3, each wing's six signed 4–8 kHz force/moment RMS values are **75.249–91.847% lower** than the corresponding old coupled cycle-3 values. The sampled 7,700 Hz native tip-velocity component is **0.165376 mm/s RMS**, versus **1.761137 mm/s** in that matched old recording. At the actual 64 kHz structural clock, the 8,300 Hz velocity and acceleration components decrease from cycle 1 to 3.

**Some displacement response still grows:** native tip-Z at 8,300 Hz rises about **19%**, and its 4–8 kHz band rises **3.874×** from cycle 1 to 3. Tiny symmetry-cancelled total Fy/Mx/Mz percentage changes are not used as physical improvement evidence. These observations admit only a longer diagnostic, not a stability or production pass. No material/damping parameter or acceptance threshold was relaxed.

See the [actual short-gate findings](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/analysis_independent/elastic_three_cycle_review20261017/ACTUAL_FINDINGS.md>) and [root's bound review](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1/runs/g_11513e3f9b054440/root_three_cycle_review.json>) (SHA256 `f214eb3c7407120faf725ef7b9f84b2851dcafc364cb55a1dc7b4f71105a41d6`).

## Running: the candidate's own 12-cycle diagnostic

Started **17 October 2026, 07:43:53 China time** under fresh identity `elasticlong1_20261016T234353Z_5faaf4fb26764c8d97f6f12d07900220`:

- Campaign/child: `elastic_velocity_v1/runs/l_5faaf4fb26764c8d/c_878f71703d0e40c5`.
- Requested horizon: **640 intervals/cycle × 12 cycles = 7,680 intervals, 7,681 endpoints and 30,721 quarter rows**, or 0.48 s physical time.
- The retained launch observation confirmed the first 40 accepted intervals with empty stderr. This is a launch milestone, not a final count or result. The existing retained command and its sole watcher own the run; no concurrent native job is admitted.
- **Outcome unknown until actual command exit, worker closure and full recorded analysis.** Assess cycle-3→12 growth across all signed total/left/right loads and actual structural-quarter spectra through 32 kHz, alongside the unchanged mean/waveform/periodicity screens.

## Earlier baseline evidence — already closed, separate from this candidate

| Time intervals per flapping cycle | Recording | Mean signed vertical force, cycles 10–12 | Maximum absolute beam-Z deflection |
| --- | --- | --- | --- |
| 160 | 12 cycles completed | 56.5602 mN | 0.163058 mm |
| 320 | 12 cycles completed | 57.0092 mN | 0.162286 mm |
| 640 | 12 cycles completed | 57.6853 mN | 0.162396 mm |

The old family `f_810927821fe14190` is actually closed at exit 0. Both lift mean/waveform pairs and final cycle-mean periodicity screens passed, while its finest 4–8 kHz force/moment response still grew. Those results remain historical comparisons and do not qualify the new elastic-velocity candidate.

The fresh 640-step aero-only/structural replay sequence `s_e311cb4dec62484b` also completed at actual exit 0: 12 aerodynamic cycles and 30,720 paired structural quarter advances. All 18 aerodynamic 4–8 kHz RMS values fell from cycle 3 to 12; an actual 8.3 kHz structural feature decayed, with other bands nonmonotonic. This supports the targeted velocity-exchange experiment, without proving a unique cause. Do not rerun these unchanged simply to repeat completion.

## Practical sequence remaining

1. **Immediate minimum:** finish the already-running 12-cycle diagnostic and review its actual loads, deformation and full resolved spectral growth. If a concern persists, preserve it and diagnose before another numerical/material change.
2. **Numerical qualification of the adopted candidate:** fresh matched 160/320/640 time comparisons, wake/panel/beam sensitivity and feedback-suppressed/doubled-effective-stiffness controls; select and verify a combined setting. Earlier 40-step seeds cannot be launched unchanged as a refined campaign. Frozen 2% mean/5% waveform limits and absolute floors remain unchanged; passing them is distinct from stability.
3. **Full paper programme:** qualified current-installation C2/C3/C5 corners and the actual 90-degree C4; separately resolve original-motion compatibility, the 37 S7/S7b geometry mappings, PI/CFRP mechanics and independent measurements, fixed-area AR×frequency/surrogate design, and matched Fluent mesh/motion/force history. These are not all immediately runnable cases.
4. Adopt new equations/figures/exports only from the same accepted, source-bound result after its assessment. Current Rev14 manuscript edits are editorial; they do not insert this running candidate as a completed result.

The [remaining paper case matrix](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/paper_pending/NEXT_RESEARCH_CASES_PENDING.md>) retains exact case IDs, grids and blockers. The [earlier baseline completion report](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/SEQUENCE_COMPLETE_REPORT.md>) and [pass/fail definitions](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/analysis_stages/VERDICT_KEY.md>) retain their original scope.

Both previous notes were preserved byte-for-byte under [the dated progress snapshot](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/progress_snapshots/20261016T234739Z_a2149451>). Earlier failures and audit evidence remain intact. Scope remains the fixed-body wing paper: the effective 1 mm beam is not a measured connected 25 µm PI/CFRP wing, and inviscid UVLM is not viscous CFD. Aircraft/PID/path-planning work is excluded.
