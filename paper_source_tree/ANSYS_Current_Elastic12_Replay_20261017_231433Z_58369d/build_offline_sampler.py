"""Compile exact UDF position arithmetic into a standalone DLL; no Fluent runtime."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,subprocess
OUT=Path(__file__).resolve().parent
SRC=OUT/'source_snapshots/recorded_surface_grid_motion_v1.c'
text=SRC.read_text(encoding='ascii')
start=text.index('static int hb_position(');end=text.index('static void hb_apply(',start)
body=text[start:end].strip()
typedef=next(line for line in text.splitlines() if line.startswith('typedef struct { int side,i,j;'))
prefix="""#include <math.h>
#define Error(...) ((void)0)
#define HB_NS 21
#define HB_NC 9
static int hb_probe_nt;
#define HB_NT hb_probe_nt
static const double *hb_times;
static const double (*hb_positions)[2][HB_NS][HB_NC][3];
"""
wrappers="""
__declspec(dllexport) void hb_probe_bind(int n,const double *times,const double *positions) {
 hb_probe_nt=n; hb_times=times;hb_positions=(const double (*)[2][HB_NS][HB_NC][3])positions;
}
__declspec(dllexport) int hb_probe_position(int side,int i,int j,double u,double v,double offset,double t,double *out) {
 HBBinding b;
 if(side<0||side>1||i<0||i>=HB_NS-1||j<0||j>=HB_NC-1||u<0||u>1||v<0||v>1)return 0;
 b.side=side;b.id=0;b.i=i;b.j=j;b.u=u;b.v=v;b.offset=offset;
 return hb_position(side,&b,t,out);
}
__declspec(dllexport) int hb_probe_frame_vertices(int frame,double *out) {
 int side,i,j,a;double xyz[3];HBBinding b;
 if(frame<0||frame>=HB_NT)return 0;
 b.id=0;b.offset=0;
 for(side=0;side<2;side++)for(i=0;i<HB_NS;i++)for(j=0;j<HB_NC;j++) {
  b.side=side;b.i=i==HB_NS-1?i-1:i;b.j=j==HB_NC-1?j-1:j;b.u=i==HB_NS-1?1:0;b.v=j==HB_NC-1?1:0;
  if(!hb_position(side,&b,hb_times[frame],xyz))return 0;
  for(a=0;a<3;a++)out[(((side*HB_NS)+i)*HB_NC+j)*3+a]=xyz[a];
 }
 return 1;
}
"""
source=OUT/'tests/offline_position_sampler.c';source.write_text(prefix+typedef+'\n'+body+'\n'+wrappers,encoding='ascii',newline='\n')
clangroot=Path(r'C:/Program Files/ANSYS Inc/v261/fluent/ntbin/clang')
sdk=Path(r'C:/Program Files (x86)/Windows Kits/10/Lib/10.0.26100.0/um/x64')
cmd=[str(clangroot/'bin/clang-cl.exe'),'/nologo','/TC','/O2','/LD','/MT','/I'+str(clangroot/'MSVC/14.10.25017/include'),'/I'+str(clangroot/'10/Include/10.0.18362.0/ucrt'),str(source),'/Fo'+str(OUT/'tests/offline_position_sampler.obj'),'/link','/LIBPATH:'+str(clangroot/'lib'),'/LIBPATH:'+str(sdk),'/OUT:'+str(OUT/'tests/offline_position_sampler.dll')]
(OUT/'tests/temp').mkdir(exist_ok=True)
env=os.environ.copy();env.update(TEMP=str(OUT/'tests/temp'),TMP=str(OUT/'tests/temp'))
r=subprocess.run(cmd,cwd=OUT/'tests',env=env,capture_output=True,text=True,encoding='utf8',timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
(OUT/'tests/offline_compile.stdout.log').write_text(r.stdout,encoding='utf8');(OUT/'tests/offline_compile.stderr.log').write_text(r.stderr,encoding='utf8')
receipt={'schema':'standalone-recorded-position-arithmetic-compile-v1','createdUtc':datetime.now(timezone.utc).isoformat(),'command':cmd,'actualExitCode':r.returncode,'sourceSha256':hashlib.sha256(source.read_bytes()).hexdigest(),'exactUdfPositionFunctionSha256':hashlib.sha256(body.encode('ascii')).hexdigest(),'sourceSnapshotSha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'compilerSha256':hashlib.sha256(Path(cmd[0]).read_bytes()).hexdigest(),'dllSha256':hashlib.sha256((OUT/'tests/offline_position_sampler.dll').read_bytes()).hexdigest() if r.returncode==0 else None,'arrayStorage':'Readonly recorded NumPy float64 table provided by ctypes pointer; exact C hb_position arithmetic copied without changes','FluentStarted':False,'FluentHostNodeUdfCompileClaimed':False,'flowOrMeshAccess':False}
(OUT/'tests/offline_compile_receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps({'actualExitCode':r.returncode,'stdout':r.stdout,'stderr':r.stderr,'receipt':str(OUT/'tests/offline_compile_receipt.json')}))
raise SystemExit(r.returncode)
