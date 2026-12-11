"""Owned Fluent 26.1 compile/load + no-mesh arithmetic probe. No CFD solve."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib,json,os,shutil,subprocess,time,uuid
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'matched_udf_v1'
OUT=ROOT/('compile_probe_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8])
OUT.mkdir(exist_ok=False)
(OUT/'temp').mkdir()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for name in ['recorded_surface_grid_motion_v1.c','recorded_surface_table.h','export_manifest.json']:
    shutil.copy2(SOURCE/name,OUT/name)
journal=OUT/'compile_probe.jou'
journal.write_text('/define/user-defined/use-built-in-compiler? yes\n/define/user-defined/compiled-functions compile "libhb_recorded_v1" yes "recorded_surface_grid_motion_v1.c" "" "recorded_surface_table.h" ""\n/define/user-defined/compiled-functions load "libhb_recorded_v1"\n/define/user-defined/execute-on-demand "hb_recorded_probe_v1::libhb_recorded_v1"\n(display "HB_COMPILE_PROBE_JOURNAL_END\\n")\n/exit yes\n',encoding='ascii')
command=['C:/Program Files/ANSYS Inc/v261/fluent/ntbin/win64/fluent.exe','3ddp','-g','-t1','-i',str(journal)]
env=os.environ.copy();env.update(TEMP=str(OUT/'temp'),TMP=str(OUT/'temp'))
receipt=dict(schema='rineng-fluent-current-motion-compile-1',startedUtc=datetime.now(timezone.utc).isoformat(),command=command,cwd=str(OUT),journalSha256=sha(journal),sourceSha256=sha(OUT/'recorded_surface_grid_motion_v1.c'),tableSha256=sha(OUT/'recorded_surface_table.h'),runnerSha256=sha(Path(__file__)),caseLoaded=False,gridMotionExecuted=False,flowIterationsPerformed=False,oldLibraryLoaded=False)
begin=time.perf_counter();timed_out=False
print(json.dumps(dict(output=str(OUT),status='launched_no_flow')),flush=True)
with (OUT/'stdout.log').open('wb') as stdout,(OUT/'stderr.log').open('wb') as stderr:
    p=subprocess.Popen(command,cwd=OUT,env=env,stdout=stdout,stderr=stderr,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    receipt['ownedPid']=p.pid;(OUT/'execution_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    try:code=p.wait(timeout=240)
    except subprocess.TimeoutExpired:
        timed_out=True;subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));code=p.wait(timeout=30)
stdout_text=(OUT/'stdout.log').read_text(errors='replace')
receipt.update(actualExitCode=code,timedOut=timed_out,elapsedWallS=time.perf_counter()-begin,endedUtc=datetime.now(timezone.utc).isoformat(),stdoutSha256=sha(OUT/'stdout.log'),stderrSha256=sha(OUT/'stderr.log'),probeMarkerObserved='HB_RECORDED_PROBE_COMPLETE samples=' in stdout_text,interpolationProbeCreated=(OUT/'udf_interpolation_probe.csv').exists(),compiledLibraries={str(p.relative_to(OUT)):sha(p) for p in OUT.glob('libhb_recorded_v1/win64/*/libudf.dll')},journalErrorObserved='An error or interrupt occurred while reading the journal' in stdout_text)
(OUT/'execution_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(dict(output=str(OUT),receipt=receipt,stdoutTail=stdout_text[-7000:])),flush=True)
raise SystemExit(0 if code==0 and not timed_out and receipt['probeMarkerObserved'] and not receipt['journalErrorObserved'] else 1)
