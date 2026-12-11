"""Observe one unchanged raw GRPC response below the unchanged SDK decorators.

No SDK import at module import, no communicator/model monkeypatch and no retry.
The saved value is the transport-decoded JSON envelope, not original wire bytes.
"""
from pathlib import Path
import hashlib,inspect,json,types,sys

HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def function_from_closure(func,name):
    values=dict(zip(func.__code__.co_freevars,(x.cell_contents for x in func.__closure__ or ())))
    if name not in values:raise ValueError('Expected exact unchanged SDK closure binding: '+name)
    return values[name]

def verified_chain(comm):
    """Accept the exact installed class and its two unchanged wrapper layers."""
    spec=json.loads((HERE/'communicator_contract.json').read_text(encoding='utf8'))
    for row in spec['sourceFiles']:
        if sha(row['path'])!=row['sha256']:raise ValueError('Installed communicator/decorator source changed: '+row['path'])
    canonical=sys.modules.get(spec['communicatorModule'])
    handlers=sys.modules.get('ansys.meshing.prime.internals.error_handling')
    cls=type(comm)
    if canonical is None or handlers is None or cls is not getattr(canonical,spec['communicatorClass'],None):
        raise ValueError('Only the actual loaded canonical GRPCCommunicator class is admitted')
    if cls.__module__!=spec['communicatorModule'] or cls.__name__!=spec['communicatorClass']:
        raise ValueError('Only the exact bound GRPCCommunicator class is admitted')
    if 'serve' in vars(comm):raise ValueError('Instance serve substitution is not admitted')
    public=cls.__dict__.get('serve')
    if not isinstance(public,types.FunctionType):raise ValueError('Expected original class serve function')
    middle=getattr(public,'__wrapped__',None);raw=getattr(middle,'__wrapped__',None)
    if not isinstance(middle,types.FunctionType) or not isinstance(raw,types.FunctionType) or hasattr(raw,'__wrapped__'):
        raise ValueError('Exact two-decorator chain required')
    if [public.__code__.co_name,middle.__code__.co_name,raw.__code__.co_name]!=spec['wrapperCodeNames']:
        raise ValueError('SDK decorator order changed')
    if function_from_closure(public,'func') is not middle or function_from_closure(middle,'func') is not raw:
        raise ValueError('SDK decorator closure links changed')
    if raw.__globals__ is not vars(canonical) or public.__globals__ is not vars(handlers) or middle.__globals__ is not vars(handlers):
        raise ValueError('Raw serve and wrapper globals must be the actual loaded SDK module namespaces')
    expected_files=[spec['errorHandlingPath'],spec['errorHandlingPath'],spec['grpcCommunicatorPath']]
    if any(Path(inspect.getsourcefile(f)).resolve()!=Path(p).resolve() for f,p in zip((public,middle,raw),expected_files)):
        raise ValueError('SDK wrapper source origin changed')
    error_handler=public.__globals__['error_code_handler']
    communicator_handler=middle.__globals__['communicator_error_handler']
    if error_handler is not getattr(handlers,'error_code_handler',None) or communicator_handler is not getattr(handlers,'communicator_error_handler',None):
        raise ValueError('Selected decorators must be the actual loaded canonical SDK handler objects')
    for func,name in ((error_handler,'error_code_handler'),(communicator_handler,'communicator_error_handler')):
        if func.__name__!=name or Path(inspect.getsourcefile(func)).resolve()!=Path(spec['errorHandlingPath']).resolve():
            raise ValueError('Ordinary SDK decorator implementation differs')
    return raw,communicator_handler,error_handler

def capture_on_chain(comm,model,command,object_id,args,raw_serve,communicator_handler,error_handler,capture,record,persist):
    """One RPC; capture its SAME envelope, then apply exact normal SDK handlers.

    Pure test seam: mocks pass extracted unchanged installed decorator functions.
    Production always obtains this chain through verified_chain above.
    """
    invocations=0
    def observed_raw(actual_comm,actual_model,actual_command,*actual_ids,**actual_kwargs):
        nonlocal invocations
        invocations+=1
        if invocations!=1:raise RuntimeError('No second raw RPC is permitted')
        record['actualRawServeCallCount']=invocations
        record['actualMeshCallCount']=invocations
        persist()
        envelope=raw_serve(actual_comm,actual_model,actual_command,*actual_ids,**actual_kwargs)
        capture(envelope)  # Mandatory: no error/Results handling has executed yet.
        record['rawEnvelopeObserverReturnedSameObject']=True
        persist()
        return envelope
    # Decorator order matches installed @error_code_handler over
    # @communicator_error_handler; neither implementation is changed.
    observed=error_handler(communicator_handler(observed_raw))
    return observed(comm,model,command,object_id,args=args)

def serve_with_capture(comm,model,command,object_id,args,output,record,persist):
    raw,communicator_handler,error_handler=verified_chain(comm)
    output=Path(output)
    if output.exists():raise ValueError('Fresh response path required; never reuse a capture')
    record['rawCaptureLayer']='Transport-decoded full JSON envelope below unchanged communicator and error-code decorators; not original wire bytes'
    record['sdkDecoratorOrder']=['error_code_handler','communicator_error_handler','original_raw_GRPCCommunicator.serve']
    def capture(envelope):
        # Persisting the envelope is mandatory. A storage failure remains a real
        # failure and does not trigger a retry, invented response or SDK decode.
        with output.open('x',encoding='utf8') as stream:
            json.dump(envelope,stream,indent=2);stream.write('\n')
        record['rawResponseCapture']={'path':str(output.resolve()),'sha256':sha(output),'bytes':output.stat().st_size,'fullTransportDecodedEnvelope':True,'beforeCommunicatorErrorHandling':True,'beforeTypedSdkDecode':True,'originalWireBytesClaimed':False}
        persist()
    return capture_on_chain(comm,model,command,object_id,args,raw,communicator_handler,error_handler,capture,record,persist)
