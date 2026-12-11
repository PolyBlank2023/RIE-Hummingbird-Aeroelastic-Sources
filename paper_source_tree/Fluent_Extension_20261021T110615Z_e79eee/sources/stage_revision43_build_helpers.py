"""Stage document-build sources only after the gated Rev43 target exists.

This helper performs no compilation, PDF creation, solver import or solver
launch. Its later execution requires the actual released nine-case assessment,
publication manifest and PREPARATION_Rev43.json bindings. The document builder
retains the Rev42 actual-AUX loop, normal compiler-exit checks, figure guard and
sequential Windows memory guard without changing their implementations.
"""
from pathlib import Path
from datetime import datetime, timezone
import ast
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('D:/A_paper_revision_RIE/Rev42_FIGURE_CLARITY_20261021T014505Z_a86d3e')
OUTPUTS = {
    'CAS': 'Manuscript_Rev43_Fluent_Nine_Case_CAS.pdf',
    'INTERACT': 'Manuscript_Rev43_Fluent_Nine_Case_INTERACT.pdf',
    'S3': 'Supplementary_Material_S3_Detailed_Evidence_Rev43_Fluent_Nine_Case.pdf',
}
UNCHANGED_DEFINITIONS = (
    'read', 'verify', 'snapshot', 'figure_guard', 'MemoryStatus', 'resource',
    'new_run', 'compile_one', 'closed_refs', 'coupled_loop', 'proof',
)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def bind(path):
    p = Path(path)
    with p.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
    return {'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest}


def verify(binding):
    actual = bind(binding['path'])
    assert all(actual[key] == binding[key] for key in ('path', 'bytes', 'sha256')), binding['path']


def replace_once(text, old, new):
    assert text.count(old) == 1, ('Unexpected Rev42 template occurrence count', old, text.count(old))
    return text.replace(old, new, 1)


def definition_map(text):
    tree = ast.parse(text)
    return {node.name: node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def without_summary_assignment(function):
    return [ast.dump(node, include_attributes=False) for node in function.body
            if not (isinstance(node, ast.Assign) and any(isinstance(target, ast.Name)
                    and target.id == 'summary' for target in node.targets))]


def adapt_builder(source):
    base_lines = re.findall(r'(?m)^BASE=Path\(.*\)$', source)
    output_lines = re.findall(r'(?m)^OUTPUTS=\{.*\}$', source)
    assert len(base_lines) == len(output_lines) == 1
    assessment = ROOT / 'analysis/final_grid_assessment.json'
    adapted = replace_once(source, base_lines[0],
        f'BASE=Path({BASE.as_posix()!r})\nCAMPAIGN_ASSESSMENT=Path({assessment.as_posix()!r})')
    adapted = replace_once(adapted, output_lines[0], 'OUTPUTS=' + repr(OUTPUTS))
    adapted = replace_once(adapted, 'PREPARATION_Rev42.json', 'PREPARATION_Rev43.json')
    adapted = replace_once(adapted, "'Rev42-backup-before-edits-v1'", "'Rev43-backup-before-edits-v1'")
    dynamic_protection = """ expected={str(p.relative_to(BASE))for top in ('07_manuscript','06_figures')for p in (BASE/top).rglob('*')if p.is_file()}
 assert set(d['protectedSourceFiles'])==expected,'Protected source set differs from actual Rev42 baseline'
 for rel,b in d['protectedSourceFiles'].items():
  assert Path(b['path']).resolve()==(BASE/rel).resolve()
  verify(b)
 verify(d['actualGridAssessment']);verify(d['actualPublicationManifest'])
 assert bind(CAMPAIGN_ASSESSMENT)==d['actualGridAssessment']
 grid=read(CAMPAIGN_ASSESSMENT)
 assert grid['allNineActualComparisonsAvailable']and grid['newCFDConfigurations']==8 and grid['reusedExactBaselinePrefix']==1
 assert len(grid['cases'])==9 and len({c['case']for c in grid['cases']})==9"""
    adapted = replace_once(adapted, " assert len(d['protectedSourceFiles'])==208", dynamic_protection)
    adapted = replace_once(adapted, "revision='Rev42_FIGURE_CLARITY'", "revision='Rev43_FLUENT_NINE_CASE'")
    adapted = replace_once(adapted, 'protectedSourceFileCount=208', "protectedSourceFileCount=len(prep['protectedSourceFiles'])")
    adapted = replace_once(adapted, 'protectedOriginals=208', "protectedOriginals=len(d['protectedSourceFiles'])")
    adapted = replace_once(adapted,
        'nativeSolverExecuted=False,newCFDRun=False,newSHARPyRun=False,visualReviewPending=True)',
        "nativeSolverExecuted=False,newCFDRun=True,newCFDConfigurations=8,reusedExactBaselinePrefix=1,newSHARPyRun=False,\n"
        "  actualGridAssessment=bind(CAMPAIGN_ASSESSMENT),documentBuildLaunchedCFD=False,\n"
        "  executionScope='Document compilation only; newCFDRun describes the eight actual CFD configurations included in this revision, plus one reused exact baseline prefix. No native or SHARPy solver is launched by this build.',visualReviewPending=True)")
    before, after = definition_map(source), definition_map(adapted)
    for name in UNCHANGED_DEFINITIONS:
        assert ast.dump(before[name], include_attributes=False) == ast.dump(after[name], include_attributes=False), name
    assert without_summary_assignment(before['build']) == without_summary_assignment(after['build'])
    assert 'PREPARATION_Rev42.json' not in adapted and 'protectedSourceFileCount=208' not in adapted
    assert 'protectedOriginals=208' not in adapted and "revision='Rev42_FIGURE_CLARITY'" not in adapted
    return adapted


def write_new_or_verify(path, payload):
    path = Path(path)
    if path.exists():
        assert path.read_bytes() == payload, ('Refusing to overwrite a different staged source', str(path))
    else:
        with path.open('xb') as handle:
            handle.write(payload)


def main():
    target_path = ROOT / 'analysis/manuscript_target.json'
    assert target_path.is_file(), 'No released/prepared Rev43 manuscript target; staging is intentionally blocked'
    target = read(target_path)
    root = Path(target['root']).resolve()
    assert target['revision'] == 'Rev43' and Path(target['sourceRoot']).resolve() == BASE.resolve()
    assert root.parent == BASE.resolve().parent and root.name.startswith('Rev43_FLUENT_NINE_CASE_')
    assert root != BASE.resolve() and root.is_dir()
    assert target['compiled'] is False and target['activated'] is False
    prep_path = root / 'build_evidence/PREPARATION_Rev43.json'
    verify(target['preparation'])
    assert Path(target['preparation']['path']).resolve() == prep_path.resolve()
    prep = read(prep_path)
    assert prep['schema'] == 'Rev43-backup-before-edits-v1'
    assert Path(prep['root']).resolve() == root and Path(prep['sourceRoot']).resolve() == BASE.resolve()
    assert prep['backupCompletedBeforeWorkingEdits'] and prep['pdfOperationMarkerSucceeded']
    expected = {str(path.relative_to(BASE)) for top in ('07_manuscript', '06_figures')
                for path in (BASE / top).rglob('*') if path.is_file()}
    assert len(expected) == 223 and set(prep['protectedSourceFiles']) == expected
    for relative, binding in prep['protectedSourceFiles'].items():
        assert Path(binding['path']).resolve() == (BASE / relative).resolve()
        verify(binding)
    for binding in prep['protectedDeliveryFiles'].values():
        verify(binding)
    for binding in prep['backupFiles']:
        verify(binding)
    assessment_path = ROOT / 'analysis/final_grid_assessment.json'
    publication_path = ROOT / 'analysis/publication/publication_manifest.json'
    assert prep['actualGridAssessment'] == bind(assessment_path)
    assert prep['actualPublicationManifest'] == bind(publication_path)
    assessment = read(assessment_path)
    assert assessment['allNineActualComparisonsAvailable']
    assert assessment['newCFDConfigurations'] == 8 and assessment['reusedExactBaselinePrefix'] == 1
    expected_cases = {f'r{span:03d}_f{frequency}' for span in (60, 70, 80) for frequency in (20, 25, 30)}
    assert len(assessment['cases']) == 9 and {case['case'] for case in assessment['cases']} == expected_cases
    assert all(case['allExpectedClocksFiniteAndComplete'] for case in assessment['cases'])
    source_builder = BASE / 'build_evidence/build_rev42.py'
    source_bridge = BASE / 'build_evidence/cross_document_aux.py'
    builder_text = adapt_builder(source_builder.read_text(encoding='utf-8-sig'))
    bridge_bytes = source_bridge.read_bytes()
    ast.parse(bridge_bytes.decode('utf-8-sig'))
    destination_builder = root / 'build_evidence/build_rev43.py'
    destination_bridge = root / 'build_evidence/cross_document_aux.py'
    receipt_path = root / 'build_evidence/build_helpers_staging_Rev43.json'
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt['revision'] == 'Rev43_FLUENT_NINE_CASE'
        for binding in receipt['sourceTemplates'] + receipt['stagedSources']:
            verify(binding)
        assert destination_builder.read_bytes() == builder_text.encode('utf-8')
        assert destination_bridge.read_bytes() == bridge_bytes
        print(json.dumps({'alreadyStaged': True, 'receipt': bind(receipt_path), 'compilationExecuted': False}))
        return
    write_new_or_verify(destination_builder, builder_text.encode('utf-8'))
    write_new_or_verify(destination_bridge, bridge_bytes)
    receipt = {
        'schema': 'Rev43-document-build-helper-staging-v1',
        'revision': 'Rev43_FLUENT_NINE_CASE', 'createdUtc': datetime.now(timezone.utc).isoformat(),
        'root': str(root), 'sourceRoot': str(BASE), 'stagingHelper': bind(__file__),
        'manuscriptTarget': bind(target_path), 'preparation': bind(prep_path),
        'actualGridAssessment': bind(assessment_path), 'actualPublicationManifest': bind(publication_path),
        'sourceTemplates': [bind(source_builder), bind(source_bridge)],
        'stagedSources': [bind(destination_builder), bind(destination_bridge)],
        'protectedSourceFileCount': len(prep['protectedSourceFiles']), 'outputNames': OUTPUTS,
        'unchangedDefinitionAstChecks': list(UNCHANGED_DEFINITIONS),
        'buildFunctionUnchangedExceptRevisionEvidenceSummary': True,
        'crossDocumentAuxByteIdenticalToRev42': True,
        'compilerConcurrency': 1, 'minimumPhysicalGiB': 4, 'minimumCommitGiB': 2,
        'newCFDRunDescribesRevisionEvidence': True, 'newCFDConfigurations': 8,
        'reusedExactBaselinePrefix': 1, 'nativeSolverExecuted': False, 'newSHARPyRun': False,
        'stagingLaunchedAnySolver': False, 'stagingLaunchedCompiler': False,
        'pdfCreatedByStaging': False, 'manuscriptOrOldSourceChangedByStaging': False,
    }
    write_new_or_verify(receipt_path, (json.dumps(receipt, indent=2) + '\n').encode('utf-8'))
    print(json.dumps({'staged': True, 'receipt': bind(receipt_path), 'outputNames': OUTPUTS,
                      'protectedSourceFileCount': receipt['protectedSourceFileCount'], 'compilationExecuted': False}))


if __name__ == '__main__':
    main()
