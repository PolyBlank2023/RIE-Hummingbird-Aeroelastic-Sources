"""Actual imported-file provenance; never imports or launches an engine itself."""
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import platform
import sys

def file_sha(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk:=stream.read(1024*1024):result.update(chunk)
    return result.hexdigest()

def capture_actual_imports(revision_root,donor_root,storage_branch):
    revision_root,donor_root=Path(revision_root).resolve(),Path(donor_root).resolve()
    port=Path(__file__).resolve().parent
    required={'pterasoftware.unsteady_ring_vortex_lattice_method','modern_external_bridge',
              'modern_external_streaming','modern_external_objective','modern_external_finite_material_core',
              'modern_external_finite_core_prescribed_transport','v5_app.geometry','v5_app.frames',
              'v5_app.load_transfer','scripts.experimental_bounded_sharpy_session','fixed_kinematics'}
    if storage_branch=='bounded_adjacent_native':required.add('native_bounded_transport_runtime_20261003')
    if required-set(sys.modules):raise ValueError('Actual native import closure missing: '+str(sorted(required-set(sys.modules))))
    modules={};files={}
    for name,module in list(sys.modules.items()):
        origin=getattr(module,'__file__',None)
        if origin is None:
            modules[name]={'file':None,'kind':'built-in, namespace, or runtime module'}
            continue
        path=Path(origin).resolve()
        controlled=(name=='pterasoftware' or name.startswith('pterasoftware.')
                    or name=='v5_app' or name.startswith('v5_app.')
                    or name.startswith('modern_external_') or name.startswith('native_bounded_transport_')
                    or name=='scripts' or name.startswith('scripts.')
                    or name in {'fixed_kinematics','configuration','runtime_provenance'})
        if controlled and not (path.is_relative_to(donor_root) or path.is_relative_to(port)):
            raise ValueError('Actual import escaped private BDF2 runtime: '+name+' -> '+str(path))
        if path.is_file() and str(path) not in files:
            files[str(path)]={'sha256':file_sha(path),'sizeBytes':path.stat().st_size,
                              'revisionOwned':path.is_relative_to(revision_root)}
        modules[name]={'file':str(path),'controlledPrivateSource':controlled,
                       'fileSha256':files.get(str(path),{}).get('sha256')}
    return {'schema':'bdf2-actual-runtime-import-manifest-1','capturedUtc':datetime.now(timezone.utc).isoformat(),
            'stage':'after copied adapter and structural transport imports, before structural/aero engines are instantiated',
            'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
            'executableSha256':file_sha(sys.executable),'requiredPrivateModules':sorted(required),
            'allRequiredPrivateImportsWithinNewTree':True,'modules':modules,'files':files,
            'sharpyContainerImports':'Separate process in immutable pinned image; source image digest and copied worker scripts bound in branch manifest; initialization response records sharpy.__file__',
            'nativeLaunchedByThisFunction':False}
