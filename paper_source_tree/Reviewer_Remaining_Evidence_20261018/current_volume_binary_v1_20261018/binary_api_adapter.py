"""Readback transport and byte-identical import-path adapter; no engine launch.

The immutable current-wing builder receives actual SDK results, never source
coordinates substituted for observations. Model, geometry and mesh parameters
are passed unchanged. This module never certifies volume quality or CFD.
"""
import importlib.util,json
from pathlib import Path

HERE=Path(__file__).resolve().parent
BUILDER=HERE.parent/'current_baffle_volume_candidate_20261018T002627Z_f8fc45'
TRANSPORT=HERE.parent/'current_import_transport_v1_20261018'

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def evidence_helpers():return load(TRANSPORT/'capture_import.py','immutable_passed_transport_capture')

def prepare_private_input(runtime):
    """Contain new importer sidecars; source bytes and original path are sealed."""
    runtime=Path(runtime).resolve()
    if runtime.parent!=Path('D:/RIEpm').resolve() or not runtime.is_dir():raise ValueError('Use the fresh owned short D runtime')
    helper=evidence_helpers();spec=json.loads((BUILDER/'candidate_input.json').read_text())
    original=Path(spec['input']).resolve();private=runtime/'current_boundaries_GEOMETRY_ONLY.inp'
    if original!=BUILDER/'current_boundaries_GEOMETRY_ONLY.inp' or helper.sha(original)!=spec['sha256']:raise ValueError('Original exact input changed')
    with private.open('xb') as stream:stream.write(original.read_bytes())
    if helper.sha(private)!=spec['sha256']:raise ValueError('Runtime input bytes differ')
    return {'path':str(private),'sha256':spec['sha256'],'originalPath':str(original),'originalSha256':helper.sha(original),'sidecarsContainedIn':str(runtime)}

class BinaryReadbackApi:
    def __init__(self,api,model,private_input,observation_output,builder_output):
        self.api=api;self.model=model;self.private=Path(private_input).resolve();self.output=Path(observation_output).resolve();self.builder_output=Path(builder_output).resolve()
        if self.builder_output.parent!=BUILDER or self.builder_output.exists() or not self.builder_output.name.startswith('current_volume_'):raise ValueError('Immutable builder requires a fresh direct-child output')
        if self.private.parent.parent!=Path('D:/RIEpm').resolve():raise ValueError('Input must remain in owned short D runtime')
        self.output.mkdir(exist_ok=False);self.helper=evidence_helpers();self.spec=json.loads((BUILDER/'candidate_input.json').read_text());self.import_called=False;self.query_count=0
        self.state={'schema':'actual-current-wing-binary-api-adapter-v1','CFDAllowed':False,'geometryMutated':False,'originalInput':self.spec['input'],'privateInput':str(self.private),'inputSha256':self.spec['sha256'],'queries':[],'imports':[],'exports':[]}
        self.persist()
    def persist(self):self.helper.save(self.output/'adapter_observations.json',self.state)
    def __getattr__(self,name):return getattr(self.api,name)
    def FileIO(self,model):
        if model is not self.model:raise ValueError('FileIO must use the SAME owned model')
        real=self.api.FileIO(model);owner=self
        class FileIOProxy:
            def __getattr__(self,name):return getattr(real,name)
            def import_abaqus_inp(self,file_name,params):
                original=Path(owner.spec['input']).resolve()
                if Path(file_name).resolve()!=original or owner.import_called:raise ValueError('Only one import of the exact original expected path is allowed')
                for p in (original,owner.private):
                    if owner.helper.sha(p)!=owner.spec['sha256']:raise ValueError('Original/private input hash changed')
                owner.import_called=True
                record={'requestedOriginalPath':str(original),'actualPrivatePath':str(owner.private),'originalSha256':owner.helper.sha(original),'privateSha256':owner.helper.sha(owner.private),'actualParameters':owner.helper.plain(params)};owner.state['imports'].append(record);owner.persist()
                try:
                    result=real.import_abaqus_inp(str(owner.private),params);record['actualReturn']=owner.helper.plain(result);return result
                except BaseException as error:
                    record['exception']={'type':type(error).__name__,'message':str(error)};raise
                finally:
                    sidecar=Path(str(owner.private)+'.inpmap');record['sidecar']={'path':str(sidecar),'exists':sidecar.exists(),'sha256':owner.helper.sha(sidecar) if sidecar.exists() else None};owner.persist()
            def export_fluent_meshing_mesh(self,file_name,params):
                expected=owner.builder_output/'UNQUALIFIED_current_volume.msh';actual=Path(file_name).resolve()
                if actual!=expected or not owner.builder_output.is_dir() or actual.exists():raise ValueError('Only fresh immutable-builder UNQUALIFIED export is allowed; no overwrite')
                record={'path':str(actual),'actualParameters':owner.helper.plain(params),'CFDAllowed':False};owner.state['exports'].append(record);owner.persist()
                try:
                    result=real.export_fluent_meshing_mesh(str(actual),params);record['actualReturn']=owner.helper.plain(result);return result
                except BaseException as error:
                    record['exception']={'type':type(error).__name__,'message':str(error)};raise
                finally:owner.persist()
        return FileIOProxy()
    def MeshInfo(self,model):
        if model is not self.model:raise ValueError('MeshInfo must use the SAME owned model')
        owner=self
        class MeshInfoProxy:
            def __getattr__(self,name):return getattr(owner.api.MeshInfo(owner.model),name)
            def get_face_and_edge_connectivity(self,part_ids,params):
                owner.query_count+=1;folder=owner.output/('query_'+str(owner.query_count).zfill(4));folder.mkdir(exist_ok=False)
                record={'partIds':list(map(int,part_ids)),'actualParameters':owner.helper.plain(params),'transportQueries':[],'captureComplete':False,'sameActualSdkObjectReturned':False};owner.state['queries'].append(record);owner.persist()
                try:
                    raw=owner.helper.query_mode(owner.api,owner.model,part_ids,params,True,record['transportQueries'])
                    record.update(owner.helper.capture_connectivity(raw,folder));record['captureComplete']=True
                    grids,_=load(BUILDER/'current_baffle_builder.py','immutable_grid_reference_only').load_source()
                    record['diagnosticNearestSourceDistances']=owner.helper.diagnostic_distances(raw,grids)
                    record['sameActualSdkObjectReturned']=True;owner.persist()
                    return raw
                except BaseException as error:
                    record['exception']={'type':type(error).__name__,'message':str(error)};raise
                finally:owner.persist()
        return MeshInfoProxy()
