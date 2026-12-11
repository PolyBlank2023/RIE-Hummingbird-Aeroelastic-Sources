"""SIMPLE-only scientific reader; definitions only, no native/import-time actions."""
from pathlib import Path
from collections.abc import Mapping
import datetime as dt
import hashlib
import json
import math
import re
import threading
import types

OLD = Path('D:/A_paper_revision_RIE/Fluent_Continuation_20261019T165849Z_a2529a')
REPORT_SOURCE = OLD/'source_only_transient_pilot_20261020/transient_reports_actual261_v2.py'
REPORT_SHA256 = 'fb50a8cda1c98a2009e7a44a3831c93b3bf6d0bbe20e8914052b3c9053059e7d'
PARSER_SOURCE = OLD/'offline_force_analysis/analyze_actual_fluent_residuals.py'
PARSER_SHA256 = '1107f675d3c8ed0503f523dff8b18ba52fceeedfa6bab58583676b3b5f20af03'
STEP_S = .00025
TARGET = 1e-5
CG_WORLD_M = [0, 0, .2]



def completed_time_steps(session):
    """Actual idle/returned N_TIME; never the requested parameters count.
    Primary: Fluent2026R1 CustomizationManual3.5 Table3.44.
    https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/flu_udf/flu_udf_RPVariables.html
    """
    value=session.scheme.eval("(rpgetvar 'time-step)")
    if isinstance(value,bool):
        raise ValueError("Boolean is not a native completed-step count")
    number=float(value)
    if not math.isfinite(number) or number<0 or not number.is_integer():
        raise ValueError("Actual native time-step count must be finite/nonnegative/integer")
    return int(number)

def require(value, message):
    if not value:
        raise ValueError(message)


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def binding(path):
    path = Path(path)
    return dict(path=str(path), bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def json_ready(value):
    if isinstance(value, float) and not math.isfinite(value):
        return {'nonfiniteActualValue': str(value)}
    if isinstance(value, Mapping):
        return {key: json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    return value


def save(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(json_ready(value), stream, indent=2, allow_nan=False, default=str)
        stream.write('\n')


def frozen_module(path, expected_sha, name):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected_sha, 'Unchanged reused source hash required: '+str(path))
    module = types.ModuleType(name)
    module.__file__ = str(path)
    # Compile/exec only definitions and stdlib imports; __name__ is not __main__.
    # No import loader is used, so no bytecode is written into the old source.
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def actual_settings(session):
    s = session.settings
    return dict(solver=s.setup.general.solver.get_state(), models=s.setup.models.get_state(),
        air=s.setup.materials.fluid['air'].get_state(),
        boundaries=s.setup.boundary_conditions.get_state(),
        dynamicMesh=s.setup.dynamic_mesh.get_state(),
        methods=s.solution.methods.get_state(), controls=s.solution.controls.get_state(),
        residualEquations=s.solution.monitor.residual.equations.get_state(),
        residualOptions=s.solution.monitor.residual.options.get_state(),
        timeStepS=float(s.solution.run_calculation.parameters.time_step_size.get_state()),
        transientType=s.solution.run_calculation.transient_controls.type.get_state(),
        transientMethod=s.solution.run_calculation.transient_controls.method.get_state())


def assert_contract(actual):
    require(actual['solver']['type'] == 'pressure-based' and actual['solver']['time'] == 'transient',
            'Require pressure-based transient solver')
    require(actual['models']['viscous']['model'] == 'laminar', 'Require unchanged laminar flow')
    require(abs(actual['timeStepS']-STEP_S) <= 1e-15 and actual['transientType'] == 'Fixed'
            and actual['transientMethod'] == 'User-Specified', 'Require unchanged fixed 250 microsecond step')
    require(actual['methods']['p_v_coupling']['flow_scheme'] == 'SIMPLE',
            'Require genuinely observed SIMPLE in this separate diagnostic branch')
    for name in ('continuity', 'x-velocity', 'y-velocity', 'z-velocity'):
        equation = actual['residualEquations'][name]
        require(equation['monitor'] is True and equation['check_convergence'] is True
                and float(equation['absolute_criteria']) == TARGET, 'Unchanged all-four 1e-5 residual criterion required')
    options = actual['residualOptions']
    require(options['criterion_type'] == 'absolute' and options['normalize'] is False
            and options['residual_values']['scale_residuals'] is True
            and options['residual_values']['compute_local_scale'] is False,
            'Require global-scaled, non-normalized absolute residuals')
    require(options['print'] is True, 'Actual residual printing must already be enabled; no monitor writes here')


def segment_gate(parser, text, expected_step, expected_time, observed_time, observed_step):
    analysis = parser.analyze_text(text, target=TARGET)
    rows = analysis['completedSteps']
    clock = (len(rows) == 1 and rows[0]['timeStep'] == expected_step
             and abs(rows[0]['flowTimeS']-expected_time) <= 1e-12
             and math.isfinite(observed_time) and abs(observed_time-expected_time) <= 1e-12
             and observed_step == expected_step)
    finite = not re.search(r'floating point exception|fatal error|divergence detected|negative cell volume detected', text, re.I)
    passed = bool(clock and finite and rows[0]['strictResidualAndExplicitMarkerPassed']
                  and analysis['inProgressResidualRowsAfterLastFlowTime'] == 0)
    return dict(expectedTimeStep=expected_step, expectedFlowTimeS=expected_time,
                observedSchemeFlowTimeS=observed_time, observedCompletedTimeStep=observed_step,
                exactStepAndClockPassed=bool(clock),
                fatalDiagnosticAbsent=bool(finite), strictGatePassed=passed, actualResidualAnalysis=analysis)

