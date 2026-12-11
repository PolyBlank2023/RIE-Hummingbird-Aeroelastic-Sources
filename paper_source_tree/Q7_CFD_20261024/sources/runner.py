"""Fresh Q7 laminar100us/SIMPLE/600inner control; no solver by default.

--prepare repeats exact registered mesh-only preparation for100steps/10ms or
separately admitted400steps/40ms. --run-baseline needs a source/window-bound
root admission and repeats preparation. --probe-models queries actual installed
options without changing models or running fluid. Original inputs are immutable.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,copy,csv,ctypes,hashlib,importlib.util,json,math,os,re,shutil,subprocess,sys,time,uuid
from ctypes import wintypes
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
PROFILE=Path('D:/A_paper_revision_RIE/Computational_Completion_20261024T030356Z_8e8107/fluent/pilot100_profile.json')
ORIGINAL_RUNNER=Path('D:/A_paper_revision_RIE/Computational_Completion_20261024T030356Z_8e8107/fluent/run_time100_pilot.py')
ORIGINAL_RUNNER_SHA='dbabb3be04b8c537bd60efa614570452d1d5e80582630e58bb164396038de3cc'
INNER_CAP=600
PROFILE_SHA='3ba8c82ff41f1d232b91b4ee4bbd1c1a40678124e7f060b8253c0093b185b35b'
ANSYS=Path('C:/Program Files/ANSYS Inc/v261')
PYFLUENT=ANSYS/'commonfiles/CPython/3_10/winx64/Release/Ansys/PyFluentCore'
FLAGS=('recon/pressure-generic-gradient-t?','recon/pressure-recon-grad-ggcb?')
SAVE_PATH=('dynamicMesh','options','in_cylinder','write_in_cylinder_ouput','file_name')
FATAL=re.compile(r'floating.point.exception|received.a.fatal.signal|Divergence detected|negative cell volume|\bError:',re.I)
class Memory(ctypes.Structure):
 _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(n,ctypes.c_ulonglong)for n in ('totalPhysical','availablePhysical','totalPage','availablePage','totalVirtual','availableVirtual','extended')]
def utc():return datetime.now(timezone.utc).isoformat()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def bind(p):
 p=Path(p).resolve();h=hashlib.sha256()
 with p.open('rb')as f:
  for v in iter(lambda:f.read(1048576),b''):h.update(v)
 return dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest())
def verify(b):
 if bind(b['path'])!=b:raise ValueError('Immutable source/input changed: '+b['path'])
def save(p,v):
 p=Path(p);q=p.with_suffix(p.suffix+'.pending');q.write_text(json.dumps(v,indent=2,default=str,allow_nan=False)+'\n',encoding='utf-8');os.replace(q,p)
def load(name,b):
 verify(b);s=importlib.util.spec_from_file_location(name,b['path']);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def resources():
 m=Memory();m.length=ctypes.sizeof(m);assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
 return dict(utc=utc(),availablePhysicalGiB=m.availablePhysical/2**30,availableCommitGiB=m.availablePage/2**30,DfreeGiB=shutil.disk_usage(ROOT).free/2**30)
def source_preflight():
 assert bind(ORIGINAL_RUNNER)['sha256']==ORIGINAL_RUNNER_SHA
 assert bind(PROFILE)['sha256']==PROFILE_SHA
 p=read(PROFILE)
 for key in ('referenceProtocol','referenceEndReceipt','referenceAssessment','recordedPositions','recordedTimes'):verify(p[key])
 for b in p['referenceInitialCaseData']:verify(b)
 for b in p['unchangedSourceDependencies'].values():verify(b)
 end=read(p['referenceEndReceipt']['path']);a=read(p['referenceAssessment']['path'])
 assert end['actualNativeCallsReturned']==40 and a['strictPassedSteps']and len(a['strictPassedSteps'])==26
 assert p['reference250us40IsStrictPass']is False and p['dtS']==.0001 and p['steps']==100
 return p
def host_solvers():
 command=['powershell.exe','-NoProfile','-Command',"@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(fluent|fl2610|cx2610|fl_mpi2610|fluent_mpi2610)\.exe$' } | Select-Object ProcessId,ParentProcessId,Name,CreationDate,ExecutablePath) | ConvertTo-Json -Compress"]
 x=subprocess.run(command,capture_output=True,text=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
 assert x.returncode==0,(x.stdout,x.stderr)
 return json.loads(x.stdout)if x.stdout.strip()else []
def retained_identity(proc):
 # The retained kernel handle, not a later PID lookup, identifies cleanup ownership.
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
 kernel.GetProcessTimes.restype=wintypes.BOOL
 created,ended,kern,user=[wintypes.FILETIME()for _ in range(4)]
 assert kernel.GetProcessTimes(wintypes.HANDLE(int(proc._handle)),ctypes.byref(created),ctypes.byref(ended),ctypes.byref(kern),ctypes.byref(user))
 kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
 kernel.QueryFullProcessImageNameW.restype=wintypes.BOOL
 text=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(text))
 assert kernel.QueryFullProcessImageNameW(wintypes.HANDLE(int(proc._handle)),0,text,ctypes.byref(size))
 return dict(pid=proc.pid,rawCreationFILETIME=(created.dwHighDateTime<<32)|created.dwLowDateTime,image=bind(text.value),identityFromActualRetainedKernelHandle=True)
class Owner:
 def __init__(self,p,compiler):
  self.p=p;self.token=uuid.uuid4().hex;self.out=ROOT/'runs'/('p_'+self.token[:12]);self.out.mkdir(parents=True)
  self.runtime=ROOT/'runtime'/('e_'+self.token[:8]);self.runtime.mkdir(parents=True)
  for n in ('tmp','cache','server'):(self.runtime/n).mkdir()
  self.proc=self.session=None;self.streams=[];self.allowedSaveNames={p['referenceSettings']['dynamicMesh']['options']['in_cylinder']['write_in_cylinder_ouput']['file_name']}
  self.state=dict(schema='fresh-q7-SIMPLE100us-600inner-Fluent-owner-v1',token=self.token,startedUtc=utc(),output=str(self.out),runtime=str(self.runtime),processorCount=16,sessionReady=False,ownershipReleased=False,solverLaunched=False,observations=[],requiredClosedPredecessors=dict(actual16Compiler=compiler))
 def record(self,name,value):
  f=self.out/(f'{len(self.state["observations"]):04d}_'+name+'.json');save(f,dict(name=name,value=value,utc=utc()));self.state['observations'].append(dict(name=name,**bind(f)));self.persist()
 def persist(self):save(self.out/'console_stage.json',self.state)
 def __enter__(self):
  self.lock=ROOT/'.fresh_fluent16.lock'
  with self.lock.open('x',encoding='utf-8')as f:f.write(self.token)
  try:
   assert_no_native_overlap()
   observed=resources();assert observed['availablePhysicalGiB']>=20 and observed['availableCommitGiB']>=18 and observed['DfreeGiB']>=50,observed
   existing=host_solvers();assert not existing,existing
   self.state['preLaunchResources']=observed;self.state['actualOtherHostSolversBeforeLaunch']=existing
   sys.path.insert(0,str(PYFLUENT))
   import ansys.fluent.core as pf
   from ansys.fluent.core.launcher.standalone_launcher import StandaloneLauncher
   from ansys.fluent.core.launcher.launcher_utils import _await_fluent_launch
   env=dict(os.environ,TEMP=str(self.runtime/'tmp'),TMP=str(self.runtime/'tmp'),TMPDIR=str(self.runtime/'tmp'),XDG_CACHE_HOME=str(self.runtime/'cache'),SERVER_INFO_DIR=str(self.runtime/'server'),AWP_ROOT261=str(ANSYS),PYTHONDONTWRITEBYTECODE='1')
   os.environ.update({k:env[k]for k in ('TEMP','TMP','TMPDIR','XDG_CACHE_HOME','SERVER_INFO_DIR','AWP_ROOT261')});os.chdir(self.runtime)
   pf.config.fluent_server_info_dir=str(self.runtime/'server');pf.config.launch_fluent_ip='127.0.0.1'
   launcher=StandaloneLauncher(mode='solver',product_version=261,dimension=3,precision='double',processor_count=16,ui_mode='no_gui_or_graphics',fluent_path=str(ANSYS/'fluent/ntbin/win64/fluent.exe'),cwd=str(self.runtime),env=env,py=False,start_timeout=90,cleanup_on_exit=False,start_transcript=False,start_watchdog=False)
   sif=Path(launcher._server_info_file_name).resolve();assert sif.parent==self.runtime/'server'
   for n in ('fluent.stdout.log','fluent.stderr.log'):self.streams.append((self.out/n).open('wb'))
   kw=dict(launcher._kwargs);kw.update(stdin=subprocess.PIPE,stdout=self.streams[0],stderr=self.streams[1],creationflags=subprocess.CREATE_NO_WINDOW)
   self.proc=subprocess.Popen(launcher._launch_cmd,**kw);self.state.update(solverLaunched=True,actualLaunchCommand=launcher._launch_cmd,freshLauncherPid=self.proc.pid,retainedLaunchIdentity=retained_identity(self.proc));self.persist()
   _await_fluent_launch(str(sif),90,launcher._sifile_last_mtime)
   self.session=launcher.new_session._create_from_server_info_file(server_info_file_name=str(sif),file_transfer_service=None,cleanup_on_exit=True,start_transcript=False,launcher_args=launcher.argvals,inside_container=False);self.session._process=self.proc
   cp=self.session.connection_properties;self.state.update(sessionReady=True,actualPort=int(cp.port),actualCortexPid=cp.cortex_pid,actualVersion=str(self.session.get_fluent_version()),postLaunchResources=resources());self.persist()
   self.session.transcript.start(file_name=str(self.out/'actual_fluent_transcript.log'),write_to_stdout=False)
   print(json.dumps(dict(event='fresh16_ready',output=str(self.out),runtime=str(self.runtime))),flush=True);return self
  except BaseException:self.__exit__(*sys.exc_info());raise
 def __exit__(self,typ,error,tb):
  if error:self.state['error']=dict(type=typ.__name__,message=str(error))
  if self.session is not None:
   try:self.session.exit();self.state['sdkExitReturned']=True
   except BaseException as e:self.state['sdkExitError']=str(e)
  if self.proc is not None:
   while True:
    try:
     self.state['actualLauncherExitCode']=self.proc.wait(timeout=50);self.state['actualRetainedPopenWaitReturned']=True;break
    except subprocess.TimeoutExpired:
     self.state['actualRetainedExitStillPendingUtc']=utc();self.state['automaticTerminationOnTimeoutPerformed']=False;self.persist()
     print(json.dumps(dict(event='actual_owned_exit_pending',output=str(self.out),automaticKillPerformed=False)),flush=True)
   self.state['ownershipReleased']=self.proc.poll()is not None
  if self.proc is None:
   self.state.update(ownershipReleased=True,solverNeverLaunched=True)
  for f in self.streams:f.close()
  remaining=host_solvers();self.state['actualOtherHostSolversAfterClosure']=remaining;self.state['allFreshHostSolversConfirmedAbsent']=not remaining
  normal=not remaining and self.state.get('sdkExitReturned')is True and self.state.get('actualLauncherExitCode')==0 and self.state['ownershipReleased']and 'ownedTreeStopExitCode'not in self.state
  self.state.update(endedUtc=utc(),normalNativeClosurePassed=normal,success=typ is None and normal,postClosureResources=resources());self.persist();save(self.out/'actual_owner_exit.json',self.state)
  if self.lock.exists()and self.lock.read_text()==self.token and self.state['ownershipReleased']:self.lock.unlink()
  print(json.dumps(dict(event='fresh16_closed',output=str(self.out),normalNativeClosurePassed=normal)),flush=True)
  if typ is None and not normal:raise RuntimeError('Actual owned Fluent closure failed; do not publish or admit flow')
  return False

def hidden(s):return {k:s.scheme.eval("(rpgetvar '"+k+")")for k in FLAGS}
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)
def settings_match(o,reader,dt):
 actual=reader.actual_settings(o.session);comparison=copy.deepcopy(actual);expected=copy.deepcopy(o.p['referenceSettings']);expected['timeStepS']=dt
 for values in (comparison,expected):
  c=values['dynamicMesh']['options']['in_cylinder'];assert c['enabled']is False and c['write_in_cylinder_ouput']['enabled']is False
  f=c['write_in_cylinder_ouput'];assert f['file_name']in o.allowedSaveNames,f['file_name'];f['file_name']='EXACT_DISABLED_SAVE_METADATA'
 assert canon(comparison)==canon(expected),'Actual complete settings differ from reference plus sole timestep/verified-disabled-save metadata'
 assert hidden(o.session)==o.p['referenceHiddenFlags']
 return actual

def disabled_save_metadata(case):
 assert str(case).endswith('.cas.h5')
 return str(case)[:-7]+'.txt'

def configure_reference(o,reader,configure,zones):
 s=o.session;case=o.runtime/('configured_'+uuid.uuid4().hex[:8]+'.cas.h5')
 result=configure.configure(s,o.record,o.runtime,zones,case_name=case.name)
 assert Path(result['case']).resolve()==case and case.is_file()
 o.record('actual_saved_configured_case_binding',bind(case));o.allowedSaveNames.add(disabled_save_metadata(case))
 # Apply only reference numerical settings. Complete actual snapshots below
 # must equal the genuine reference, except dt and exact disabled file metadata.
 method=s.settings.solution.methods.p_v_coupling.flow_scheme;assert 'SIMPLE'in method.allowed_values();method.set_state('SIMPLE')
 s.settings.solution.methods.set_state(o.p['referenceSettings']['methods'])
 s.settings.solution.controls.set_state(o.p['referenceSettings']['controls'])
 if hidden(s)!=o.p['referenceHiddenFlags']:
  assert o.p['referenceHiddenFlags']==dict(zip(FLAGS,(False,True)))
  s.tui.solve.set.gradient_options.pressure_reconstruction_type('no')
 s.settings.solution.run_calculation.parameters.time_step_size=.0001
 s.settings.solution.run_calculation.parameters.max_iter_per_time_step=INNER_CAP
 observed=settings_match(o,reader,.0001);o.record('actual_reference_settings_with_only100us_step',observed)
 return observed

def capture_geometry(o,smoke,np,positions,times,at,bindings,members,routes,label):
 s=o.session;dest=o.out/label;dest.mkdir();coordinates={};observed_members={}
 # Capture UDF preserves existing files by design. Move only these owned,
 # unbound runtime copies; registration binds its separate immutable snapshots.
 expected_paths=[o.runtime/f'baffle_capture_{stem}_rank_{rank}.csv'for rank in range(16)for stem in ('nodes','complete')]
 assert all(p.is_file()for p in expected_paths)
 archive=dest/'preexisting_runtime_captures';archive.mkdir();archived=[];old_ids={}
 for source in expected_paths:
  before=bind(source);old_ids[source.name]=source.stat().st_ino;target=archive/source.name
  source.rename(target);assert bind(target)['sha256']==before['sha256']
  archived.append(dict(sourceBeforeMove=before,preserved=bind(target),sourceFileIdentity=old_ids[source.name],preservedFileIdentity=target.stat().st_ino))
 save(dest/'runtime_capture_preservation.json',archived)
 assert not any(p.exists()for p in expected_paths)
 start_ns=time.time_ns();s.execute_tui('/define/user-defined/execute-on-demand "'+smoke.CAPTURE_SYMBOL+'"')
 fresh=[]
 for source in expected_paths:
  assert source.is_file()and source.stat().st_ino!=old_ids[source.name]
  assert source.stat().st_mtime_ns>=start_ns-2000000000
  fresh.append(dict(binding=bind(source),newFileIdentity=source.stat().st_ino,mtimeNs=source.stat().st_mtime_ns,ctimeNs=source.stat().st_ctime_ns,creationTimeMayBeTunneledOnWindowsExFAT=True))
 save(dest/'fresh_capture_file_identity.json',dict(requestedAtNs=start_ns,filesystemTimestampToleranceS=2,all32NewIdentitiesAndFreshModificationTimesVerified=True,all32PathsAbsentBeforeCapture=True,creationTimesObservedNotUsedForFreshness=True,files=fresh))
 for rank in range(16):
  for stem in ('nodes','complete'):
   p=o.runtime/f'baffle_capture_{stem}_rank_{rank}.csv';shutil.copy2(p,dest/p.name)
  complete=smoke.rows(dest/f'baffle_capture_complete_rank_{rank}.csv')
  assert len(complete)==4 and all(int(x['rank'])==rank and int(x['compute_nodes'])==16 and int(x['complete'])==1 for x in complete)
  for row in smoke.rows(dest/f'baffle_capture_nodes_rank_{rank}.csv'):
   key=(rank,int(row['side']),int(row['node_id']));value=np.asarray([float(row[k])for k in ('x_m','y_m','z_m')])
   assert np.all(np.isfinite(value))
   if key in coordinates:assert np.max(np.abs(coordinates[key]-value))<=1e-12
   coordinates[key]=value;observed_members.setdefault((rank,key[1],int(row['thread_id'])),set()).add(key[2])
 assert set(coordinates)==set(bindings)and all(observed_members.get(k,set())==value for k,value in members.items())
 k=int(np.searchsorted(times,at,side='right'))-1;k=max(0,min(k,len(times)-2));q=(at-times[k])/(times[k+1]-times[k]);maximum=0.
 for key,row in bindings.items():
  side,i,j=(int(row[n])for n in ('side','span_cell','chord_cell'));u,v,off=(float(row[n])for n in ('span_weight','chord_weight','normal_offset_m'));assert abs(off)<=1e-10
  c=np.asarray([(1-q)*positions[k,side,i+di,j+dj]+q*positions[k+1,side,i+di,j+dj]for di,dj in ((0,0),(1,0),(0,1),(1,1))])
  expected=sum(weight*c[n]for n,weight in enumerate(((1-u)*(1-v),u*(1-v),(1-u)*v,u*v)))
  normal=np.cross((1-v)*(c[1]-c[0])+v*(c[3]-c[2]),(1-u)*(c[2]-c[0])+u*(c[3]-c[1]));expected+=off*normal/np.linalg.norm(normal)
  assert np.all(np.isfinite(expected))
  error=float(np.linalg.norm(coordinates[key]-expected));assert math.isfinite(error)
  maximum=max(maximum,error)
 assert maximum<=1e-12,maximum
 result=dict(timeS=at,completeCurrentRankLocalNodeAndThreadCoverage=True,maximumPositionErrorM=maximum,strict1e12PositionGatePassed=True,sourceTimes=bind(o.p['recordedTimes']['path']),captures=[bind(p)for p in dest.glob('*.csv')]);save(dest/'actual_geometry_comparison.json',result);return result

def prepare(o,p,mods):
 import numpy as np
 s=o.session;reader=mods['settingsReader'];physical=mods['physical'];register=mods['registration'];configure=mods['configure'];smoke=mods['smoke']
 pair=p['referenceInitialCaseData'];case=next(x for x in pair if x['path'].endswith('.cas.h5'))
 s.settings.file.read(file_type='case-data',file_name=case['path']);assert abs(float(s.scheme.eval("(rpgetvar 'flow-time)")))<1e-14 and reader.completed_time_steps(s)==0
 loaded=s.settings.setup.user_defined.unload.udf_library_name.allowed_values()
 for name in ('motion16','capture16'):
  if name in loaded:s.settings.setup.user_defined.unload(udf_library_name=[name])
 geometry=physical.prepare(s,o.record,o.runtime,o.out);zones=geometry['actualWingZones']
 s.settings.setup.dynamic_mesh.enabled=True;s.settings.setup.dynamic_mesh.methods.remeshing.enabled=False;s.settings.setup.dynamic_mesh.methods.layering.enabled=False
 def routes(label,first=False):return register.register(s,o.record,o.runtime,o.out,o.out/label,compiler_run=p['compilerRun'],compiler_session=p['compilerSession'],capture_already_exists=first)
 registration=routes('fresh_initial_registration',True);configure_reference(o,reader,configure,zones)
 # Save our own genuine initialized T0 pair before mesh-only preview.
 own=o.runtime/'own_initialized100us_T0.cas.h5';s.settings.file.write_case_data(file_name=str(own));o.allowedSaveNames.add(disabled_save_metadata(own))
 settings_match(o,reader,.0001)
 mp,manifest,bindings,members,route=smoke.route_model(Path(registration['manifest']).parent)
 positions=np.load(p['recordedPositions']['path'],mmap_mode='r');times=np.load(p['recordedTimes']['path'],mmap_mode='r')
 preview=o.out/'preview100';preview.mkdir();stream=(preview/'actual_mesh_preview.log').open('x',encoding='utf-8');callback=s.transcript.register_callback(lambda text:(stream.write(text),stream.flush()),keep_new_lines=True)
 checks=[];geometry_checks=[]
 try:
  for step in range(1,p['steps']+1):
   start=(o.out/'actual_fluent_transcript.log').stat().st_size
   s.settings.setup.dynamic_mesh.mesh_motion(dt=.0001,steps=1,display_grid=False,display_frequency=1,save_picture=False,enable_autosave=False,update_mesh_interfaces=False,update_overset_interfaces=False,update_monitors=False)
   for _ in range(20):
    with (o.out/'actual_fluent_transcript.log').open('rb')as f:f.seek(start);text=f.read().decode('utf-8',errors='replace')
    clocks=[float(x)for x in re.findall(r'Updating mesh to time\s*([\d.eE+-]+)',text)];vol=[float(x)for x in re.findall(r'Minimum Volume\s*=\s*([\d.eE+-]+)',text)];quality=[float(x)for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',text)]
    try:
     callbacks=smoke.callback_receipt(text,step*.0001,route,members)
    except ValueError:
     callbacks=None
    if clocks and vol and quality and callbacks:break
    time.sleep(.1)
   assert len(clocks)==len(vol)==len(quality)==1 and abs(clocks[0]-step*.0001)<1e-12 and vol[0]>0 and quality[0]>=.01 and not FATAL.search(text)
   callbacks=smoke.callback_receipt(text,step*.0001,route,members);checks.append(dict(step=step,timeS=clocks[0],minimumVolumeM3=vol[0],minimumQuality=quality[0],all64CallbacksObserved=callbacks['all64ActualLocalCallbacksObserved']))
   if step in p['offKnotCaptureSteps']:geometry_checks.append(capture_geometry(o,smoke,np,positions,times,step*.0001,bindings,members,route,f'preview_geometry_{step:04d}'))
  proof=dict(schema='actual-owned16-100us10ms-mesh-preview-v1',passed=True,steps=p['steps'],dtS=.0001,endS=p['endS'],meshOnly=True,fluidStepsExecuted=0,minimumQualityCriterion=.01,stepReports=checks,geometryChecks=geometry_checks,notFull12CyclePreview=True)
  save(preview/'actual_preview_receipt.json',proof)
 finally:s.transcript.unregister_callback(callback);stream.close()
 # Mesh preview is not elapsed fluid time. Restore only our own true T0.
 s.settings.file.read(file_type='case-data',file_name=str(own));assert abs(float(s.scheme.eval("(rpgetvar 'flow-time)")))<1e-14 and reader.completed_time_steps(s)==0
 registration=routes('fresh_post_preview_registration');configure_reference(o,reader,configure,zones)
 final=o.runtime/'prepared_q7_100us_T0.cas.h5';s.settings.file.write_case_data(file_name=str(final));o.allowedSaveNames.add(disabled_save_metadata(final))
 settings=settings_match(o,reader,.0001)
 result=dict(schema='actual-q7-SIMPLE100us600inner-preparation-v1',prepared=True,profile=bind(PROFILE),source=bind(__file__),ownerToken=o.token,output=str(o.out),ranks=16,dtS=.0001,steps=p['steps'],physicalEndS=p['endS'],maxInnerIterations=INNER_CAP,
  reference250us40Passed=False,referenceStrictPassCount=26,referenceProtocol=p['referenceProtocol'],referenceInitialState=pair,
  actualPreview=bind(preview/'actual_preview_receipt.json'),actualNewRegistration=bind(registration['manifest']),actualSettings=settings,hiddenFlags=hidden(s),
  actualInitializedCaseData=[bind(final),bind(final.with_name('prepared_q7_100us_T0.dat.h5'))],fluidStepsExecuted=0,allRequestedFluidStepsPending=True,full12CycleAdmission=False,physicalValidationEstablished=False)
 save(o.out/'actual_preparation_receipt.json',result);return result,geometry['actualWingZones']

def pilot(o,p,mods,prepared,zones):
 s=o.session;reader=mods['settingsReader'];parser=mods['residualParser'];reports=mods['reports'];loads=mods['loadParser']
 walls={wing:[x['name']for x in zones if x['side']==side]for side,wing in enumerate(('left','right'))};sides={name:wing for wing,names in walls.items()for name in names}
 (o.out/'loads').mkdir()
 observations=[];started=time.monotonic();history=o.out/'pilot_history.jsonl';native_call_seconds=[]
 def signed_reports(step):
  assert reader.completed_time_steps(s)==step
  clock=float(s.scheme.eval("(rpgetvar 'flow-time)"));assert abs(clock-step*.0001)<1e-12
  dest=reports.capture_six_decomposed_reports(s,walls,o.out/'loads',f'step_{step:04d}');signed={}
  for kind in ('forces','moments'):
   for axis in ('x','y','z'):
    sections=loads.parse(dest/(kind+'_'+axis+'.txt'),sides);vec=next(x for x in sections if x['vectorSection']);proj=next(x for x in sections if not x['vectorSection']);value,arithmetic=loads.arithmetic(vec,proj,sides);assert all(x['passed']for x in arithmetic)
    assert all(math.isfinite(v)for wing in value.values()for part in wing for v in part)
    if kind in signed:assert canon(signed[kind])==canon(value),'Vector reports must remain identical across projection queries'
    else:signed[kind]=value
  return dict(step=step,timeS=clock,signedLoads=signed,actualReportReceipt=bind(dest/'actual_report_receipt.json'))
 initial=signed_reports(0);save(o.out/'actual_initial_signed_loads.json',initial);capture_mass_report(o,reader,0)
 with history.open('x',encoding='utf-8')as hist:
  hist.write(json.dumps(initial,allow_nan=False)+'\n');hist.flush()
  for step in range(1,p['steps']+1):
   assert_no_native_overlap();observed_resources=resources();assert observed_resources['availableCommitGiB']>=12
   settings_match(o,reader,.0001);assert reader.completed_time_steps(s)==step-1
   log=o.out/'actual_fluent_transcript.log';offset=log.stat().st_size
   native_start=time.monotonic();s.settings.solution.run_calculation.dual_time_iterate(time_step_count=1,max_iter_per_step=INNER_CAP);native_call_seconds.append(time.monotonic()-native_start)
   clock=float(s.scheme.eval("(rpgetvar 'flow-time)"));count=reader.completed_time_steps(s)
   for attempt in range(21):
    with log.open('rb')as f:f.seek(offset);text=f.read().decode('utf-8',errors='replace')
    if len(parser.analyze_text(text,target=1e-5)['completedSteps'])==1:break
    time.sleep(.1)
   gate=reader.segment_gate(parser,text,step,step*.0001,clock,count);actual=gate['actualResidualAnalysis']['completedSteps'][0]
   assert gate['exactStepAndClockPassed']and gate['fatalDiagnosticAbsent']and actual['lastResidualsFinite']and not FATAL.search(text)
   signed=signed_reports(step)['signedLoads']
   meshdir=o.out/f'mesh_{step:04d}';meshdir.mkdir();f=(meshdir/'actual_mesh.log').open('x',encoding='utf-8');cb=s.transcript.register_callback(lambda text:(f.write(text),f.flush()),keep_new_lines=True)
   try:
    s.settings.mesh.check();s.settings.mesh.quality()
    for attempt in range(20):
     text=(meshdir/'actual_mesh.log').read_text()
     if re.search(r'Minimum Orthogonal Quality\s*=',text)and re.search(r'(?:Minimum Volume\s*=|minimum volume \(m3\):)',text):break
     time.sleep(.1)
   finally:s.transcript.unregister_callback(cb);f.close()
   text=(meshdir/'actual_mesh.log').read_text();vol=[float(x)for x in re.findall(r'(?:Minimum Volume\s*=|minimum volume \(m3\):)\s*([\d.eE+-]+)',text)];quality=[float(x)for x in re.findall(r'Minimum Orthogonal Quality\s*=\s*([\d.eE+-]+)',text)];assert vol and min(vol)>0 and quality and min(quality)>=.01
   row=dict(step=step,timeS=clock,strictResidualAndMarkerPassed=gate['strictGatePassed'],actualResidual=actual,signedLoads=signed,minimumVolumeM3=min(vol),minimumQuality=min(quality),elapsedS=time.monotonic()-started,nativeFluidCallWallS=native_call_seconds[-1],resourcesBeforeStep=observed_resources)
   hist.write(json.dumps(row,allow_nan=False)+'\n');hist.flush();observations.append(row)
   if step%20==0 or step==p['steps']:
    capture_mass_report(o,reader,step)
   if step in p['checkpointSteps']:
    path=o.out/f'checkpoint_{step:04d}';path.mkdir();s.settings.file.write_case_data(file_name=str(path/'actual_fields.cas.h5'));o.allowedSaveNames.add(str(path/'actual_fields.txt'));settings_match(o,reader,.0001)
   if step%20==0:print(json.dumps(dict(event='bounded_fluid_progress',step=step,steps=p['steps'],timeS=clock)),flush=True)
 save(o.out/'actual_pilot_end_receipt.json',dict(schema='actual-q7-baseline100us600inner-result-v1',completedSteps=len(observations),requestedSteps=p['steps'],actualEndS=p['endS'],maxInnerIterations=INNER_CAP,strictPassedSteps=sum(x['strictResidualAndMarkerPassed']for x in observations),strictPassedStepIds=[x['step']for x in observations if x['strictResidualAndMarkerPassed']],historyIncludesActualT0AndAllReturnedSteps=True,initialSignedLoads=bind(o.out/'actual_initial_signed_loads.json'),nativeFluidCallsWallSeconds=sum(native_call_seconds),allResidualMissesPreserved=True,elapsedS=time.monotonic()-started,history=bind(history),source=bind(__file__),profile=bind(PROFILE),referenceProtocol=p['referenceProtocol'],CFDQualified=False,physicalAccuracyQualified=False,settledPeriodicityQualified=False,full12CycleAdmitted=False))

def assert_no_native_overlap():
 command=['powershell.exe','-NoProfile','-Command',"@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\\.exe$' -and $_.CommandLine -match '(run_worker\\.py|Nan_Parallel_Expansion|Nan_Parallel_Recovery|native[\\\\/]stiffness)' } | Select-Object ProcessId,CreationDate,ExecutablePath,CommandLine) | ConvertTo-Json -Compress"]
 x=subprocess.run(command,capture_output=True,text=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
 assert x.returncode==0,(x.stdout,x.stderr)
 active=json.loads(x.stdout)if x.stdout.strip()else []
 assert not active,dict(reason='Native worker overlap refused',processes=active)
 x=subprocess.run(['docker','ps','--format','{{.ID}} {{.Names}}'],capture_output=True,text=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
 if x.returncode==0:
  assert not x.stdout.strip(),dict(reason='Running container overlap refused conservatively',containers=x.stdout)
  return dict(actualNativeWorkerCommandMatches=[],actualRunningContainers=[],dockerQueryActualExitCode=0,solverOrContainerStopped=False)
 # A stopped Docker Desktop daemon is not started just for a CFD guard. It
 # counts as inactive ONLY with independently absent localVM/backend hosts and
 # a successful read-only WSL running-distro query showing no running distro.
 hosts=subprocess.run(['powershell.exe','-NoProfile','-Command',"@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(vmmem|vmmemWSL|com[.]docker[.]backend|Docker Desktop|dockerd)([.]exe)?$' } | Select-Object ProcessId,Name,CreationDate) | ConvertTo-Json -Compress"],capture_output=True,text=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
 assert hosts.returncode==0 and (not hosts.stdout.strip() or json.loads(hosts.stdout)==[]),(hosts.stdout,hosts.stderr)
 wsl=subprocess.run(['wsl.exe','--list','--running','--quiet'],capture_output=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
 stdout=wsl.stdout.decode('utf-16-le',errors='replace').replace('\x00','').strip('\ufeff\r\n ')
 assert wsl.returncode==0 and not stdout,dict(reason='Dockerdaemonunavailable and runningWSL state not proved empty',stdout=stdout,stderr=repr(wsl.stderr))
 return dict(actualNativeWorkerCommandMatches=[],dockerQueryActualExitCode=x.returncode,dockerDaemonUnavailable=True,actualLocalVmAndDockerBackendHosts=[],actualWslRunningDistros=[],solverOrContainerStopped=False)

def installed_models_probe(o):
 s=o.session;v=s.settings.setup.models.viscous
 before=v.get_state();result=dict(schema='actual261-model-allowed-values-query-v1',actualVersion=str(s.get_fluent_version()),before=before,modelMutated=False,fluidStepsExecuted=0)
 for key in ('model','k_omega_model','transition_module'):
  try:
   node=getattr(v,key);result[key]=dict(actualAllowedValues=list(node.allowed_values()),actualState=node.get_state())
  except Exception as e:result[key]=dict(unavailableWhileCurrentModelInactive=True,errorType=type(e).__name__,error=str(e))
 assert canon(v.get_state())==canon(before)
 result['actualSettingsUnchanged']=True
 o.record('actual_installed_model_options_read_only',result)
 return result

def capture_mass_report(o,reader,step):
 # External pressure outlets only. Wing parent/shadow sides are INTERNAL and
 # must not be double-counted in an external mass balance. This is a report,
 # not a conservation pass or an extra fluid solve.
 actual=reader.actual_settings(o.session);zones=sorted(actual['boundaries']['pressure_outlet'])
 dest=o.out/'mass_flux';dest.mkdir(exist_ok=True);path=dest/f'step_{step:04d}.txt'
 note=dict(schema='actual-external-boundary-mass-report-attempt-v1',step=step,timeS=float(o.session.scheme.eval("(rpgetvar 'flow-time)")),externalPressureOutletZones=zones,internalWingSidesExcluded=True,momentumBalanceOrConservationPassClaimed=False)
 try:
  assert zones and len(zones)==len(set(zones)) and not path.exists()
  value=o.session.settings.results.report.fluxes.mass_flow(zones=zones,write_to_file=True,file_name=str(path),append_data=False)
  assert path.is_file()and path.stat().st_size>0
  note.update(actualReportWritten=True,report=bind(path),actualReturnedValue=value)
 except Exception as e:note.update(actualReportWritten=False,errorType=type(e).__name__,error=str(e))
 save(dest/f'step_{step:04d}_receipt.json',note)
 return note

def planned_profile(steps):
 assert steps in (100,400),'Only separately admitted10ms oronefull40mscycle'
 p=source_preflight();p['steps']=steps;p['endS']=steps*.0001
 p['schema']='q7-derived-laminar100us600inner-request-v1';p['innerCap']=INNER_CAP;p['immutableBaseProfile']=bind(PROFILE)
 p['offKnotCaptureSteps']=sorted(set(p['offKnotCaptureSteps']+[steps]+([160,240,320,400]if steps==400 else [])))
 p['checkpointSteps']=sorted(set(p['checkpointSteps']+[steps]+([160,240,320,400]if steps==400 else [])))
 p['ownPreviewScope']='Own full requestedstartupwindow; noflowor12cycleproof'
 return p

def validate_admission(a,p):
 assert a.get('schema')=='authorized-q7-baseline-laminar-100us600inner-v1'
 assert a.get('source')==bind(__file__)and a.get('profile')==bind(PROFILE)
 assert a.get('rootAuthorizedFluidPilot')is True and a.get('fluidSteps')==p['steps']and a.get('ranks')==16 and a.get('maxInnerIterations')==INNER_CAP
 assert a.get('physicalWindowS')==[0,p['endS']]and a.get('flowModel')=='laminar'
 for key in ('preparation','preparationOwnerExit'):verify(a[key])
 prior=read(a['preparation']['path']);closed=read(a['preparationOwnerExit']['path'])
 assert prior['prepared']is True and prior['source']==bind(__file__)and prior['profile']==bind(PROFILE)and prior['fluidStepsExecuted']==0
 assert prior['steps']==p['steps']and prior['maxInnerIterations']==INNER_CAP and prior['allRequestedFluidStepsPending']is True
 assert closed['normalNativeClosurePassed']is True and closed['actualLauncherExitCode']==0 and closed['actualRetainedPopenWaitReturned']is True and closed['allFreshHostSolversConfirmedAbsent']is True
 assert Path(prior['output']).resolve()==Path(closed['output']).resolve()
 if p['steps']==400:
  # A fullcycle is NEVER automatic. Bind the fresh shortcontrol's actual end
  # and owner0; retain every actual residual result, including any failure.
  for key in ('shortBaselineResult','shortBaselineOwnerExit'):verify(a[key])
  short=read(a['shortBaselineResult']['path']);end=read(a['shortBaselineOwnerExit']['path'])
  assert short['source']==bind(__file__)and short['completedSteps']==100 and short['requestedSteps']==100 and short['strictPassedSteps']==100
  assert end['normalNativeClosurePassed']is True and end['actualLauncherExitCode']==0 and end['actualRetainedPopenWaitReturned']is True
  assert Path(a['shortBaselineResult']['path']).parent==Path(end['output']).resolve()
 return True

def source_checks():
 import ast
 original=ast.parse(ORIGINAL_RUNNER.read_text(encoding='utf-8'));current=ast.parse(Path(__file__).read_text(encoding='utf-8'))
 old={n.name:ast.dump(n,include_attributes=False)for n in original.body if isinstance(n,ast.FunctionDef)}
 new={n.name:ast.dump(n,include_attributes=False)for n in current.body if isinstance(n,ast.FunctionDef)}
 unchanged=('retained_identity','hidden','canon','settings_match','disabled_save_metadata','capture_geometry','resources','host_solvers')
 assert all(old[k]==new[k]for k in unchanged)
 text=Path(__file__).read_text(encoding='utf-8');tree=ast.parse(text)
 assert INNER_CAP==600 and PROFILE_SHA=='3ba8c82ff41f1d232b91b4ee4bbd1c1a40678124e7f060b8253c0093b185b35b'
 assert not any(isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr in ('terminate','kill')for n in ast.walk(tree))
 assert not any(isinstance(n,ast.Call)and isinstance(n.func,ast.Attribute)and n.func.attr=='dual_time_iterate' for n in ast.walk(next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='prepare')))
 for invalid in (0,40,101,1920,4800):
  try:planned_profile(invalid)
  except AssertionError:pass
  else:raise AssertionError('Undeclaredwindowaccepted')
 for a in ({},{'schema':'authorized-q7-baseline-laminar-100us600inner-v1'}):
  try:validate_admission(a,dict(steps=100,endS=.01))
  except (AssertionError,KeyError):pass
  else:raise AssertionError('Unboundproductionaccepted')
 print(json.dumps(dict(sourceChecksPassed=True,unchangedPureOrScientificGuards=list(unchanged),invalidWindowsRefused=5,missingAdmissionRefused=2,noFluidInPrepare=True,solverLaunched=False)))

def main():
 parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--prepare',action='store_true');g.add_argument('--run-baseline',action='store_true');g.add_argument('--probe-models',action='store_true');g.add_argument('--source-checks',action='store_true');parser.add_argument('--steps',type=int,choices=(100,400),default=100);parser.add_argument('--production-admission-json',type=Path);args=parser.parse_args()
 if args.source_checks:source_checks();return 0
 p=planned_profile(args.steps)
 if not(args.prepare or args.run_baseline or args.probe_models):print(json.dumps(dict(sourcePreflightPassed=True,source=bind(__file__),originalRunner=bind(ORIGINAL_RUNNER),profile=bind(PROFILE),windowS=[0,p['endS']],steps=p['steps'],maxInnerIterations=INNER_CAP,solverLaunched=False)));return 0
 if args.run_baseline:
  assert args.production_admission_json is not None,'Source/window-bound rootadmissionrequired'
  validate_admission(read(args.production_admission_json),p)
 else:assert args.production_admission_json is None
 mods={k:load('q7_'+k,b)for k,b in p['unchangedSourceDependencies'].items()}
 guard=mods['compilerGuard'].closed_guard();compiler=guard.compiler16_closed(p['compilerRun'],p['compilerSession'])
 with Owner(p,compiler)as o:
  save(o.out/'prospective_q7_plan.json',dict(schema='q7-baseline-laminar-plan-v1',source=bind(__file__),originalRunner=bind(ORIGINAL_RUNNER),profile=bind(PROFILE),maxInnerIterations=INNER_CAP,requestedSteps=p['steps'],windowS=[0,p['endS']],flowModel='laminar',fullCycleAutomaticallyAdmitted=False))
  save(o.out/'prospective_profile.json',p)
  if args.probe_models:
   installed_models_probe(o)
  else:
   prepared,zones=prepare(o,p,mods);installed_models_probe(o)
   assert o.session.settings.setup.models.viscous.model.get_state()=='laminar'
   if args.run_baseline:pilot(o,p,mods,prepared,zones)
   if not args.run_baseline:print(json.dumps(dict(event='actual_q7_preparation_complete_no_fluid',preparation=bind(o.out/'actual_preparation_receipt.json'))),flush=True)
  source_preflight()
 return 0
if __name__=='__main__':raise SystemExit(main())
