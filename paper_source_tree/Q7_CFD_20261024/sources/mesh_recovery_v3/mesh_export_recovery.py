"""Narrow audit of an already exported mesh after documented SDK shutdown.

Never relabels Prime's server3221225786 or command1 as zero. Only independent
Fluent import/quality/material/motion qualification may subsequently admit CFD.
No solver/mesher launch or process termination exists in this module.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,ast,json,socket,subprocess,sys
import numpy as np
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
V2=HERE.parent/'mesh_refine'
sys.path.insert(0,str(V2));sys.path.insert(0,str(HERE.parent))
from refined_geometry import binding,require,WINGS,OUTER
import run_refined_registration as legacy
import actual_carrier
import refined_physical
READY=HERE/'SOURCE_READY.json'
ROOT=HERE.parents[1]
PRIME=ROOT/'runs/refined_prime_ebe0435229ff/execution_receipt.json'
PRIME_SHA='41a3fddf3f8ef5ee6b71d12d708a8d125a5b83d44ca03532e4ad9a9fa295c33d'
V2_READY_SHA='409343cd65fde0ec5d6db3a9ef71aa4c4bcdfeca4e2fdd46d8de6c9b5fa6c407'
SDK=Path('C:/Program Files/ANSYS Inc/v261/meshing/site/ansys/meshing/prime/internals/client.py')
SDK_SHA='b199f5f116baf678ea153dd1e108a3085a6da104c2eea306b074d459aa325cd6'

def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def verify(b):
    require(binding(b['path'])==b,'Recovery evidence changed: '+b['path']);return read(b['path'])
def save(path,value):
    with Path(path).open('x',encoding='utf8') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
def verify_ready():
    require(binding(V2/'SOURCE_READY.json')['sha256']==V2_READY_SHA,'The original used V2 readiness changed')
    legacy.verify_ready();ready=read(READY)
    require(ready.get('sourceFixtureChecksPassed') is True and ready.get('engineLaunched') is False,'Reviewed recovery source required')
    for b in ready['sourceBindings']+ready['immutableDependencies']:require(binding(b['path'])==b,'V3 source/dependency changed')
    return ready

def validate_outcome(m,w):
    require(m.get('meshGenerationReturned') is True and m.get('clientExitReturned') is True and m.get('actualRetainedWaitReturned') is True,'Actual complete generation, SDK return and retained exit required')
    require(m.get('actualLauncherExitCode')==3221225786 and m.get('normalEngineClosure') is False and m.get('success') is False,'Preserve the actual nonzero Prime outcome')
    require(m.get('ownershipReleased') is True and m.get('actualPostHostInventory')==[] and 'error' not in m and 'clientExitError' not in m,'Generation/procedural error or incomplete ownership prevents export recovery')
    require(w.get('schema')=='root-observed-q7-prime-command-exit-v1' and w.get('actualToolExitCode')==1 and w.get('actualServerExitCode')==3221225786 and w.get('actualGenerationReturned') is True,'Actual retained parent exit1 witness required')
    require(w.get('sdkExitTerminatesOwnedServer') is True and w.get('normalExitZeroClaimed') is False and 'process 41684' in w.get('toolOutputExcerpt','').lower(),'Actual SDK shutdown witness missing')

def original_export_checks():
    require(binding(PRIME)['sha256']==PRIME_SHA,'Recovery is limited to this genuine completed Prime export')
    m=read(PRIME);witness_path=PRIME.parent/'root_actual_command_exit.json';w=read(witness_path)
    validate_outcome(m,w)
    require(w['actualExecution']==binding(PRIME) and w['export']==m['unqualifiedMesh'],'Parent witness/export chain differs')
    require(m['sourceReadiness']==binding(V2/'SOURCE_READY.json'),'Actual generation V2 source changed')
    require(binding(m['unqualifiedMesh']['path'])==m['unqualifiedMesh'],'Actual exported mesh changed')
    require(binding(SDK)['sha256']==SDK_SHA and w['sdkClientSource']==binding(SDK),'Installed SDK exit implementation changed')
    tree=ast.parse(SDK.read_text());methods=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='exit']
    require(len(methods)==1 and any(isinstance(n,ast.Call) and ast.unparse(n.func)=='terminate_process' for n in ast.walk(methods[0])),'Installed client.exit no longer has the observed terminate_process semantics')
    adapter_path=PRIME.parent/'binary_adapter/adapter_observations.json';a=read(adapter_path)
    require(a.get('geometryMutated') is False and a.get('CFDAllowed') is False,'Actual adapter geometry/provenance changed')
    export=[x for x in a['exports'] if Path(x['path']).resolve()==Path(m['unqualifiedMesh']['path']).resolve()]
    require(len(export)==1 and export[0]['actualReturn']['errorCode']==0,'Actual file export did not complete')
    automesh_path=PRIME.parent/'binary_adapter/actual_raw_automesh_response.json'
    require(read(automesh_path)['Results']['errorCode']==0,'Actual meshing backend reported an error')
    require(a['triangleCarrierImportVerification']['passed'] is True and a['postVolumeCarrierVerification']['passed'] is True,'Actual pre/post carrier gate failed')
    proof=[];files=[PRIME,witness_path,SDK,SDK.with_name('utils.py'),adapter_path,automesh_path,Path(m['unqualifiedMesh']['path']),Path(m['builderOutput'])/'candidate_state.json']
    for n in (1,2,3):
        path=PRIME.parent/f'binary_adapter/query_{n:04d}/actual_import_connectivity_arrays.npz'
        with np.load(path,allow_pickle=False) as arrays:
            raw={k:arrays['part0_'+k] for k in ('face_zonelet_ids','num_nodes_per_face_zonelet','num_face_list_per_face_zonelet','node_coords','face_list')}
            wings=m['builderState']['actualWingZonelets'];outer=set(raw['face_zonelet_ids'].tolist())-set(wings[0])-set(wings[1])
            require(len(outer)==1,'Actual complete three-label surface required')
            proof.append(actual_carrier.validate(raw,{WINGS[0]:wings[0],WINGS[1]:wings[1],OUTER:sorted(outer)},post_volume=n==3))
        files.append(path)
    orientation=a['postVolumeCarrierVerification']['proof']['actualCompleteCarrierProof'];verify(orientation);files.append(Path(orientation['path']))
    require(len(m['actualPartSummaries'])==1 and m['actualPartSummaries'][0]['nTetCells']==m['actualPartSummaries'][0]['nCells']==501813,'Actual501813tet complete export required')
    return m,dict(actualParentExitCode=1,actualServerExitCode=3221225786,originalNormalClosureClaimed=False,
        SDKExitCallsTerminateProcess=True,supportedGracefulZeroExitIdentified=False,carrierChecksRecomputedFromActualBinaryArrays=proof,
        artifactBindings=[binding(p) for p in files],mesh=m['unqualifiedMesh'],generationSourceReadiness=m['sourceReadiness'],
        FluentQualityOrFlowClaimed=False,CFDAllowed=False)

def fresh_prime_absence(m):
    """Read-only current ownership/port check; another Fluent may still be active.
    Actual engine admission separately requires no live solver and shared lock.
    """
    pid=int(m['retainedIdentity']['pid']);server=41684;port=int(m['requestedPort'])
    require(pid==5064 and port==63415,'Unexpected actual Prime retained identity/port')
    command="@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^prime.*[.]exe$' -or $_.ProcessId -eq 5064 -or $_.ProcessId -eq 41684 } | Select-Object ProcessId,Name,@{Name='CreationFileTimeUtc';Expression={$_.CreationDate.ToFileTimeUtc()}},ExecutablePath) | ConvertTo-Json -Compress"
    p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],capture_output=True,text=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
    require(p.returncode==0,'Current actual Prime identity query failed')
    records=json.loads(p.stdout) if p.stdout.strip() else [];records=[records] if isinstance(records,dict) else records
    require(not any(x['Name'].lower().startswith('prime') or x['ProcessId']==server or (x['ProcessId']==pid and x['CreationFileTimeUtc']==m['retainedIdentity']['rawCreationFILETIME']) for x in records),'Actual old Prime owner/server or another Prime remains active')
    command="$ErrorActionPreference='Stop'; $q7Listeners=@(Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -eq 63415 } | Select-Object LocalAddress,LocalPort,State,OwningProcess); [pscustomobject]@{querySucceeded=$true;listeners=$q7Listeners} | ConvertTo-Json -Compress"
    tcp=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],capture_output=True,text=True,timeout=25,creationflags=subprocess.CREATE_NO_WINDOW)
    require(tcp.returncode==0 and tcp.stdout.strip(),'Actual Windows TCP listener query unavailable; timeout/failure is not absence')
    sockets=json.loads(tcp.stdout);require(sockets.get('querySucceeded') is True and sockets.get('listeners')==[],'Original port has a current listener or listener state is unavailable')
    return dict(checkedUtc=datetime.now(timezone.utc).isoformat(),actualProcessQueryExitCode=0,matchingPidOrPrimeObservations=records,
        originalRetainedIdentity=m['retainedIdentity'],originalSDKServerPid=server,originalPort=port,actualTCPListenerQueryExitCode=0,
        actualTCPListenerQuery=sockets,originalOwnedIdentityAbsent=True,originalPortHasNoCurrentListener=True,
        socketConnectionTimeoutUsedAsAbsence=False,processTerminationPerformed=False)

def audit(output):
    verify_ready();m,proof=original_export_checks();absence=fresh_prime_absence(m)
    value=dict(schema='actual-completed-mesh-export-recovery-audit-v3',source=binding(__file__),sourceReadiness=binding(READY),
        originalPrimeReceipt=binding(PRIME),originalOutcome=proof,currentPrimeAbsence=absence,
        eligibleForIndependentFluentImport=True,independentFluentQualificationStillRequired=True,CFDAllowed=False,
        originalFilesChanged=False,geometryOrThresholdChanged=False,proceduralRecoveryIsNotScientificPass=True)
    save(output,value);return value

def check_recovery(audit_binding,prime_binding,*,live):
    audit=verify(audit_binding);m,proof=original_export_checks()
    require(audit.get('schema')=='actual-completed-mesh-export-recovery-audit-v3' and audit.get('sourceReadiness')==binding(READY),'Wrong/unbound recovery audit')
    require(audit.get('source')==binding(__file__) and audit.get('originalPrimeReceipt')==prime_binding==binding(PRIME),'Recovery source/export chain differs')
    require(audit['originalOutcome']==proof and audit.get('eligibleForIndependentFluentImport') is True and audit.get('CFDAllowed') is False,'Recovery altered the original outcome or claimed CFD')
    if live:return m,fresh_prime_absence(m)
    return m,None

def pre_admission(a,driver,schema):
    verify_ready();require(a.get('schema')==schema and a.get('driverSource')==binding(driver),'Wrong V3 driver/schema')
    require(a.get('sourceReadiness')==binding(V2/'SOURCE_READY.json') and a.get('recoverySourceReadiness')==binding(READY),'Both immutable V2 and recovery V3 sources must be bound')
    stamp=datetime.fromisoformat(a['checkedUtc'].replace('Z','+00:00'))
    require(stamp.tzinfo is not None and 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=300,'Fresh V3 admission within300seconds required')
    require(a.get('computerName','').casefold()==socket.gethostname().casefold(),'Wrong admission host')
    review=verify(a['recoveryIndependentReview'])
    require(review.get('schema')=='q7-mesh-export-recovery-source-review-v3' and review.get('passed') is True and review.get('sourceReadiness')==binding(READY) and review.get('engineLaunched') is False,'Independent V3 source review required')
    legacy.check_independent_review(a);refined_physical.closed_baseline(a)
    require(a.get('originalPrimeNonzeroExitAcknowledged') is True and a.get('recoveryForIndependentFluentQualificationOnly') is True,'Original nonzero mesher outcome must remain explicit')
    return check_recovery(a['meshExportRecoveryAudit'],a['primeReceipt'],live=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',action='store_true');p.add_argument('--output',type=Path);a=p.parse_args()
    verify_ready()
    if not a.audit:print(json.dumps(dict(sourceReady=True,engineLaunched=False,oldSourcesUnchanged=True)));return
    require(a.output is not None,'New audit path required');audit(a.output);print(json.dumps(dict(audit=binding(a.output),CFDAllowed=False)))
if __name__=='__main__':main()
