"""Single meshing-config diagnostic: dispatch empty volume_control_ids only.

No engine launch, surface change or SDK enum/default monkeypatch. The frozen
scope/binary/private-input adapter still validates the instantiated FLUID
control, retained as an explicitly unused diagnostic control in this dispatch.
"""
import copy,importlib.util
import observed_communicator
from pathlib import Path
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'current_volume_scope_v1_20261018'
spec=importlib.util.spec_from_file_location('immutable_volume_scope_adapter',PRIOR/'scope_api_adapter.py');scope=importlib.util.module_from_spec(spec);spec.loader.exec_module(scope)
prepare_private_input=scope.prepare_private_input

class BinaryReadbackApi(scope.BinaryReadbackApi):
    def __init__(self,api,model,private_input,observation_output,builder_output):
        owner=self
        class DispatchApi:
            def __getattr__(self,name):return getattr(api,name)
            def AutoMesh(self,owned_model):
                if owned_model is not model:raise ValueError('Same owned model required')
                actual=api.AutoMesh(owned_model)
                class MeshDispatch:
                    def __getattr__(self,name):return getattr(actual,name)
                    def mesh(self,part_id,params):
                        if not isinstance(part_id,int):raise TypeError("Invalid argument type passed for 'part_id'. Valid argument type is int.")
                        if not isinstance(params,api.AutoMeshParams):raise TypeError("Invalid argument type passed for 'automesh_params'. Valid argument type is AutoMeshParams.")
                        original=copy.deepcopy(params._jsonify())
                        clone=api.AutoMeshParams(owned_model,json_data=copy.deepcopy(original))
                        if owner.helper.plain(clone)!=owner.helper.plain(params):raise ValueError('Typed AutoMesh parameter clone changed original fields')
                        ids=list(map(int,params.volume_control_ids))
                        if len(ids)!=1:raise ValueError('Expected original one scoped FLUID control request')
                        clone.volume_control_ids=[]
                        requested=owner.helper.plain(params);dispatched=owner.helper.plain(clone)
                        expected=copy.deepcopy(requested);expected['volumeControlIds']=[]
                        if dispatched!=expected:raise ValueError('Default-all diagnostic changed fields beyond volumeControlIds')
                        record={'originalRequestedAutoMeshParameters':requested,'actualDispatchedAutoMeshParameters':dispatched,'originalRequestedVolumeControlIds':ids,'actualDispatchedVolumeControlIds':[],'instantiatedScopedFluidControlRetainedUnusedByRequest':ids,'actualEngineInterpretationQualified':False,'singleChangedMeshingParameter':'volumeControlIds -> [] for official default-all * selection','CFDAllowed':False,'actualMeshCallCount':0}
                        owner.state['defaultAllMeshDispatch']=record;owner.persist()
                        try:
                            # Exact installed AutoMesh.mesh RPC/args/object-ID
                            # route, with full JSON envelope persisted below communicator error decorators BEFORE the
                            # unchanged SDK result conversion can reject1704.
                            args={'part_id':part_id,'automesh_params':clone._jsonify()}
                            command_name='PrimeMesh::AutoMesh/Mesh'
                            record['diagnosticDispatchRoute']='Exact installed AutoMesh.mesh RPC; full envelope captured before unchanged communicator handlers and typed SDK decode'
                            record['actualAutoMeshObjectId']=int(actual._object_id);record['actualRpcCommand']=command_name;record['actualRpcArguments']=owner.helper.plain(args)
                            owned_model._print_logs_before_command('mesh',args)
                            record['dispatchPrepared']=True;owner.persist()
                            raw=observed_communicator.serve_with_capture(owned_model._communicator,owned_model,command_name,actual._object_id,args,owner.output/'actual_raw_automesh_response.json',record,owner.persist)
                            owned_model._print_logs_after_command('mesh',api.AutoMeshResults(model=owned_model,json_data=raw))
                            result=api.AutoMeshResults(model=owned_model,json_data=raw);record['actualSdkReturn']=owner.helper.plain(result)
                            if owner.helper.plain(params)!=requested:raise ValueError('Original requested params were mutated by dispatch')
                            return result
                        except BaseException as error:
                            record['exception']={'type':type(error).__name__,'message':str(error)};raise
                        finally:owner.persist()
                return MeshDispatch()
        # Composition only: original SDK/model/controls/functions are untouched.
        # Frozen pre-mesh scope gate observes the original requested control.
        super().__init__(DispatchApi(),model,private_input,observation_output,builder_output)
