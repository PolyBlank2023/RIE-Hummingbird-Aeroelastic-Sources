"""Compile case-specific recorded-motion UDF with installed Fluent26.1 SConstruct."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,time,uuid
from owned_fluent import ROOT,ANSYS,bind,save,utc
SOURCE=Path('D:/A_paper_revision_RIE/Reviewer_Remaining_Evidence_20261020/baffle_parallel4_v1_20261020T120000Z/recorded_surface_baffle_motion_parallel4_v1.c')
TEMPLATE=ANSYS/'fluent/fluent26.1.0/src/udf/sconstruct.udf'
PYHOME=ANSYS/'commonfiles/CPython/3_10/winx64/Release/python'
def build(case):
 motion=ROOT/'motion'/case;manifest=motion/'export_manifest.json'
 if not manifest.exists():raise FileNotFoundError('Actual case motion not yet exported: '+str(manifest))
 receipt=motion/'compiled_motion.json';assert not receipt.exists()
 work=Path('D:/RIEudf')/('e'+uuid.uuid4().hex[:8]);lib=work/'motion_ext';src=lib/'src';src.mkdir(parents=True)
 (work/'tmp').mkdir();(work/'cache').mkdir()
 text=SOURCE.read_text(encoding='utf-8');text=text.replace('hb_baffle_left_parallel4_v1','hb_ext_left').replace('hb_baffle_right_parallel4_v1','hb_ext_right')
 text='/* Fresh case '+case+': exact recorded positions, no temporal wrapping. */\n'+text
 (src/SOURCE.name).write_text(text,encoding='ascii',newline='\n');shutil.copy2(motion/'recorded_surface_table.h',src/'recorded_surface_table.h')
 env=os.environ.copy();env.update(FLUENT_INC=str(ANSYS/'fluent'),FLUENT_UDF_COMPILER='clang',FLUENT_UDF_CLANG='builtin',PYTHONHOME=str(PYHOME),PYTHONPATH=str(PYHOME),TEMP=str(work/'tmp'),TMP=str(work/'tmp'),TMPDIR=str(work/'tmp'),XDG_CACHE_HOME=str(work/'cache'),PYTHONDONTWRITEBYTECODE='1')
 commands=[]
 for version in ('3ddp_host','3ddp_node'):
  leaf=lib/'win64'/version;leaf.mkdir(parents=True);shutil.copy2(TEMPLATE,leaf/'SConstruct')
  (leaf/'user.txt').write_text("VERSION = '"+version+"'\nFLUENT_ARCH = 'win64'\nFLUENT_RELEASE = 'fluent26.1.0'\nHOST_FLAGS = ''\nCSOURCES = '$(SRC)"+SOURCE.name+"'\nHSOURCES = '$(SRC)recorded_surface_table.h'\n",encoding='ascii')
  cmd=[str(PYHOME/'Scripts/scons.exe'),'-s','-j1'];start=time.monotonic()
  with (motion/(version+'_compile.stdout.log')).open('wb')as out,(motion/(version+'_compile.stderr.log')).open('wb')as err:
   p=subprocess.Popen(cmd,cwd=leaf,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   try:code=p.wait(timeout=180)
   except subprocess.TimeoutExpired:
    subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));p.wait(timeout=10);raise
  commands.append(dict(version=version,actualExitCode=code,wallS=time.monotonic()-start,command=cmd,cwd=str(leaf)))
  if code:save(motion/'compile_failure.json',dict(case=case,commands=commands));raise RuntimeError('Actual UDF compile failed: '+version)
  assert (leaf/'libudf.dll').exists()
 result=dict(schema='case-specific-actual-motion-UDF-compile-v1',case=case,createdUtc=utc(),libraryPath=str(lib),actualExitCode=0,commands=commands,originalSource=bind(SOURCE),motionExport=bind(manifest),sourceCopy=bind(src/SOURCE.name),tableCopy=bind(src/'recorded_surface_table.h'),libraries=[bind(lib/'win64'/v/'libudf.dll')for v in ('3ddp_host','3ddp_node')],FluentMotionValidated=False)
 save(receipt,result);print(json.dumps(dict(event='case_motion_compiled',case=case,libraryPath=str(lib))),flush=True);return result
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('case');a.add_argument('--external-claim-token');args=a.parse_args()
 from parallel_capacity import compilation_slot
 with compilation_slot(args.case,args.external_claim_token)as needed:
  if needed:build(args.case)
