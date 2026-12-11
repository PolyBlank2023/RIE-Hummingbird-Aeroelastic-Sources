"""Exact frozen elastic-rate interface with only prescribed camber exponent varied."""
from __future__ import annotations
from dataclasses import replace
import hashlib, importlib.util, sys
from pathlib import Path
EV=Path(__file__).resolve().parents[1]/"elastic_velocity_v1"
FROZEN=EV/"elastic_interface.py"
EXPECTED="f34b128beac81220282fe9196db5cbfc3dd2b1300dae669f132448e7d640bcd7"
if hashlib.sha256(FROZEN.read_bytes()).hexdigest()!=EXPECTED:
    raise ValueError("Frozen elastic interface changed")
name="camber_frozen_elastic_interface"
if name not in sys.modules:
    spec=importlib.util.spec_from_file_location(name,FROZEN)
    frozen=importlib.util.module_from_spec(spec);sys.modules[name]=frozen;spec.loader.exec_module(frozen)
else:frozen=sys.modules[name]
from camber_membrane import CamberMembraneAdapter
class CamberRigInterface(frozen.ElasticRigInterface):
    def __init__(self,cfg,resolved=None,*,camber_exponent):
        super().__init__(cfg,resolved)
        self.camber_exponent=camber_exponent
        self.reconstruction=CamberMembraneAdapter(self.cfg.span_panels+1,self.cfg.chord_panels+1,exponent=camber_exponent)
    def frame_at(self,timestamp,native_states):
        frame=super().frame_at(timestamp,native_states)
        diagnostics=dict(frame.elastic_mapping_diagnostics)
        diagnostics.update(prescribedCamberExponent=self.camber_exponent,
            ordinaryGeometryAuthority="Frozen membrane construction with explicit prescribed-camber exponent; native beam-Z/J/Jdot untouched",
            sensitivityScope="predeclared numerical sensitivity; not material calibration or physical uncertainty")
        return replace(frame,elastic_mapping_diagnostics=diagnostics)
