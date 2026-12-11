"""Join extracted published references to declared native cases; no result filling."""
from pathlib import Path
from datetime import datetime,timezone
import csv,json,hashlib
ROOT=Path(__file__).resolve().parents[1]

def bind(p):return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def main():
    source=ROOT/'analysis/reference_extraction/published_fitted_means_displayed_SD_20Hz.csv'
    study=ROOT/'study.json';d=json.loads(study.read_text());mapping={}
    for case in d['caseMatrix']:
        for m in case['familyMemberships']:
            k=(m['family'],m['wingName'],float(m['assemblyCamberDeg']));assert k not in mapping
            mapping[k]=(case,m)
    rows=list(csv.DictReader(source.open(encoding='utf-8-sig')));assert len(rows)==len(mapping)==32
    output=[];seen=set()
    for r in rows:
        key=(int(r['family']),int(r['wing_id']),float(r['assembly_camber_deg']))
        assert key in mapping and key not in seen;seen.add(key);case,m=mapping[key]
        assert float(r['frequency_hz'])==case['frequencyHz']==20
        for ref,decl in [('half_span_mm','lengthMm'),('root_chord_mm','rootChordMm'),('tip_chord_mm','tipChordMm'),('listed_single_wing_area_mm2','reportedSingleWingAreaMm2')]:assert float(r[ref])==m[decl]
        assert r['CI95_computed']=='False'and r['raw_repeat_observations_recovered']=='False'
        output.append(dict(family=key[0],wing=key[1],assembly_camber_deg=key[2],native_case=case['name'],frequency_Hz=20,source_figure=r['source_figure'],source_mean_mN=r['pair_mean_lift_mN'],source_displayed_SD_mN=r['displayed_SD_mN'],source_data_role=r['data_role'],source_axis=r['source_x_axis'],listed_source_x=r['listed_x'],source_reported_area_mm2=m['reportedSingleWingAreaMm2'],actual_native_nominal_area_mm2=case['geometry']['actualNominalAreaMm2'],native_recording_status='pending; no native result inserted',physically_matched_conditions=False))
    assert seen==set(mapping)
    out=ROOT/'analysis/reference_to_native_case_map.csv';assert not out.exists()
    with out.open('w',newline='',encoding='utf-8')as f:w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
    shared=[]
    for name in sorted(set(r['native_case']for r in output)):
        references=[r for r in output if r['native_case']==name]
        if len(references)>1:shared.append(dict(nativeCase=name,separatePublishedReferences=references,sourceMeanRange_mN=max(float(r['source_mean_mN'])for r in references)-min(float(r['source_mean_mN'])for r in references),referencesAveraged=False,referencesAssumedIndependentReplicates=False))
    proof=dict(schema='nan-five-family-reference-native-case-join-v1',createdUtc=datetime.now(timezone.utc).isoformat(),sourceReference=bind(source),sourceStudy=bind(study),output=bind(out),all32FamilyIncidencesMatched=True,uniqueNativeDesignCases=28,nativeForceValuesInserted=False,sharedGeometrySourceValuesRetainedSeparately=shared,R1_06FullyResolved=False,existingNineCaseStudyUntouched=True)
    p=ROOT/'analysis/reference_native_join_receipt.json';assert not p.exists();p.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(matchedFamilyIncidences=32,uniqueNativeDesigns=28,sharedGeometryGroups=len(shared),nativeResultsGenerated=False,receipt=str(p))))

if __name__=='__main__':main()
