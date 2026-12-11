"""Old proven Prime build body, NEW material carrier and exact actual verifier.
Import is source-only. Engine lifecycle remains exclusively the root owner's job.
"""
import importlib.util,types
from pathlib import Path
import numpy as np
from refined_geometry import HERE,PACKET,reference,WINGS,OUTER,require
import actual_carrier

ORIGINAL=Path('D:/A_paper_revision_RIE/Reviewer_Remaining_Evidence_20261018/current_baffle_volume_candidate_20261018T002627Z_f8fc45/current_baffle_builder.py')
sp=importlib.util.spec_from_file_location('q7_protected_original_builder',ORIGINAL)
old=importlib.util.module_from_spec(sp);sp.loader.exec_module(old)
CandidateBlocked=old.CandidateBlocked

def load_source():
    _,src=reference();grid=np.array([[src['nodes'][1+s*697+i*17+j] for i in range(41) for j in range(17)] for s in (0,1)]).reshape(2,41,17,3)
    return grid,None

def verify_imported_wing_carriers(api,model,part,baffles):
    raw=api.MeshInfo(model).get_face_and_edge_connectivity([part.id],api.FaceAndEdgeConnectivityParams(model))
    require(raw.error_code==api.ErrorCode.NOERROR and len(raw.face_connectivity_result_per_part)==1,'Actual carrier read failed')
    value=raw.face_connectivity_result_per_part[0];require(value.error_code==api.ErrorCode.NOERROR,'Actual part carrier failed')
    groups={label:part.get_face_zonelets_of_label_name_pattern(label,api.NamePatternParams(model)) for label in (*WINGS,OUTER)}
    require(all(list(groups[label])==list(baffles[k]) for k,label in enumerate(WINGS)),'Actual baffle label assignment mismatch')
    fields=('face_zonelet_ids','num_nodes_per_face_zonelet','num_face_list_per_face_zonelet','node_coords','face_list')
    proof=actual_carrier.validate({k:getattr(value,k) for k in fields},groups)
    api.state['triangleCarrierImportVerification']=proof;api.persist();return proof

namespace=dict(vars(old));namespace.update(HERE=HERE,load_source=load_source,
    verify_imported_wing_carriers=verify_imported_wing_carriers)
build_with_owned_empty_model=types.FunctionType(old.build_with_owned_empty_model.__code__,namespace,
    'build_with_owned_empty_model',old.build_with_owned_empty_model.__defaults__,old.build_with_owned_empty_model.__closure__)
