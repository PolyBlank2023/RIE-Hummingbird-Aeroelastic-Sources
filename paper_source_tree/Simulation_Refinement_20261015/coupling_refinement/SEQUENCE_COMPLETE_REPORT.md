# Baseline coupling sequence completed

**17 October 2026, 02:04 China time (UTC+8).** The retained native family command actually exited **0**. All three fixed-body baseline recordings completed 12 flapping cycles; the independent closed-family analysis also exited **0**. The broader paper rerun campaign remains unfinished.

The completed sequence isolated aerodynamics and structure, implemented repeated fluid/structure trials at the same physical endpoint, and exercised native transaction, short-prefix, checkpoint-replay and fresh three-cycle gates before the full family. Each structural trial starts from the accepted checkpoint; four structural quarters use an endpoint-load ramp. Aerodynamic trials preserve the accepted wake/history, then commit once after the unchanged convergence checks. Separate left/right native structural solves and all six signed loads per wing remain recorded.

| Time intervals per cycle | Recorded frames | Mean signed vertical force, cycles 10–12 | Maximum absolute beam-Z deflection |
| --- | --- | --- | --- |
| 160 | 1,921 | 56.5602 mN | 0.163058 mm |
| 320 | 3,841 | 57.0092 mN | 0.162286 mm |
| 640 | 7,681 | 57.6853 mN | 0.162396 mm |

Both time-refinement comparisons passed the frozen lift screens:

| Comparison | Mean-force difference | Final-cycle waveform RMS difference |
| --- | --- | --- |
| 160 → 320 | 0.7875% | 1.1777% |
| 320 → 640 | 1.1721% | 1.1614% |

The limits remain 2% for the mean and 5% for the unshifted waveform, each with a 0.1 mN absolute floor. All three resolutions also passed their final cycle-mean periodicity screen. These passes apply to the stated effective-beam baseline and measures.

**The oscillation concern is not fully resolved.** In the 640-step recording, the 4–8 kHz band grows between cycles 3 and 12: total vertical-force RMS **0.0159167 → 0.0329682 mN**, fore–aft-force RMS **0.280890 → 0.590880 mN**, and pitch-moment RMS **3.84445 → 8.08345 µN·m**. Declining overall ≥500 Hz vertical-force RMS does not remove this narrower-band growth. No spectral pass threshold has been invented, and these results do not establish general fluid–structure stability or full coupled second-order accuracy.

Review the [final-cycle signed loads](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/runs/f_810927821fe14190/analysis_closed_family/signed_final_cycle.pdf>), [complete resolved spectra](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/runs/f_810927821fe14190/analysis_closed_family/full_resolved_final_cycle_fft.pdf>), [pass/fail definitions](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/analysis_stages/VERDICT_KEY.md>) and [remaining paper case matrix](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/paper_pending/NEXT_RESEARCH_CASES_PENDING.md>). The [20-state right-wing Figure 5 draft](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/paper_pending/figures/fig5_320_PENDING/render_closed320/pending_fig5_right_wing_20_states.pdf>) remains pending manuscript adoption.

Original failed recordings and the [previous progress snapshot](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/progress_snapshots/SEQUENCE_PROGRESS_20261017_0124_UTCp08.md>) are preserved. Further numerical diagnosis and the larger wake/panel/beam, ablation and corner-case programme remain separate work. The effective 1 mm beam is not a measured connected 25 µm PI/CFRP wing; inviscid UVLM is not viscous CFD. Physical validation, whole-aircraft flight and PID success are not established.
