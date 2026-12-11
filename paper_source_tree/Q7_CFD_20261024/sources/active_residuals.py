"""Read all declared active Fluent residual columns and bind final markers.

Pure offline parser. No solver imports, numerical writes or inferred convergence.
"""
import math
import re

FLOAT=r'[-+]?(?:(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][-+]?\d+)?|inf|nan)'
FLOW=re.compile(r'Flow time\s*=\s*('+FLOAT+r')s,\s*time step\s*=\s*(\d+)',re.I)
MARKER=re.compile(r'!\s*(\d+)\s+solution is converged\b',re.I)
ALIASES={'continuity':'continuity','x-velocity':'x-velocity','y-velocity':'y-velocity',
         'z-velocity':'z-velocity','k':'k','turb-kinetic-energy':'k','omega':'omega',
         'specific-diss-rate':'omega','intermit':'intermittency','intermittency':'intermittency'}

def canonical(names):
    try: values=tuple(ALIASES[n.lower()] for n in names)
    except KeyError as error: raise ValueError('Unrecognised active residual equation: '+str(error))
    if len(set(values))!=len(values):raise ValueError('Duplicate active residual equations')
    return values

def analyze(text,active_names,target=1e-5):
    expected=canonical(active_names)
    if not math.isfinite(target) or target<=0:raise ValueError('Positive finite target required')
    if set(expected[:4])!={'continuity','x-velocity','y-velocity','z-velocity'}:
        raise ValueError('Explicit continuity and XYZ velocity equations required')
    header=None;pending=[];markers=[];steps=[]
    previous_time=previous_step=None
    for number,line in enumerate(text.splitlines(),1):
        tokens=line.split()
        if tokens and tokens[0].lower()=='iter' and 'time/iter' in tokens:
            observed=canonical(tokens[1:tokens.index('time/iter')])
            if set(observed)!=set(expected):raise ValueError('Actual printed active-equation header differs from declared equations')
            header=observed
        if header:
            match=re.fullmatch(r'\s*(\d+)\s+'+r'\s+'.join('('+FLOAT+')' for _ in header)+r'\s+\d+:\d+:\d+\s+(\d+)\s*',line,re.I)
            if match:
                values=[float(v.replace('D','E').replace('d','e')) for v in match.groups()[1:-1]]
                pending.append(dict(globalIteration=int(match.group(1)),residuals=dict(zip(header,values)),lineNumber=number,actualLine=line))
        marker=MARKER.search(line)
        if marker:markers.append(dict(globalIteration=int(marker.group(1)),lineNumber=number,actualLine=line))
        flow=FLOW.search(line)
        if not flow:continue
        at=float(flow.group(1));step=int(flow.group(2))
        if not math.isfinite(at):raise ValueError('Nonfinite completed clock')
        if previous_time is not None and (at<=previous_time or step<=previous_step):
            raise ValueError('Restarted/nonmonotonic clock cannot be combined as one run')
        last=pending[-1] if pending else None
        finite=bool(last and all(math.isfinite(x) and x>=0 for x in last['residuals'].values()))
        met=bool(finite and all(x<=target for x in last['residuals'].values()))
        matching=[x for x in markers if last and x['globalIteration']==last['globalIteration']]
        steps.append(dict(timeS=at,timeStep=step,activeEquations=list(expected),lastResidualRow=last,
             residualRows=len(pending),allActiveFinite=finite,allActiveAtOrBelowTarget=met,
             finalGlobalIterationMarker=bool(matching),strictPassed=bool(met and matching),
             matchingMarkers=matching))
        pending=[];markers=[];previous_time=at;previous_step=step
    return dict(target=target,declaredActiveEquations=list(expected),observedHeader=list(header) if header else None,
                steps=steps,inProgressResidualRows=len(pending),inProgressMarkers=markers)
