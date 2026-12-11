"""Source-only current open-baffle volume candidate. This module starts no engine.

``build_with_owned_empty_model`` is for a future bounded, freshly owned Prime
worker. It creates an UNQUALIFIED volume candidate; projection/volume checks
are separate, explicit admission requirements. No Fluent IDs are supplied.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
PACKET = Path(r"D:\A_paper_revision_RIE\ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d")
PREP = Path(r"D:\A_paper_revision_RIE\Reviewer_Remaining_Evidence_20261018\current_mesh_preparation_20261017T235727Z_1dd344")
PATCH_FILE = PACKET / "reference_bilinear_patches_t0.json"
LABELS = ("LEFT_RECORDED_T0", "RIGHT_RECORDED_T0")


def diagnostic_value(value):
    """Keep observed SDK data JSON serializable without importing an engine."""
    if hasattr(value, "_jsonify"):
        return diagnostic_value(value._jsonify())
    if isinstance(value, dict):
        return {str(key): diagnostic_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, np.ndarray)):
        return [diagnostic_value(item) for item in value]
    if isinstance(value, np.generic):
        return value.item()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


class CandidateBlocked(RuntimeError):
    """A blocked stage retains observed IDs/results even in generic worker logs."""
    def __init__(self, stage, diagnostics=None):
        self.stage = stage
        self.diagnostics = diagnostic_value(diagnostics or {})
        super().__init__(json.dumps(self.as_dict(), sort_keys=True))

    def as_dict(self):
        return {"stage": self.stage, "diagnostics": self.diagnostics}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_source():
    manifest = json.loads((PACKET / "packet_manifest.json").read_text(encoding="utf-8"))
    row = next(row for row in manifest["files"] if row["path"] == PATCH_FILE.name)
    assert sha(PATCH_FILE) == row["sha256"]
    patches = np.asarray(json.loads(PATCH_FILE.read_text(encoding="utf-8"))["controlPointsWorldM"])
    assert patches.shape == (2, 20, 8, 4, 3)
    grids = np.empty((2, 21, 9, 3))
    grids[:, :-1, :-1] = patches[..., 0, :]
    grids[:, -1, :-1] = patches[:, -1, :, 1, :]
    grids[:, :-1, -1] = patches[:, :, -1, 2, :]
    grids[:, -1, -1] = patches[:, -1, -1, 3, :]
    assert np.array_equal(grids[:, 1:, :-1], patches[..., 1, :])
    assert np.array_equal(grids[:, :-1, 1:], patches[..., 2, :])
    return grids, patches


def prepare_inputs(padding_m=.21):
    """Write geometry-only carrier, without cap/healing/thickness or engine."""
    assert np.isfinite(padding_m) and padding_m > 0
    grids, patches = load_source()
    prior = json.loads((PREP / "offline_mesh_input_receipt.json").read_text(encoding="utf-8"))
    sweep = prior["fullRecordedSweepBoundsWorldM"]
    lo, hi = np.asarray(sweep["min"]) - padding_m, np.asarray(sweep["max"]) + padding_m
    outer = np.array([[lo[0],lo[1],lo[2]], [hi[0],lo[1],lo[2]], [hi[0],hi[1],lo[2]], [lo[0],hi[1],lo[2]],
                      [lo[0],lo[1],hi[2]], [hi[0],lo[1],hi[2]], [hi[0],hi[1],hi[2]], [lo[0],hi[1],hi[2]]])
    points = np.concatenate((grids.reshape(-1, 3), outer))
    faces = {}
    for side, label in enumerate(LABELS):
        offset = side * 189
        faces[label] = [[offset+i*9+j+1, offset+(i+1)*9+j+1, offset+(i+1)*9+j+2, offset+i*9+j+2] for i in range(20) for j in range(8)]
    faces["OUTER_FARFIELD_GEOMETRY"] = [[379+x for x in face] for face in ([0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7])]
    lines = ["*Heading", "** GEOMETRY CANDIDATE ONLY: canonical tags are NOT Fluent IDs.", "*Part, name=CURRENT_FLUID_BOUNDARY_CANDIDATE", "*Node"]
    lines += [str(index)+", "+", ".join(format(float(x), ".17g") for x in p) for index,p in enumerate(points,1)]
    count = 0
    for label, group in faces.items():
        lines.append("*Element, type=S4, elset="+label)
        for face in group:
            count += 1
            lines.append(str(count)+", "+", ".join(map(str,face)))
    lines += ["*End Part", "*Assembly, name=BOUNDARY_CANDIDATE", "*Instance, name=BOUNDARY, part=CURRENT_FLUID_BOUNDARY_CANDIDATE", "*End Instance", "*End Assembly", ""]
    path = HERE / "current_boundaries_GEOMETRY_ONLY.inp"
    with path.open("x",encoding="utf-8",newline="\n") as stream:
        stream.write("\n".join(lines))
    cross_term = patches[...,0,:]-patches[...,1,:]-patches[...,2,:]+patches[...,3,:]
    receipt = {"schema":"source-only-current-open-baffle-input-v1", "input":str(path), "sha256":sha(path),
               "sourcePatchPath":str(PATCH_FILE), "sourcePatchSha256":sha(PATCH_FILE), "nodeTagsAreFluentIds":False,
               "inputNodes":len(points), "inputQuadFaces":count, "inputCells":0, "wingLabels":list(LABELS),
               "domain":{"minWorldM":lo.tolist(),"maxWorldM":hi.tolist(),"paddingM":padding_m,"sourceSweep":sweep,
                         "scope":"Configurable free-air geometry candidate; no ground, inlet or domain-convergence claim."},
               "physicalAmbientMps":[0,0,0], "artificialNativeWakeMarkerIsAmbient":False,
               "initialNativePanelDiagonalInterpolationBoundM":float(np.linalg.norm(cross_term,axis=-1).max()/4),
               "surfaceErrorCaveat":"Bound concerns the original panel diagonal triangulation. Actual new mesh faces require their own source-patch parameter mapping/error bound; curved bilinear face interiors are not declared equal to triangles.",
               "meshOrSolverExecuted":False,"matchedVolumeExists":False}
    (HERE/"candidate_input.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    return receipt


def checked_baffle_adjacency(part, baffles, volumes):
    """Do not mesh a volume that silently omitted either open wing sheet."""
    observed = {"actualVolumes": list(volumes), "actualWingZonelets": baffles}
    if len(volumes) != 1:
        raise CandidateBlocked("expected_one_free_air_volume", observed)
    if not baffles[0] or not baffles[1] or set(baffles[0]) & set(baffles[1]):
        raise CandidateBlocked("separate_left_right_baffle_zonelets_missing", observed)
    observed["query"] = "get_face_zonelets_of_volumes"
    try:
        raw_retained = part.get_face_zonelets_of_volumes(volumes)
        observed["returnedFaceZonelets"] = diagnostic_value(raw_retained)
        retained = set(map(int, raw_retained))
    except Exception as error:
        observed["queryError"] = {"type": type(error).__name__, "message": str(error)}
        raise CandidateBlocked("cannot_query_computed_volume_face_membership", observed) from error
    observed["retainedFaceZoneletSet"] = sorted(retained)
    observed["adjacencyObservations"] = []
    for group in baffles:
        for zonelet in group:
            observation = {"zonelet": int(zonelet)}
            observed["adjacencyObservations"].append(observation)
            observed["query"] = "get_volumes_of_face_zonelet"
            try:
                raw_adjacent = part.get_volumes_of_face_zonelet(zonelet)
                observation["returnedVolumes"] = diagnostic_value(raw_adjacent)
                adjacent = set(map(int, raw_adjacent))
                observation["adjacentVolumeSet"] = sorted(adjacent)
            except Exception as error:
                observation["queryError"] = {"type": type(error).__name__, "message": str(error)}
                raise CandidateBlocked("cannot_query_open_baffle_adjacency", observed) from error
            if zonelet not in retained or adjacent != set(volumes):
                observed["failedZonelet"] = int(zonelet)
                raise CandidateBlocked("open_baffle_not_associated_with_computed_fluid_volume", observed)


def checked_computed_volumes(part, computed, success_code, baffles):
    """Preserve the actual compute result and volume query on capability failure."""
    observed = {"actualWingZonelets": baffles,
                "computeResult": diagnostic_value(computed),
                "actualErrorCode": diagnostic_value(computed.error_code),
                "expectedSuccessCode": diagnostic_value(success_code)}
    try:
        raw_volumes = part.get_volumes()
        observed["returnedVolumes"] = diagnostic_value(raw_volumes)
        volumes = list(map(int, raw_volumes))
    except Exception as error:
        observed["volumeQueryError"] = {"type": type(error).__name__, "message": str(error)}
        stage = ("Prime_compute_closed_volumes_rejected_boundary_with_open_baffles"
                 if computed.error_code != success_code else "cannot_query_computed_volumes")
        raise CandidateBlocked(stage, observed) from error
    if computed.error_code != success_code:
        raise CandidateBlocked("Prime_compute_closed_volumes_rejected_boundary_with_open_baffles", observed)
    checked_baffle_adjacency(part, baffles, volumes)
    return volumes


def verify_imported_wing_carriers(api,model,part,baffles):
    helper_spec=importlib.util.spec_from_file_location("protected_mesh_check",PREP/"mesh_import_validation.py")
    helper=importlib.util.module_from_spec(helper_spec);helper_spec.loader.exec_module(helper)
    grids,_=load_source()
    connectivity=api.MeshInfo(model).get_face_and_edge_connectivity([part.id],api.FaceAndEdgeConnectivityParams(model))
    if connectivity.error_code != api.ErrorCode.NOERROR or len(connectivity.face_connectivity_result_per_part)!=1:
        raise CandidateBlocked("cannot_read_actual_initial_wing_mesh_connectivity")
    actual=connectivity.face_connectivity_result_per_part[0]
    node_start=face_start=0
    pieces={}
    for index,zonelet in enumerate(actual.face_zonelet_ids):
        n=int(actual.num_nodes_per_face_zonelet[index]);f=int(actual.num_face_list_per_face_zonelet[index])
        pieces[int(zonelet)]=(np.asarray(actual.node_coords)[node_start:node_start+3*n],np.asarray(actual.face_list)[face_start:face_start+f],n,f)
        node_start+=3*n;face_start+=f
    for side,group in enumerate(baffles):
        selected={"num_nodes_per_face_zonelet":[],"num_face_list_per_face_zonelet":[],"node_coords":[],"face_list":[]}
        for zonelet in group:
            xyz,faces,n,f=pieces[zonelet]
            selected["num_nodes_per_face_zonelet"].append(n);selected["num_face_list_per_face_zonelet"].append(f)
            selected["node_coords"].extend(xyz.tolist());selected["face_list"].extend(faces.tolist())
        expected={"name":LABELS[side],"nodes":grids[side].reshape(-1,3),
                  "faces":[[i*9+j,(i+1)*9+j,(i+1)*9+j+1,i*9+j+1] for i in range(20) for j in range(8)]}
        helper.validate_part_connectivity(selected,expected)


def build_with_owned_empty_model(api, model, output, projection_quality_bridge=None, max_cell_size_m=.005):
    """Actual API candidate for later execution; never launches a server itself.

    The bridge must apply explicitly planned surface-node projection (if any)
    and return ACTUAL node/face error and signed-volume/quality evidence. Exact
    CAD is an alternative, not a mandatory route. Neither bridge exists here.
    """
    spec = json.loads((HERE/"candidate_input.json").read_text(encoding="utf-8"))
    assert sha(spec["input"]) == spec["sha256"]
    assert not list(model.parts), "Use a fresh owned empty model"
    assert np.isfinite(max_cell_size_m) and max_cell_size_m > 0
    output = Path(output).resolve()
    assert output.parent == HERE
    output.mkdir(exist_ok=False)
    io = api.FileIO(model)
    imported = io.import_abaqus_inp(spec["input"], api.ImportAbaqusParams(model))
    if imported.error_code != api.ErrorCode.NOERROR or len(model.parts) != 1:
        raise CandidateBlocked("geometry_only_reader_did_not_create_one_boundary_part")
    part = list(model.parts)[0]
    baffles = [list(map(int,part.get_face_zonelets_of_label_name_pattern(label,api.NamePatternParams(model)))) for label in LABELS]
    if not all(baffles) or set(baffles[0]) & set(baffles[1]):
        raise CandidateBlocked("reader_did_not_preserve_separate_wing_labels")
    verify_imported_wing_carriers(api,model,part,baffles)
    # No cap, wrapper, healing, thickness or surface-remeshing calls.
    computed = part.compute_closed_volumes(api.ComputeVolumesParams(model,create_zones_type=api.CreateVolumeZonesType.PERVOLUME))
    volumes = checked_computed_volumes(part, computed, api.ErrorCode.NOERROR, baffles)
    control = model.control_data.create_volume_control()
    control.set_scope(api.ScopeDefinition(model,evaluation_type=api.ScopeEvaluationType.ZONES,zone_expression="*"))
    control.set_params(api.VolumeControlParams(model,cell_zonelet_type=api.CellZoneletType.FLUID))
    meshed = api.AutoMesh(model).mesh(part.id,api.AutoMeshParams(model,max_size=max_cell_size_m,
                 volume_fill_type=api.VolumeFillType.TET,volume_control_ids=[control.id]))
    if meshed.error_code != api.ErrorCode.NOERROR:
        raise CandidateBlocked("Prime_AutoMesh_failed", {"actualWingZonelets":baffles,
            "actualVolumes":volumes, "meshResult":diagnostic_value(meshed),
            "actualErrorCode":diagnostic_value(meshed.error_code)})
    checked_baffle_adjacency(part,baffles,list(map(int,part.get_volumes())))
    summary = part.get_summary(api.PartSummaryParams(model,print_mesh=True))
    if summary.n_cells <= 0:
        raise CandidateBlocked("no_actual_volume_cells_created")
    # Preserve UNQUALIFIED mesh before applying any separate projection branch.
    saved = io.export_fluent_meshing_mesh(str(output/"UNQUALIFIED_current_volume.msh"),api.ExportFluentMeshingMeshParams(model))
    if saved.error_code != api.ErrorCode.NOERROR:
        raise CandidateBlocked("candidate_volume_export_failed")
    state = {"status":"UNQUALIFIED volume candidate", "actualWingZonelets":baffles,
             "actualVolumes":volumes, "CFDAllowed":False, "FluentIdsKnown":False,
             "projectionAndSignedVolumeQualityVerified":False}
    if projection_quality_bridge is None:
        state["missingCapability"] = "Apply explicit current-wall node projection using actual global node IDs, recheck all surrounding signed cells and quality, and measure actual surface-face discretisation error. Prime MeshInfo here exposes zonelet-local coordinates/connectivity, not a certified global-node position-update bridge."
    else:
        evidence = projection_quality_bridge(model,part,baffles,output,PATCH_FILE)
        if evidence.get("kind") != "actual_mesh_only_execution" or evidence.get("sourcePatchSha256") != spec["sourcePatchSha256"]:
            raise CandidateBlocked("projection_bridge_has_no_actual_source_bound_execution")
        for key in ("maximumPostProjectionNormalOffsetM","maximumPostProjectionTangentialResidualM","minimumSignedCellVolumeM3","declaredSurfaceDiscretisationErrorBoundM"):
            if not np.isfinite(evidence[key]):
                raise CandidateBlocked("nonfinite_projection_or_quality_evidence")
        if any(evidence[key]<0 for key in ("maximumPostProjectionNormalOffsetM","maximumPostProjectionTangentialResidualM","declaredSurfaceDiscretisationErrorBoundM")):
            raise CandidateBlocked("maximum_absolute_error_or_bound_must_be_nonnegative")
        if (evidence["maximumPostProjectionNormalOffsetM"]>1e-10 or evidence["maximumPostProjectionTangentialResidualM"]>1e-8
                or evidence["minimumSignedCellVolumeM3"]<=0 or evidence["nonpositiveCellCount"]!=0 or not evidence["declaredQualityRulePassed"]):
            raise CandidateBlocked("post_projection_geometry_or_signed_volume_quality_failed")
        state["projectionAndSignedVolumeQualityVerified"] = True
        state["projectionEvidence"] = evidence
        # Fluent shadow coverage, hooks, full-clock preview and CFD still remain.
    (output/"candidate_state.json").write_text(json.dumps(state,indent=2)+"\n",encoding="utf-8")
    return state


def plan_surface_projection(points, side):
    """Pure explicit projection plan; no mesh movement or IDs fabricated."""
    assert side in (0,1)
    grids,patches=load_source()
    cross_term=patches[...,0,:]-patches[...,1,:]-patches[...,2,:]+patches[...,3,:]
    declared_budget=float(np.linalg.norm(cross_term,axis=-1).max()/4)
    module_spec=importlib.util.spec_from_file_location("protected_registrar",PACKET/"register_surface_nodes_original.py")
    registrar=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(registrar)
    planned=[]
    for point in np.asarray(points,dtype=float):
        if not np.isfinite(point).all():raise CandidateBlocked("nonfinite_input_point")
        error,distance,i,j,u,v,offset=registrar.closest(grids[side],point)
        if error>1e-8:raise CandidateBlocked("point_has_tangential_mismatch_not_normal_surface_approximation")
        target=registrar.patch(patches[side,i,j],u,v)[0]
        if np.linalg.norm(target-point)>declared_budget+1e-12:
            raise CandidateBlocked("projection_exceeds_declared_initial_geometry_approximation_budget")
        check=registrar.closest(grids[side],target)
        if check[0]>1e-8 or abs(check[-1])>1e-10:raise CandidateBlocked("projected_point_not_on_protected_surface")
        planned.append({"sourcePointM":point.tolist(),"projectedPointM":target.tolist(),"displacementM":(target-point).tolist(),
                        "spanCell":i,"chordCell":j,"u":u,"v":v,"postNormalOffsetM":check[-1]})
    return planned


if __name__=="__main__":
    print(json.dumps(prepare_inputs(),indent=2))
