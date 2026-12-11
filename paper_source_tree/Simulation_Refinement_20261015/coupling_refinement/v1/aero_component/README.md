# Aerodynamic component isolation

The source is prepared; this directory itself contains no native result. Root
coordinates serialized native execution and resource admission. Originals and
the frozen BDF2 v4 runtime remain unchanged.

`run_aero_component.run(output, steps_per_cycle=320, cycles=12, raw_frames=False)`
uses the exact frozen v4 donor and geometry/coordinate/load-transfer equations.
It sets only live elastic beam-Z feedback to zero and does not initialize,
import or execute SHARPy. Prescribed harmonic flap, feathering and empirical
camber remain, so “prescribed” does not mean a stationary flat wing.

The default case retains 25 Hz, 55° flap, 24° twist, phase 90°, zero ambient,
20×8 panels per wing, both interacting native wings, signed six-component loads,
the BDF2 local derivative branch and two physical periods of native wake.
At 320 intervals per period this is 3841 frames, 0.48 s, dt=0.000125 s and
640 native wake rows. Wake-marker transport remains (0,0,−2) m/s. Ground,
vehicle motion, controllers and substitute loads are not introduced.

Before the explicit run call, the parent suite must select the native Python
`D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe` and create fresh
short D: paths for `NUMBA_CACHE_DIR`, `TEMP` and `TMP`. Use a fresh output beneath
`coupling_refinement/v1`. Run each resolution in a fresh child process to prevent
module/cache reuse and contamination by later structural imports. CLI example:

```powershell
& 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v1/aero_component/run_aero_component.py' `
  --output 'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v1/runs/FRESH_ID' `
  --steps-per-cycle 320 --cycles 12
```

Outputs:

- `history.csv`: all six signed WORLD loads for total, left and right wings;
  actual native Gamma-derivative, velocity-return and unsteady-force summaries.
- `native_component_frames.jsonl.gz`: full actual temporal derivative arrays,
  actual native force/moment contribution sums in their explicitly named GP1
  frame, native panel loads, meshes, bound Gamma and wake-row counts. Native
  wake remains in the solve; full wake geometry export is optional.
- `structural_drive.jsonl.gz`: each interval's exact current native panel loads
  mapped through the unchanged **nonzero** reduced geometry Jacobian to A-frame
  nodal loads. Each interval includes all four held-load advance requests with
  the original moving-frame acceleration and gravity convention.
- `drive_metadata.json`: `initializeRequest` contains the unchanged beam input
  for each wing, plus exact reference-node coordinates. A structural-only
  replay sends this initialize request followed by each recorded quarter request
  in order; no aerodynamic solver is needed in that replay.
- provenance, source bindings and a manifest preserve completed or failed state.

The load map intentionally remains nonzero when generating the structural drive.
The old `prescribed_rigid_comparison` backend also ran SHARPy and zeroed its load
Jacobian; this component does neither. Gravity is not added to aerodynamic
loads. The recorded frame requests carry the original gravity treatment for the
later structural component, whose worker must retain `gravity_on=False`.

Source-only checks actually completed with exit 0:

- `validate_source.py` verifies all 1689 frozen donor rows, clock/resolution,
  prescribed geometry periodicity, nonzero conservative load transfer and four
  held-load quarter requests; no native aerodynamic/structural engine imports.
- `validate_preserved_frame.py` reads **one line only** from the failed BDF2 v4
  archive. Actual derivative and force-part schemas match the recorder, and its
  initial left/right meshes equal this component's initial meshes exactly.

These source checks establish readiness, not numerical stability, aerodynamic
accuracy, physical validation or completion of the requested native tests.
