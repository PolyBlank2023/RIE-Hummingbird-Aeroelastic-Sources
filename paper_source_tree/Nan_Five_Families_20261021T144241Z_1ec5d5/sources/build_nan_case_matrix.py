"""Generate declared Nan-table geometry inputs; contains no aerodynamic result."""
from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,json,math,re,shutil

ROOT=Path(__file__).resolve().parents[1]
TEMPLATE=Path('D:/A_paper_revision_RIE/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/03_cases/native_inputs/S6_C1_baseline/case.dat')
BASE_CONFIG=TEMPLATE.parents[2]/'configs/bdf2_time_320_12cycles_bounded.json'

def bind(p):return dict(path=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def put_json(p,x):
    assert not p.exists(),str(p)
    p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n',encoding='utf-8')

def production_dat(r,cr,ct,beta):
    r,cr,ct=(v/1000 for v in (r,cr,ct));area=r*(cr+ct)/2;mean=(cr+ct)/2
    # Same straight leading-edge placement and analytic bulge law as Native-F5.
    upper=cr/2
    def boundary(s):return upper,upper-(cr+(ct-cr)*s)
    def peak(s):return (cr+(ct-cr)*s)*math.tan(math.radians(beta))/4*(4*s*(1-s))**.85
    # Peak metadata is computed from the original law, not used as a fitted gain.
    lo,hi=0.,1.
    for _ in range(90):
        x=lo+(hi-lo)/3;y=hi-(hi-lo)/3
        if peak(x)<peak(y):lo=x
        else:hi=y
    at=(lo+hi)/2
    updates=dict(half_wing_area_m2=area,full_wing_area_m2=2*area,semi_span_m=r,aerodynamic_span_m=2*r,tip_to_tip_span_m=2*r+.03,root_chord_m=cr,tip_chord_m=ct,mean_chord_m=mean,aspect_ratio=2*r*r/area,taper_ratio=ct/cr,flapping_rate_hz=20.,period_s=.05,camber_angle_deg=beta,membrane_initial_peak_m=peak(at),membrane_peak_span_fraction=at)
    source=TEMPLATE.read_text(encoding='utf-8-sig').splitlines();result=[];section=''
    for line in source:
        if line.startswith('['):section=line;result.append(line);continue
        parts=line.split('\t')
        if parts[0]in updates:result.append(parts[0]+'\t'+repr(updates[parts[0]]));continue
        if section=='[CONTROL_POINTS]'and len(parts)==3 and parts[0]in ['U0','U1','U2','U3','L0','L1','L2','L3']:
            s=int(parts[0][1])/3;u,l=boundary(s);result.append('\t'.join([parts[0],repr(r*s),repr(u if parts[0][0]=='U'else l)]));continue
        if section=='[CHORD_DISTRIBUTION]'and len(parts)==5 and parts[0].isdigit():
            s=(int(parts[0])-1)/119;u,l=boundary(s);result.append('\t'.join([parts[0],repr(r*s),repr(u),repr(l),repr(u-l)]));continue
        if section=='[CARBON_BARS]'and len(parts)>=9 and parts[0].startswith('bar-'):
            s0,e0,s1,e1=map(float,parts[2:6]);u0,l0=boundary(s0);u1,l1=boundary(s1)
            x0=u0+(l0-u0)*e0;x1=u1+(l1-u1)*e1
            parts[7]=repr(math.hypot((s1-s0)*r,x1-x0));parts[8]=repr(math.degrees(math.atan2(x1-x0,(s1-s0)*r)))
            result.append('\t'.join(parts));continue
        result.append(line)
    # No old result is copied or used as a target.
    return '\n'.join(result)+'\n',updates

def main():
    memberships=[]
    def add(family,wing,r,cr,ct,beta,reported,axis,axis_value):
        memberships.append(dict(family=family,wingName=wing,lengthMm=r,rootChordMm=cr,tipChordMm=ct,assemblyCamberDeg=beta,reportedSingleWingAreaMm2=reported,sourceAxis=axis,sourceAxisValue=axis_value))
    for beta in (5,10,15,18,20,22):add(1,46,70,25,25,beta,1750,'assemblyCamberDeg',beta)
    add(2,46,70,25,25,18,1750,'reportedPairAspectRatio',5.6)
    for wing,r,c,ar in [(47,75,23.3,6.4),(48,80,22,7.3),(49,85,20.6,8.3),(50,90,19.4,9.3),(51,95,18.4,10.3),(52,100,17.5,11.4)]:add(2,wing,r,c,c,18,1750,'reportedPairAspectRatio',ar)
    add(3,46,70,25,25,18,1750,'taperRatio',1.)
    for wing,cr,ct in [(59,30,20),(60,32.5,17.5),(61,35,15),(62,40,10)]:add(3,wing,70,cr,ct,18,1750,'taperRatio',ct/cr)
    add(4,46,70,25,25,18,1750,'reportedPairAspectRatio',5.6)
    for wing,r,ct,ar in [(53,75,21.7,6.4),(54,80,18.8,7.3),(55,85,16.2,8.3),(56,90,13.8,9.3),(57,95,11.8,10.3),(58,100,10,11.4)]:add(4,wing,r,25,ct,18,1750,'reportedPairAspectRatio',ar)
    for wing,r,cr,ct,area in [(63,70,19.4,10.8,1059),(64,75,20.2,11.6,1215),(65,80,22.2,12.4,1383),(66,85,23.6,13.1,1561),(67,90,25,13.8,1750),(68,95,26.4,14.7,1950),(69,100,27.8,15.4,2161)]:add(5,wing,r,cr,ct,18,area,'reportedSingleWingAreaMm2',area)
    groups={}
    for m in memberships:
        key=tuple(m[k]for k in ('lengthMm','rootChordMm','tipChordMm','assemblyCamberDeg'))
        groups.setdefault(key,[]).append(m)
    assert len(memberships)==32 and len(groups)==28
    matrix=[];control='control_native_f5_r070_f25_beta16';p=ROOT/'cases'/control;p.mkdir();shutil.copy2(TEMPLATE,p/'case.dat')
    matrix.append(dict(name=control,caseDat=str(p/'case.dat'),sha256=bind(p/'case.dat')['sha256'],frequencyHz=25.,control=True,role='Unchanged current-engine source-equivalence control; not a Nan experimental design',familyMemberships=[],wingNames=[],geometry=dict(lengthMm=70,rootChordMm=19.4,tipChordMm=10.8,modelCamberDeg=16,actualNominalAreaMm2=1057)))
    for key,member in groups.items():
        wings=sorted(set(m['wingName']for m in member));beta=key[3]
        name='nan_w'+str(wings[0])+'_beta'+str(beta)+'_f20'
        p=ROOT/'cases'/name;p.mkdir();text,values=production_dat(*key);(p/'case.dat').write_text(text,encoding='utf-8')
        area=values['half_wing_area_m2']*1e6
        geometry=dict(lengthMm=key[0],rootChordMm=key[1],tipChordMm=key[2],modelCamberDeg=beta,sourceAssemblyCamberDeg=beta,camberMappingIdentified=False,actualNominalAreaMm2=area,reportedAreaMm2=sorted(set(m['reportedSingleWingAreaMm2']for m in member)),actualPairAspectRatio=values['aspect_ratio'],actualTaperRatio=values['taper_ratio'])
        matrix.append(dict(name=name,caseDat=str(p/'case.dat'),sha256=bind(p/'case.dat')['sha256'],frequencyHz=20.,control=False,geometry=geometry,familyMemberships=member,wingNames=wings,modelLimitations=['Source assembly angle is mapped numerically to the existing prescribed bulge parameter; physical equivalence is unverified','Uniform effective beam; saved rod layout is metadata, not an identified Nan film/frame constitutive model','Published rounded chords and stated areas retained separately; no area or force correction']))
    # Pilot ordering exposes reference geometries and all five families early.
    priority=['nan_w46_beta18_f20','nan_w63_beta18_f20','nan_w46_beta5_f20','nan_w46_beta22_f20','nan_w52_beta18_f20','nan_w62_beta18_f20','nan_w56_beta18_f20','nan_w69_beta18_f20']
    order={name:i for i,name in enumerate(priority)}
    matrix=matrix[:1]+sorted(matrix[1:],key=lambda r:(order.get(r['name'],len(priority)),r['name']))
    policy=dict(minimumAvailablePhysicalGiB=8.,minimumCommitHeadroomGiB=6.,minimumDfreeFloorGiB=50.,liveAbortReserveGiB=16.,forecastExpectedPerCaseGiB=5.585,forecastPerCaseGiB=48.909,reserveGiB=16.,transientCacheAllowanceGiB=2.,oneNativeCaseAtATime=True,requireCurrentFluentCampaignActuallyClosed=True)
    study=dict(schema='nan2017-five-family-current-native-geometry-trend-study-v1',createdUtc=datetime.now(timezone.utc).isoformat(),sourcePDF=bind(ROOT/'reference/Nan2017_primary.pdf'),baselineConfig=bind(BASE_CONFIG),originalTemplate=bind(TEMPLATE),sourcePaperTable=2,sourceConstantFrequencyFigures={'1':'9a','2':'10a','3':'11a','4':'12a','5':'13a'},frequencyHz=20.,stepsPerCycle=640,cycles=3,structuralSubsteps=4,wakePeriods=2,spanPanels=20,chordPanels=8,wallBudgetPerCaseS=21600.,caseMatrix=matrix,sourceFamilyMembershipCount=len(memberships),distinctExperimentalGeometryCount=len(groups),freshSourceEquivalenceControlCount=1,resources=policy,fullFrequencySweepAdmitted=False,modelTunedToNanForces=False,nativeLaunched=False,R1_06FullyResolved=False,scientificScope='Conditional external trend benchmark using the current unchanged effective-beam aeroelastic algorithm and published geometry; not matched physical validation, own-robot confidence intervals, or raw independent replication',knownSourceInconsistencies=[dict(wing=64,publishedLengthMm=75,publishedRootChordMm=20.2,publishedTipChordMm=11.6,publishedAreaMm2=1215,nominalTrapezoidAreaMm2=1192.5,action='Retain printed values separately; do not silently alter chord or area to force consistency')])
    put_json(ROOT/'study.json',study)
    fields=['case','family','wing','R_mm','root_chord_mm','tip_chord_mm','source_assembly_camber_deg','model_bulge_camber_deg','frequency_Hz','source_reported_area_mm2','actual_nominal_area_mm2','source_axis','source_axis_value']
    with(ROOT/'cases/family_case_matrix.csv').open('w',newline='',encoding='utf-8')as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in matrix[1:]:
            for m in row['familyMemberships']:w.writerow(dict(case=row['name'],family=m['family'],wing=m['wingName'],R_mm=m['lengthMm'],root_chord_mm=m['rootChordMm'],tip_chord_mm=m['tipChordMm'],source_assembly_camber_deg=m['assemblyCamberDeg'],model_bulge_camber_deg=row['geometry']['modelCamberDeg'],frequency_Hz=20,source_reported_area_mm2=m['reportedSingleWingAreaMm2'],actual_nominal_area_mm2=row['geometry']['actualNominalAreaMm2'],source_axis=m['sourceAxis'],source_axis_value=m['sourceAxisValue']))
    put_json(ROOT/'analysis/case_generation_receipt.json',dict(generatedUtc=datetime.now(timezone.utc).isoformat(),source=bind(Path(__file__)),sourceTemplateUnchanged=bind(TEMPLATE)==study['originalTemplate'],caseCount=len(matrix),familyIncidences=32,uniqueNanConfigurations=28,sharedWing56And67NotDuplicated=True,firstControlByteIdentical=bind(ROOT/'cases'/control/'case.dat')['sha256']==bind(TEMPLATE)['sha256'],study=bind(ROOT/'study.json'),nativeResultsGenerated=False))
    print(json.dumps(dict(root=str(ROOT),totalCases=len(matrix),uniqueNanConfigurations=28,familyIncidences=32,nativeLaunched=False)))

if __name__=='__main__':main()
