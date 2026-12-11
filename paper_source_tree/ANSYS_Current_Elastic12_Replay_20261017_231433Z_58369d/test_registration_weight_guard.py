"""Exercise inherited and guarded C CSV parsers standalone; no Fluent or mesh."""
from pathlib import Path
from datetime import datetime,timezone
import ctypes,hashlib,json,os,subprocess
OUT=Path(__file__).resolve().parent
old=(OUT/'source_snapshots/recorded_surface_grid_motion_v1.c').read_text(encoding='ascii')
new=(OUT/'recorded_surface_grid_motion_elastic12_v1.c').read_text(encoding='ascii')
def block(s,a,b):return s[s.index(a):s.index(b,s.index(a))].strip()
original=block(old,'static int hb_load_bindings(','static int hb_position(')
guarded=block(new,'static int hb_load_bindings(','static int hb_position(')
assert '!isfinite(b.u)||!isfinite(b.v)' in guarded and '!isfinite(b.u)' not in original
compare=block(old,'static int hb_compare(','static int hb_load_threads(')
typedef=next(s for s in old.splitlines() if s.startswith('typedef struct { int side,i,j;'))
prefix="""#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#define Error(...) ((void)0)
#define HB_NS 21
#define HB_NC 9
#define HB_MAX_BINDINGS 200000
"""
tail="""
__declspec(dllexport) int hb_test_load(int strengthened) {
 hb_count=0;hb_loaded=0;
 return strengthened?hb_load_bindings_guarded():hb_load_bindings_original();
}
"""
body=prefix+typedef+'\nstatic HBBinding hb_bindings[HB_MAX_BINDINGS];\nstatic int hb_count=0,hb_loaded=0;\n'+compare+'\n'+original.replace('hb_load_bindings(','hb_load_bindings_original(')+'\n'+guarded.replace('hb_load_bindings(','hb_load_bindings_guarded(')+'\n'+tail
source=OUT/'tests/offline_binding_guard.c';source.write_text(body,encoding='ascii',newline='\n')
cr=Path(r'C:/Program Files/ANSYS Inc/v261/fluent/ntbin/clang')
cmd=[str(cr/'bin/clang-cl.exe'),'/nologo','/TC','/O2','/LD','/MT','/I'+str(cr/'MSVC/14.10.25017/include'),'/I'+str(cr/'10/Include/10.0.18362.0/ucrt'),str(source),'/Fo'+str(OUT/'tests/offline_binding_guard.obj'),'/link','/LIBPATH:'+str(cr/'lib'),'/LIBPATH:C:/Program Files (x86)/Windows Kits/10/Lib/10.0.26100.0/um/x64','/OUT:'+str(OUT/'tests/offline_binding_guard.dll')]
env=os.environ.copy();env.update(TEMP=str(OUT/'tests/temp'),TMP=str(OUT/'tests/temp'))
r=subprocess.run(cmd,cwd=OUT/'tests',env=env,capture_output=True,text=True,encoding='utf8',timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
(OUT/'tests/binding_guard_compile.stdout.log').write_text(r.stdout,encoding='utf8');(OUT/'tests/binding_guard_compile.stderr.log').write_text(r.stderr,encoding='utf8')
assert r.returncode==0,(r.stdout,r.stderr)
dll=ctypes.CDLL(str(OUT/'tests/offline_binding_guard.dll'));dll.hb_test_load.argtypes=[ctypes.c_int];dll.hb_test_load.restype=ctypes.c_int
fixtures=[('valid','.5','.5','0',1,1),('nan_u','nan','.5','0',1,0),('nan_v','.5','nan','0',1,0),('inf_u','inf','.5','0',0,0),('infinite_offset','.5','.5','inf',0,0),('out_of_range','1.1','.5','0',0,0)]
results=[];cwd=Path.cwd()
try:
 for name,u,v,offset,expected_old,expected_new in fixtures:
  path=OUT/'tests/SYNTHETIC_guard_fixtures'/name;path.mkdir(parents=True,exist_ok=False)
  (path/'node_bindings.csv').write_text('side,node_id,span_cell,chord_cell,span_weight,chord_weight,normal_offset_m\n'+f'0,1,0,0,{u},{v},{offset}\n1,1,0,0,.5,.5,0\n',encoding='ascii')
  os.chdir(path);a,b=dll.hb_test_load(0),dll.hb_test_load(1)
  assert (a,b)==(expected_old,expected_new),(name,a,b)
  results.append({'syntheticFixture':name,'originalAccepted':bool(a),'newGuardAccepted':bool(b),'expectedBehaviorVerified':True})
finally:os.chdir(cwd)
receipt={'schema':'standalone-registration-weight-guard-test-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'compileCommand':cmd,'compileExitCode':r.returncode,'sourceSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'dllSha256':hashlib.sha256((OUT/'tests/offline_binding_guard.dll').read_bytes()).hexdigest(),'newPacketCSourceSha256':hashlib.sha256((OUT/'recorded_surface_grid_motion_elastic12_v1.c').read_bytes()).hexdigest(),'exactGuardedLoaderBodySha256':hashlib.sha256(guarded.encode('ascii')).hexdigest(),'fixtures':results,'checksPassed':len(results),'checksFailed':0,'actualFluentInvocation':False,'actualWallRegistration':False,'protectedOriginalModified':False}
(OUT/'tests/registration_weight_guard_test.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps({'guardTestsPassed':len(results),'oldNaNBypassReproduced':True,'newGuardRejectsNaN':True,'actualFluentInvocation':False}))
