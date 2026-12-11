"""Read-only structure inspection; never starts/imports a solver."""
from pathlib import Path
import json, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
BASE = Path("D:/A_paper_revision_RIE/complete_version_interactcadlatex_v8 Elsevier/Elsevier_Tamplate/els-cas-templates/revision_output/data_release/release_v1.0")
PATHS = [BASE / "uvlm_results/baseline/article_baseline_payload.json",
         Path("D:/Hummingbird_Robot_Wing_Simulator_UDF_Fix/saved_cases/baseline_70mm_debug/case.json")]
def visit(x, prefix=""):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in {"frames", "panels", "gridVertices", "pteraMesh", "results", "animation", "simulationFrames", "aeroelastic", "aeroelasticAnimation"}:
                print(prefix + "/" + k, type(v).__name__, len(v) if hasattr(v, "__len__") else "", list(v)[:14] if isinstance(v, dict) else (list(v[0])[:14] if isinstance(v, list) and v and isinstance(v[0], dict) else ""))
            visit(v, prefix + "/" + k)
    elif isinstance(x, list) and x:
        visit(x[0], prefix + "[0]")
for path in PATHS:
    x = json.loads(path.read_text(encoding="utf-8-sig"))
    print("INPUT", str(path), path.stat().st_size, "ROOT_KEYS", list(x))
    visit(x)
    a=x['results']['unsteadyAnimation']
    print('ANIMATION_SUMMARY',json.dumps({k:v for k,v in a.items() if k not in {'frames','sharpyLog','calculationDetails'}},ensure_ascii=False)[:6800])
    print('FRAME0_KEYS', list(a['frames'][0]), 'WING_KEYS',list(a['frames'][0]['wings'][0]))
    reference=json.loads((BASE/'uvlm_results/s6/C1_baseline_frames.json').read_text())
    print('CLOCKS',a['frames'][0]['timeS'],a['frames'][1]['timeS'],a['frames'][-1]['timeS'])
    print('ARCHIVE_FORCE_MAX_ABS_DIFF',max(abs(float(f['forceW'][j])-float(g['forceW'][j])) for f,g in zip(a['frames'],reference)for j in range(3)))
