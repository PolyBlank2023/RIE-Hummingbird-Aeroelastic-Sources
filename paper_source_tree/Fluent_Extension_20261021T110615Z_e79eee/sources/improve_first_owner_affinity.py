"""Task-local CPU placement for a fresh, identity-checked running owner only.

No solver RPC, priority change, global setting, PID termination or model edit.
"""
from pathlib import Path
import ctypes as c,importlib.util,json,subprocess
from ctypes import wintypes as w
from datetime import datetime,timezone
from owned_fluent import ROOT,save,bind,utc
OLD=Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a/performance_affinity_20261019195916Z_89723eed/apply_task_affinity.py')
spec=importlib.util.spec_from_file_location('previous_readonly_win32_definitions',OLD);api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api);K=api.K
owner_path=ROOT/'runs/r070_f20_fb54e29f/owner.json';owner=json.loads(owner_path.read_text());assert owner['label']=='r070_f20'and owner['sessionReady']and not owner['ownershipReleased']
target=ROOT/'analysis/first_owner_cpu_placement.json';assert not target.exists()
started=datetime.fromisoformat(owner['startedUtc']).timestamp();handles={};selected=[];operations=[]
def get(pid,change=False):
 h=K.OpenProcess(0x1400|(0x200 if change else 0),False,int(pid));assert h,c.get_last_error()
 times=[w.FILETIME()for _ in range(4)];assert K.GetProcessTimes(h,*[c.byref(x)for x in times]);raw=api.ft(times[0]);stamp=(raw-116444736000000000)/1e7
 name=c.create_unicode_buffer(32768);n=w.DWORD(len(name));assert K.QueryFullProcessImageNameW(h,0,name,c.byref(n))
 mask,system=c.c_size_t(),c.c_size_t();assert K.GetProcessAffinityMask(h,c.byref(mask),c.byref(system))
 return h,dict(pid=int(pid),rawCreationFILETIME=raw,creationUtc=datetime.fromtimestamp(stamp,timezone.utc).isoformat(),secondsAfterOwnerLaunch=stamp-started,image=name.value,mask=int(mask.value))
try:
 command='Get-NetTCPConnection -State Listen -LocalPort '+str(int(owner['actualPort']))+' | Select-Object OwningProcess | ConvertTo-Json -Compress'
 p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],capture_output=True,text=True,check=True)
 socket=json.loads(p.stdout);socket=socket if isinstance(socket,list)else[socket];assert len(socket)==1
 h,host=get(socket[0]['OwningProcess']);handles[host['pid']]=h;assert 0<=host['secondsAfterOwnerLaunch']<30
 assert host['image'].lower().endswith(r'\3ddp_host\fl2610.exe')or(host['pid']==owner['actualCortexPid']and 'cx2610.exe'in host['image'].lower())
 h,cortex=get(owner['actualCortexPid']);handles[cortex['pid']]=h;assert 'cx2610.exe'in cortex['image'].lower()and 0<=cortex['secondsAfterOwnerLaunch']<30
 cmd="Get-CimInstance Win32_Process | Where-Object {$_.Name -eq 'fl_mpi2610.exe'} | Select-Object -ExpandProperty ProcessId | ConvertTo-Json -Compress"
 p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',cmd],capture_output=True,text=True,check=True);pids=json.loads(p.stdout)
 for pid in pids:
  h,x=get(pid,True)
  if 0<=x['secondsAfterOwnerLaunch']<30:
   assert x['image'].lower().endswith(r'\3ddp_node\fl_mpi2610.exe');handles[x['pid']]=h;selected.append(x)
  else:K.CloseHandle(h)
 assert len(selected)==4 and sorted(x['mask']for x in selected)==[1,64,4096,262144]
 classes={x['cpu']:x['efficiencyClass']for x in api.cpu_sets()if x['group']==0};assert classes[10]>classes[6]and classes[22]>classes[18]
 # Move only the two efficiency-core ranks to available performance-core IDs.
 for x in selected:
  if x['mask']not in (64,262144):continue
  h=handles[x['pid']];times=[w.FILETIME()for _ in range(4)];assert K.GetProcessTimes(h,*[c.byref(v)for v in times]);assert api.ft(times[0])==x['rawCreationFILETIME']
  wanted=(1<<10)if x['mask']==64 else(1<<22)
  assert K.SetProcessAffinityMask(h,wanted),c.get_last_error()
  actual,system=c.c_size_t(),c.c_size_t();assert K.GetProcessAffinityMask(h,c.byref(actual),c.byref(system))and actual.value==wanted
  operations.append(dict(pid=x['pid'],rawCreationFILETIME=x['rawCreationFILETIME'],beforeMask=x['mask'],afterMask=wanted,api='SetProcessAffinityMask',success=True))
 save(target,dict(schema='fresh-task-local-Fluent-CPU-placement-v1',completedUtc=utc(),owner=bind(owner_path),actualLiveSocketHost=host,actualLiveCortex=cortex,allFourUniquelyTimedRanks=selected,ownershipAssociation='Current SDK-bound local port/host/cortex and exactly four rank births in the sole Fluent launch interval; immutable raw creation times checked before writes',operations=operations,processCountUnchanged=True,physicalSettingsUnchanged=True,priorityUnchanged=True,solverRPC=False,globalPowerPlanUnchanged=True,unownedProcessesModified=False))
 print(json.dumps(dict(event='first_owner_cpu_placement_improved',operations=operations)),flush=True)
finally:
 for h in handles.values():K.CloseHandle(h)
