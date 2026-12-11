"""Manufactured host/configuration checks; never execute native aerodynamic/structural kernels."""
from copy import deepcopy
import gzip
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import common

sys.dont_write_bytecode=True

def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);value=importlib.util.module_from_spec(spec)
    sys.modules[name]=value;spec.loader.exec_module(value);return value

aero=module('aero640_contract',common.ROOT/'aero_component/run_aero_component.py')
replay=module('replay640_contract',common.ROOT/'structure_component/run_replay.py')

class Mesh:
    def __init__(self,t,p,left,right,cg_world_m):
        self.timestamp_s,self.phase_rad=t,p
        self.left_world_m,self.right_world_m=np.asarray(left),np.asarray(right)
        self.cg_world_m=cg_world_m


class ComponentContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config,cls.resolved=aero.resolved_configuration()
        geometry,cls.reference,cls.meta,endpoint,drive=aero.make_geometry(cls.config,cls.resolved,SimpleNamespace(MeshFrame=Mesh))
        cls.geometry,cls.endpoint,cls.drive=staticmethod(geometry),staticmethod(endpoint),staticmethod(drive)

    def endpoint_at(self,n,sign=1):
        value=self.geometry(n)
        wings={}
        for side in ('left','right'):
            mesh=getattr(value,side+'_world_m')
            centre=mesh[[0,1,1,0],[0,0,1,1]].mean(axis=0)
            force=np.asarray([.2,-.1,.3])*sign
            moment=np.cross(centre-np.asarray(value.cg_world_m),force)
            wings[side]=dict(panels=[dict(spanIndex=0,chordIndex=0,forceWorldN=force.tolist(),momentAboutCgWorldNm=moment.tolist())],forceWorldN=force.tolist(),momentAboutCgWorldNm=moment.tolist())
        return self.endpoint(dict(step=n,timestampS=value.timestamp_s,unwrappedPhaseRad=value.phase_rad,wings=wings,
            meshesWorldM={s:getattr(value,s+'_world_m') for s in ('left','right')}))

    def test_exact_current640_configuration_except_declared_feedback_suppression(self):
        actual=common.load(common.EXPECTED_FAMILY/'n640_bdb7f0300b034c00/resolved_config.json')
        differences={k:(actual.get(k),self.resolved.get(k)) for k in set(actual)|set(self.resolved) if actual.get(k)!=self.resolved.get(k)}
        self.assertEqual(set(differences),{'geometry_branch'})
        self.assertEqual(actual['geometry_branch'],'live_effective_beam_z')
        self.assertEqual(self.resolved['geometry_branch'],'prescribed_rigid_comparison')
        self.assertEqual((self.resolved['num_intervals'],self.resolved['num_frames'],self.resolved['max_wake_rows']),(7680,7681,1280))
        self.assertEqual(self.meta['initializeRequest']['left']['numSteps'],30720)
        self.assertEqual((self.meta['aeroSampleRateHz'],self.meta['aeroNyquistHz']),(16000,8000))

    def test_endpoint_ramp_preserves_signed_initial_Q0_and_consecutive_endpoints(self):
        a,b=self.endpoint_at(0),self.endpoint_at(1,-1)
        interval=self.drive(a,b)
        replay.validate_interval(interval,0,self.resolved['resolved_native_dt_s'],a['generalizedLoadsA'])
        self.assertGreater(np.max(np.abs(a['generalizedLoadsA']['left'])),0)
        self.assertEqual(interval['structuralSubsteps'][-1]['request']['left']['loadsA'],b['generalizedLoadsA']['left'])
        np.testing.assert_array_equal(np.asarray(interval['structuralSubsteps'][1]['request']['right']['loadsA']),
            .5*np.asarray(a['generalizedLoadsA']['right'])+.5*np.asarray(b['generalizedLoadsA']['right']))
        with self.assertRaises(ValueError):self.drive(a,self.endpoint_at(2))

    def test_malformed_held_load_clock_or_initial_endpoint_is_rejected(self):
        a,b=self.endpoint_at(9),self.endpoint_at(10,-1);value=self.drive(a,b)
        bad=deepcopy(value);bad['structuralSubsteps'][0]['request']['left']['loadsA']=b['generalizedLoadsA']['left']
        with self.assertRaises(ValueError):replay.validate_interval(bad,9,.0000625,a['generalizedLoadsA'])
        bad=deepcopy(value);bad['structuralSubsteps'][0]['timestampS']+=1e-12
        with self.assertRaises(ValueError):replay.validate_interval(bad,9,.0000625)
        with self.assertRaises(ValueError):replay.validate_interval(value,9,.0000625,b['generalizedLoadsA'])

    def test_actual_V3_interval_requests_match_generated_drive_exactly(self):
        frozen=module('matched_v3_interval640',common.MATCHED_INTERVAL)
        values=common.load(aero.CASE);values.update(steps_per_cycle=640,cycle_count=12,geometry_branch='live_effective_beam_z')
        interface=frozen.FixedRigInterface(values)
        interface.frame_at=lambda t,s:SimpleNamespace(timestamp_s=t)
        for index in (0,9,639,640,7679):
            start,end=self.endpoint_at(index),self.endpoint_at(index+1,-1)
            prepared=self.drive(start,end);reference=np.asarray(self.meta['referenceNodesAM'])
            class Session:
                failed=False
                def __init__(self):
                    self.states={s:dict(step=4*index,timestampS=(4*index)*(.0000625/4),nodesAM=reference.tolist(),referenceNodesAM=reference.tolist()) for s in ('left','right')}
                    self.saved=None
                def request(self,payload):
                    command=payload['command']
                    if command=='checkpoint':self.saved=deepcopy(self.states)
                    elif command=='restore':self.states=deepcopy(self.saved)
                    elif command=='advance':
                        for s in ('left','right'):
                            self.states[s]['step']+=1;self.states[s]['timestampS']=self.states[s]['step']*(.0000625/4)
                            self.states[s]['structuralGuard']=dict(nativeStepReturned=True,finiteArraysPassed=True,nativeFailureMarkerObserved=False)
                    return deepcopy(self.states)
            session=Session()
            interval=frozen.FixedStructuralInterval(interface,session,start['timestampS'],session.states,
                {s:np.asarray(start['generalizedLoadsA'][s]) for s in ('left','right')})
            trial=interval.trial({s:np.asarray(end['generalizedLoadsA'][s]) for s in ('left','right')})
            for ours,actual in zip(prepared['structuralSubsteps'],trial['structuralSubsteps']):
                self.assertEqual(ours['timestampS'],actual['timestampS'])
                self.assertEqual(ours['loadFraction'],actual['loadFraction'])
                self.assertEqual(ours['request'],actual['request'])
        self.assertEqual(self.meta['initializeRequest'],interface.initialize_request(7680))

    def test_worker_and_guard_sources_are_exact_copies(self):
        for name in ('guard_utils.py','guarded_session.py','guarded_worker.py'):
            self.assertEqual(common.sha(common.ROOT/'structure_component'/name),common.sha(common.ROOT.parent/'v1/structure_component'/name))

    def test_operational_budgets_are_finite_positive_only(self):
        for value in (0,-1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):common.wall_budget(value)
        self.assertEqual(common.wall_budget(10800),10800)
        self.assertEqual(self.config.wall_budget_s,3600)

    def test_actual_closed_family_prerequisite_is_closed_not_a_prefix(self):
        actual=common.closed_family_prerequisite(common.EXPECTED_FAMILY)
        self.assertEqual(actual['actualDriverExitCode'],0)
        self.assertTrue(actual['highFrequencyConcernRemains'])
        with self.assertRaises(ValueError):common.closed_family_prerequisite(common.ROOT.parent/'v1')

    def test_prerequisite_rejects_missing_actual_exit_or_worker_closure(self):
        original_load=common.load
        def manufacture_terminal_failure(path):
            value=original_load(path)
            if Path(path).name=='actual_retained_tool_terminal.json':value['exit_code']=1
            return value
        with patch.object(common,'load',side_effect=manufacture_terminal_failure):
            with self.assertRaisesRegex(ValueError,'actualexit0'):common.closed_family_prerequisite(common.EXPECTED_FAMILY)
        def manufacture_live_worker(path):
            value=original_load(path)
            if Path(path).name=='run_manifest.json':value['workerOwnership']['nativeClosed']=False
            return value
        with patch.object(common,'load',side_effect=manufacture_live_worker):
            with self.assertRaisesRegex(ValueError,'closure'):common.closed_family_prerequisite(common.EXPECTED_FAMILY)

    def test_deep_generated_windows_paths_and_real_gzip_creation(self):
        paths=common.fresh_layout('a'*32,'b'*32,'c'*32)
        all_paths=common.generated_paths(paths['aero'])+common.generated_paths(paths['structure'])
        self.assertLessEqual(max(map(lambda p:len(str(p.resolve())),all_paths)),240)
        with tempfile.TemporaryDirectory(prefix='path_test_',dir=common.ROOT) as directory:
            deepest=Path(directory)/('s_'+'a'*16)/('q_'+'b'*16)/'native_diagnostics'/'initialization_native_fd_capture.log'
            self.assertLessEqual(len(str(deepest.resolve())),240)
            deepest.parent.mkdir(parents=True);deepest.write_text('manufactured filesystem check only')
            archive=deepest.parent/'native_structure_states.jsonl.gz'
            with gzip.open(archive,'wt',encoding='utf-8') as stream:stream.write('{"nativeLaunched":false}\n')
            with gzip.open(archive,'rt',encoding='utf-8') as stream:self.assertFalse(json.loads(stream.read())['nativeLaunched'])


if __name__=='__main__':unittest.main()
