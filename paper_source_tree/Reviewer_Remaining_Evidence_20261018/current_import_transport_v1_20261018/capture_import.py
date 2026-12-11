"""Capture actual Prime import data before the unchanged strict verifier.

No server is launched here. No volume, remesh, repair, scale or label mutation.
"""
import hashlib,importlib.util,json,math
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent
BUILDER=ROOT.parent/'current_baffle_volume_candidate_20261018T002627Z_f8fc45'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def plain(v):
    if hasattr(v,'_jsonify'):return plain(v._jsonify())
    if isinstance(v,np.ndarray):return plain(v.tolist())
    if isinstance(v,np.generic):return plain(v.item())
    if isinstance(v,dict):return {str(k):plain(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)):return [plain(x) for x in v]
    if isinstance(v,float) and not math.isfinite(v):return {'nonfiniteActualFloat':repr(v)}
    if v is None or isinstance(v,(str,int,float,bool)):return v
    return str(v)
def save(p,v):Path(p).write_text(json.dumps(plain(v),indent=2,allow_nan=False)+'\n',encoding='utf-8')
def immutable_builder():
    spec=importlib.util.spec_from_file_location('immutable_import_contract_builder',BUILDER/'current_baffle_builder.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

ARRAY_FIELDS=('face_zonelet_ids','topo_face_ids','mesh_face_ids','face_zone_ids','num_nodes_per_face_zonelet','node_coords','num_face_list_per_face_zonelet','face_list')

def query_mode(api,model,part_ids,params,binary,observation):
    """Official public context, with exception-safe restoration of its flag.

    Installed config contexts lack a finally around yield. This outer finally
    restores only client transport configuration; it never changes model data.
    """
    previous=bool(api.is_optimizing_numpy_arrays())
    state={'requestedBinary':bool(binary),'before':previous,'inside':None,'after':None}
    observation.append(state)
    context=api.numpy_array_optimization_enabled if binary else api.numpy_array_optimization_disabled
    try:
        with context():
            state['inside']=bool(api.is_optimizing_numpy_arrays())
            if state['inside']!=binary:raise RuntimeError('Requested public transport context not active')
            return api.MeshInfo(model).get_face_and_edge_connectivity(part_ids,params)
    except BaseException as error:
        state['queryException']={'type':type(error).__name__,'message':str(error)}
        raise
    finally:
        if bool(api.is_optimizing_numpy_arrays())!=previous:
            (api.enable_optimizing_numpy_arrays if previous else api.disable_optimizing_numpy_arrays)()
        state['after']=bool(api.is_optimizing_numpy_arrays())
        state['restored']=state['after']==previous
        if not state['restored']:raise RuntimeError('Client transport flag restoration failed')

def verify_captured(builder,api,model,part,baffles,params,raw):
    """Original strict verifier receives the identical actual result object."""
    class CachedMeshInfo:
        def get_face_and_edge_connectivity(self,ids,parameters):
            if list(ids)!=[part.id] or plain(parameters)!=plain(params):raise ValueError('Verifier requested different data from actual capture')
            return raw
    class ReadOnlyApi:
        def __getattr__(self,name):return getattr(api,name)
        def MeshInfo(self,unused_model):return CachedMeshInfo()
    return builder.verify_imported_wing_carriers(ReadOnlyApi(),model,part,baffles)

def capture_connectivity(raw,output):
    """Save exact ndarray dtypes/bits as NPZ and portable JSON before checks."""
    values={};description=[]
    parts=getattr(raw,'face_connectivity_result_per_part',[])
    for i,part in enumerate(parts):
        fields={}
        for field in ARRAY_FIELDS:
            value=getattr(part,field,None)
            if value is not None:
                array=np.asarray(value);key='part'+str(i)+'_'+field;values[key]=array
                fields[field]={'npzKey':key,'dtype':str(array.dtype),'shape':list(array.shape)}
        description.append({'partResultIndex':i,'arrays':fields,'faceZoneNames':plain(getattr(part,'face_zone_names',None)),'rawPartResult':plain(part)})
    np.savez(Path(output)/'actual_import_connectivity_arrays.npz',**values)
    return {'rawConnectivityResult':plain(raw),'faceConnectivityParts':description,'arrayArchive':{'path':str(Path(output)/'actual_import_connectivity_arrays.npz'),'sha256':sha(Path(output)/'actual_import_connectivity_arrays.npz')},'note':'Arrays are unmodified actual SDK returns; zonelet-local IDs are not Fluent/global node IDs.'}

def diagnostic_distances(raw,grids):
    """Observe raw coordinate/label correspondence; never relabel or rescale."""
    result=[]
    for part_i,part in enumerate(getattr(raw,'face_connectivity_result_per_part',[])):
        offsets=0;face_offset=0
        coords=np.asarray(part.node_coords)
        for index,zonelet in enumerate(part.face_zonelet_ids):
            n=int(part.num_nodes_per_face_zonelet[index]);length=int(part.num_face_list_per_face_zonelet[index])
            points=coords[offsets:offsets+3*n].reshape(-1,3);offsets+=3*n
            entry={'partResultIndex':part_i,'returnedZonelet':int(zonelet),'returnedNodeCount':n,'returnedFaceListLength':length,'faceListOffset':face_offset};face_offset+=length
            if len(points) and np.isfinite(points).all():
                entry.update(rawBoundsMin=points.min(axis=0).tolist(),rawBoundsMax=points.max(axis=0).tolist(),nearestExpectedWingVertices=[])
                for side in (0,1):
                    expected=grids[side].reshape(-1,3);d=np.linalg.norm(points[:,None,:]-expected[None,:,:],axis=-1);nearest=d.argmin(axis=1)
                    entry['nearestExpectedWingVertices'].append({'expectedSideIndex':side,'maximumNearestDistanceNominalM':float(d.min(axis=1).max()),'minimumNearestDistanceNominalM':float(d.min(axis=1).min()),'nearestSourceVertexIndices':nearest.tolist(),'uniqueNearestSourceVertices':len(set(nearest.tolist()))})
            else:entry['nonfiniteOrEmptyCoordinates']=True
            result.append(entry)
    return result

def compare_actual_returns(text,binary):
    """Diagnostic differences only; neither result is changed or preferred here."""
    left=list(text.face_connectivity_result_per_part);right=list(binary.face_connectivity_result_per_part)
    out={'textPartResultCount':len(left),'binaryPartResultCount':len(right),'pairedPartFields':[]}
    for index,(a,b) in enumerate(zip(left,right)):
        for field in ARRAY_FIELDS:
            x=np.asarray(getattr(a,field));y=np.asarray(getattr(b,field))
            item={'partResultIndex':index,'field':field,'textDtype':str(x.dtype),'binaryDtype':str(y.dtype),'textShape':list(x.shape),'binaryShape':list(y.shape),'exactValuesEqual':bool(np.array_equal(x,y))}
            if field=='node_coords' and x.shape==y.shape and np.isfinite(x).all() and np.isfinite(y).all():item['maximumAbsoluteObservedDifferenceM']=float(np.max(np.abs(x-y))) if x.size else 0.
            out['pairedPartFields'].append(item)
    return out

def run_capture(api,model,output,input_copy):
    output=Path(output).resolve();output.mkdir(exist_ok=False)
    builder=immutable_builder();spec=json.loads((BUILDER/'candidate_input.json').read_text());input_copy=Path(input_copy).resolve()
    if sha(input_copy)!=spec['sha256'] or sha(spec['input'])!=spec['sha256']:raise ValueError('Diagnostic must import identical immutable INP bytes')
    if list(model.parts):raise ValueError('Fresh owned empty model required')
    params=api.ImportAbaqusParams(model)
    observation={'schema':'actual-current-wing-import-transport-capture-v1','inputCopy':str(input_copy),'inputCopySha256':sha(input_copy),'originalInput':spec['input'],'originalInputSha256':spec['sha256'],'importParameters':plain(params),'declaredSourceCoordinates':'SI metres in original INP; no unit override, coordinate scaling or geometry mutation applied','actualImportUnitSetting':'ImportAbaqusParams SDK has only initial_counters; no length_unit field. Returned-coordinate precision cause is evaluated from actual paired returns.','initialObservedBinaryFlag':bool(api.is_optimizing_numpy_arrays()),'transportQueries':[],'noVolumeOrRemeshOrRepairRequested':True,'CFDAllowed':False,'captureComplete':False,'originalVerifierPassed':False,'sourcePatchSha256':spec['sourcePatchSha256']}
    try:
        imported=api.FileIO(model).import_abaqus_inp(str(input_copy),params)
        observation['actualImportReturn']=plain(imported);save(output/'actual_import_capture.json',observation)
        parts=list(model.parts);observation['actualParts']=[];wing_query_errors={}
        for part in parts:
            item={'id':int(part.id),'name':str(part.name),'queries':{}}
            for name,query in [('labels',lambda:part.get_labels()),('faceZonelets',lambda:part.get_face_zonelets()),('summary',lambda:part.get_summary(api.PartSummaryParams(model,print_mesh=True)))]:
                try:item['queries'][name]=plain(query())
                except Exception as error:item['queries'][name]={'queryError':{'type':type(error).__name__,'message':str(error)}}
            item['wingLabelZonelets']={}
            for label in builder.LABELS:
                try:item['wingLabelZonelets'][label]=plain(part.get_face_zonelets_of_label_name_pattern(label,api.NamePatternParams(model)))
                except Exception as error:
                    item['wingLabelZonelets'][label]={'queryError':{'type':type(error).__name__,'message':str(error)}};wing_query_errors[(int(part.id),label)]=error
            observation['actualParts'].append(item)
        save(output/'actual_import_capture.json',observation)
        conn_params=api.FaceAndEdgeConnectivityParams(model);observation['connectivityParameters']=plain(conn_params)
        grids,_=builder.load_source();raws={}
        for name,binary in (('text',False),('binary',True)):
            mode_output=output/name;mode_output.mkdir(exist_ok=False)
            raw=query_mode(api,model,[p.id for p in parts],conn_params,binary,observation['transportQueries'])
            raws[name]=raw
            observation[name]={**capture_connectivity(raw,mode_output),'diagnosticNearestSourceDistances':diagnostic_distances(raw,grids),'captureComplete':True}
            save(output/'actual_import_capture.json',observation)
        observation['captureComplete']=True
        observation['observedBinaryFlagAfterBothQueries']=bool(api.is_optimizing_numpy_arrays())
        observation['actualTextVersusBinaryComparison']=compare_actual_returns(raws['text'],raws['binary'])
        sidecar=Path(str(input_copy)+'.inpmap')
        observation['importerSidecar']={'exists':sidecar.exists(),'path':str(sidecar),'sha256':sha(sidecar) if sidecar.exists() else None}
        save(output/'actual_import_capture.json',observation)
        # Assertions follow the raw-data persistence. Original arrays/labels and
        # the exact1e-12 carrier assertion remain unchanged.
        if imported.error_code!=api.ErrorCode.NOERROR or len(parts)!=1:raise builder.CandidateBlocked('geometry_only_reader_did_not_create_one_boundary_part',observation['actualParts'])
        part=parts[0]
        for label in builder.LABELS:
            if (part.id,label) in wing_query_errors:raise wing_query_errors[(part.id,label)]
        baffles=[list(map(int,observation['actualParts'][0]['wingLabelZonelets'][label])) for label in builder.LABELS]
        if not all(baffles) or set(baffles[0])&set(baffles[1]):raise builder.CandidateBlocked('reader_did_not_preserve_separate_wing_labels',{'actualBaffles':baffles})
        try:
            verify_captured(builder,api,model,part,baffles,conn_params,raws['text'])
            observation['textOriginalVerifierPassed']=True
        except BaseException as error:
            observation['textOriginalVerifierPassed']=False
            observation['textOriginalVerifierException']={'type':type(error).__name__,'message':str(error)}
        save(output/'actual_import_capture.json',observation)
        verify_captured(builder,api,model,part,baffles,conn_params,raws['binary'])
        observation['originalVerifierPassed']=True;save(output/'actual_import_capture.json',observation)
        return {'captureComplete':True,'originalVerifierPassed':True,'CFDAllowed':False,'volumeComputed':False,'volumeMeshGenerated':False,'capturePath':str(output/'actual_import_capture.json')}
    except BaseException as error:
        observation['originalException']={'type':type(error).__name__,'message':str(error)}
        save(output/'actual_import_capture.json',observation)
        raise
