"""Pure/source fixtures only; no Prime/Fluent execution or runtime admission."""
import copy,unittest
from collections import Counter
import numpy as np
import refined_geometry as g
import actual_carrier as ac
import register_refined_serial as sr
import prepare_refined16_routes as pr

def serial_fixture(src):
    assignment=[];capture=[];complete=[]
    for side,label in enumerate(g.WINGS):
        z0=31+side*2
        for shadow in (False,True):
            zone=z0+int(shadow);other=z0+int(not shadow)
            assignment.append(dict(side=str(side),thread_id=str(zone)))
            for face,(element,seq) in enumerate(src['groups'][label]):
                seq=tuple(reversed(seq)) if shadow else seq
                for ordinal,tag in enumerate(seq):
                    p=src['nodes'][tag]
                    capture.append(dict(side=str(side),thread_id=str(zone),shadow_thread_id=str(other),face_id=str(face),
                        node_id=str(100000*zone+tag),node_ordinal=str(ordinal),x_m=repr(float(p[0])),y_m=repr(float(p[1])),z_m=repr(float(p[2]))))
            n=len(src['groups'][label]);complete.append(dict(side=str(side),thread_id=str(zone),shadow_thread_id=str(other),face_count=str(n),node_occurrences=str(3*n),complete='1'))
    return assignment,capture,complete

def route_fixture(src):
    a,c,e=serial_fixture(src);b,_=sr.validate_serial(a,c,e,source=src)
    heads=['side','node_id','span_cell','chord_cell','span_weight','chord_weight','normal_offset_m']
    bindings=[dict(zip(heads,map(str,r))) for r in b]
    reg=dict(maximum_allowed_normal_offset_m=1e-10,tangential_tolerance_m=1e-12,maximum_tangential_error_m=0.,maximum_normal_offset_m=0.)
    captures={r:[] for r in range(16)};completes={r:[] for r in range(16)}
    for row in c:
        rank=int(row['face_id'])%16;out=dict(row,rank=str(rank),compute_nodes='16')
        out['node_id']=str(int(row['node_id'])+rank*10000000) # Rank-local fresh IDs, never serial reuse.
        captures[rank].append(out)
    for rank in range(16):
        nf=Counter()
        for row in captures[rank]:nf[int(row['thread_id'])]+=int(row['node_ordinal'])==0
        for row in e:
            z=int(row['thread_id']);completes[rank].append(dict(row,rank=str(rank),compute_nodes='16',face_count=str(nf[z]),node_occurrences=str(3*nf[z])))
    return a,c,e,bindings,reg,captures,completes

def prime_fixture(src,post=False):
    ids=[];counts=[];lengths=[];xyz=[];flat=[];groups={}
    for z,(label,faces) in enumerate(src['groups'].items(),7):
        tags=sorted({v for _,f in faces for v in f});index={t:k for k,t in enumerate(tags)}
        groups[label]=[z];ids.append(z);counts.append(len(tags));lengths.append(4*len(faces))
        xyz.extend(v for t in tags for v in src['nodes'][t])
        for _,f in faces:
            f=tuple(reversed(f)) if post and label==g.OUTER else f
            flat.extend([3]+[index[v] for v in f])
    return dict(face_zonelet_ids=np.array(ids),num_nodes_per_face_zonelet=np.array(counts),
        num_face_list_per_face_zonelet=np.array(lengths),node_coords=np.array(xyz),face_list=np.array(flat)),groups

class GeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.spec,cls.src=g.reference()
    def test_counts(self):
        self.assertEqual(len(self.src['nodes']),3474);self.assertEqual(len(self.src['material']),1394)
        self.assertEqual([len(self.src['groups'][k]) for k in (*g.WINGS,g.OUTER)],[1280,1280,4156])
    def test_outer_exact(self):
        old=g.read_inp(g.COARSE/'current_boundaries_GEOMETRY_ONLY.inp')
        self.assertEqual([tuple(old['nodes'][v] for v in f) for _,f in old['groups'][g.OUTER]],
                         [tuple(self.src['nodes'][v] for v in f) for _,f in self.src['groups'][g.OUTER]])
    def test_exact_source_hashes(self):self.assertEqual(len(g.verify_sources()),4)
    def test_full_time_bound(self):
        b=self.spec['fullRecordedGeometryBound'];self.assertEqual(b['sourceKnotCount'],7681)
        self.assertEqual(b['coarseTriangleMaximumSameParameterEuclideanBoundM']/4,b['refinedTriangleMaximumSameParameterEuclideanBoundM'])
    def test_original_corners_retained(self):
        p=np.load(g.PACKET/'recorded/positions_world_m.npy',mmap_mode='r')
        for s in (0,1):
            for i in range(21):
                for j in range(9):np.testing.assert_array_equal(self.src['nodes'][1+s*697+2*i*17+2*j],p[0,s,i,j])
    def test_bilinear_refinement_analytic(self):
        q=np.array([[[0.,0,0],[0,1,0]],[[1,0,0],[1,1,1.]]])
        a=g.eval_binding(q,(0,0,.25,.75,0));np.testing.assert_allclose(a,[.25,.75,.1875],rtol=0,atol=1e-15)
    def test_out_of_range_material_index(self):
        with self.assertRaises(ValueError):g.material_binding(41,0)
    def test_nonzero_offset_rejected(self):
        with self.assertRaises(ValueError):g.eval_binding(np.zeros((2,2,3)),(0,0,.5,.5,1e-7))
    def test_invalid_clock_rejected(self):
        with self.assertRaises(ValueError):g.validate_full_motion_bound(np.empty((0,2,21,9,3)),np.empty(0))

class CarrierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):_,cls.src=g.reference();cls.raw,cls.groups=prime_fixture(cls.src)
    def test_full_actual_array_fixture_pre(self):self.assertTrue(ac.validate(self.raw,self.groups,source=self.src)['passed'])
    def test_full_actual_array_fixture_post(self):
        raw,groups=prime_fixture(self.src,True);self.assertTrue(ac.validate(raw,groups,post_volume=True,source=self.src)['passed'])
    def test_wrong_post_outer_winding(self):
        with self.assertRaises(ValueError):ac.validate(self.raw,self.groups,post_volume=True,source=self.src)
    def test_float_ids_rejected(self):
        raw=dict(self.raw,face_zonelet_ids=self.raw['face_zonelet_ids'].astype(float))
        with self.assertRaises(ValueError):ac.validate(raw,self.groups,source=self.src)
    def test_changed_coordinate_rejected(self):
        raw=copy.deepcopy(self.raw);raw['node_coords'][0]+=1e-8
        with self.assertRaises(ValueError):ac.validate(raw,self.groups,source=self.src)
    def test_duplicate_triangle_rejected(self):
        raw=copy.deepcopy(self.raw);raw['face_list'][4:8]=raw['face_list'][:4]
        with self.assertRaises(ValueError):ac.validate(raw,self.groups,source=self.src)
    def test_missing_label_rejected(self):
        groups=copy.deepcopy(self.groups);groups.pop(g.WINGS[0])
        with self.assertRaises(ValueError):ac.validate(self.raw,groups,source=self.src)
    def test_new_surface_node_rejected(self):
        raw=copy.deepcopy(self.raw);raw['node_coords'][0]+=.5e-3
        with self.assertRaises(ValueError):ac.validate(raw,self.groups,source=self.src)

class SerialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):_,cls.src=g.reference();cls.a,cls.c,cls.e=serial_fixture(cls.src)
    def test_complete_new_boundary(self):
        b,p=sr.validate_serial(self.a,self.c,self.e,source=self.src)
        self.assertEqual(p['actualUniqueMaterialVertices'],1394);self.assertEqual(len(b),2788)
    def test_truncated_capture(self):
        with self.assertRaises(ValueError):sr.validate_serial(self.a,self.c[:-1],self.e,source=self.src)
    def test_unknown_coordinate(self):
        c=copy.deepcopy(self.c);c[0]['x_m']=str(float(c[0]['x_m'])+1e-7)
        with self.assertRaises(ValueError):sr.validate_serial(self.a,c,self.e,source=self.src)
    def test_old_face_count_rejected(self):
        e=copy.deepcopy(self.e);e[0]['face_count']='320';e[0]['node_occurrences']='960'
        with self.assertRaises(ValueError):sr.validate_serial(self.a,self.c,e,source=self.src)
    def test_nonreciprocal_shadow(self):
        e=copy.deepcopy(self.e);e[0]['shadow_thread_id']=e[0]['thread_id']
        with self.assertRaises(ValueError):sr.validate_serial(self.a,self.c,e,source=self.src)
    def test_noncanonical_id(self):
        c=copy.deepcopy(self.c);c[0]['node_id']='1.0'
        with self.assertRaises(ValueError):sr.validate_serial(self.a,c,self.e,source=self.src)
    def test_wrong_ordinal(self):
        c=copy.deepcopy(self.c);c[0]['node_ordinal']='2'
        with self.assertRaises(ValueError):sr.validate_serial(self.a,c,self.e,source=self.src)
    def test_synthetic_context_rejected(self):
        with self.assertRaises(ValueError):sr.verify_context(dict(synthetic=True),[])

class ParallelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):_,cls.src=g.reference();cls.inputs=route_fixture(cls.src)
    def test_actual_shape_fixture_new_ids_all16(self):
        out,p=pr.validate_and_build(*self.inputs,source=self.src)
        self.assertEqual(len(out),16);self.assertTrue(p['completeSerialBoundaryUnionVerified']);self.assertFalse(p['oldSerialSourceReused'])
    def test_changed_fractional_binding(self):
        v=copy.deepcopy(self.inputs);v[3][10]['span_weight']='0.49'
        with self.assertRaises(ValueError):pr.validate_and_build(*v,source=self.src)
    def test_missing_rank(self):
        v=copy.deepcopy(self.inputs);v[5].pop(15)
        with self.assertRaises(ValueError):pr.validate_and_build(*v,source=self.src)
    def test_wrong_local_rank(self):
        v=copy.deepcopy(self.inputs);v[5][0][0]['rank']='1'
        with self.assertRaises(ValueError):pr.validate_and_build(*v,source=self.src)
    def test_local_wrong_geometry(self):
        v=copy.deepcopy(self.inputs);v[5][0][0]['x_m']=str(float(v[5][0][0]['x_m'])+1e-7)
        with self.assertRaises(ValueError):pr.validate_and_build(*v,source=self.src)
    def test_missing_local_completion(self):
        v=copy.deepcopy(self.inputs);v[6][15].pop()
        with self.assertRaises(ValueError):pr.validate_and_build(*v,source=self.src)
    def test_flipped_local_face(self):
        v=copy.deepcopy(self.inputs);a,b=v[5][0][0],v[5][0][1]
        for key in ('node_id','x_m','y_m','z_m'):a[key],b[key]=b[key],a[key]
        with self.assertRaises(ValueError):pr.validate_and_build(*v,source=self.src)

class LifecycleSourceTests(unittest.TestCase):
    def test_no_fluid_step_in_preparation_drivers(self):
        for name in ('run_prime_refined.py','run_refined_registration.py'):
            text=(g.HERE/name).read_text();self.assertNotIn('dual_time_iterate',text);self.assertNotIn('taskkill',text)
    def test_prime_admission_empty_rejected(self):
        from run_prime_refined import check_admission
        with self.assertRaises(ValueError):check_admission({})
    def test_registration_admission_empty_rejected(self):
        from run_refined_registration import admission
        with self.assertRaises(ValueError):admission({})
    def test_source_imports_do_not_import_sdk(self):
        import sys,current_baffle_builder,triangle_api_adapter,capture_refined_boundary
        self.assertFalse(any(x.startswith('ansys.') for x in sys.modules))
    def test_owner_rank_control(self):
        from run_refined_registration import owner_class,load_runner
        c=owner_class(load_runner())
        with self.assertRaises(ValueError):c({}, {}, 2)
    def test_independent_review_required(self):
        from run_prime_refined import check_independent_review
        with self.assertRaises(ValueError):check_independent_review({})

if __name__=='__main__':unittest.main(verbosity=2)
