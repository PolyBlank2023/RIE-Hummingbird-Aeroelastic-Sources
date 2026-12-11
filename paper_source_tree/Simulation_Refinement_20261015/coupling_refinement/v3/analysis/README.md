# Canonical-clock v3 derived analysis

These helpers execute no solver. They were copied from the prepared v2 analysis
after the v3 runtime owner declared its files ready. Only the new v3 manifest/
campaign schemas and dynamic runtime-root path restrictions were adapted in the
full-family loader. Frozen scalar statistics, FFT definitions, numerical criteria
and unresolved-frequency handling remain unchanged. No v1/v2 runtime source or
historical result was edited.

Run the three-cycle screen helper only after root observes the actual retained
proof command exiting zero and saves `actual_retained_tool_terminal.json` in that
campaign. It verifies the completed proof receipt, fresh worker closures and the
actual full configured 320-step/three-cycle recording before reading its history:

```powershell
& 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v3/analysis/analyze_three_cycle_screen.py' `
  'D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/v3/runs/ACTUAL_CLOSED_PROOF_ID'
```

API: `analyze_three_cycle_screen(campaign)`. Output is a fresh append-only
`analysis_three_cycle_screen` directory in that closed campaign. It preserves all
961 native numeric history rows/columns, total and independent-wing six signed
forces/moments, exact piecewise-linear signed cycle means/RMS, native 320-sample
complex FFTs for cycles1–3, complete resolved frequency bins and disjoint500Hz
bands. Structural observations report actual maximum beam Z/acceleration and the
accepted coupling iteration distribution. Native-only plots show loads, spectra,
structural observations and iterations. Raw frame/trial archives are not read.

Cycle1 is cold start. Completion of three configured cycles is explicitly
separate from a twelve-cycle research recording, temporal refinement, bounded
high-frequency response and physical wing validation. No new stability pass/fail
threshold is invented. The report retains those qualification flags as false.

After a separate own 160/320/640 **twelve-cycle family** actually completes and its
retained command exits zero, call `analyze_closed_family(campaign)` from the sibling
module/CLI. Its explicit v3 loader requires every full horizon, worker closure,
source/configuration agreement and native checkpoint/capture ledger. It reuses
the frozen 2% signed-mean /5% unshifted phase-waveform criteria and separate0.0001N
floors, 160 phase intervals, complete signed native FFTs and descriptivecycle3→12
growth. Only declared time-resolution configuration differences are allowed.
It makes no stability or physical validation claim from those numerical screens.

Executed source/analytical checks: twelve full-family mathematical/gate tests and
three screening mathematical/gate tests passed, tool chunk `bbce6f`, actual tool
exit0. Tests import no PteraSoftware/SHARPy engine, create no native recording
files and make no scientific result figure. No native v3 analysis has been
executed by this preparation step.
