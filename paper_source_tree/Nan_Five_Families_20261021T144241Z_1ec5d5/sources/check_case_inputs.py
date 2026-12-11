"""Independent polygon/metadata checks of generated research inputs, no solver."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,math
ROOT=Path(__file__).resolve().parents[1]

def main():
    study=json.loads((ROOT/'study.json').read_text());checks=[]
    assert len(study['caseMatrix'])==29
    for case in study['caseMatrix']:
        p=Path(case['caseDat']);assert p.resolve().is_relative_to((ROOT/'cases').resolve())
        assert hashlib.sha256(p.read_bytes()).hexdigest()==case['sha256']
        sections={};current=''
        for line in p.read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('['):current=line;sections[current]=[]
            elif line and not line.startswith('#'):sections[current].append(line.split('\t'))
        meta={r[0]:float(r[1])for r in sections['[GEOMETRY]']}
        motion={r[0]:r[1]for r in sections['[MOTION_SETTINGS]']if len(r)>1}
        points={r[0]:tuple(map(float,r[1:]))for r in sections['[CONTROL_POINTS]']if r[0]!='name'}
        polygon=[points['U'+str(i)]for i in range(4)]+[points['L'+str(i)]for i in reversed(range(4))]
        area=abs(sum(x*yn-y*xn for (x,y),(xn,yn)in zip(polygon,polygon[1:]+polygon[:1])))/2
        assert math.isclose(area,meta['half_wing_area_m2'],rel_tol=1e-12,abs_tol=1e-16)
        assert math.isclose(meta['aspect_ratio'],2*meta['semi_span_m']**2/area,rel_tol=1e-12)
        assert math.isclose(meta['mean_chord_m'],area/meta['semi_span_m'],rel_tol=1e-12)
        chord_rows=[tuple(map(float,r))for r in sections['[CHORD_DISTRIBUTION]']if r[0].isdigit()]
        assert len(chord_rows)==120 and chord_rows[0][1]==0.
        assert math.isclose(chord_rows[-1][1],meta['semi_span_m'],abs_tol=1e-16)
        assert all(b[1]>a[1]for a,b in zip(chord_rows,chord_rows[1:]))
        assert all(math.isclose(r[2]-r[3],r[4],rel_tol=1e-12)and r[4]>0 for r in chord_rows)
        chord_integral=sum((b[1]-a[1])*(b[4]+a[4])/2 for a,b in zip(chord_rows,chord_rows[1:]))
        assert math.isclose(area,chord_integral,rel_tol=1e-12)
        assert float(motion['flapping_rate_hz'])==case['frequencyHz']
        assert float(motion['camber_angle_deg'])==case['geometry']['modelCamberDeg']
        assert float(motion['flapping_angle_deg'])==55 and float(motion['twist_angle_deg'])==24
        assert float(motion['wing_gap_m'])==.03
        assert math.isclose(area*1e6,case['geometry']['actualNominalAreaMm2'],rel_tol=1e-12)
        checks.append(dict(case=case['name'],polygonAreaMm2=area*1e6,independentChordIntegralMm2=chord_integral*1e6,parsedCamberDeg=float(motion['camber_angle_deg']),frequencyHz=case['frequencyHz'],passed=True))
    p=ROOT/'analysis/independent_input_checks.json';assert not p.exists()
    p.write_text(json.dumps(dict(checkedUtc=datetime.now(timezone.utc).isoformat(),all29InputsPassed=True,checks=checks,actualNativeOrCFDRun=False,noScientificResultsGenerated=True),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(actualExit=0,all29InputsPassed=True,nativeOrCFDLaunched=False,receipt=str(p))))

if __name__=='__main__':main()
