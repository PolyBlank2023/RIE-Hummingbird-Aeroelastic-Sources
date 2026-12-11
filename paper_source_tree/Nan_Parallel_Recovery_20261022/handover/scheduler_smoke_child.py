from pathlib import Path
from datetime import datetime,timezone
import json,os,ctypes
p=Path('D:/A_paper_revision_RIE/Nan_Parallel_Recovery_20261022/evidence/scheduler_smoke_actual.json')
p.write_text(json.dumps({'actualChildRan':True,'nativeSolverLaunched':False,'pid':os.getpid(),'parentPid':os.getppid(),'completedUtc':datetime.now(timezone.utc).isoformat()}),encoding='utf-8')
