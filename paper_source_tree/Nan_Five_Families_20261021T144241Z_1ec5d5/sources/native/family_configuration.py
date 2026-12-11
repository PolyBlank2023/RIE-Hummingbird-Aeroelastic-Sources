"""Hash-bound input boundary adapter; frozen physical/numerical resolver retained."""
from __future__ import annotations
from dataclasses import asdict, replace
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CPL = Path(r"D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement")
V4 = CPL.parent / "experimental_bdf2/v4/runtime_revision"
SOURCE = V4 / "02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native/configuration.py"
BASE_CONFIG = V4 / "03_cases/configs/bdf2_time_320_12cycles_bounded.json"
BASE_CONFIG_SHA256 = "4e943bd5b630fdad7bed715849619026735488bb48a0de9bb01fb8988b42ac81"
if hashlib.sha256(BASE_CONFIG.read_bytes()).hexdigest() != BASE_CONFIG_SHA256:
    raise ValueError("Frozen baseline configuration changed")
BASE_PATH = Path(json.loads(BASE_CONFIG.read_text(encoding="utf-8-sig"))["case_dat"]).resolve()
_name = "nan_families_frozen_configuration"
if _name not in sys.modules:
    spec = importlib.util.spec_from_file_location(_name, SOURCE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_name] = module
    spec.loader.exec_module(module)
else:
    module = sys.modules[_name]
FrozenWingConfig = module.FixedWingConfig


def study():
    value = json.loads((ROOT / "study.json").read_text(encoding="utf-8"))
    if value.get("schema") != "nan2017-five-family-current-native-geometry-trend-study-v1":
        raise ValueError("Unexpected declared study schema")
    fixed = dict(stepsPerCycle=640, cycles=3, structuralSubsteps=4,
                 wakePeriods=2, spanPanels=20, chordPanels=8)
    if any(value.get(key) != expected for key, expected in fixed.items()):
        raise ValueError("Original resolution, horizon, quarters or wake changed")
    rows = value["caseMatrix"]
    if len(rows) != 29 or len({row["name"] for row in rows}) != 29:
        raise ValueError("Require the 29 unique predeclared cases")
    controls = [row for row in rows if row.get("control") is True]
    if len(controls) != 1 or controls[0] != rows[0]:
        raise ValueError("Exactly one first fresh source-equivalence control required")
    if controls[0]["frequencyHz"] != 25.0 or any(
            row["frequencyHz"] != 20.0 for row in rows[1:]):
        raise ValueError("Only declared 25-Hz control and 20-Hz trend cases admitted")
    return value


class FamilyConfig(FrozenWingConfig):
    def resolved(self):
        declaration = study()
        actual = Path(self.case_dat).resolve()
        if not actual.is_relative_to((ROOT / "cases").resolve()) or actual.name != "case.dat":
            raise ValueError("Actual input must remain in this new study's cases")
        matches = [row for row in declaration["caseMatrix"]
                   if Path(row["caseDat"]).resolve() == actual
                   and row["frequencyHz"] == self.frequency_hz]
        if len(matches) != 1:
            raise ValueError("Only one exact predeclared geometry/frequency input admitted")
        row = matches[0]
        if hashlib.sha256(actual.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Declared case DAT changed")
        base = json.loads(BASE_CONFIG.read_text(encoding="utf-8-sig"))
        base.update(steps_per_cycle=640, cycle_count=3)
        for key, value in asdict(self).items():
            if key not in {"case_dat", "frequency_hz"} and value != base[key]:
                raise ValueError("Unrelated physical/numerical baseline parameter changed: " + key)
        if row["control"] and actual.read_bytes() != BASE_PATH.read_bytes():
            raise ValueError("Fresh control input must be byte-identical to original baseline")
        # Only the historical file containment boundary is adapted. All frozen
        # validation, time, wake, physical and numerical checks execute unchanged.
        value = FrozenWingConfig.resolved(replace(self, case_dat=str(BASE_PATH)))
        value["case_dat"] = str(actual)
        return value
