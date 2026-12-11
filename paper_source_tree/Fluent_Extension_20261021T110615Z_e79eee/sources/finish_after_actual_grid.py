"""One-time continuation of this fresh batch through a compiled Rev43 draft.

Waits on verified current Windows driver handles, never resumes a Fluent SDK
session, controls no process, and launches no extra CFD. Actual driver exits
gate all analysis and manuscript steps. Final visual QA/reviewer integration
and activation deliberately remain pending for the supervising agent.
"""
from pathlib import Path
from datetime import datetime,timezone
from ctypes import wintypes
import ctypes, json, os, subprocess, sys, time, traceback
from owned_fluent import ROOT, bind, save, utc

DPY=Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')
DOC=Path('C:/Users/Jiabao.AN20/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe')
POPPLER=Path('C:/Users/Jiabao.AN20/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe')
ANSYS_PY=Path('C:/Program Files/ANSYS Inc/v261/commonfiles/CPython/3_10/winx64/Release/python/python.exe')
FIRST=ROOT/'runs/r070_f20_fb54e29f/owner.json'
K=ctypes.WinDLL('kernel32',use_last_error=True)
K.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];K.OpenProcess.restype=wintypes.HANDLE
K.GetProcessTimes.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME)];K.GetProcessTimes.restype=wintypes.BOOL
K.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];K.WaitForSingleObject.restype=wintypes.DWORD
K.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)];K.GetExitCodeProcess.restype=wintypes.BOOL
K.CloseHandle.argtypes=[wintypes.HANDLE];K.CloseHandle.restype=wintypes.BOOL

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def same_path(a,b):return os.path.normcase(os.path.abspath(a))==os.path.normcase(os.path.abspath(b))

class CurrentDriver:
    def __init__(self,pid,source,reference_utc,label):
        self.pid=int(pid);self.label=label
        self.handle=K.OpenProcess(0x100000|0x1000,False,self.pid)
        assert self.handle,('Current driver handle unavailable',label,ctypes.get_last_error())
        c,e,k,u=[wintypes.FILETIME()for _ in range(4)]
        assert K.GetProcessTimes(self.handle,ctypes.byref(c),ctypes.byref(e),ctypes.byref(k),ctypes.byref(u))
        raw=(c.dwHighDateTime<<32)|c.dwLowDateTime
        created=raw/10_000_000-11644473600
        ref=datetime.fromisoformat(reference_utc).timestamp()
        assert -60<=created-ref<=1,('Driver is not from this fresh invocation',label,created-ref)
        # Read only command-line/image evidence for this exact current PID.
        ps=f"Get-CimInstance Win32_Process -Filter 'ProcessId = {self.pid}' | Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Compress"
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],capture_output=True,text=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
        assert result.returncode==0
        current=json.loads(result.stdout)
        assert current['ProcessId']==self.pid and same_path(current['ExecutablePath'],ANSYS_PY)
        normalized=current['CommandLine'].replace('\\','/').lower()
        assert source.as_posix().lower()in normalized
        if label=='r070_f20':assert normalized.rstrip().endswith('r070_f20')
        assert K.WaitForSingleObject(self.handle,0)==258,'Register only a current still-running driver'
        self.evidence=dict(label=label,currentPid=self.pid,rawCreationFILETIME=raw,creationUtc=datetime.fromtimestamp(created,timezone.utc).isoformat(),secondsRelativeToFreshOwner=created-ref,currentCommandLine=current['CommandLine'],currentImage=current['ExecutablePath'],handleRetainedUntilActualExit=True)
    def returned(self):
        status=K.WaitForSingleObject(self.handle,0)
        if status==258:return None
        assert status==0
        value=wintypes.DWORD();assert K.GetExitCodeProcess(self.handle,ctypes.byref(value))
        return int(value.value)
    def close(self):
        if self.handle:K.CloseHandle(self.handle);self.handle=None

