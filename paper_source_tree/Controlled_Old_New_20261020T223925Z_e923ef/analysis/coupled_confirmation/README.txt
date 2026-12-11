This is a source-only offline assessor. No current/future coupled output was read
to prepare it. It does not import Ptera/SHARPy, invoke Docker, query processes, or
launch a native solve. Parent must first confirm the genuine retained command has
returned and persist actual_retained_tool_terminal.json in the coupled run folder.

Default plan:
  D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe -B assess_closed_coupled.py

Small source/analytic fixtures only (no solver and no actual-run read):
  .../python.exe -B assess_closed_coupled.py --source-checks

Future explicit CLOSED assessment:
  .../python.exe -B assess_closed_coupled.py --assess-closed <coupled_confirmation/runs/c_ID> --out <this_folder/results_FRESH>

Output schema: independent-closed-coupled-confirmation-analysis-v1.
Output analysis.json, assessment_receipt.json and (when a fourth cycle exists)
cycle4_signed18_component_means.csv. Terminal is read before execution/scientific
files. Parent exit1 and failed returned cases are retained; safe cleanup is not a
completed scientific horizon. No completed means are made from incomplete windows.

It independently integrates all18 signed force/moment channels over .12–.16s,
checks per-wing sums, endpoint/quarter CSV clocks/counts and accepted native-state
telemetry, reparses accepted raw snapshots, checks saved numerical gate ratios and
thresholds against the unchanged original policy, and binds all declared outputs.
Discarded trial stencils are hash-bound but not recomputed; the finite/native-log
observation gate is not a positive native structural convergence certificate.
Source arrays/solver kernels remain untouched. Fresh coupled results are distinct
from the preceding fixed-recorded-response aerodynamic replays.
