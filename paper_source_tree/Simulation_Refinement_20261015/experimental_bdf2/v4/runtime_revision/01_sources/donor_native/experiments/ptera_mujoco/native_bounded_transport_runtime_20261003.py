"""Private ownership adapter for the declared experimental BDF2 v3 solver.

The ten native array allocation expressions and lazy-history read guards are
preserved. The separate two-accepted-step BDF2 point cache lives in the private
Ptera source, not in expanded historical arrays. Retained physical wake rows
are explicitly caller declared and never shortened by storage policy.
Strict source hashes, import-path checks, allocation seams and exact inherited
method identity guards bind this new source. No eager/bounded equivalence or
long-run/native algorithm qualification follows merely from loading it.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import hashlib
import importlib
import json
import numpy as np
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
POLICY = 'three-adjacent-native-states-explicit-bdf2-point-cache-v3'
IO_POLICY = 'lossless-minified-finite-json-exclusive-publish-20261003-1'
WINDOW_STEPS = 3
PINNED = {
    'modern_external_finite_core_prescribed_transport.py': 'f907fa2088f70046449ec13924467201c4fe8a924989bf905b0fb56ba18398dd',
    'modern_external_finite_material_core.py': '05a71cac1b7ca3bd5ad8fb71ef321897d6a1f8dee5f63ef2fc68746d3d66d7b7',
    'modern_external_streaming.py': '2ab07f7a91cdf38d350cfab2e2592c09365d29a8a82283722c337001e9410de6',
    'modern_external_bridge.py': '66f48d91bf85c00acc95c1d9ce9fa3e816ef59a0cdca8a2599410f4003c63ead',
    'modern_external_objective.py': '1fd25c68ab0715f8922148c1bb7dec8d9b496471e6f4121136262dd85b55cfdd',
    'upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py': 'aae76507a325b0b2aee7a3aa1c428e8943c8718e33331dfc200a62db4444ed64',
}
BOUND_NAMES = tuple('_listStack' + corner + 'brvp_GP1_CgP1' for corner in ('Br', 'Fr', 'Fl', 'Bl'))
WAKE_NAMES = ('_list_wake_vortex_strengths', '_list_wake_r_c0s') + tuple(
    'listStack' + corner + 'wrvp_GP1_CgP1' for corner in ('Br', 'Fr', 'Fl', 'Bl'))
ARRAY_NAMES = BOUND_NAMES + WAKE_NAMES
NUMERICAL_METHOD_NAMES = (
    '_apply_body_rate', '_calculate_chordwise_induced_velocity', '_calculate_chordwise_vorticity_densities',
    '_calculate_chordwise_vorticity_differences', '_calculate_current_movement_velocities',
    '_calculate_freestream_wing_influences', '_calculate_induced_velocity', '_calculate_loads',
    '_calculate_loads_joukowski', '_calculate_loads_katz', '_calculate_local_flow_directions',
    '_calculate_spanwise_vorticity_densities', '_calculate_vortex_strengths',
    '_calculate_wake_grid_induced_velocities', '_calculate_wake_induced_velocity',
    '_calculate_wake_wing_influences', '_calculate_wing_wing_influences', '_check_bound_cores',
    '_collapse_geometry', '_collapse_geometry_katz_data', '_convectionOmegasRad_GP1__E',
    '_currentOmegasRad_GP1__E', '_evaluate_step_aerodynamics', '_finalize_loads',
    '_get_steady_problem_at', '_initialize_panel_vortices', '_initialize_panel_vortices_at',
    '_operating_point_at', '_populate_next_airplanes_wake', '_populate_next_airplanes_wake_vortex_points',
    '_populate_next_airplanes_wake_vortices', '_process_panel_loads_hook', '_reinitialize_step_arrays_hook',
    '_update_next_step_hook', 'calculate_solution_velocity', 'initialize_step_geometry', 'run',
    '_bdf2_diagnostic_step', '_bdf2_gamma_difference', '_bdf2_previous_movement_points', '_capture_bdf2_current_points', '_capture_bdf2_native_force_parts', '_record_bdf2_gamma_return', '_record_bdf2_movement_return', 'experimental_native_force_diagnostics', 'experimental_temporal_diagnostics',
)

EQUIVALENCE_DESIGN = {
    'schema': 'native-bounded-history-equivalence-design-1',
    'nativeFrames': 101,
    'nativeDtS': .001,
    'maxWakeRows': 64,
    'inputs': 'Identical first 101 meshes, CGs, phases and timestamps from a closed independently audited hold05 archive.',
    'solvers': 'Fresh frozen and bounded Ptera sessions, same 320-panel topology, ambient, material cores and marker transport.',
    'comparison': 'Every recorded value exactly equal after removing only elapsedWallS and elapsedAeroStepWallS. Include each wing pressure, circulation, all six loads, wake vertices/cores/ages and checks.',
    'sourceVerification': 'Bind source receipt, summary, raw archive and all executable sources before either replay; verify unchanged after both.',
    'memoryChecks': 'Each of ten lazy histories and problem/mesh ownership retain at most three adjacent native steps after repeated wrap and the 64-row wake cap.',
    'notEstablished': ['fresh SHARPy coupling equivalence', 'closed-loop body/control equivalence', '15-second resource admission', 'stable hover'],
    'nextRequiredEvidence': 'Fresh independently audited short closed-loop supported/released case before admitting longer new-family runs.',
}


class HistoricalNativeRead(RuntimeError):
    """A caller attempted to use native state outside the declared live window."""


def _integer(value, label):
    if type(value) is not int:
        raise TypeError(label + ' must be a Python integer; slices and negative aliases are not native steps.')
    return value


class AdjacentNativeHistory:
    """Append-only absolute indexing with at most three retained objects.

    len() is the accepted prefix length, not the number of objects retained.
    Iterating an evicted prefix fails rather than inventing missing history.
    The initial MeshFrame is separately retained by the unchanged session
    closure for its shape/clock checks; no extra initial Ptera problem is kept.
    """

    def __init__(self, initial, horizon):
        if _integer(horizon, 'horizon') < 2:
            raise ValueError('At least two native frames are required.')
        self.horizon = horizon
        self._count = 1
        self._items = {0: initial}
        self.maximum_retained = 1

    def __len__(self):
        return self._count

    def __getitem__(self, step):
        _integer(step, 'native step')
        if step < 0 or step >= self._count:
            raise HistoricalNativeRead('Native geometry step is outside the accepted prefix: ' + str(step))
        if step not in self._items:
            raise HistoricalNativeRead('Native geometry step has been persisted and evicted: ' + str(step))
        return self._items[step]

    def __iter__(self):
        # The frozen upstream constructor checks all currently supplied
        # operating points: exactly the initial problem at construction.
        if self._count != len(self._items):
            raise HistoricalNativeRead('Full native geometry history is not resident; read the closed recording.')
        return (self._items[step] for step in range(self._count))

    def append(self, value):
        if self._count >= self.horizon:
            raise ValueError('Native geometry append exceeds the declared horizon.')
        step = self._count
        # Remove a no-longer-needed prior step before admitting the successor.
        self._items = {i: item for i, item in self._items.items() if i >= step - 2}
        self._items[step] = value
        self._count += 1
        self.maximum_retained = max(self.maximum_retained, len(self._items))

    def diagnostics(self):
        return {'acceptedPrefixFrames': self._count, 'retainedSteps': sorted(self._items),
                'maximumRetainedSteps': self.maximum_retained}


class LazyNativeArrayHistory:
    """Exact ndarray factory with absolute, adjacent-step, fail-closed reads.

    Arrays are allocated with the frozen expression when first needed.  An
    evicted index can never be allocated again as a misleading zero array.
    The numerical operations continue to use ordinary NumPy ndarrays.
    """

    def __init__(self, owner, name, factory):
        self.owner, self.name, self.factory = owner, name, factory
        self._items = {}
        self._last_current = 0
        self._last_allocated = -1
        self.maximum_retained = 0
        self.total_allocations = 0

    def __len__(self):
        return self.owner.num_steps

    def __getitem__(self, step):
        _integer(step, 'native array step')
        current = _integer(self.owner._current_step, 'current native step')
        if current < self._last_current or current > self._last_current + 1:
            raise HistoricalNativeRead(self.name + ': native clock rewound or skipped an interval.')
        if not (0 <= current < self.owner.num_steps):
            raise HistoricalNativeRead(self.name + ': invalid current native clock.')
        if not (max(0, current - 1) <= step <= min(self.owner.num_steps - 1, current + 1)):
            raise HistoricalNativeRead(self.name + ': unexpected historical/future native read ' + str(step))
        self._last_current = current
        self._items = {i: array for i, array in self._items.items() if i >= current - 1}
        if step not in self._items:
            if step != self._last_allocated + 1:
                raise HistoricalNativeRead(self.name + ': missing or evicted native state must not be recreated.')
            self._items[step] = self.factory(step)
            self._last_allocated = step
            self.total_allocations += 1
        self.maximum_retained = max(self.maximum_retained, len(self._items))
        if len(self._items) > WINDOW_STEPS:
            raise RuntimeError('Native history exceeded its declared three-step ownership.')
        return self._items[step]

    def __iter__(self):
        raise HistoricalNativeRead('Full native array history iteration is not supported.')

    def diagnostics(self):
        return {'retainedSteps': sorted(self._items), 'maximumRetainedSteps': self.maximum_retained,
                'totalAllocations': self.total_allocations,
                'retainedArrayBytes': sum(array.nbytes for array in self._items.values())}


def _history(owner, name, factory):
    if not hasattr(owner, '_bounded_native_arrays'):
        owner._bounded_native_arrays = {}
    if name not in ARRAY_NAMES or name in owner._bounded_native_arrays:
        raise RuntimeError('Native allocation inventory differs from the declared ten histories.')
    history = LazyNativeArrayHistory(owner, name, factory)
    owner._bounded_native_arrays[name] = history
    return history


def _mesh_history(session, initial):
    history = AdjacentNativeHistory(initial, session.steps)
    session._bounded_mesh_history = history
    return history


def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def source_paths():
    """Additional adapter closure; callers also retain their full physics closure."""
    return [Path(__file__).resolve(), ROOT / 'tests/test_native_bounded_transport_runtime_20261003.py',
            *(HERE / name for name in PINNED),
            ROOT / 'scripts/run_native_bounded_replay_20261003.py',
            ROOT / 'tests/test_native_bounded_replay_runner_20261003.py',
            ROOT / 'scripts/run_native_maneuver_20261002.py',
            ROOT / 'tests/test_native_maneuver_runner_20261002.py']


def verify_sources():
    for name, expected in PINNED.items():
        if sha(HERE / name) != expected:
            raise ValueError('Frozen native storage seam changed: ' + name)


def _method(source, class_name, method_name):
    tree = ast.parse(source)
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name]
    methods = [node for node in classes[0].body if isinstance(node, ast.FunctionDef) and node.name == method_name] if len(classes) == 1 else []
    if len(methods) != 1:
        raise ValueError('Require one exact native method ' + class_name + '.' + method_name)
    return deepcopy(methods[0])


def transformed_constructor_ast(source=None):
    """Replace only ten eager list comprehensions, leaving all expressions intact."""
    if source is None:
        verify_sources()
        source = (HERE / 'upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py').read_text(encoding='utf-8')
    node = _method(source, 'UnsteadyRingVortexLatticeMethodSolver', '__init__')
    counts = dict.fromkeys(ARRAY_NAMES, 0)
    for statement in ast.walk(node):
        target = (statement.targets[0] if isinstance(statement, ast.Assign) and len(statement.targets) == 1
                  else statement.target if isinstance(statement, ast.AnnAssign) else None)
        if not (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                and target.value.id == 'self' and target.attr in counts
                and isinstance(statement.value, ast.ListComp)):
            continue
        name, original = target.attr, statement.value
        if len(original.generators) != 1 or original.generators[0].ifs or original.generators[0].is_async:
            raise ValueError('Native allocation comprehension changed: ' + name)
        generator = original.generators[0]
        expected = 'range(self.num_steps)' if name in BOUND_NAMES else 'wake_sizes_per_step'
        target_name = '_' if name in BOUND_NAMES else 'n'
        if ast.unparse(generator.iter) != expected or ast.unparse(generator.target) != target_name:
            raise ValueError('Native allocation iteration changed: ' + name)
        expression = deepcopy(original.elt)
        if name in WAKE_NAMES:
            class WakeSize(ast.NodeTransformer):
                def visit_Name(self, item):
                    if item.id == 'n':
                        return ast.copy_location(ast.Subscript(
                            value=ast.Attribute(value=ast.Name(id='self', ctx=ast.Load()), attr='list_num_wake_vortices', ctx=ast.Load()),
                            slice=ast.Name(id='native_step', ctx=ast.Load()), ctx=ast.Load()), item)
                    return item
            expression = WakeSize().visit(expression)
        factory = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg='native_step')],
                            kwonlyargs=[], kw_defaults=[], defaults=[]), body=expression)
        statement.value = ast.copy_location(ast.Call(func=ast.Name(id='_bounded_native_history', ctx=ast.Load()),
            args=[ast.Name(id='self', ctx=ast.Load()), ast.Constant(name), factory], keywords=[]), original)
        counts[name] += 1
    if any(count != 1 for count in counts.values()):
        raise ValueError('Require exactly one allocation for each of ten native histories: ' + repr(counts))
    return ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))


def transformed_session_ast(source=None):
    """Two ownership substitutions; unchanged native recording/advance callback."""
    if source is None:
        verify_sources()
        source = (HERE / 'modern_external_finite_core_prescribed_transport.py').read_text(encoding='utf-8')
    node = _method(source, 'ModernExternalPteraFiniteCorePrescribedTransportSession', 'run')
    problem_count = frames_count = 0
    for statement in ast.walk(node):
        if isinstance(statement, ast.Call) and ast.unparse(statement.func) == 'finite.original._ExternalProblem':
            statement.func = ast.Name(id='_BoundedExternalProblem', ctx=ast.Load())
            problem_count += 1
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and ast.unparse(statement.targets[0]) == '(frames, snapshots)'):
            if ast.unparse(statement.value) != '([initial], [])':
                raise ValueError('Native mesh/snapshot initialization changed.')
            statement.value.elts[0] = ast.parse('_bounded_mesh_history(self, initial)', mode='eval').body
            frames_count += 1
    if (problem_count, frames_count) != (1, 1):
        raise ValueError('Require exact native problem/mesh ownership seams.')
    return ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))


def load_adapter():
    """Return a new private native adapter; no solver is instantiated or run.

    The MRO diamond inserts only the lazy constructor ahead of the upstream
    base.  Frozen super() methods retain their original classes and globals.
    In particular no global NumPy allocation or frozen module is monkeypatched.
    """
    verify_sources()
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    retained = importlib.import_module('modern_external_finite_core_prescribed_transport')
    if Path(retained.__file__).resolve() != (HERE / 'modern_external_finite_core_prescribed_transport.py').resolve():
        raise RuntimeError('Native adapter resolved outside the pinned source directory.')
    upstream = importlib.import_module('pterasoftware.unsteady_ring_vortex_lattice_method')
    if Path(upstream.__file__).resolve() != (HERE / 'upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py').resolve():
        raise RuntimeError('Native upstream constructor globals resolved outside the pinned source directory.')
    for name in PINNED:
        if '/' not in name:
            module = sys.modules.get(Path(name).stem)
            if module is None or Path(module.__file__).resolve() != (HERE / name).resolve():
                raise RuntimeError('Native dependency resolved outside its pinned source: ' + name)
    original = retained.finite.original
    constructor_globals = {**vars(upstream), '_bounded_native_history': _history}
    exec(compile(transformed_constructor_ast(), str(HERE / 'upstream/pterasoftware/unsteady_ring_vortex_lattice_method.py'), 'exec'), constructor_globals)

    class LazyNativeBase(upstream.UnsteadyRingVortexLatticeMethodSolver):
        __init__ = constructor_globals['__init__']

    class BoundedNativeSolver(retained._FiniteCorePrescribedTransportSolver, LazyNativeBase):
        def _initialize_step_vortices(self, step):
            _integer(step, 'native initialization step')
            if not max(0, self._current_step - 1) <= step <= min(self.num_steps - 1, self._current_step + 1):
                raise HistoricalNativeRead('Unexpected historical vortex initialization.')
            self.initialized_steps.intersection_update(range(max(0, self._current_step - 1), self._current_step + 2))
            return super()._initialize_step_vortices(step)

        def storage_diagnostics(self):
            return {'policy': POLICY, 'currentNativeStep': self._current_step,
                    'physicalWakeRowsUnchanged': self._max_wake_rows,
                    'problemHistory': self.unsteady_problem.items.diagnostics(),
                    'initializedNativeSteps': sorted(self.initialized_steps),
                    'arrayHistories': {name: item.diagnostics() for name, item in self._bounded_native_arrays.items()},
                    'nativeEquivalenceEstablished': False}

    class BoundedExternalProblem(original._ExternalProblem):
        def __init__(self, initial, dt, steps, max_wake_rows):
            super().__init__(initial, dt, steps, max_wake_rows)
            self.items = AdjacentNativeHistory(initial, steps)

    session_globals = {**vars(retained), '_BoundedExternalProblem': BoundedExternalProblem,
                       '_bounded_mesh_history': _mesh_history,
                       '_FiniteCorePrescribedTransportSolver': BoundedNativeSolver}
    exec(compile(transformed_session_ast(), str(HERE / 'modern_external_finite_core_prescribed_transport.py'), 'exec'), session_globals)

    class BoundedTransportSession(retained.ModernExternalPteraFiniteCorePrescribedTransportSession):
        run = session_globals['run']

        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            if self.retain_snapshots:
                raise ValueError('Bounded native storage requires streamed snapshots, not snapshot-list retention.')
            if not np.isfinite(self.dt) or self.dt <= 0 or type(self.wake_limit) is not int or self.wake_limit < 1:
                raise ValueError('BDF2 resolution family requires positive finite dt and explicit positive integer retained wake rows.')

        def storage_diagnostics(self):
            if self.solver is None:
                raise RuntimeError('No native session has been initialized.')
            return {**self.solver.storage_diagnostics(),
                    'meshHistory': self._bounded_mesh_history.diagnostics(),
                    'initialMeshRetainedForUnchangedClockAndTopologyChecks': True}

    # Every inherited Python method other than the constructor and bounded
    # initialized-step set wrapper must still be the same frozen object.
    method_identity = {}
    for cls in retained._FiniteCorePrescribedTransportSolver.__mro__:
        for name, method in vars(cls).items():
            if callable(method) and hasattr(method, '__code__') and name not in ('__init__', '_initialize_step_vortices'):
                method_identity[name] = (getattr(BoundedNativeSolver, name)
                                         is getattr(retained._FiniteCorePrescribedTransportSolver, name))
    if set(method_identity) != set(NUMERICAL_METHOD_NAMES) or not all(method_identity.values()):
        raise RuntimeError('A native numerical method was replaced by the storage adapter.')

    def provenance():
        result = retained.provenance()
        result.update(nativeStoragePolicy=POLICY,
            storageAdapterSha256=sha(__file__),
            physicalWakeRowsUnchanged='explicit caller retained-row count; storage does not change it', nativeHistorySlots=WINDOW_STEPS,
            historicalArrayAllocationLazy=True, nativeGeometryHistoryBounded=True,
            nativeSmallPerHorizonProgressMetadataRetained=True,
            nativeEquivalenceEstablished=False, longRunResourceAdmission=False,
            temporalAlgorithmBranch='experimental-causal-bdf2-local-aero-derivatives-runtime-v3',
            unchangedFrozenFirstOrderDerivatives=False,
            storageScope='Ownership/allocation relative to declared BDF2 v3 source; explicit two-state point cache; fresh eager/bounded equivalence required.')
        return result

    return SimpleNamespace(ModernExternalPteraStreamingSession=BoundedTransportSession,
        MeshFrame=original.MeshFrame, provenance=provenance, storage_policy=POLICY,
        BoundedNativeSolver=BoundedNativeSolver, BoundedExternalProblem=BoundedExternalProblem,
        numerical_method_identity=method_identity,
        source_seam_counts={'eagerArrayHistoriesChanged': 10, 'sessionOwnershipExpressionsChanged': 2,
                            'initializedStepSetPruned': True})


def snapshot_digest(snapshot):
    """Canonical exact values, including signed zero; exclude only two wall clocks."""
    value = {key: item for key, item in snapshot.items()
             if key not in ('elapsedWallS', 'elapsedAeroStepWallS')}
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'), allow_nan=False)
    digest = hashlib.sha256()
    for piece in encoder.iterencode(value):
        digest.update(piece.encode('utf-8'))
    return digest.hexdigest()


def _binding(path):
    path = Path(path).resolve()
    return {'path': path.as_posix(), 'sha256': sha(path), 'bytes': path.stat().st_size}


def prepare_equivalence_spec(summary_path, receipt_path):
    """Read-only preparation from one closed, completed, independently audited case.

    This checks the small source closure and streams hashes of the recordings.
    It neither starts Ptera nor writes a plan.  The caller owns the global
    native-engine lease and must arrange the serialized execution slot.
    """
    verify_sources()
    summary_path, receipt_path = Path(summary_path).resolve(), Path(receipt_path).resolve()
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    if receipt.get('independentAuditPassed') is not True or receipt.get('requestedPrefixCompleted') is not True:
        raise ValueError('Replay inputs require a completed independently audited closed recording.')
    if receipt.get('summarySha256') != sha(summary_path):
        raise ValueError('Closed native summary differs from its independent receipt.')
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    cfg = summary['configuration']
    if summary.get('requestedPrefixCompleted') is not True or summary.get('completedNativeFrames', 0) < 101:
        raise ValueError('Closed native prefix must include all 101 replay frames.')
    archive = summary_path.parent / summary['rawArchive']['path']
    if archive.resolve().parent != summary_path.parent:
        raise ValueError('Raw native replay archive must be inside the closed recording directory.')
    if sha(archive) != receipt.get('rawArchiveSha256') or receipt['rawArchiveSha256'] != summary['rawArchive']['sha256']:
        raise ValueError('Closed raw native archive differs from its independent receipt.')
    expected = {'nativeDtS': .001, 'spanPanels': 20, 'chordPanels': 8, 'maxWakeRows': 64,
                'physicalAmbientWorldMps': [0., 0., 0.], 'prescribedMarkerVelocityWorldMps': [0., 0., -2.]}
    if any(cfg.get(key) != value for key, value in expected.items()):
        raise ValueError('Equivalence source differs from the unchanged native fixture/clock/transport.')
    # The closed case contains the full native solver/helper dependency list.
    # Reverify it directly, without recursively preparing any previous plan.
    physical_sources = []
    for binding in cfg['sourceBindings']:
        path = (ROOT / binding['path']).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != binding['sha256']:
            raise ValueError('Closed native source changed before storage comparison: ' + binding['path'])
        physical_sources.append(path)
    sources = list(dict.fromkeys([*physical_sources, *source_paths()]))
    return {'schema': 'native-bounded-history-replay-plan-1', 'design': deepcopy(EQUIVALENCE_DESIGN),
        'sourceSummary': _binding(summary_path), 'sourceReceipt': _binding(receipt_path),
        'sourceArchive': _binding(archive), 'sourceBindings': [_binding(path) for path in sources],
        'sessionArguments': {'reference_chord_m': cfg['coreReferenceChordM'],
            'wake_marker_velocity_world_mps': cfg['prescribedMarkerVelocityWorldMps'],
            'dt_s': .001, 'num_steps': 101, 'max_wake_rows': 64,
            'ambient_world_mps': [0., 0., 0.], 'prescribed_wake': False,
            'retain_snapshots': False, 'diagnostics_stride': 20, 'wake_output_stride': 1},
        'freshStructuralSolverRun': False, 'freshBodyIntegrationRun': False,
        'longRunAdmittedByThisPlan': False}


def _verify_bindings(spec):
    for binding in [spec['sourceSummary'], spec['sourceReceipt'], spec['sourceArchive'], *spec['sourceBindings']]:
        path = Path(binding['path'])
        if path.stat().st_size != binding['bytes'] or sha(path) != binding['sha256']:
            raise ValueError('Storage replay source drift: ' + binding['path'])


def run_replay_equivalence(spec, output_path, *, lease_job_id):
    """Explicit native probe entry point; never called by normal adapter loading.

    The parent serial worker must own the native-engine slot.  Both sessions
    replay the same closed physical meshes; no SHARPy/body engine runs here.
    A fresh short closed-loop case is still required after this probe passes.
    """
    import gc
    import gzip
    import numpy as np
    from scripts import run_native_bounded_replay_20261003 as replay_worker
    if Path(sys.executable).resolve() != (HERE / '.venv/Scripts/python.exe').resolve():
        raise RuntimeError('The equivalence probe requires the pinned native Python.')
    if spec.get('schema') != 'native-bounded-history-replay-plan-1' or spec.get('design') != EQUIVALENCE_DESIGN:
        raise ValueError('Require the exact predeclared 101-frame storage comparison.')
    dispatch_evidence = replay_worker.validate_probe_authorization(spec, output_path, lease_job_id)
    # Reconstruct all preparation fields independently, including constructor
    # arguments, rather than trusting a caller-edited numeric fixture.
    expected = prepare_equivalence_spec(spec['sourceSummary']['path'], spec['sourceReceipt']['path'])
    if spec != expected:
        raise ValueError('The storage comparison plan differs from its closed source or current source closure.')
    target = Path(output_path).resolve()
    if target.exists():
        raise FileExistsError('Do not overwrite a prior native equivalence result.')
    target.parent.mkdir(parents=True, exist_ok=True)
    adapter = load_adapter()
    retained = importlib.import_module('modern_external_finite_core_prescribed_transport')
    inputs = []
    with gzip.open(spec['sourceArchive']['path'], 'rt', encoding='utf-8') as stream:
        for step in range(101):
            frame = json.loads(next(stream))
            if frame['step'] != step or abs(frame['timestampS'] - step * .001) > 1e-12:
                raise ValueError('Closed native mesh replay input clock is not consecutive.')
            inputs.append(adapter.MeshFrame(frame['timestampS'], frame['unwrappedPhaseRad'],
                np.asarray(frame['meshesWorldM']['left']), np.asarray(frame['meshesWorldM']['right']), frame['cgWorldM']))
    del frame
    hashes, elapsed, bounded_storage = {}, {}, None
    for label, factory in [('frozen', retained.ModernExternalPteraStreamingSession),
                           ('bounded', adapter.ModernExternalPteraStreamingSession)]:
        session = factory(**spec['sessionArguments'])
        recorded = []
        started = time.perf_counter()
        def record(snapshot):
            step = snapshot['step']
            if step != len(recorded) or step >= 101:
                raise ValueError('Native replay callback prefix is not consecutive.')
            digest = snapshot_digest(snapshot)
            if label == 'bounded' and digest != hashes['frozen'][step]:
                raise ValueError('Exact native snapshot differs at step ' + str(step))
            recorded.append(digest)
        result = session.run(inputs[0], lambda snapshot: inputs[snapshot['step'] + 1], record)
        if result != [] or len(recorded) != 101:
            raise ValueError('The complete streamed native comparison was not recorded.')
        hashes[label] = recorded
        elapsed[label] = time.perf_counter() - started
        if label == 'bounded':
            bounded_storage = session.storage_diagnostics()
            groups = [bounded_storage['problemHistory'], bounded_storage['meshHistory'],
                      *bounded_storage['arrayHistories'].values()]
            if (len(bounded_storage['arrayHistories']) != 10 or
                    any(group['maximumRetainedSteps'] > 3 for group in groups) or
                    len(bounded_storage['initializedNativeSteps']) > 3):
                raise RuntimeError('Native replay exceeded its three-step storage contract.')
        del session
        gc.collect()
    _verify_bindings(spec)
    proof = {'schema': 'native-bounded-history-replay-equivalence-1', 'storagePolicy': POLICY,
        'plan': spec, 'nativeFramesCompared': 101, 'nativeEndS': .1,
        'exactNativeSnapshotDigestsEqual': hashes['frozen'] == hashes['bounded'],
        'frameDigests': hashes['bounded'], 'elapsedWallS': elapsed,
        'numericalMethodIdentityChecks': adapter.numerical_method_identity,
        'sourceSeamCounts': adapter.source_seam_counts, 'sourceBindingsReverifiedAfterRuns': True,
        'nativeDispatchEvidence': dispatch_evidence,
        'boundedStorage': bounded_storage,
        'onlyExcludedSnapshotFields': ['elapsedWallS', 'elapsedAeroStepWallS'],
        'allPressureCirculationWakeAndSixSignedLoadsCompared': True,
        'physicalWakeRowsUnchanged': 64, 'nativeStorageEquivalencePassed': True,
        'freshStructuralSolverRun': False, 'freshBodyIntegrationRun': False,
        'freshClosedLoopEquivalenceEstablished': False, 'longRunResourceAdmission': False,
        'flightQualified': False, 'stableHoverClaim': False}
    write_json_minified_atomic(target, proof)
    return proof


def write_json_minified_atomic(path, value, *, exclusive=True):
    """Lossless finite JSON, streamed; works on Windows exFAT without hard links.

    This is an explicit new-format policy, never a rewrite of earlier files.
    Native Windows rename fails if the destination exists, including races.
    """
    if type(exclusive) is not bool:
        raise ValueError('exclusive must be Boolean.')
    destination = Path(path)
    descriptor, name = tempfile.mkstemp(dir=destination.parent, prefix='.' + destination.name + '.', suffix='.tmp')
    temporary = Path(name)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(value, stream, allow_nan=False, separators=(',', ':'))
            stream.flush()
            os.fsync(stream.fileno())
        if not exclusive:
            os.replace(temporary, destination)
        elif os.name == 'nt':
            os.rename(temporary, destination)
        else:
            os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
