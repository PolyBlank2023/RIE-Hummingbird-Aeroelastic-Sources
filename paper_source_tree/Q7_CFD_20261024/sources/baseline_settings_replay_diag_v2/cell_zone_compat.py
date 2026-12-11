"""Read-only complete public zone evidence; semantic absence is never raw {}."""
import copy

EXPECTED_FLUID_NAME = 'outer_farfield_geometry'
EXPECTED_CELL_COUNT = 276583
INACTIVE_ERROR = dict(type='RuntimeError', message='api-get-var: the object is not active\nError Object: setup/cell-zone-conditions/solid')
FACE_ZONE_TYPES = frozenset(('wall', 'pressure-outlet', 'interior'))


def require(ok, message):
    if not ok: raise ValueError(message)


def thread_enums():
    """Only called for an admitted session; values come from installed protobuf."""
    from ansys.api.fluent.v0 import svar_pb2
    return dict(CELL_THREAD=svar_pb2.ThreadType.CELL_THREAD, FACE_THREAD=svar_pb2.ThreadType.FACE_THREAD)


def collect(session):
    """Collect every available public value/error without validating or setting."""
    result = dict(schema='actual-public-cell-zone-readback-v1', queryErrors={}, rows=[],
        inventoryAPI='session.fields.solution_variable_info.get_zones_info()', inventoryFilter=None)
    def get(target, name, query, label):
        try: target[name] = copy.deepcopy(query())
        except Exception as error: result['queryErrors'][label] = dict(type=type(error).__name__, message=str(error))
    get(result, 'solidRawActivityAttributes', lambda: session.settings.setup.cell_zone_conditions.solid.get_attrs(['active?']), 'solid.get_attrs')
    get(result, 'solidIsActive', lambda: session.settings.setup.cell_zone_conditions.solid.is_active(), 'solid.is_active')
    get(result, 'threadEnums', thread_enums, 'threadEnums')
    try:
        info = session.fields.solution_variable_info.get_zones_info()
        result['unfilteredAllZonesCallReturned'] = True
    except Exception as error:
        result['queryErrors']['get_zones_info'] = dict(type=type(error).__name__, message=str(error))
        return result
    get(result, 'zoneNames', lambda: info.zone_names, 'zone_names')
    if type(result.get('zoneNames')) is not list:
        result['queryErrors']['zone_names_shape'] = dict(type='IncompleteMetadata',message='Public zone_names is not a list')
        return result
    for index, name in enumerate(result.get('zoneNames', [])):
        row = dict(lookupName=copy.deepcopy(name)); result['rows'].append(row)
        try: zone = info[name]
        except Exception as error:
            result['queryErrors']['zone[%d]' % index] = dict(type=type(error).__name__, message=str(error)); continue
        for field in ('name','zone_id','zone_type','thread_type','count'):
            get(row, field, lambda field=field: getattr(zone, field), 'zone[%d].%s' % (index,field))
        try: partitions = list(zone.partitions_info)
        except Exception as error:
            result['queryErrors']['zone[%d].partitions_info' % index] = dict(type=type(error).__name__, message=str(error)); continue
        row['partitions_info'] = []
        for part_index, part in enumerate(partitions):
            item = {}; row['partitions_info'].append(item)
            for field in ('count','start_index','end_index'):
                get(item, field, lambda field=field, part=part: getattr(part,field), 'zone[%d].partition[%d].%s' % (index,part_index,field))
    return result


def prove_absence(observation, raw_fluid_state, original_solid_error):
    """Pure fail-closed proof for this exact original baseline, not other meshes."""
    require(original_solid_error == INACTIVE_ERROR, 'Only the preserved exact inactive solid getter error is compatible')
    require(observation.get('schema')=='actual-public-cell-zone-readback-v1' and observation.get('queryErrors')=={}
        and observation.get('unfilteredAllZonesCallReturned') is True and observation.get('inventoryFilter') is None,
        'Complete successful raw public inventory/activity evidence required')
    attrs = observation.get('solidRawActivityAttributes')
    require(type(attrs) is dict, 'Raw solid activity metadata missing')
    attrs = attrs.get('attrs', attrs)
    require(type(attrs) is dict and attrs.get('active?') is False and observation.get('solidIsActive') is False,
        'Solid activity must be explicitly Boolean false in raw metadata and is_active')
    enums = observation.get('threadEnums', {})
    require(set(enums)=={'CELL_THREAD','FACE_THREAD'} and all(type(x) is int for x in enums.values())
        and enums['CELL_THREAD']!=enums['FACE_THREAD'], 'Exact installed public thread enum constants required')
    names = observation.get('zoneNames'); rows = observation.get('rows')
    require(type(names) is list and names and all(type(x) is str and x for x in names)
        and len(set(names))==len(names) and type(rows) is list and len(rows)==len(names), 'Complete unique public names/rows required')
    require(type(raw_fluid_state) is dict and list(raw_fluid_state)==[EXPECTED_FLUID_NAME], 'Exact sole original fluid state key required')
    ids = set(); cells = []
    for name, row in zip(names, rows):
        require(row.get('lookupName')==row.get('name')==name, 'Public lookup/zone names disagree')
        zone_id = row.get('zone_id'); count = row.get('count'); thread = row.get('thread_type')
        require(type(zone_id) is int and zone_id>0 and zone_id not in ids, 'Unique positive integer zone IDs required'); ids.add(zone_id)
        require(type(count) is int and count>=0 and type(thread) is int and thread in enums.values(), 'Recognized integer thread/count required')
        parts = row.get('partitions_info')
        require(type(parts) is list and parts, 'Complete public partitions required')
        for part in parts:
            require(type(part) is dict and all(type(part.get(key)) is int and part[key]>=0 for key in ('count','start_index','end_index')),
                'Nonnegative integer public partition metadata required')
        require(sum(part['count'] for part in parts)==count, 'Public count must equal public partition counts')
        if thread==enums['CELL_THREAD']:
            require(row.get('zone_type')=='fluid' and count>0, 'No solid, dead or other nonfluid cell rows allowed'); cells.append(row)
        else:
            require(row.get('zone_type') in FACE_ZONE_TYPES, 'Unknown/non-face zone type rejected')
    require(len(cells)==1 and cells[0]['name']==EXPECTED_FLUID_NAME and cells[0]['count']==EXPECTED_CELL_COUNT,
        'Exact sole original positive fluid CELL_THREAD count276583 required')
    return dict(schema='proven-inactive-solid-absence-v1', solidAbsent=True, rawSolidGetStateAvailable=False,
        originalSolidGetterError=copy.deepcopy(original_solid_error), rawSolidStateInvented=False,
        completePublicZoneInventoryValidated=True, soleFluidName=EXPECTED_FLUID_NAME, soleCellCount=EXPECTED_CELL_COUNT,
        publicZoneRows=len(rows), uniquePublicZoneIds=len(ids), explicitRawActivityFalse=True,
        scope='Exact bound original baseline case only; semantic absence, not raw get_state value')
