"""Retain one command while preparing and running seven remaining CFD cases.

r070_f20 is independently retained by the root. r070_f25 reuses the proven
identical first-three-cycle baseline. Up to two additional four-rank cases run
concurrently, keeping the campaign at a maximum of three active Fluent cases.
"""
from pathlib import Path
import argparse,json,os,subprocess,time
from owned_fluent import ROOT,save,bind,resources,utc,ANSYS
PY=ANSYS/'commonfiles/CPython/3_10/winx64/Release/python/python.exe'
DPY=Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')
ORDER=['r070_f30','r060_f20','r060_f25','r060_f30','r080_f20','r080_f25','r080_f30']
def main():
 lock=ROOT/'.remaining_grid_owner.json';token=os.urandom(12).hex()
 with lock.open('x')as f:json.dump(dict(token=token,pid=os.getpid(),createdUtc=utc()),f)
 active={};done=[];failed=[];start=time.monotonic()
 logroot=ROOT/'logs';statepath=ROOT/'grid_status.json'
 def launch_command(cmd,case,phase):
  out=(logroot/(case+'_'+phase+'.stdout.log')).open('xb');err=(logroot/(case+'_'+phase+'.stderr.log')).open('xb')
  p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));code=p.wait();out.close();err.close()
  save(logroot/(case+'_'+phase+'_execution.json'),dict(command=cmd,actualExitCode=code,completedUtc=utc()));return code
 try:
  remaining=ORDER.copy()
  while remaining or active:
   for case,item in list(active.items()):
    p,out,err,cmd=item
    if p.poll()is not None:
     code=p.wait();out.close();err.close();save(logroot/(case+'_flow_execution.json'),dict(command=cmd,actualExitCode=code,completedUtc=utc()))
     (done if code==0 else failed).append(case);del active[case]
     print(json.dumps(dict(event='case_process_returned',case=case,actualExitCode=code)),flush=True)
   if remaining and len(active)<2:
    case=remaining[0];mdir=ROOT/'motion'/case;ready=mdir/'readback_verification.json'
    if ready.exists():
     check=json.loads(ready.read_text());assert check['verificationPassed'] and check['fullCompressedRawHashVerifiedDuringExtraction']
     assert bind(mdir/'export_manifest.json')['sha256']==check['manifest']['sha256']
     r=resources()
     if r['availablePhysicalGiB']>=12 and r['availableCommitGiB']>=10:
      if not (mdir/'initial_mesh.json').exists():
       if launch_command([str(DPY),'-B',str(ROOT/'sources/prepare_initial_mesh.py'),case],case,'initial_mesh')!=0:
        failed.append(case);remaining.pop(0);continue
      if not (mdir/'compiled_motion.json').exists():
       if launch_command([str(PY),'-B',str(ROOT/'sources/build_case_motion.py'),case],case,'compile')!=0:
        failed.append(case);remaining.pop(0);continue
      out=(logroot/(case+'_flow.stdout.log')).open('xb');err=(logroot/(case+'_flow.stderr.log')).open('xb');cmd=[str(PY),'-B',str(ROOT/'sources/run_case.py'),case]
      p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));active[case]=(p,out,err,cmd);remaining.pop(0)
      print(json.dumps(dict(event='case_process_started',case=case,ownedPythonPid=p.pid,activeCases=list(active))),flush=True)
   save(statepath,dict(schema='remaining-seven-case-actual-execution-v1',updatedUtc=utc(),queued=remaining,active=list(active),completed=done,failed=failed,elapsedS=time.monotonic()-start,independentFirst20HzCase='r070_f20; root retained command28187',baseline25Hz='existing exact recorded-motion three-cycle prefix',scientificAccuracyClaimed=False))
   if remaining or active:time.sleep(5)
  save(ROOT/'grid_execution_returned.json',dict(completedUtc=utc(),actualReturnedCases=done,failedCases=failed,requestedCases=ORDER,elapsedS=time.monotonic()-start))
  print(json.dumps(dict(event='remaining_grid_returned',completed=done,failed=failed)),flush=True)
  return 0 if not failed else 2
 finally:
  # No unowned process is controlled. Normal completion reaps each own child.
  if active:save(ROOT/'retained_children_attention.json',dict(ownChildren=[dict(case=c,pid=x[0].pid)for c,x in active.items()],reason='Supervisor interrupted; inspect this invocation before any retry'))
  elif lock.exists()and json.loads(lock.read_text())['token']==token:lock.unlink()
if __name__=='__main__':raise SystemExit(main())
