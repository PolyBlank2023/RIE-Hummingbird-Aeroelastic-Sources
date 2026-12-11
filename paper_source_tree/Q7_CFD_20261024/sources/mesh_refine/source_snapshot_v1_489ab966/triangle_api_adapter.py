"""Original default-all/scope/binary class bodies in independent input namespace.

No original module, SDK/model method, enum or numerical parameter is patched.
AST bodies are reused unchanged; only private base/scope class bindings and the
explicit new carrier directory differ. Binary raw capture/RPC/decode are exact.
"""
import ast,importlib.util,types,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
for sibling in ('volume_sizefield','post_volume_carrier','actual_carrier','refined_geometry'):
    cached=sys.modules.get(sibling)
    if cached is not None and Path(cached.__file__).resolve().parent!=HERE:raise ValueError('Foreign cached mesh helper: '+sibling)
ROOT=Path('D:/A_paper_revision_RIE/Reviewer_Remaining_Evidence_20261018')

def load(path,name):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def bound_definition(path,name,namespace):
    tree=ast.parse(Path(path).read_text(encoding='utf8'))
    node=next(n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef)) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),namespace)
    return namespace[name]

PROVIDER=ROOT/'current_volume_default_all_raw_v4_20261018T223300Z_53e714'
helper_name='observed_communicator'
if helper_name in sys.modules and Path(getattr(sys.modules[helper_name],'__file__','')).resolve()!=(PROVIDER/(helper_name+'.py')).resolve():
    raise ValueError('A foreign observed_communicator module is already cached')
# Resolve the immutable provider's local stdlib-only helper during independent
# module loading; restore the import path immediately, even on failure.
sys.path.insert(0,str(PROVIDER))
try:old=load(PROVIDER/'default_all_api_adapter.py','protected_original_default_all_readonly')
finally:sys.path.pop(0)
base_path=ROOT/'current_volume_binary_v1_20261018/binary_api_adapter.py'
base_ns=dict(vars(old.scope.base));base_ns.update(BUILDER=HERE,__name__='triangle_private_binary_namespace')
Base=bound_definition(base_path,'BinaryReadbackApi',base_ns)
prepare_private_input=bound_definition(base_path,'prepare_private_input',base_ns)
scope_path=ROOT/'current_volume_scope_v1_20261018/scope_api_adapter.py'
scope_ns=dict(vars(old.scope));scope_ns.update(base=types.SimpleNamespace(BinaryReadbackApi=Base),__name__='triangle_private_scope_namespace')
Scope=bound_definition(scope_path,'BinaryReadbackApi',scope_ns)
default_path=PROVIDER/'default_all_api_adapter.py'
default_ns=dict(vars(old));default_ns.update(scope=types.SimpleNamespace(BinaryReadbackApi=Scope),__name__='triangle_private_default_all_namespace')
DefaultAll=bound_definition(default_path,'BinaryReadbackApi',default_ns)

class BinaryReadbackApi(DefaultAll):
    def __init__(self,*args,**kwargs):
        self._real_prime=args[0]
        super().__init__(*args,**kwargs)
        self.state['declaredTriangleCarrierNamespace']={
            'directory':str(HERE),'inputSHA256':self.spec['sha256'],
            'physicalWingTriangles':2560,'outerTriangles':4156,
            'materialSubpanels':[2,2],'recordedBilinearMotionUnchanged':True,
            'oldTriangleSurfaceIdentical':False,'surfaceNormalEquivalenceEstablished':False,
            'prismLayers':0,'wingSoftTargetM':.001,'CFDAllowed':False}
        self.persist()


    def AutoMesh(self, model):
        if model is not self.model:
            raise ValueError('Refinement requires the same owned model')
        delegated=super().AutoMesh(model)
        owner=self
        class RefinedVolume:
            def __getattr__(self,name): return getattr(delegated,name)
            def mesh(self,part_id,params):
                import copy
                import volume_sizefield
                parts=[p for p in model.parts if p.id==part_id]
                if len(parts)!=1: raise ValueError('Exact owned boundary part missing')
                part=parts[0]
                def record(name,actual):
                    owner.state.setdefault('volumeRefinement',{})[name]=owner.helper.plain(actual)
                    owner.persist()
                check_count=[0]
                def actual_carrier_check():
                    check_count[0]+=1
                    if check_count[0]==1:
                        builder=load(HERE/'current_baffle_builder.py','refined_actual_carrier_checker')
                        baffles=[part.get_face_zonelets_of_label_name_pattern(label,owner._real_prime.NamePatternParams(model))
                                 for label in volume_sizefield.WING_LABELS]
                        builder.verify_imported_wing_carriers(owner,model,part,baffles)
                        return copy.deepcopy(owner.state['triangleCarrierImportVerification'])
                    if check_count[0]!=2:raise ValueError('Unexpected extra carrier-check stage')
                    import post_volume_carrier
                    raw=owner.MeshInfo(model).get_face_and_edge_connectivity([part.id],owner._real_prime.FaceAndEdgeConnectivityParams(model))
                    if raw.error_code!=owner._real_prime.ErrorCode.NOERROR or len(raw.face_connectivity_result_per_part)!=1:
                        raise ValueError('Cannot read actual post-volume carrier')
                    actual=raw.face_connectivity_result_per_part[0]
                    if actual.error_code!=owner._real_prime.ErrorCode.NOERROR:raise ValueError('Actual post-volume readback failed')
                    fields=('face_zonelet_ids','num_nodes_per_face_zonelet','num_face_list_per_face_zonelet','node_coords','face_list')
                    observed={k:getattr(actual,k)for k in fields}
                    labels=(*volume_sizefield.WING_LABELS,post_volume_carrier.initial.OUTER)
                    groups={label:part.get_face_zonelets_of_label_name_pattern(label,owner._real_prime.NamePatternParams(model))for label in labels}
                    record={'actualRawBinaryArrays':True,'actualArraysChanged':False,'passed':False,
                            'declaredPostOuterOrientationParity':-1,'declaredWingOrientationParity':1,'CFDAllowed':False}
                    owner.state['postVolumeCarrierVerification']=record;owner.persist()
                    try:
                        proof=post_volume_carrier.validate(observed,groups,owner.output/'actual_post_volume_face_orientation_map.json')
                        record.update(passed=True,proof=proof);return copy.deepcopy(record)
                    except BaseException as error:
                        record['error']={'type':type(error).__name__,'message':str(error)};raise
                    finally:owner.persist()
                return volume_sizefield.mesh_with_volume_sizefield(
                    owner._real_prime,model,part,params,delegated.mesh,
                    actual_carrier_check,record,wing_target_m=.001,growth_rate=1.15)
        return RefinedVolume()
