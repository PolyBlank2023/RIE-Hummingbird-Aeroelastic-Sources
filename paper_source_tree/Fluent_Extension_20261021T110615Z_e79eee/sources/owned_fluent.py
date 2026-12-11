"""Fresh local Fluent26.1 Popen ownership; never attaches to historical PIDs."""
from pathlib import Path
from datetime import datetime,timezone
import ctypes,hashlib,json,os,subprocess,sys,time,uuid
ROOT=Path(__file__).resolve().parents[1]
ANSYS=Path('C:/Program Files/ANSYS Inc/v261')
PYFLUENT=ANSYS/'commonfiles/CPython/3_10/winx64/Release/Ansys/PyFluentCore'
BASE_CASE=Path('D:/RIEfc/ffb4f5b46/initialized_fluid_t0.cas.h5')
BASE_DATA=BASE_CASE.with_name('initialized_fluid_t0.dat.h5')
def utc():return datetime.now(timezone.utc).isoformat()
def save(p,x):
 p=Path(p);q=p.with_suffix(p.suffix+'.pending');q.write_text(json.dumps(x,indent=2,default=str,allow_nan=False)+'\n',encoding='utf-8');os.replace(q,p)
def bind(p):
 p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
class Memory(ctypes.Structure):
 _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),('totalPhysical',ctypes.c_ulonglong),('availablePhysical',ctypes.c_ulonglong),('totalPage',ctypes.c_ulonglong),('availablePage',ctypes.c_ulonglong),('totalVirtual',ctypes.c_ulonglong),('availableVirtual',ctypes.c_ulonglong),('availableExtended',ctypes.c_ulonglong)]
def resources():
 m=Memory();m.length=ctypes.sizeof(m);assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
 return dict(checkedUtc=utc(),availablePhysicalGiB=m.availablePhysical/1024**3,availableCommitGiB=m.availablePage/1024**3)
class Owner:
 def __init__(self,label):
  assert label.replace('_','').isalnum()
  self.token=uuid.uuid4().hex;self.out=ROOT/'runs'/(label+'_'+self.token[:8]);self.out.mkdir()
  self.runtime=Path('D:/RIEfc')/('e'+self.token[:8]);self.runtime.mkdir()
  for n in ('tmp','cache','server'):(self.runtime/n).mkdir()
  self.state=dict(schema='fresh-nine-case-Fluent-owner-v1',token=self.token,label=label,startedUtc=utc(),output=str(self.out),runtime=str(self.runtime),ranks=4,precision='double',parentPid=os.getpid(),resources=resources(),ownershipReleased=False,solverLaunched=False)
  self.proc=None;self.session=None;self.streams=[]
 def __enter__(self):
  r=self.state['resources'];assert r['availablePhysicalGiB']>=8 and r['availableCommitGiB']>=6,r
  env=os.environ.copy();env.update(TEMP=str(self.runtime/'tmp'),TMP=str(self.runtime/'tmp'),TMPDIR=str(self.runtime/'tmp'),XDG_CACHE_HOME=str(self.runtime/'cache'),SERVER_INFO_DIR=str(self.runtime/'server'),PYTHONDONTWRITEBYTECODE='1',AWP_ROOT261=str(ANSYS))
  os.environ.update({k:env[k]for k in ('TEMP','TMP','TMPDIR','XDG_CACHE_HOME','SERVER_INFO_DIR','AWP_ROOT261')})
  os.chdir(self.runtime);sys.path.insert(0,str(PYFLUENT))
  import ansys.fluent.core as pf
  from ansys.fluent.core.launcher.standalone_launcher import StandaloneLauncher
  from ansys.fluent.core.launcher.launcher_utils import _await_fluent_launch
  pf.config.fluent_server_info_dir=str(self.runtime/'server');pf.config.launch_fluent_ip='127.0.0.1'
  launcher=StandaloneLauncher(mode='solver',product_version=261,dimension=3,precision='double',processor_count=4,ui_mode='no_gui_or_graphics',fluent_path=str(ANSYS/'fluent/ntbin/win64/fluent.exe'),cwd=str(self.runtime),env=env,py=False,start_timeout=90,cleanup_on_exit=False,start_transcript=False,start_watchdog=False)
  sif=Path(launcher._server_info_file_name).resolve();assert sif.parent==self.runtime/'server'
  kw=dict(launcher._kwargs)
  for n in ('fluent.stdout.log','fluent.stderr.log'):self.streams.append((self.out/n).open('wb'))
  kw.update(stdin=subprocess.PIPE,stdout=self.streams[0],stderr=self.streams[1],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  self.state['actualLaunchCommand']=launcher._launch_cmd
  try:
   self.proc=subprocess.Popen(launcher._launch_cmd,**kw);self.state.update(solverLaunched=True,freshLauncherPid=self.proc.pid);save(self.out/'owner.json',self.state)
   _await_fluent_launch(str(sif),90,launcher._sifile_last_mtime)
   # Explicit SDK exit must request server shutdown for this fresh owned session.
   # With False the installed SDK only disconnects, leaving the launcher alive.
   self.session=launcher.new_session._create_from_server_info_file(server_info_file_name=str(sif),file_transfer_service=None,cleanup_on_exit=True,start_transcript=False,launcher_args=launcher.argvals,inside_container=False)
   self.session._process=self.proc
   cp=self.session.connection_properties;self.state.update(actualPort=int(cp.port),actualCortexPid=cp.cortex_pid,version=str(self.session.get_fluent_version()),sessionReady=True)
   self.session.transcript.start(file_name=str(self.out/'actual_transcript.log'),write_to_stdout=False)
   save(self.out/'owner.json',self.state);print(json.dumps(dict(event='fresh_fluent_ready',output=str(self.out),ranks=4)),flush=True)
   return self
  except BaseException:
   self.__exit__(*sys.exc_info());raise
 def __exit__(self,typ,error,tb):
  if error:self.state['error']=dict(type=typ.__name__,message=str(error))
  if self.session is not None:
   try:self.session.exit();self.state['sdkExitReturned']=True
   except BaseException as e:self.state['sdkExitError']=str(e)
  if self.proc is not None:
   try:self.state['actualLauncherExitCode']=self.proc.wait(timeout=20)
   except subprocess.TimeoutExpired:
    # This exact retained Popen is the only permissible cleanup target.
    r=subprocess.run(['taskkill','/PID',str(self.proc.pid),'/T','/F'],capture_output=True,text=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));self.state['ownedTreeStopExitCode']=r.returncode
    try:self.state['actualLauncherExitCode']=self.proc.wait(timeout=10)
    except subprocess.TimeoutExpired:self.state['ownedClosureUnproven']=True
   self.state['ownershipReleased']=self.proc.poll() is not None
  for f in self.streams:f.close()
  normal=self.state.get('sdkExitReturned')is True and self.state.get('actualLauncherExitCode')==0 and self.state['ownershipReleased']and 'ownedTreeStopExitCode'not in self.state
  self.state.update(endedUtc=utc(),success=typ is None and normal,normalNativeClosurePassed=normal);save(self.out/'owner.json',self.state)
  print(json.dumps(dict(event='fresh_fluent_closed',output=str(self.out),success=self.state['success'],ownershipReleased=self.state['ownershipReleased'])),flush=True)
  if typ is None and not normal:raise RuntimeError('Fresh Fluent did not close normally; preserved owner receipt rejects publication')
  return False
