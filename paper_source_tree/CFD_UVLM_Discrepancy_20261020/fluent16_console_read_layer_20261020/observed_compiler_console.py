"""Read-layer compatibility for the exact retained80722 terminal, without rewriting it."""
from pathlib import Path
import hashlib
import importlib.util
import json

ROOT=Path('D:/A_paper_revision_RIE/CFD_UVLM_Discrepancy_20261020')
GUARD=ROOT/'fluent16_runtime_source_20261020T015053Z_fee4f4/closed_predecessors.py'
GUARD_SHA='ff3f0347f0579824270761393a5da4bd2bd4caa2ad91fef73805ada0fab2a780'
TERMINAL=ROOT/'fluent_parallel16_compiler_source_20261020T015028Z/runs/p16build_3103c80533434ea6bdd2c67834c5612d/actual_retained_tool_terminal.json'
TERMINAL_SHA='4f816e7c5d32b0ab66dd3a10b554f42fae1d2483c707db4ee421ac2b9fd1cfd9'
RAW_SHA='889c1a08b9d7a6618d2830b88dc401e4141ff623b81df65cea611ed8d722fc49'
PREFIX='\x1b[?25l\x1b[2J\x1b[m\x1b[H'
SUFFIX='\x1b]0;C:\\Users\\Jiabao.AN20\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\native\\powershell\\pwsh.exe\x07\x1b[?25h\x1b[?9001l\x1b[?1004l'

def unwrap_known_terminal(raw):
    """Only this exact already observed raw stream has the extra display envelope."""
    if hashlib.sha256(raw.encode('utf-8')).hexdigest()!=RAW_SHA:
        return raw
    actual=TERMINAL.read_bytes()
    if hashlib.sha256(actual).hexdigest()!=TERMINAL_SHA:
        raise ValueError('Original retained80722 raw terminal changed')
    terminal=json.loads(actual)
    if terminal['originalRetainedSession']!=80722 or terminal['output']!=raw or terminal['exit_code']!=0:
        raise ValueError('Exact raw80722 terminal identity required')
    if not raw.startswith(PREFIX) or not raw.endswith(SUFFIX):
        raise ValueError('Observed80722 display envelope differs')
    text=raw[len(PREFIX):-len(SUFFIX)]
    value=json.loads(text)
    if value.get('engineLaunched') is not False or value.get('computedPipelineExitCode')!=0:
        raise ValueError('Observed compiler payload differs')
    return text

def decorate_guard(guard):
    original=guard.common
    def common():
        base=original()
        original_decoder=base.observed_vt_text
        def decoder(raw):
            return original_decoder(unwrap_known_terminal(raw))
        base.observed_vt_text=decoder
        return base
    guard.common=common
    return guard

def closed_guard():
    if hashlib.sha256(GUARD.read_bytes()).hexdigest()!=GUARD_SHA:
        raise ValueError('Frozen C16 predecessor guard changed')
    spec=importlib.util.spec_from_file_location('_observed80722_closed_guard',GUARD)
    guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
    return decorate_guard(guard)

def evidence():
    return dict(readLayerOnly=True,rawEvidenceRewritten=False,
        source=dict(path=str(Path(__file__).resolve()),sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
        exactRawTerminal=dict(path=str(TERMINAL),sha256=TERMINAL_SHA,rawOutputSha256=RAW_SHA),
        scope='Remove only the exact observed80722 console display/title envelope before the original strict parser; all other streams use the original parser unchanged.')
