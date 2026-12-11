"""Independent145303-cell Q7 startup control. No solver by default.

The pinned baseline numerical/owner/preparation functions are reused unchanged.
Only the genuine coarse T0 case/data pair and a separate output namespace differ.
Preparation always performs fresh16-rank capture/registration and own preview.
No baseline worker/output/source is attached to, overwritten or resumed.
"""
from pathlib import Path
import argparse, copy, hashlib, importlib.util, json, math, sys
sys.dont_write_bytecode=True
PACKET=Path(__file__).resolve().parents[1]
ROOT=PACKET/'coarse_control'
BASELINE=PACKET/'sources/runner.py'
BASELINE_SHA='967370cecfdedcad160e0329d4dea4ff16c40ac47ef17bf7e42d690e4c4c4736'
COARSE=[dict(path='D:/RIEfc/ffb4f5b46/initialized_fluid_t0.cas.h5',bytes=3538996,sha256='0660cbe19d4d4973aece26c3dd139dd7cc7eb95b2978521fa6aa7ff388674c70'),
        dict(path='D:/RIEfc/ffb4f5b46/initialized_fluid_t0.dat.h5',bytes=1440249,sha256='4777a48e953b7f192cf22c5689a9159cfec724382b5ff4c7e39c5b9f77eaecd3')]

def bind(p):
 p=Path(p).resolve();h=hashlib.sha256()
 with p.open('rb')as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return dict(path=str(p),bytes=p.stat().st_size,sha256=h.hexdigest())

def verify(binding):
 actual=bind(binding['path'])
 assert actual['bytes']==binding['bytes']and actual['sha256']==binding['sha256'],binding['path']
 return actual

def baseline_module():
 assert bind(BASELINE)['sha256']==BASELINE_SHA,'Frozen baseline source changed'
 spec=importlib.util.spec_from_file_location('q7_frozen_baseline_for_coarse',BASELINE)
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 # Operational output root only. No function, source/profile or numerical
 # constant is substituted. Shared host/Native guards still prevent overlap.
 module.ROOT=ROOT
 return module

class SharedPacketLock:
 """Keep the shared Q7 exclusion lock distinct from the private owner lock."""
 def __init__(self,base,owner):
  self.base=base;self.owner=owner;self.path=PACKET/'.fresh_fluent16.lock'
 def __enter__(self):
  # Exclusive create cannot replace a baseline/refined owner's existing lock.
  with self.path.open('x',encoding='utf8')as f:f.write(self.owner.token)
  self.state=dict(schema='actual-q7-coarse-shared-lock-v1',path=str(self.path),token=self.owner.token,
   acquiredExclusively=True,privateOwnerLock=str(ROOT/'.fresh_fluent16.lock'),released=False)
  self.base.save(self.owner.out/'shared_q7_lock_receipt.json',self.state)
  return self
 def __exit__(self,typ,value,tb):
  try:
   remaining=self.base.host_solvers()
   self.state['actualOtherHostSolversAfterOwnerExit']=remaining
   self.state['allFreshHostSolversConfirmedAbsent']=not remaining
   owns=self.path.exists()and self.path.read_text(encoding='utf8')==self.owner.token
   self.state['exactOwnTokenStillPresent']=owns
   if not remaining and owns:
    self.path.unlink();self.state['released']=True
  except Exception as error:
   self.state['cleanupObservationError']=repr(error)
  self.base.save(self.owner.out/'shared_q7_lock_receipt.json',self.state)
  if typ is None:assert self.state['released'],'Shared lock retained because actual solver absence/own token was not proved'
  return False

def profile(base):
 p=base.planned_profile(100)
 for b in COARSE:verify(b)
 original=copy.deepcopy(p['referenceInitialCaseData'])
 p['referenceInitialCaseData']=[verify(b)for b in COARSE]
 p['schema']='q7-coarse145303-laminar100us600inner-request-v1'
 p['meshControl']=dict(coarseSourceCaseData=p['referenceInitialCaseData'],baselineSourceCaseData=original,
  frozenBaselineImplementation=bind(BASELINE),adapterSource=bind(__file__),expectedCells=145303,
  timeStepS=.0001,maxInnerIterations=600,physicalWindowS=[0,.01],onlyPhysicalInputChanged='volume-mesh topology and its genuine uniform initialized T0 field representation',
  pressureSurfaceRefinementClaimed=False,flowModel='laminar',settingsExceptMeshAndRegistrationUnchanged=True)
 return p

