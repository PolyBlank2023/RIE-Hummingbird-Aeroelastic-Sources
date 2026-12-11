# Independent closed-family spectral review

The 12-cycle 160/320/640 family completed and its frozen signed-lift mean, unshifted waveform and periodicity screens passed. **A late growing near-Nyquist response remains in the 640 case.** Those aggregate screens do not establish general coupled stability or physical PI/carbon-rod accuracy.

Only the small closed analysis CSV/JSON outputs were read. No raw native archive, native engine, active recording or runtime source was opened or modified. Frequencies are native-cycle FFT bins at25Hz spacing, with endpoint excluded, signed complex coefficients, no window/filter/phase fit and Parseval one-sided power (DC/Nyquist once). RMS below includes the specified frequencies and has its physical unit; it is not a peak amplitude.

## Finest-case 4–8kHz response

Values below are cycles3,6,8,10,12; forces in mN, moments in µN m. All six **per-wing** bands grow by approximately2.07–2.10× from cycle3 to12. Near-zero total Fy/Mx/Mz are opposite-wing cancellation residuals, not evidence that either wing has no high-frequency response.

|Group|Component|C3|C6|C8|C10|C12|C12/C3|C12/C6|C12 peak Hz|C12 peak-bin RMS|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|total|Fx|0.28089|0.3591892|0.4249784|0.5014514|0.59088|2.1036|1.64504|7700|0.5794933|
|total|Fy|3.568078e-10|5.045863e-10|9.547978e-10|1.271112e-09|1.630027e-09|4.56836|3.23042|7675|1.151843e-09|
|total|Fz|0.01591668|0.02028474|0.02421771|0.02866675|0.03296823|2.0713|1.62527|7725|0.02284896|
|total|Mx|4.87611e-09|6.861629e-09|1.391067e-08|1.729358e-08|2.203754e-08|4.51949|3.21171|7725|1.560197e-08|
|total|My|3.844454|4.914248|5.816618|6.862546|8.083448|2.10263|1.6449|7700|7.924516|
|total|Mz|1.195382e-08|1.691088e-08|3.241518e-08|4.412236e-08|5.518851e-08|4.61681|3.26349|7700|5.467605e-08|
|left|Fx|0.140445|0.1795946|0.2124892|0.2507257|0.29544|2.1036|1.64504|7700|0.2897466|
|left|Fy|0.1069958|0.1370739|0.1616929|0.1907286|0.2249838|2.10274|1.64133|7675|0.1604995|
|left|Fz|0.007958338|0.01014237|0.01210885|0.01433337|0.01648411|2.0713|1.62527|7725|0.01142448|
|left|Mx|1.456593|1.864898|2.199052|2.593088|3.054819|2.09724|1.63806|7675|2.173705|
|left|My|1.922227|2.457124|2.908309|3.431273|4.041724|2.10263|1.6449|7700|3.962258|
|left|Mz|3.64928|4.645364|5.514638|6.497246|7.633567|2.0918|1.64327|7700|7.574433|
|right|Fx|0.140445|0.1795946|0.2124892|0.2507257|0.29544|2.1036|1.64504|7700|0.2897466|
|right|Fy|0.1069958|0.1370739|0.1616929|0.1907286|0.2249838|2.10274|1.64133|7675|0.1604995|
|right|Fz|0.007958338|0.01014237|0.01210885|0.01433337|0.01648411|2.0713|1.62527|7725|0.01142448|
|right|Mx|1.456593|1.864898|2.199052|2.593088|3.054819|2.09724|1.63806|7675|2.173705|
|right|My|1.922227|2.457124|2.908309|3.431273|4.041724|2.10263|1.6449|7700|3.962258|
|right|Mz|3.64928|4.645364|5.514638|6.497245|7.633567|2.0918|1.64327|7700|7.574433|

