# Prepared only: pending closed-320 Figure 5 variant

**No320 case, parent receipt or accepted archive has been read by this
preparation. No extraction or rendering has been executed. Wait for the retained
driver's completed320/case-started640 signal before calling the entry point.**

Sources are independent copies of the executed160 method; the executed160 source
and output remain unchanged.

- `extract_closed320_pending.py`: strict metadata gate for the intended closed
  S6C1 child:320 intervals/cycle,12 cycles,3840 accepted intervals,3841 recorded
  frames,0.48s, actual worker exit0 and confirmed closure/absence. Incomplete,
  active, prefix or differently configured children are rejected before opening
  the archive.
- `extract_geometry_core.py`: unchanged mathematical reference/reconstruction
  method, with a320-specific pending status. One compressed sequential pass,
  inline SHA/byte verification,20 retained native states, bitwise actual-geometry
  reconstruction observation and a hard rejection if the reconstructed surface
  differs by more than1e-12m.
- `render_pending_montage.py`:5 rows by4 columns; Figure4's RdBu_r palette;
  actual unamplified geometry; common real projected-mm axes and explicit
  orthonormal camera. Colour is mean corner distance from the same-phase
  G(q_z=0,m) reference, retaining prescribed camber and motion. No pressure,
  viscous-wake, strain or full-membrane accuracy claim.
- `test_preparation_only.py`: manufactured metadata and exact phase-plan tests,
  with no real native case or archive reads and no numerical engine imports.

Planned cycle12 frame indices are `3520+16*k`, k=0,...,19:3520 through3824,
phases0 through342degrees in18degree increments, nominal times0.4400 through
0.4780s. Actual recorded clocks/geometry are authoritative when extraction is
later authorized; planned values are not new simulation results.

After the explicit retained-driver closure signal, use:

`extract_closed320_pending.py --closed-case <completed320child> --output
<new-extraction-directory>`

Then render the selected NPZ with `render_pending_montage.py
--geometry-directory <new-extraction-directory> --output <new-render-directory>
--reference-zip <Rev11-editable-ZIP>`. Outputs must use fresh directories. The
whole figure remains **PENDING outside the manuscript** until full-family
assessment supports its use. No main figure replacement is automatic.
