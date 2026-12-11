"""Prospective volume-sizing insertion; imports no SDK and launches no engine.

Call only inside a fresh parent-owned Prime worker after its existing import,
single-volume/FLUID gates and before its single AutoMesh call. The supplied
AutoMesh delegate remains the existing binary/scope/default-all/raw observer.
No surface-meshing, adaptation, prism, coordinate-update or motion call occurs.
"""
import copy
import math

WING_LABELS = ('LEFT_RECORDED_T0', 'RIGHT_RECORDED_T0')


def value(obj):
    if hasattr(obj, '_jsonify'):
        return value(obj._jsonify())
    if isinstance(obj, dict):
        return {str(k): value(v) for k, v in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [value(v) for v in obj]
    if hasattr(obj, 'tolist'):
        return value(obj.tolist())
    return obj


def mesh_with_volume_sizefield(api, model, part, original_params,
                               mesh_delegate, validate_actual_carrier, record,
                               wing_target_m=0.001, growth_rate=1.15):
    """Compute a wing-scoped SOFT size field and make one delegated volume call.

    validate_actual_carrier is the existing outer_grid40mm strict binary-readback
    validator against all 3474 input vertices / 2560 wing + 4156 outer T3s. It must
    QUERY the actual current model on EACH invocation, before AND after meshing.
    It must not reconstruct expected coordinates or replace an actual capture.
    Any changed/new wing boundary node is rejected, not projected or accepted.

    The 1 mm field request is NOT a first-layer height or resolution guarantee.
    No caller should use this callable as an ownership/admission bypass.
    """
    if not (math.isfinite(wing_target_m) and 0 < wing_target_m < 0.02
            and math.isfinite(growth_rate) and 1 < growth_rate <= 1.2):
        raise ValueError('Invalid declared sizing request')
    before = copy.deepcopy(value(original_params))
    if before.get('maxSize') != 0.02:
        raise ValueError('This candidate preserves the existing 20 mm bulk cap')
    if int(before.get('volumeFillType', -1)) != int(api.VolumeFillType.TET):
        raise ValueError('This candidate preserves TET filling')
    record('preMeshActualCarrierCheck', validate_actual_carrier())
    # core.Model setter returns None; its getter is a client-side cache, so the
    # record explicitly avoids calling that cache an independent server proof.
    global_params = api.GlobalSizingParams(model, min=wing_target_m, max=0.02,
                                          growth_rate=growth_rate)
    record('globalSizingRequested', value(global_params))
    model.set_global_sizing_params(global_params)
    controls = []
    seen_zonelets = set()
    for label in WING_LABELS:
        expected = set(map(int, part.get_face_zonelets_of_label_name_pattern(
            label, api.NamePatternParams(model))))
        if not expected or seen_zonelets.intersection(expected):
            raise ValueError('Actual wing-label zonelets missing or overlapping')
        seen_zonelets.update(expected)
        scope = api.ScopeDefinition(model, entity_type=api.ScopeEntity.FACEZONELETS,
                                   evaluation_type=api.ScopeEvaluationType.LABELS,
                                   part_expression=part.name, label_expression=label,
                                   zone_expression='')
        actual = set(map(int, model.control_data.get_scope_face_zonelets(
            scope, api.ScopeZoneletParams(model))))
        record('actualSizingScope_' + label,
               {'requested': value(scope), 'expectedZonelets': sorted(expected),
                'evaluatedZonelets': sorted(actual)})
        if actual != expected:
            raise ValueError('Sizing scope includes a different boundary')
        control = model.control_data.create_size_control(api.SizingType.SOFT)
        for stage, setter in (
                ('setScope', lambda: control.set_scope(scope)),
                ('setSoftSizing', lambda: control.set_soft_sizing_params(
                    api.SoftSizingParams(model, max=wing_target_m,
                                         growth_rate=growth_rate)))):
            result = setter()
            record(label + '_' + stage, value(result))
            if result.error_code != api.ErrorCode.NOERROR:
                raise RuntimeError('Actual sizing control setter failed')
        record(label + '_actualSoftSizing', value(control.get_soft_sizing_params()))
        record(label + '_actualScope', value(control.get_scope()))
        controls.append(control)
    ids = [int(c.id) for c in controls]
    if len(set(ids)) != 2:
        raise ValueError('Expected two distinct actual size-control IDs')
    field = api.SizeField(model)
    computed = field.compute_volumetric(
        ids, api.VolumetricSizeFieldComputeParams(model,
                                                 enable_multi_threading=False,
                                                 enable_periodicity=False))
    record('actualSizeFieldCompute', value(computed))
    if computed.error_code != api.ErrorCode.NOERROR:
        raise RuntimeError('Actual volumetric sizing failed')
    changed = copy.deepcopy(before)
    changed['sizeFieldType'] = int(api.SizeFieldType.VOLUMETRIC)
    params = api.AutoMeshParams(model, json_data=changed)
    after = value(params)
    if after != changed:
        raise ValueError('SDK changed the explicit AutoMesh request')
    record('volumeSizingDelta', {
        'originalAutoMeshParams': before, 'newAutoMeshParams': after,
        'onlyAutoMeshFieldChanged': 'sizeFieldType',
        'sizeControlIds': ids, 'computedSizeFieldId': int(computed.size_field_id),
        'wingTargetIsNotFirstCellHeight': True,
        'surfaceRemeshingRequested': False, 'CFDQualified': False})
    # Retain field + controls through the volume call. Do NOT delete the computed
    # field first. Original delegate still preserves its actual raw response.
    result = mesh_delegate(part.id, params)
    record('postMeshActualCarrierCheck', validate_actual_carrier())
    return result