The dominant side-force/roll-moment wing bin is7675Hz; the fore-aft/pitch/yaw wing bin is7700Hz and lift is7725Hz. Therefore the old7675Hz bin alone also understates nearby growing bins. At16kHz native sampling the finest-case Nyquist frequency is8000Hz; the next coarser320 case cannot resolve this4–8kHz range. The existing320 structural/aero isolation cannot identify its source.

## Startup decline and late growth differ

- Fx_N:500–8000Hz RMS C3=0.0004932503766, C12=0.0006171288508;4–8kHz C3=0.0002808899685, C12=0.000590880048. Units N. The broad-band trend cannot replace the upper-band inspection.
- Fz_N:500–8000Hz RMS C3=0.0001252690188, C12=6.81646998e-05;4–8kHz C3=1.591667628e-05, C12=3.29682288e-05. Units N. The broad-band trend cannot replace the upper-band inspection.
- My_Nm:500–8000Hz RMS C3=7.97042573e-06, C12=8.677531747e-06;4–8kHz C3=3.844454004e-06, C12=8.083448151e-06. Units N m. The broad-band trend cannot replace the upper-band inspection.

The first cycle contains a large startup transient; that initial decrease does not demonstrate late-cycle stability. The selected3/6/8/10/12 upper-band values rise throughout. The supplied all-cycle CSV retains cycles1–12 so the transient and late trend remain separately reviewable.

## Cancellation and absolute scale

At cycle12 the total residual versus the sum of independent-wing RMS in4–8kHz is:

|Component|Total RMS|Left RMS|Right RMS|Total/(left+right)|Unit|
|---|---:|---:|---:|---:|---|
|Fx|0.000590880048|0.000295440025|0.000295440023|1|N|
|Fy|1.63002748e-12|0.000224983847|0.000224983846|3.622543e-09|N|
|Fz|3.29682288e-05|1.64841145e-05|1.64841144e-05|1|N|
|Mx|2.20375402e-14|3.054819e-06|3.05481898e-06|3.607012e-09|N m|
|My|8.08344815e-06|4.04172409e-06|4.04172406e-06|1|N m|
|Mz|5.51885083e-14|7.63356733e-06|7.63356728e-06|3.614857e-09|N m|

The totals' signed complex coefficients equal the independent left/right sum to floating arithmetic precision recorded in the review receipt. The tiny symmetric-total residuals are consistent with cancellation/roundoff and must be reported with their absolute magnitudes. This does not dismiss the finite per-wing growth: the approximately doubled per-wing response and co-adding total Fx/Fz/My require further diagnosis. No numerical cutoff was added to declare either result harmless or failed.

## Practical verdict and next diagnostic

This family establishes completed recordings and passes only the stated aggregate numerical screens. It does **not** justify 'oscillations solved', unconditional FSI stability, second-order convergence of the complete coupled scheme, or physical material qualification. Preserve these outputs and the successful mean/waveform/periodicity results together with the upper-band concern.

Before changing coupling, damping or material properties, run a fresh bounded640 component-isolation pair using the same geometry, clocks, four structural quarters, signed load transfer and native kernels: (1) true prescribed-geometry aerodynamic-only response; (2) structural-only replay driven by the recorded signed accepted640 load sequence, with the same quarter interpolation. Retain actual node displacement/velocity/acceleration plus all six independent-wing forces/moments, and inspect the7675/7700/7725Hz neighborhood at native endpoints and structural-quarter clocks. Include the original startup and enough late cycles to compare3/6/8/10/12. This separates component responses from coupled amplification; it does not preassign a unique physical cause. Root owns admission and any native launch. Additional finer-time work or small-signal analysis is warranted only after that bounded evidence identifies the behavior.

The CSVs also retain all six total/left/right components at every native-resolved frequency via their bound source spectra, full-resolved and common-band metrics, inclusive3–3.5kHz, the old7675Hz bin and all cycle3/6/8/10-to12 ratios. Unresolved4–8kHz at160/320 remains null rather than zero.
