"""Offline byte/coverage/Python-syntax verification; no payload imports or solves."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import json
import warnings


def main():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root/'provenance/RELEASE_CONTENTS.json').read_text(encoding='utf-8'))
    selected = manifest['archiveFiles']
    errors, warning_rows = [], []
    archive_python = 0
    for entry in selected + manifest['authoredFiles']:
        relative = PurePosixPath(entry['path'])
        if relative.is_absolute() or '..' in relative.parts or '\\' in entry['path'] or ':' in entry['path']:
            errors.append({'path': entry['path'], 'error': 'Unsafe relative path'})
            continue
        path = root.joinpath(*relative.parts)
        try:
            raw = path.read_bytes()
        except OSError as exc:
            errors.append({'path': entry['path'], 'error': type(exc).__name__})
            continue
        if len(raw) != entry['bytes'] or hashlib.sha256(raw).hexdigest() != entry['sha256']:
            errors.append({'path': entry['path'], 'error': 'Byte size or SHA256 mismatch'})
        if path.suffix == '.py':
            try:
                with warnings.catch_warnings(record=True) as seen:
                    warnings.simplefilter('always', SyntaxWarning)
                    ast.parse(raw, filename=entry['path'])
                for item in seen:
                    warning_rows.append({'path': entry['path'], 'line': item.lineno, 'warning': str(item.message)})
                if entry in selected:
                    archive_python += 1
            except (SyntaxError, UnicodeError) as exc:
                errors.append({'path': entry['path'], 'error': str(exc)})
    actual_paths = {x['path'] for x in selected}
    required = manifest['requiredScientificBindings']
    selected_by_path = {x['path']: x for x in selected}
    for entry in required:
        if entry['path'] not in actual_paths or selected_by_path[entry['path']]['sha256'] != entry['sha256']:
            errors.append({'path': entry['path'], 'error': 'Required scientific binding missing or changed'})
    if len(required) != manifest['requiredScientificBindingCount']:
        errors.append({'error': 'Required binding count mismatch'})
    exclusions = json.loads((root/'provenance/EXCLUDED_ARCHIVE_MEMBERS.json').read_text(encoding='utf-8'))
    excluded_paths = {x['archivePath'] for x in exclusions['files']}
    if excluded_paths & actual_paths or len(excluded_paths) + len(actual_paths) != manifest['sourceArchiveMemberCount']:
        errors.append({'error': 'Selected/excluded member coverage mismatch'})
    print(json.dumps({'schema':'rie-offline-source-verification-1', 'passed':not errors,
        'archiveFilesVerified':len(selected), 'authoredFilesVerified':len(manifest['authoredFiles']),
        'requiredScientificBindingsPresent':len(required), 'archivePythonFilesParsed':archive_python,
        'syntaxWarnings':warning_rows, 'errors':errors, 'nativeSolverExecuted':False,
        'payloadModulesImported':False, 'portableExecutionEstablished':False}, indent=2))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
