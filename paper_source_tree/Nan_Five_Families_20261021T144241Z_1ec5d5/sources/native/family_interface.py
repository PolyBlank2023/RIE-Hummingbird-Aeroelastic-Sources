"""Unmodified frozen elastic geometry, velocity and work-conjugate load interface."""
from __future__ import annotations
import hashlib
import importlib.util
import sys
from pathlib import Path

EV = Path(r"D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1")
FROZEN = EV / "elastic_interface.py"
EXPECTED = "f34b128beac81220282fe9196db5cbfc3dd2b1300dae669f132448e7d640bcd7"
if hashlib.sha256(FROZEN.read_bytes()).hexdigest() != EXPECTED:
    raise ValueError("Frozen elastic interface changed")
_name = "nan_families_frozen_elastic_interface"
if _name not in sys.modules:
    spec = importlib.util.spec_from_file_location(_name, FROZEN)
    frozen = importlib.util.module_from_spec(spec)
    sys.modules[_name] = frozen
    spec.loader.exec_module(frozen)
else:
    frozen = sys.modules[_name]


class FamilyRigInterface(frozen.ElasticRigInterface):
    """No numerical overrides. Actual declared DAT and frequency arrive via cfg."""
    pass