def check_profile_delta(base,p):
 original=base.planned_profile(100)
 changed={k for k in set(original)|set(p)if original.get(k)!=p.get(k)}
 assert changed=={'schema','referenceInitialCaseData','meshControl'},changed
 assert p['steps']==100 and p['dtS']==.0001 and p['endS']==.01 and p['innerCap']==600
 assert p['referenceSettings']==original['referenceSettings']and p['referenceHiddenFlags']==original['referenceHiddenFlags']
 assert p['unchangedSourceDependencies']==original['unchangedSourceDependencies']
 return sorted(changed)

def read_case_state(case,data):
 # Offline HDF5 extraction only; invoke --inspect-inputs with the existing
 # Native analysis Python+analysis_deps. This imports no solver engine.
 try:import h5py
 except ImportError:
  sys.path.insert(0,'D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020/analysis_deps')
  import h5py
 import numpy as np
 import re
 with h5py.File(case,'r')as h:
  text=h['settings/Rampant Variables'][0].decode()
  clock=re.findall(r'\(flow-time\s+([^\s()]+)\)',text);step=re.findall(r'\(time-step\s+([^\s()]+)\)',text)
  assert len(clock)==len(step)==1 and float(clock[0])==0 and int(step[0])==0
  nodes=h['meshes/1/nodes/coords'];keys=list(nodes)
  assert len(keys)==1
  xyz=nodes[keys[0]][:];assert xyz.ndim==2 and xyz.shape[1]==3 and np.isfinite(xyz).all()
  nn=h['meshes/1/faces/nodes/1/nnodes'][:];flat=h['meshes/1/faces/nodes/1/nodes'][:]-1;starts=np.r_[0,np.cumsum(nn)]
  z=h['meshes/1/faces/zoneTopology'];names=z['name'][0].decode().split(';')
  walls={}
  for name in ('wall','wall-shadow','wall.1','wall.1-shadow'):
   i=names.index(name);lo,hi=int(z['minId'][i])-1,int(z['maxId'][i]);faces=[]
   for j in range(lo,hi):
    ids=flat[starts[j]:starts[j+1]];assert len(ids)==3
    v=xyz[ids];order=np.lexsort((v[:,2],v[:,1],v[:,0]));faces.append(tuple(v[order].ravel()))
   walls[name]=np.asarray(sorted(faces));assert walls[name].shape==(320,9)
  cells=h['meshes/1/cells/zoneTopology'];cellcount=int(np.sum(cells['maxId'][:]-cells['minId'][:]+1))
  bounds=dict(lowM=xyz.min(axis=0).tolist(),highM=xyz.max(axis=0).tolist())
 with h5py.File(data,'r')as h:
  field={}
  for name in ('SV_U','SV_V','SV_W','SV_P','SV_DENSITY','SV_MU_LAM'):
   node=h['results/1/phase-1/cells/'+name];a=np.concatenate([np.asarray(node[k][:]).ravel()for k in node])
   assert len(a)==cellcount and np.isfinite(a).all()
   field[name]=dict(minimum=float(a.min()),maximum=float(a.max()),allExactlyUniform=bool(np.all(a==a[0])))
 return dict(flowTimeS=0,completedSteps=0,cellCount=cellcount,nodeCount=len(xyz),wholeNodeBounds=bounds,initialCellFields=field),walls

