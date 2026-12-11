# Closed 160/320/640 family: independent compact-evidence review

No blocking discrepancy found in the reported completion, source compatibility,
signed-lift refinement or cycle-mean periodicity verdicts. This review did not
rerun the analysis, launch a solver, rewrite evidence or open native frame/trial
archives. Spectral interpretation is reviewed separately.

The actual retained terminal records **exit 0**, chunk `374bb2`; the closed driver
records completion, ownership release and no failure. All three native workers
record exit 0 and confirmed container absence. Each case has exactly twelve
cycles: 1920/3840/7680 accepted intervals and 1921/3841/7681 frames, ending at
0.48 s. Compact histories retain finite signed total and independent left/right
six-load arrays with consistent sums and native time/phase. Both recorded
four-quarter replay probes (indices 0 and 320) reproduce all returned numerical
arrays/clocks and the accepted start state exactly.

The 25 direct source bindings are identical across cases, match their current
preserved files and are included in the closed driver bindings. Manifest/input,
derived statistics/NPZ, pair-report and terminal bindings checked here agree.
Source hashes at execution/assessment do not supply missing in-process import
or package provenance. The original failed V3 timeout remains failed; the report
separately identifies its fresh successful replacement gate.

## Exact pair results

Both comparisons are compatible and pass the unchanged 2% signed-mean and 5%
unshifted-waveform screens, with separate 0.0001 N absolute floors.

| Pair | Signed-mean difference (%) | Final-cycle waveform RMS difference (%) | Mean difference (N) | Waveform RMS difference (N) |
| --- | ---: | ---: | ---: | ---: |
| 160→320 | 0.7875201824951893 | 1.1776634359308427 | 0.00044895879598077365 | 0.000824980412883024 |
| 320→640 | 1.1720802068608498 | 1.1614143643874393 | 0.0006761179560481612 | 0.0008229010309269919 |

Mean limits are 0.0011401835939195532 / 0.0011537059530405164 N;
waveform RMS limits are 0.0035026153810700056 / 0.003542667699658647 N,
respectively. The 0.0001 N floors are inactive for these reference magnitudes.
Mean uses cycles 10–12; waveform uses cycle 12 at the same 160 phase intervals /
161 endpoints, without a fitted phase shift.

## Per-case observations

Maximum displacement and acceleration below are the largest recorded value over
either wing and the full twelve-cycle recording, not a final-cycle average.

| Intervals/cycle | Signed mean total Fz, cycles 10–12 (N) | Max absolute beam Z (mm) | Max absolute acceleration (m/s²) | Accepted endpoint iterations |
| --- | ---: | ---: | ---: | --- |
| 160 | 0.056560220899996884 | 0.16305817153095025 | 291.5708650761442 | 78×3 + 1842×4; mean 3.959375 |
| 320 | 0.05700917969597766 | 0.16228615610749597 | 454.4341505890374 | 178×3 + 3662×4; mean 3.9536458333333333 |
| 640 | 0.05768529765202582 | 0.1623959503375348 | 616.9629619913051 | 65×3 + 7615×4; mean 3.9915364583333335 |

All final periodicity screens pass. They compare the range of the three signed
cycle means with `max(0.0001 N, 0.02 × |three-cycle average|)`:

| Intervals/cycle | Cycle 10–12 mean range (N) | Allowed range (N) | Range / average (%) |
| --- | ---: | ---: | ---: |
| 160 | 0.0000034556850695352526 | 0.0011312044179999376 | 0.00610974464835487 |
| 320 | 0.00000201422922639638 | 0.0011401835939195532 | 0.0035331664779917824 |
| 640 | 0.000003448512801318415 | 0.0011537059530405164 | 0.005978148578032532 |

Earlier windows ending at cycles 4, 6 and 8 also pass in every case. Complete
signed means for all six total/left/right components remain in the bound
[family assessment](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/family_ops_v1/runs/f_810927821fe14190/analysis_closed_family/closed_family_assessment.json>).

## What the numerical pass supports

`bothOwnRefinementPairsPassed` and `allFinalPeriodicityScreensPassed` are both
true. They support these specific lift-mean/waveform/periodicity screens for this
same-source effective-beam time-resolution family. The flags are independent;
pair passage does not itself include periodicity.

They do **not** establish native FSI stability, bounded high-frequency response,
full coupled second-order accuracy, spatial/wake/beam convergence or physical
PI/carbon-rod qualification. Those broad flags correctly remain false. In
particular, successive mean differences increase rather than demonstrate an
asymptotic order trend, and peak acceleration rises with refinement. Similar
maximum displacement and passing lift screens therefore cannot justify a claim
that every oscillation or structural quantity has converged. Tiny net channels
formed by left/right cancellation also require their absolute values alongside
spectral ratios. The 160/320/640 native Nyquists are 2000/4000/8000 Hz; upper
bands outside each range are unresolved, not zero. No spectral threshold was
added.

## Review provenance

- Closed assessment SHA-256: `a822fb77a9019446e3791d0b842051d4be8d9bc585b7628b82f734b98089bff0`.
- 160→320 report SHA-256: `a17717ae7f5bccf20f1f9e94b2b7c7227372322ad317df41af5af736a16efc7c`.
- 320→640 report SHA-256: `2c22682b9a9ab39ac8e7ef78fb34faf854a95e6ec1843921e24d8589da4b4f8d`.
- Unchanged analyzer SHA-256: `3efc2a1da10661e6de8d137e82587bd1353bb842878bde08103bd64a4a0e543e`.
- Read-only review commands actually exited 0: `14beb8`, `ce6192`.
- Plain-language definitions and frozen source-line links: [verdict key](<D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/analysis_stages/VERDICT_KEY.md>).
