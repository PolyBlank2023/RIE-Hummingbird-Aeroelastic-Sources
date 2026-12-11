"""Guard-only change in the NEW packet; never edit the original UDF or recordings."""
from pathlib import Path
import hashlib,json
OUT=Path(__file__).resolve().parent
p=OUT/'recorded_surface_grid_motion_elastic12_v1.c'
s=p.read_text(encoding='ascii');before=hashlib.sha256(p.read_bytes()).hexdigest()
old='||b.u<0||b.u>1||b.v<0||b.v>1||!isfinite(b.offset)'
new='||b.u<0||b.u>1||b.v<0||b.v>1||!isfinite(b.u)||!isfinite(b.v)||!isfinite(b.offset)'
assert s.count(old)==1 and new not in s
a=s.index('static int hb_position(');b=s.index('static void hb_apply(',a)
body=s[a:b]
s=s.replace(old,new)
assert body==s[s.index('static int hb_position('):s.index('static void hb_apply(')]
p.write_text(s,encoding='ascii',newline='\n')
r={'schema':'new-packet-finite-registration-weight-guard-v1','file':str(p),'beforeSha256':before,'afterSha256':hashlib.sha256(p.read_bytes()).hexdigest(),'oldClause':old,'newClause':new,'reason':'NaN weights bypass ordinary range comparisons; require finite u/v before any node mapping. Finite valid weights retain exactly the same arithmetic.','hbPositionFunctionBodyUnchanged':True,'originalGeneratorOrUdfChanged':False,'nativeOrFluentExecuted':False}
(OUT/'registration_guard_change.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf8',newline='\n')
print(json.dumps(r))