def inspect_inputs(base,p):
 original=p['meshControl']['baselineSourceCaseData']
 coarse,wc=read_case_state(COARSE[0]['path'],COARSE[1]['path'])
 fine,wf=read_case_state(original[0]['path'],original[1]['path'])
 assert coarse['cellCount']==145303 and fine['cellCount']==276583
 expected=dict(SV_U=0.,SV_V=0.,SV_W=0.,SV_P=0.,SV_DENSITY=1.225,SV_MU_LAM=1.7894e-5)
 for name,value in expected.items():
  for state in (coarse,fine):
   v=state['initialCellFields'][name]
   assert v['allExactlyUniform']and v['minimum']==v['maximum']==value,(name,v)
 import numpy as np
 errors={name:float(np.max(np.abs(wc[name]-wf[name])))for name in wc}
 assert max(errors.values())<=1e-12,errors
 for key in ('lowM','highM'):assert np.max(np.abs(np.asarray(coarse['wholeNodeBounds'][key])-fine['wholeNodeBounds'][key]))<=1e-12
 for b in COARSE+original:verify(b)
 result=dict(schema='offline-genuine-coarse-vs-baseline-T0-input-check-v1',source=bind(__file__),baselineImplementation=bind(BASELINE),
  coarseInputs=[verify(b)for b in COARSE],baselineInputs=[verify(b)for b in original],coarse=coarse,baseline=fine,
  wallShadowSides=1280,physicalSurfaceTriangles=640,sortedTriangleCoordinateMaxErrorM=errors,exactInitialPrimitiveFieldsMatched=True,
  sameDomainNodeBounds=True,surfaceGeometryAndTriangulationMatchedWithin1e12M=True,
  solverLaunched=False,flowCalculated=False,nearWallIndependenceOrFlowAccuracyEstablished=False)
 out=PACKET/'analysis/coarse_T0_input_check_v2.json';assert not out.exists(),'Preserve previous input inspection'
 out.parent.mkdir(parents=True,exist_ok=True);base.save(out,result)
 print(json.dumps(dict(inputCheck=bind(out),passed=True,solverLaunched=False),indent=2));return out

def validate_admission(base,p,a):
 assert a.get('schema')=='authorized-q7-coarse145303-startup-v1'
 assert a.get('source')==bind(__file__)and a.get('baselineImplementation')==bind(BASELINE)
 assert a.get('rootAuthorizedFluidPilot')is True and a.get('fluidSteps')==100 and a.get('ranks')==16 and a.get('maxInnerIterations')==600
 assert a.get('physicalWindowS')==[0,.01]and a.get('flowModel')=='laminar'
 assert a.get('coarseSourceCaseData')==p['referenceInitialCaseData']
 for k in ('inputCheck','preparation','preparationOwnerExit','baselineResult','baselineOwnerExit'):verify(a[k])
 check=base.read(a['inputCheck']['path']);prior=base.read(a['preparation']['path']);closed=base.read(a['preparationOwnerExit']['path'])
 assert check['source']==bind(__file__)and check['exactInitialPrimitiveFieldsMatched']and check['sameDomainNodeBounds']and check['coarseInputs']==p['referenceInitialCaseData']
 assert prior['schema']=='actual-q7-coarse145303-preparation-v1'and prior['source']==bind(__file__)and prior['baselineImplementation']==bind(BASELINE)
 assert prior['coarseSourceCaseData']==p['referenceInitialCaseData']and prior['fluidStepsExecuted']==0
 assert closed['normalNativeClosurePassed']and closed['actualLauncherExitCode']==0 and closed['actualRetainedPopenWaitReturned']and closed['allFreshHostSolversConfirmedAbsent']
 assert Path(prior['output']).resolve()==Path(closed['output']).resolve()and Path(prior['output']).resolve().parent==ROOT/'runs'
 base.verify(prior['underlyingPreparation']);underlying=base.read(prior['underlyingPreparation']['path'])
 assert underlying['prepared']and underlying['source']==bind(BASELINE)and underlying['referenceInitialState']==p['referenceInitialCaseData']
 assert underlying['steps']==100 and underlying['maxInnerIterations']==600 and underlying['fluidStepsExecuted']==0
 result=base.read(a['baselineResult']['path']);end=base.read(a['baselineOwnerExit']['path'])
 assert result['source']==bind(BASELINE)and result['completedSteps']==100 and result['maxInnerIterations']==600 and result['actualEndS']==.01
 assert end['normalNativeClosurePassed']and end['actualLauncherExitCode']==0 and end['actualRetainedPopenWaitReturned']and end['allFreshHostSolversConfirmedAbsent']
 assert Path(a['baselineResult']['path']).parent.resolve()==Path(end['output']).resolve()
 # Actual remaining strict baseline misses, if any, are retained. They cannot
 # be turned into a converged mesh-independence claim by this adapter.
 return True

