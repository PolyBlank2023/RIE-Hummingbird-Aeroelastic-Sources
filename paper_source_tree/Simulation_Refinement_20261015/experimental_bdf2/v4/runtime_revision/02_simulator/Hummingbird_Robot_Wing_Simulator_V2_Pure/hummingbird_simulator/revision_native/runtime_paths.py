"""Source-bound, fresh short D: runtime leases. No solver, registry or system edits."""
import ast
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

ROOT=Path(__file__).resolve().parents[4]
SHORT_ROOT=Path('D:/RIE_bdf2_v4_runtime')
POLICY='bdf2-v4-short-D-source-bound-per-run-cache-no-reuse-1'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))

def cache_path_budget(cache_directory):
    """Conservative primary-source filename model, including Numba atomic-write suffix."""
    package=ROOT/'01_sources/donor_native/experiments/ptera_mujoco/upstream/pterasoftware'
    candidates=[]
    for path in package.rglob('*.py'):
        tree=ast.parse(path.read_text(encoding='utf-8-sig'))
        for node in ast.walk(tree):
            if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
            cached=[decorator for decorator in node.decorator_list if isinstance(decorator,ast.Call)
                    and any(k.arg=='cache' and isinstance(k.value,ast.Constant) and k.value.value is True for k in decorator.keywords)]
            if not cached:continue
            line=min([node.lineno]+[d.lineno for d in node.decorator_list])
            filename=f'{path.stem}.{node.name}-{line}.py{sys.version_info.major}{sys.version_info.minor}{getattr(sys,"abiflags","")}.999999.nbc.tmp.'+'0'*16
            directory=path.parent.name+'_'+'0'*40
            full=Path(cache_directory)/directory/filename
            candidates.append({'source':str(path),'function':node.name,'line':line,'conservativeTemporaryPath':str(full),'characters':len(str(full))})
    if not candidates:raise ValueError('No cached primary-source functions found for path budget')
    longest=max(candidates,key=lambda row:row['characters'])
    return {'policy':POLICY,'cachedFunctionCount':len(candidates),'longestProductionTemporaryPath':longest,
            'pathCharacterLimitWithMargin':240,'allProductionCandidatesWithinMargin':all(row['characters']<=240 for row in candidates),
            'filenameModel':'source module/function + first decorator line + CPython ABI + six-digit overload suffix + native Numba .tmp.16hex atomic-write suffix',
            'candidatePaths':candidates}

def allocate_storage_lease(identity,model_fingerprint,branch_manifest_sha,launcher_sha):
    if SHORT_ROOT.resolve()!=SHORT_ROOT or SHORT_ROOT.drive.upper()!='D:':raise ValueError('Short runtime root must be direct D: path')
    SHORT_ROOT.mkdir(exist_ok=True)
    if SHORT_ROOT.is_symlink():raise ValueError('No runtime root symlinks/junction aliases')
    token=uuid.uuid4().hex[:12]
    directory=SHORT_ROOT/('run_'+token)
    directory.mkdir(exist_ok=False)
    paths={'numbaCacheDir':directory/'numba_cache','tempDir':directory/'temp','mplCacheDir':directory/'mpl'}
    for path in paths.values():path.mkdir(exist_ok=False)
    budget=cache_path_budget(paths['numbaCacheDir'])
    if not budget['allProductionCandidatesWithinMargin']:raise ValueError('Short runtime path budget failed')
    lease_file=directory/'lease_manifest.json'
    value={'schema':'bdf2-v4-fresh-short-runtime-lease-1','policy':POLICY,'identity':identity,
           'modelFingerprint':model_fingerprint,'branchManifestSha256':branch_manifest_sha,'launcherSha256':launcher_sha,
           'createdUtc':datetime.now(timezone.utc).isoformat(),'revisionRoot':str(ROOT),
           'leaseDirectory':str(directory),'leaseFile':str(lease_file),
           **{name:str(path) for name,path in paths.items()},'freshDirectoriesCreatedExclusively':True,
           'staleCacheReused':False,'windowsRegistryChanged':False,'productionCachePathBudget':budget}
    lease_file.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return value

def validate_storage_lease(identity,model_fingerprint,branch_manifest_sha):
    path=Path(os.environ.get('BDF2_RUNTIME_LEASE','')).resolve()
    if not path.is_file() or path.name!='lease_manifest.json' or path.parent.parent!=SHORT_ROOT.resolve():
        raise ValueError('Fresh short D: lease required before any native import; direct backend launch is not an admission route')
    if not re.fullmatch('run_[0-9a-f]{12}',path.parent.name):raise ValueError('Unexpected short runtime directory identity')
    value=load(path)
    if (value['identity']!=identity or value['modelFingerprint']!=model_fingerprint or value['branchManifestSha256']!=branch_manifest_sha
        or value['policy']!=POLICY or value['staleCacheReused'] is not False
        or Path(value['revisionRoot']).resolve()!=ROOT):raise ValueError('Short runtime source/model/identity binding mismatch')
    expected={'NUMBA_CACHE_DIR':'numbaCacheDir','TEMP':'tempDir','TMP':'tempDir','MPLCONFIGDIR':'mplCacheDir'}
    for variable,key in expected.items():
        actual=Path(os.environ.get(variable,'')).resolve();declared=Path(value[key]).resolve()
        if actual!=declared or declared.parent!=path.parent or not declared.is_dir() or declared.is_symlink():
            raise ValueError('Actual environment does not match fresh short runtime lease: '+variable)
    if not cache_path_budget(value['numbaCacheDir'])['allProductionCandidatesWithinMargin']:
        raise ValueError('Actual production cache filename budget failed')
    return {**value,'leaseSha256':sha(path),'validatedBeforeNativeImport':True}

def verify_cache_admission():
    path=ROOT.parent/'cache_path_admission.json'
    value=load(path)
    if (value['status']!='passed' or value['actualExitCode']!=0 or not value['actualNumbaCacheFilesWritten']
        or not value['observedActualTemporaryWritePaths'] or value['runtimePathsSourceSha256']!=sha(__file__)
        or not value['productionPathBudget']['allProductionCandidatesWithinMargin']):
        raise ValueError('Actual CPU-only Numba cache-write admission is missing or does not bind current short-path source')
    return {'path':str(path),'sha256':sha(path),'actualExitCode':value['actualExitCode'],
            'longestObservedActualTemporaryPathCharacters':max(row['characters'] for row in value['observedActualTemporaryWritePaths']),
            'longestConservativeProductionPathCharacters':value['productionPathBudget']['longestProductionTemporaryPath']['characters']}
