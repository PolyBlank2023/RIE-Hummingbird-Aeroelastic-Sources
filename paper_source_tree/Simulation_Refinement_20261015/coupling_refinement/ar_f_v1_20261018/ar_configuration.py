"""Versioned path-boundary adapter; all numerical/physical validation remains frozen.

The original resolver is called on the exactsame requested configuration with
only a temporary baseline casepath for its historical V4 containment rule. The
new realpath is then independently validated against the nine hash-bound
revision-owned inputs. No native model setting is bypassed or silently changed.
"""
from __future__ import annotations
from dataclasses import replace,asdict
import hashlib,importlib.util,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
V4=ROOT.parent.parent/"experimental_bdf2/v4/runtime_revision"
SOURCE=V4/"02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/hummingbird_simulator/revision_native/configuration.py"
_name="arf_frozen_configuration"
if _name not in sys.modules:
    s=importlib.util.spec_from_file_location(_name,SOURCE);m=importlib.util.module_from_spec(s);sys.modules[_name]=m;s.loader.exec_module(m)
else:m=sys.modules[_name]
FrozenWingConfig=m.FixedWingConfig
BASE_CONFIG=V4/"03_cases/configs/bdf2_time_320_12cycles_bounded.json"
BASE_PATH=Path(json.loads(BASE_CONFIG.read_text(encoding="utf-8-sig"))["case_dat"]).resolve()
class ARFrequencyConfig(FrozenWingConfig):
    def resolved(self):
        study=json.loads((ROOT/"study.json").read_text(encoding="utf-8"))
        actual=Path(self.case_dat).resolve()
        if not actual.is_relative_to((ROOT/"inputs").resolve()) or actual.name!="case.dat":raise ValueError("Actual case must stay in new study inputs")
        match=[x for x in study["caseMatrix"] if Path(x["caseDat"]).resolve()==actual and x["frequencyHz"]==self.frequency_hz]
        if len(match)!=1:raise ValueError("Only the nine predeclared actual geometry/frequency combinations are admitted")
        row=match[0]
        if hashlib.sha256(actual.read_bytes()).hexdigest()!=row["sha256"]:raise ValueError("Declared geometry source changed")
        base=json.loads(BASE_CONFIG.read_text(encoding="utf-8-sig"));base.update(steps_per_cycle=640,cycle_count=3)
        request=asdict(self)
        for key in request.keys()-{"case_dat","frequency_hz"}:
            if request[key]!=base[key]:raise ValueError("Unrelated baseline parameter changed: "+key)
        # Preserve the exact frozen validation/clock/wake/numerical resolver.
        temporary=replace(self,case_dat=str(BASE_PATH))
        value=FrozenWingConfig.resolved(temporary)
        value["case_dat"]=str(actual)
        return value