def source_checks(base,p):
 assert check_profile_delta(base,p)==['meshControl','referenceInitialCaseData','schema']
 assert ROOT!=base.ORIGINAL_RUNNER.parent and ROOT!=BASELINE.parent
 for invalid in ({},{'schema':'authorized-q7-coarse145303-startup-v1'}):
  try:validate_admission(base,p,invalid)
  except(AssertionError,KeyError):pass
  else:raise AssertionError('Unboundcoarseproductionaccepted')
 print(json.dumps(dict(sourceChecksPassed=True,baselineImplementation=bind(BASELINE),onlyDerivedProfileDelta=['schema','referenceInitialCaseData','meshControl'],
  sameCompleteExpectedSettings=True,samePressureFlags=True,sameAllScientificFunctionsByPinnedImport=True,missingAdmissionRefused=2,solverLaunched=False)))

def main():
 parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--prepare',action='store_true');g.add_argument('--run-coarse',action='store_true');g.add_argument('--inspect-inputs',action='store_true');g.add_argument('--source-checks',action='store_true');parser.add_argument('--production-admission-json',type=Path);args=parser.parse_args()
 base=baseline_module();p=profile(base);check_profile_delta(base,p)
 if args.source_checks:source_checks(base,p);return 0
 if args.inspect_inputs:inspect_inputs(base,p);return 0
 if not(args.prepare or args.run_coarse):
  print(json.dumps(dict(sourcePreflightPassed=True,source=bind(__file__),frozenBaselineImplementation=bind(BASELINE),coarseSourceCaseData=p['referenceInitialCaseData'],outputNamespace=str(ROOT),physicalWindowS=[0,.01],solverLaunched=False),indent=2));return 0
 if args.run_coarse:
  assert args.production_admission_json is not None
  validate_admission(base,p,base.read(args.production_admission_json))
 else:assert args.production_admission_json is None
 mods={k:base.load('q7_coarse_'+k,b)for k,b in p['unchangedSourceDependencies'].items()}
 guard=mods['compilerGuard'].closed_guard();compiler=guard.compiler16_closed(p['compilerRun'],p['compilerSession'])
 owner=base.Owner(p,compiler)
 with SharedPacketLock(base,owner),owner:
  owner.record('actual_coarse_control_provenance',dict(adapter=bind(__file__),frozenBaselineImplementation=bind(BASELINE),coarseInputCaseData=p['referenceInitialCaseData'],baselineInputCaseData=p['meshControl']['baselineSourceCaseData'],expectedSettingsUnchanged=True,oldSourceFilesEdited=False))
  base.save(owner.out/'prospective_coarse_profile.json',p)
  prepared,zones=base.prepare(owner,p,mods);base.installed_models_probe(owner)
  assert owner.session.settings.setup.models.viscous.model.get_state()=='laminar'
  coarse_prepared=dict(schema='actual-q7-coarse145303-preparation-v1',source=bind(__file__),baselineImplementation=bind(BASELINE),
   output=str(owner.out),coarseSourceCaseData=p['referenceInitialCaseData'],underlyingPreparation=base.bind(owner.out/'actual_preparation_receipt.json'),fluidStepsExecuted=0,
   actualCompleteSettings=prepared['actualSettings'],physicalWindowS=[0,.01],maxInnerIterations=600,newOwnRankLocalRegistration=True)
  base.save(owner.out/'actual_coarse_preparation_receipt.json',coarse_prepared)
  if args.run_coarse:
   base.pilot(owner,p,mods,prepared,zones)
   base.save(owner.out/'actual_coarse_control_result.json',dict(schema='actual-q7-coarse145303-startup-control-v1',source=bind(__file__),
    baselineImplementation=bind(BASELINE),coarseSourceCaseData=p['referenceInitialCaseData'],output=str(owner.out),underlyingResult=base.bind(owner.out/'actual_pilot_end_receipt.json'),
    physicalWindowS=[0,.01],pressureSurfaceRefinementClaimed=False,physicalAccuracyOrGridIndependenceEstablished=False))
  for b in p['referenceInitialCaseData']:verify(b)
  assert bind(BASELINE)['sha256']==BASELINE_SHA
 return 0

if __name__=='__main__':raise SystemExit(main())