def run(command,name):
    logs=ROOT/'logs/automatic_completion';logs.mkdir(exist_ok=True)
    stdout=logs/(name+'.stdout.log');stderr=logs/(name+'.stderr.log')
    assert not stdout.exists()and not stderr.exists()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',MPLCONFIGDIR=str(ROOT/'analysis/matplotlib_cache'),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    with stdout.open('xb')as out,stderr.open('xb')as err:
        proc=subprocess.Popen([str(x)for x in command],stdout=out,stderr=err,stdin=subprocess.DEVNULL,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        code=proc.wait()
    save(logs/(name+'.execution.json'),dict(command=[str(x)for x in command],actualExitCode=code,completedUtc=utc(),stdout=bind(stdout),stderr=bind(stderr)))
    assert code==0,('Actual postprocessing command failed',name,code,str(stderr))
    print(json.dumps(dict(event='postprocess_command_returned',name=name,actualExitCode=code)),flush=True)

def status(phase,**extra):
    save(ROOT/'postprocess_status.json',dict(updatedUtc=utc(),phase=phase,**extra))

def main():
    marker=ROOT/'analysis/pdf_operation_marker.json';receipt=read(marker)
    assert receipt['actualExitCode']==0 and receipt['operationKind']=='edit'and receipt['expectedOutputCount']==4
    first=read(FIRST);batch=read(ROOT/'.remaining_grid_owner.json')
    assert first['label']=='r070_f20'and first['token']=='fb54e29ffd2c45cea1fe5dbac30e2be6'
    assert not first['ownershipReleased']and first['solverLaunched']
    drivers={
      'r070_f20':CurrentDriver(first['parentPid'],ROOT/'sources/run_case.py',first['startedUtc'],'r070_f20'),
      'remaining_seven':CurrentDriver(batch['pid'],ROOT/'sources/run_grid_remaining.py',batch['createdUtc'],'remaining_seven')}
    registration=ROOT/'analysis/actual_current_driver_wait_registration.json'
    assert not registration.exists()
    save(registration,dict(createdUtc=utc(),oneTimeContinuation=True,freshFirstOwnerSnapshot=first,freshBatchOwnerSnapshot=batch,drivers=[d.evidence for d in drivers.values()],nativeSessionAttached=False,processTerminationOrAffinityChange=False))
    returned={}
    try:
        print(json.dumps(dict(event='actual_driver_wait_registered',drivers=list(drivers),nativeCFDAdditionalLaunches=0)),flush=True)
        while len(returned)<len(drivers):
            for name,d in drivers.items():
                if name in returned:continue
                code=d.returned()
                if code is None:continue
                returned[name]=code
                receipt=dict(actualExitCode=code,completedUtc=utc(),retainedWindowsDriver=d.evidence,registration=bind(registration),exitReadFromRetainedProcessHandle=True)
                if name=='r070_f20':
                    receipt['command']=[str(ANSYS_PY),'-B',str(ROOT/'sources/run_case.py'),'r070_f20']
                    destination=ROOT/'logs/r070_f20_flow_execution.json'
                    if destination.exists():assert read(destination)['actualExitCode']==code
                    else:save(destination,receipt)
                save(ROOT/'logs'/('actual_'+name+'_driver_exit.json'),receipt)
                print(json.dumps(dict(event='verified_current_driver_returned',driver=name,actualExitCode=code)),flush=True)
            batch_status=read(ROOT/'grid_status.json')
            closed=list(batch_status['completed'])
            if returned.get('r070_f20')==0:closed.append('r070_f20')
            status('waiting_actual_driver_exits',returned=returned,waiting=[name for name in drivers if name not in returned],completedNewCFDCases=sorted(closed),activeBatchCases=batch_status['active'],queuedBatchCases=batch_status['queued'],failedBatchCases=batch_status['failed'],allNineComparisonReleased=False)
            if len(returned)<len(drivers):time.sleep(15)
        assert all(code==0 for code in returned.values()),returned
    finally:
        for d in drivers.values():d.close()
    status('assessing_actual_closed_recordings',actualDriverExitCodes=returned)
    run([DPY,'-B',ROOT/'sources/check_initial_surface_independent.py'],'independent_all_initial_surfaces')
    run([DPY,'-B',ROOT/'sources/assess_grid.py','--release'],'release_actual_nine_case_assessment')
    run([DPY,'-B',ROOT/'sources/build_grid_publication.py'],'build_actual_publication_assets')
    run([DPY,'-B',ROOT/'sources/reproduce_compact_grid.py','--data',ROOT/'analysis/publication/data'],'independently_reproduce_compact_values')
    run([DPY,'-B',ROOT/'sources/prepare_revision43.py','--pdf-marker-receipt',marker],'prepare_protected_actual_result_revision43')
    run([DPY,'-B',ROOT/'sources/stage_revision43_build_helpers.py'],'stage_actual_revision43_document_builder')
    target=read(ROOT/'analysis/manuscript_target.json');root=Path(target['root'])
    run([DOC,'-B',root/'build_evidence/build_rev43.py','--build'],'compile_actual_revision43_draft')
    latest=read(root/'build_evidence/latest_build_run.json');build=Path(latest['buildRun'])
    summary=read(build/'build_summary.json');assert summary['buildsPassed']
    assert summary['actualCrossDocumentLabelsStable']and summary['currentSourcesUnchangedDuringBuild']
    for item in summary['builds']:
        if item['variant']in ('CAS','INTERACT'):assert item['pages']<=50,('Main draft exceeds user page ceiling',item['variant'],item['pages'])
        png=root/'build_evidence/automatic_draft_render'/item['variant'];png.mkdir(parents=True)
        run([POPPLER,'-r','90','-png',item['pdf']['path'],png/'page'],'render_actual_draft_'+item['variant'])
    target.update(compiled=True,buildRun=str(build),visualReviewPending=True,reviewerUpdatePending=True,activated=False)
    save(ROOT/'analysis/manuscript_target.json',target)
    ready=dict(completedUtc=utc(),root=str(root),revision='Rev43',actualGridAssessment=bind(ROOT/'analysis/final_grid_assessment.json'),actualBuild=bind(build/'build_summary.json'),draftPDFs={item['variant']:item['pdf']for item in summary['builds']},pages={item['variant']:item['pages']for item in summary['builds']},actualRenderPNGsCreated=True,visualReviewComplete=False,reviewerResponseAndCanvasUpdated=False,activated=False,attention='Supervising agent must inspect new figure/page renders, bind reviewer locations, finish response/canvas/source ZIP and then activate. Existing Rev42 remains active.')
    save(ROOT/'analysis/draft_documents_ready.json',ready)
    state=read(ROOT/'STATE.json');state.update(updatedUtc=utc(),phase='All nine actual comparisons released; Rev43 draft compiled and rendered; visual QA/reviewer integration pending',newCFDResults=True,manuscriptUpdated=True,manuscriptDraftOnly=True,manuscriptActivated=False,manuscriptTarget=str(root));save(ROOT/'STATE.json',state)
    status('actual_revision43_draft_ready_for_supervising_review',draft=bind(ROOT/'analysis/draft_documents_ready.json'))
    print(json.dumps(dict(event='actual_Rev43_draft_ready',root=str(root),visualReviewAndReviewerIntegrationPending=True)),flush=True)

if __name__=='__main__':
    try:main()
    except BaseException as error:
        details=dict(failedUtc=utc(),errorType=type(error).__name__,message=str(error),traceback=traceback.format_exc(),newCFDOrNativeLaunchedByFinisher=False,existingRecordingsPreserved=True,manuscriptActivationPerformed=False)
        save(ROOT/'analysis/automatic_completion_attention.json',details)
        status('attention_required_in_actual_completion_pipeline',attention=bind(ROOT/'analysis/automatic_completion_attention.json'))
        raise
