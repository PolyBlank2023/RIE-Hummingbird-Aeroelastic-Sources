# Prepared closed320-stage helper

`analyze_closed_stage320.py` is a separate adaptation of the preserved executed
160-stage source. It requires completed320×12 native intervals (3840 intervals /
3841frames), actual workerexit0/absence, exact source/output bindings, full native
clocks/replay proofs, signed total and independent left/right six-load histories,
and unchanged scalar/spectral formulas. Its completed-child operational guard
scope does not infer parent completion. The strict full-family analyzer remains
unchanged.

Native spectrum uses320samples/cycle at8kHz sampling, through4000Hz Nyquist.
All six total/left/right spectra and disjoint500Hz bands are retained; both the
half-open3–3.5kHz and inclusive variant are fully resolved and separate. Growth
from cycle3 to12 is descriptive, without a new threshold. Final signedmeans are
cycles10–12; maximum beamZ/acceleration and iteration counts are observations.
This compact CSV analysis does not recover complete3D deformation fields from
raw frame archives. No full-family/refinement/stability/physical qualification
is awarded.

Two small analytical tests passed actualexit0, chunkeaad88: exact320counts and
4000Hz Nyquist, including a3500Hz boundary harmonic and Nyquist weighting. No
native-data analysis was run during preparation. Wait for root's actual retained
case_completed320 / case_started640 event before reading the newly closed child.
Use `analyze_closed_stage320.py EXPLICIT_CLOSED_CHILD` only after that event.
