"""Read-only native Fluent wall diagnostics; no inferred y+ or shear values."""
import csv,json,hashlib
from pathlib import Path
import numpy as np

def binding(p):
    return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def capture(session,folder,zones,step):
    out=Path(folder)/'wall_diagnostics'/f'step_{step:04d}';out.mkdir(parents=True,exist_ok=False)
    at=float(session.scheme.eval("(rpgetvar 'flow-time)"))
    result=dict(schema='actual-read-only-Fluent-wall-diagnostics-v1',timeS=at,step=step,
        zones=list(zones),derivedYplusOrShearInvented=False,physicalValidationEstablished=False,fields={})
    try:
        fields=session.fields.field_info.get_scalar_fields_info()
        (out/'actual_available_scalar_fields.json').write_text(json.dumps(fields,indent=2,default=str),encoding='utf-8')
        choices={'yplus':('wall-yplus','wall-y-plus','y-plus','yplus'),
           'wall_shear':('wall-shear','wall-shear-stress'),
           'intermittency':('intermittency','intermit'),
           'kinetic_energy':('k','turb-kinetic-energy'),
           'omega':('omega','specific-diss-rate')}
        for diagnostic,aliases in choices.items():
            names=[name for name in aliases if name in fields]
            if not names:result['fields'][diagnostic]=dict(available=False);continue
            name=names[0]
            try:
                data=session.fields.field_data.get_scalar_field_data(field_name=name,surfaces=list(zones),node_value=False,boundary_value=True)
                assert set(data)==set(zones),'Actual scalar surface coverage differs'
                stats={}
                with (out/(diagnostic+'.csv')).open('x',newline='',encoding='utf-8') as f:
                    w=csv.writer(f);w.writerow(['zone','local_face_index','native_field_value'])
                    for zone in zones:
                        values=np.asarray(data[zone],dtype=float).reshape(-1)
                        assert values.size and np.isfinite(values).all()
                        for index,value in enumerate(values):w.writerow([zone,index,float(value)])
                        stats[zone]=dict(count=int(values.size),minimum=float(values.min()),median=float(np.median(values)),
                          percentile05=float(np.percentile(values,5)),percentile95=float(np.percentile(values,95)),maximum=float(values.max()))
                result['fields'][diagnostic]=dict(available=True,nativeFieldName=name,metadata=fields[name],zoneStatistics=stats,csv=binding(out/(diagnostic+'.csv')))
            except Exception as error:result['fields'][diagnostic]=dict(available=True,nativeFieldName=name,capturePassed=False,errorType=type(error).__name__,error=str(error))
        result['actualAvailableMetadata']=binding(out/'actual_available_scalar_fields.json')
    except Exception as error:result['metadataCaptureError']=dict(type=type(error).__name__,message=str(error))
    (out/'receipt.json').write_text(json.dumps(result,indent=2,default=str),encoding='utf-8')
    return result
