"""Explicit volume-control scope; original builder and geometry remain sealed.

This is a meshing-configuration correction, not a physics/criteria change.
The actual previous server-resolved scope was not captured and is unknown.
"""
import importlib.util
from pathlib import Path
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'current_volume_binary_v1_20261018'
spec=importlib.util.spec_from_file_location('immutable_binary_volume_adapter',PRIOR/'binary_api_adapter.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
prepare_private_input=base.prepare_private_input

class BinaryReadbackApi(base.BinaryReadbackApi):
    def ScopeDefinition(self,model,**requested):
        if model is not self.model or requested!={'evaluation_type':self.api.ScopeEvaluationType.ZONES,'zone_expression':'*'}:raise ValueError('Only original builder fluid-scope request may be corrected')
        old=self.api.ScopeDefinition(model,**requested)
        corrected=self.api.ScopeDefinition(model,entity_type=self.api.ScopeEntity.VOLUME,**requested)
        record={'originalRequestedArguments':self.helper.plain(requested),'originalRequestResolvedInTHISFreshModel':self.helper.plain(old),'correctedConstructedScope':self.helper.plain(corrected),'previousFailedAttemptResolvedScopeKnown':False,'meshingConfigurationChange':'entity_type explicitly VOLUME; all other resolved properties must match'}
        self.state['scopeCorrection']=record;self.persist()
        original_fields=self.helper.plain(old).copy();corrected_fields=self.helper.plain(corrected).copy()
        original_fields.pop('entityType',None);corrected_fields.pop('entityType',None)
        if original_fields!=corrected_fields or corrected.entity_type!=self.api.ScopeEntity.VOLUME:raise ValueError('Scope correction changed fields beyond explicit volume entity')
        return corrected
    def AutoMesh(self,model):
        if model is not self.model:raise ValueError('AutoMesh must use the SAME owned model')
        actual=self.api.AutoMesh(model);owner=self
        class AutoMeshProxy:
            def __getattr__(self,name):return getattr(actual,name)
            def mesh(self,part_id,params):
                record={'requestedPartId':int(part_id),'actualAutoMeshParameters':owner.helper.plain(params),'preMeshControls':[],'meshingInvoked':False,'CFDAllowed':False}
                owner.state['autoMeshObservation']=record;owner.persist()
                try:
                    ids=list(map(int,params.volume_control_ids));controls=[c for c in model.control_data.volume_controls if int(c.id) in ids]
                    if len(ids)!=1 or len(controls)!=1 or len({int(c.id) for c in controls})!=1:raise ValueError('Exactly original one fluid control must exist')
                    parts={int(p.id):p for p in model.parts}
                    if set(parts)!={int(part_id)}:raise ValueError('Only the original single owned boundary part is allowed')
                    for control in controls:
                        scope=control.get_scope();settings=control.get_params();entry={'controlId':int(control.id),'actualAppliedScope':owner.helper.plain(scope),'actualAppliedParams':owner.helper.plain(settings)};record['preMeshControls'].append(entry);owner.persist()
                        if scope.entity_type!=owner.api.ScopeEntity.VOLUME or scope.evaluation_type!=owner.api.ScopeEvaluationType.ZONES or scope.zone_expression!='*' or settings.cell_zonelet_type!=owner.api.CellZoneletType.FLUID:raise ValueError('Actual applied control is not the requested volume-scoped FLUID control')
                        # Original builder ignores its setter return. Capture a
                        # clearly labelled reapplication of the SAME scope,
                        # without replacing model/control objects or methods.
                        entry['originalBuilderSetScopeReturnCaptured']=False
                        reapplied=control.set_scope(scope)
                        entry['actualSameScopeReapplicationResult']=owner.helper.plain(reapplied);owner.persist()
                        if reapplied.error_code!=owner.api.ErrorCode.NOERROR:raise ValueError('Actual same-scope set_scope operation failed')
                        confirmed=control.get_scope();confirmed_params=control.get_params()
                        entry['actualScopeAfterReapplication']=owner.helper.plain(confirmed);entry['actualParamsAfterReapplication']=owner.helper.plain(confirmed_params);owner.persist()
                        if owner.helper.plain(scope)!=owner.helper.plain(confirmed) or owner.helper.plain(settings)!=owner.helper.plain(confirmed_params):raise ValueError('Same-scope reapplication changed actual scope/FLUID settings')
                        entry['actualControlSummary']=owner.helper.plain(control.get_summary(owner.api.VolumeControlSummaryParams(model)))
                        entry['actualSelectedPartIds']=list(map(int,model.control_data.get_scope_parts(scope)))
                        entry['actualAllComputedVolumes']=list(map(int,parts[int(part_id)].get_volumes()))
                        entry['actualZonePatternSelectedVolumes']=list(map(int,parts[int(part_id)].get_volumes_of_zone_name_pattern(scope.zone_expression,owner.api.NamePatternParams(model))))
                        owner.persist()
                        if scope.entity_type!=owner.api.ScopeEntity.VOLUME or scope.evaluation_type!=owner.api.ScopeEvaluationType.ZONES or scope.zone_expression!='*' or settings.cell_zonelet_type!=owner.api.CellZoneletType.FLUID:raise ValueError('Actual applied control is not the requested volume-scoped FLUID control')
                        if set(entry['actualSelectedPartIds'])!={int(part_id)} or len(entry['actualAllComputedVolumes'])!=1 or entry['actualZonePatternSelectedVolumes']!=entry['actualAllComputedVolumes']:raise ValueError('Actual fluid scope does not select exactly the one computed current free-air volume')
                    record['preMeshControlGatePassed']=True;owner.persist()
                    record['meshingInvoked']=True;owner.persist()
                    result=actual.mesh(part_id,params);record['actualAutoMeshReturn']=owner.helper.plain(result);return result
                except BaseException as error:
                    record['exception']={'type':type(error).__name__,'message':str(error)}
                    # Never patch an unknown SDK enum into success or rerun mesh.
                    record['postFailureReadOnlyPartObservations']=[]
                    for part in model.parts:
                        item={'partId':int(part.id)};record['postFailureReadOnlyPartObservations'].append(item)
                        for key,query in (('volumes',lambda:part.get_volumes()),('summary',lambda:part.get_summary(owner.api.PartSummaryParams(model,print_mesh=True)))):
                            try:item[key]=owner.helper.plain(query())
                            except BaseException as query_error:item[key]={'queryError':{'type':type(query_error).__name__,'message':str(query_error)}}
                    raise
                finally:owner.persist()
        return AutoMeshProxy()
