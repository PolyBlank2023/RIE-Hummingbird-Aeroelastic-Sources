"""Narrow, additive effective-stiffness experiment; imports never launch engines."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
NAN = Path('D:/A_paper_revision_RIE/Nan_Five_Families_20261021T144241Z_1ec5d5')
ORIGINAL = NAN / 'sources/native'
EXPANSION = Path('D:/A_paper_revision_RIE/Nan_Parallel_Expansion_20261022')
FINAL = Path('D:/A_paper_revision_RIE/Nan_Postprocess_20261022/handover_validator_20261022/outputs/v_20261024T020322Z_e2945d72/validation_manifest.json')
FINAL_SHA = 'aa5fd9329773feafb115d4b2235ee4f630cd8b745c5bddd8ca650d90d7905f45'
NATIVE_PYTHON = Path('D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe')
BASE_NAME = 'nan_w46_beta18_f20'
FACTORS = {'nominal': 1., 'half': .5, 'double': 2.}
BUDGET = {'physicalGiB': 9.650504112243652, 'commitGiB': 9.435345649719238, 'diskGiB': 6.}
COPIED_SHA = 'c33372d9a32711fd8fa71bac1a2f643df03b467b2ffadf490f90b71a1de2ed63'


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


wc = module(EXPANSION / 'workers/worker_common.py', 'stiffness_original_process_helpers')
read, binding, verify_bindings = wc.read, wc.binding, wc.verify_bindings
write_new, write_atomic, utc = wc.write_new, wc.write_atomic, wc.utc
process_identity, require_live_identity = wc.process_identity, wc.require_live_identity


def support():
    sys.path.insert(0, str(ORIGINAL))
    import family_support
    if Path(family_support.__file__).resolve() != (ORIGINAL / 'family_support.py').resolve():
        raise ValueError('Original support import escaped its exact source path')
    return family_support


def operations():
    return module(EXPANSION / 'coordinator/parallel_study.py', 'stiffness_original_admission')


def baseline_reference(*, verify_small=True):
    if binding(FINAL)['sha256'] != FINAL_SHA:
        raise ValueError('The independently admitted full-recording manifest changed')
    manifest = read(FINAL)
    if not (manifest.get('paperDatasetAdmitted') is True and manifest.get('fullRecordingSetQualified') is True
            and manifest.get('validationErrors') == []):
        raise ValueError('The prior full nominal recording was not admitted')
    item = manifest['qualifiedCaseEvidence'][BASE_NAME]
    if item.get('recording_qualified') is not True or item.get('native_case') != BASE_NAME:
        raise ValueError('The exact prior nominal design is not qualified')
    path = Path(item['output']).resolve()
    if not path.is_relative_to((NAN / 'runs').resolve()):
        raise ValueError('The nominal reference escaped its actual source study')
    if verify_small:
        values = {key: value for key, value in item['output_bindings'].items()
                  if not key.endswith('.gz')}
        values.update({entry['path']: entry for entry in
                       (item['worker_result_binding'], item['actual_parent_exit_binding'])})
        verify_bindings(values)
        parent = read(path / 'actual_retained_child_exit.json')
        worker = read(path / 'worker_result.json')
        own = read(path / 'worker_ownership.json')
        metrics = read(path / 'metrics.json')
        if not (parent.get('actualRetainedPopenWaitReturned') is True and parent.get('actualExitCode') == 0
                and worker.get('actualDriverExitCode') == 0 and worker.get('status') == 'completed'
                and own.get('nativeClosed') is True and own.get('actualDockerClientExitCode') == 0
                and own.get('ownedContainerFinalCheck', {}).get('confirmedAbsent') is True
                and metrics.get('acceptedPhysicalIntervals') == 1920
                and metrics.get('acceptedRecordedFrames') == 1921
                and metrics.get('acceptedRecordedNativeQuarterRows') == 7681):
            raise ValueError('Actual prior full nominal completion/exit/closure is missing')
    # Prior strict fresh raw hashing is referenced explicitly; no repeated full
    # archive hashing is needed to compare the first33 closed reference frames.
    raw_path = path / 'raw_outputs/accepted_frames.jsonl.gz'
    raw_binding = item['output_bindings'][str(raw_path)]
    if raw_path.stat().st_size != raw_binding['bytes']:
        raise ValueError('The admitted reference raw size changed')
    return {'path': str(path), 'nativeCase': BASE_NAME, 'referencedOnly': True,
            'finalValidationManifest': {'path': str(FINAL), **binding(FINAL)},
            'priorStrictFreshRawHash': raw_binding,
            'newFullNominalRecordingProduced': False,
            'qualification': item}


def original_row():
    rows = read(NAN / 'study.json')['caseMatrix']
    found = [row for row in rows if row['name'] == BASE_NAME]
    if len(found) != 1:
        raise ValueError('Exact nominal design is absent or duplicated')
    return found[0]


def source_bindings():
    values = support().source_bindings()
    for path in [*ROOT.glob('*.py'), *ROOT.glob('*.md'), *ROOT.glob('*.json'),
                 *ROOT.glob('tests/*.py'), ROOT / 'sources/native/copied_backend.py', FINAL,
                 EXPANSION / 'coordinator/parallel_study.py',
                 EXPANSION / 'workers/worker_common.py',
                 EXPANSION / 'evidence/PARALLEL_SOURCE_READY.json']:
        if path.name == 'SOURCE_READY.json':
            continue  # readiness binds sources, never recursively itself
        values[str(path.resolve())] = binding(path)
    copied = ROOT / 'sources/native/copied_backend.py'
    if binding(copied)['sha256'] != COPIED_SHA or copied.read_bytes() != (ORIGINAL / 'coupled_backend_families.py').read_bytes():
        raise ValueError('The copied numerical backend is not byte-identical')
    return values


def verify_ready():
    ready_path = ROOT / 'SOURCE_READY.json'
    ready = read(ready_path)
    if not (ready.get('sourceChecksPassed') is True and ready.get('nativeExecuted') is False
            and ready.get('schema') == 'effective-stiffness-source-readiness-v1'):
        raise ValueError('Source-only readiness is missing')
    verify_bindings(ready['sourceBindings'])
    current = source_bindings()
    if ready['sourceBindings'] != current:
        raise ValueError('Readiness omits or changes a declared source binding')
    return ready


def parameter_class(factor):
    """Only the explicit uniform effective stiffness scalar may differ."""
    if isinstance(factor, bool) or factor not in FACTORS.values():
        raise ValueError('Only the predeclared .5/1/2 effective stiffness factors are admitted')
    sys.path.insert(0, str(ORIGINAL))
    import family_configuration as original
    nominal_value = read(original.BASE_CONFIG)['stiffness_scale']

    class ParameterConfig(original.FamilyConfig):
        @classmethod
        def from_dict(cls, values):
            # The unchanged original boundary rejects every unrelated change.
            nominal = original.FamilyConfig.from_dict(values)
            from dataclasses import asdict
            payload = asdict(nominal)
            payload['stiffness_scale'] = nominal_value * factor
            value = cls(**payload)
            value.resolved()
            return value

        def resolved(self):
            from dataclasses import replace
            if self.stiffness_scale != nominal_value * factor:
                raise ValueError('The effective stiffness differs from its exact declaration')
            reference = original.FamilyConfig.resolved(replace(self, stiffness_scale=nominal_value))
            actual = original.FrozenWingConfig.resolved(replace(self, case_dat=str(original.BASE_PATH)))
            actual['case_dat'] = reference['case_dat']
            changed = {key for key in actual if actual[key] != reference[key]}
            expected = set() if factor == 1. else {'stiffness_scale'}
            if changed != expected:
                raise ValueError('A non-stiffness physical or numerical input changed')
            return actual

    return ParameterConfig


def load_backend(factor, sealed_sources):
    """The copied function bodies are unchanged; only four boundary bindings vary."""
    sys.path.insert(0, str(ORIGINAL))
    backend = module(ROOT / 'sources/native/copied_backend.py', 'stiffness_copied_backend')
    backend.FixedWingConfig = parameter_class(factor)
    backend.HERE = ROOT / 'sources/native'  # retains original runs containment test
    backend.source_bindings = lambda policy_path: dict(sealed_sources)
    return backend


def check_grant(owner_path, token, label, output, phase, live_check=require_live_identity):
    owner = read(owner_path)
    if owner.get('schema') != 'effective-stiffness-campaign-owner-v1' or owner.get('status') != 'running':
        raise ValueError('An actual running parent owner is required')
    live_check(owner['coordinatorIdentity'])
    grant = owner.get('grants', {}).get(token)
    if not (grant and grant.get('workerToken') == token and grant.get('campaignToken') == owner['campaignToken']
            and grant.get('label') == label and grant.get('phase') == phase
            and Path(grant.get('output', '')).resolve() == Path(output).resolve()
            and grant.get('status') in ('reserved', 'running')):
        raise ValueError('This exact one-use worker grant is missing')
    path = Path(output).resolve()
    if not path.is_relative_to((ROOT / 'runs').resolve()) or path.exists():
        raise ValueError('Only a fresh owned experiment output is admitted')
    if label not in FACTORS or (phase == 'full' and label == 'nominal'):
        raise ValueError('The completed full nominal must only be referenced')
    if owner.get('sourceBindings') != verify_ready()['sourceBindings']:
        raise ValueError('The parent source envelope differs from the sealed packet')
    verify_bindings(owner['sourceBindings'])
    for lock in support().LOCKS:
        observed = read(lock)
        if observed.get('identity') != owner['campaignToken'] or observed.get('pid') != owner['coordinatorIdentity']['pid']:
            raise ValueError('Original global Native lease is not held by this exact parent')
    return owner, grant
