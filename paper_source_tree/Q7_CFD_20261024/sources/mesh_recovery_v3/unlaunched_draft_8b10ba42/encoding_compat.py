"""Explicit V3 compatibility for a misspelled, otherwise nonexistent codec.

V2's six 'utf8-sig' readers intended UTF-8 with optional BOM. This installs only
that missing alias, never replaces a registered codec or modifies V2 sources.
The child launcher applies the same explicit correction in new reader processes.
"""
from pathlib import Path
import codecs,json,subprocess,sys,types

def install():
    try:
        codec=codecs.lookup('utf8-sig')
        if codec.name!='utf-8-sig':raise ValueError('Existing codec alias differs from intended UTF-8 BOM semantics')
        return
    except LookupError:pass
    def missing_alias(name):return codecs.lookup('utf-8-sig') if name=='utf8_sig' else None
    codecs.register(missing_alias)
    if codecs.lookup('utf8-sig').name!='utf-8-sig':raise ValueError('Missing codec alias installation failed')

def run_cli(script,args,out):
    import mesh_export_recovery as recovery
    if script not in ('register_refined_serial.py','prepare_refined16_routes.py'):raise ValueError('Only the two reviewed original file readers are permitted')
    command=[sys.executable,'-B',str(Path(__file__).with_name('read_original_cli.py')),script,*map(str,args)]
    result=subprocess.run(command,capture_output=True,text=True)
    recovery.save(out,dict(command=command,actualExitCode=result.returncode,stdout=result.stdout,stderr=result.stderr,
        originalReaderSource=recovery.binding(recovery.V2/script),explicitMissingCodecAliasSource=recovery.binding(__file__),
        childLauncherSource=recovery.binding(Path(__file__).with_name('read_original_cli.py')),physicsOrGeometryChanged=False))
    recovery.require(result.returncode==0,'Actual original-reader subprocess failed; evidence preserved')

def helpers(legacy):
    values=dict(vars(legacy));values['run_cli']=run_cli
    return types.SimpleNamespace(**values)
