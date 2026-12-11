"""Exact frozen elastic-rate interface for new fixed-area native geometry/frequency inputs."""
from __future__ import annotations
from dataclasses import replace
import hashlib, importlib.util, sys
from pathlib import Path
EV=Path(__file__).resolve().parents[1]/"elastic_velocity_v1"
FROZEN=EV/"elastic_interface.py"
EXPECTED="f34b128beac81220282fe9196db5cbfc3dd2b1300dae669f132448e7d640bcd7"
if hashlib.sha256(FROZEN.read_bytes()).hexdigest()!=EXPECTED:
    raise ValueError("Frozen elastic interface changed")
name="arf_frozen_elastic_interface"
if name not in sys.modules:
    spec=importlib.util.spec_from_file_location(name,FROZEN)
    frozen=importlib.util.module_from_spec(spec);sys.modules[name]=frozen;spec.loader.exec_module(frozen)
else:frozen=sys.modules[name]
class ARFrequencyRigInterface(frozen.ElasticRigInterface):
    """Exact native elastic interface; actual parsedgeometry/frequency come from cfg."""
    pass
