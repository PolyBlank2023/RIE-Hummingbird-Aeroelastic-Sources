"""Scoped operational evidence-I/O reserve guard; native calculations untouched.

Never mutate stdlibgzip.open. Aproxyisassignedonlytothe freshbackend module's
`gzip`attribute. Readmodepasses through. Validwritesdelegateexactly once.
Flush/close/trailerremainallowed afterreservefailuretopreservevalidprefix.
A detectedfailure duringacceptedwrite canoccurAFTERaero.accept:caseisfailed
incompletewithrecordedcommittedprefix,neverreportedcompleted/precommit-safe.
"""
from __future__ import annotations
import shutil
from pathlib import Path
MAX_WRITE_BYTES=256*1024*1024
class EvidenceReserveError(OSError):pass
class GuardedWriter:
    def __init__(self,inner,check,max_write=MAX_WRITE_BYTES):self.inner=inner;self.check=check;self.max_write=max_write
    def write(self,value):
        n=len(value) if isinstance(value,bytes) or value.isascii() else len(value.encode("utf-8"))
        if n>self.max_write:raise EvidenceReserveError("Singleevidencewriteexceedsdeclared256MiBboundedvolume")
        self.check("before evidence write")
        return self.inner.write(value)
    def flush(self):return self.inner.flush()
    def close(self):return self.inner.close()
    def __enter__(self):self.inner.__enter__();return self
    def __exit__(self,*args):return self.inner.__exit__(*args)
    def __getattr__(self,name):return getattr(self.inner,name)
class ScopedGzipProxy:
    def __init__(self,original,owned_output,reserve_gib,usage=shutil.disk_usage):
        self.original=original;self.output=Path(owned_output).resolve();self.reserve=float(reserve_gib);self.usage=usage;self.checks=0
    def check(self,stage):
        self.checks+=1;free=self.usage(self.output).free/2**30
        if free<self.reserve:raise EvidenceReserveError("Dreserveguard "+stage+": actual "+str(free)+"GiB < "+str(self.reserve)+"GiB; allowfailure/close withinreserve")
    def open(self,filename,mode="rb",*args,**kwargs):
        if not any(flag in mode for flag in ("w","a","x")):return self.original.open(filename,mode,*args,**kwargs)
        if not Path(filename).resolve().is_relative_to(self.output):raise ValueError("Evidencewriterescapedfreshownedcase")
        self.check("before evidence open")
        return GuardedWriter(self.original.open(filename,mode,*args,**kwargs),self.check)
    def __getattr__(self,name):return getattr(self.original,name)
