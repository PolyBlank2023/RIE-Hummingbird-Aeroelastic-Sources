"""Integration check: run the desktop job service against real native engines.

The .venv must already be prepared, or use --prepare-only for first-use setup.
This is for CI/developer checks; ordinary users use the desktop controls.
"""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gui.jobs import JobManager, TERMINAL_STAGES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('rigid', 'coupled'), default='rigid')
    parser.add_argument('--modified-wing', action='store_true')
    parser.add_argument('--prepare-only', action='store_true',
                        help='check first-use dependency setup through the desktop job service')
    args = parser.parse_args()
    manager = JobManager(ROOT)
    parameters = {'mode': args.mode, 'steps': 12}
    if args.modified_wing:
        parameters.update(wing_case='Curve_Example_105_SpanOnly', frequency_hz=22.,
                          flap_amplitude_deg=60., twist_amplitude_deg=18.,
                          camber_scale=.5, stiffness_scale=3.)
    if args.prepare_only:
        manager.install_environment()
    else:
        manager.start(parameters)
    previous = None
    deadline = time.monotonic()+420
    cancelled = False
    while True:
        state = manager.status()
        if state['stage'] != previous:
            print(json.dumps({key: state[key] for key in
                              ('stage', 'output_dir', 'frames_completed', 'elapsed_s')}), flush=True)
            previous = state['stage']
        if state['stage'] in TERMINAL_STAGES:
            break
        if time.monotonic() > deadline and not cancelled:
            manager.cancel()
            cancelled = True
            print('CI deadline reached; requested safe cancellation.', flush=True)
        time.sleep(.2)
    if state['stage'] != 'completed':
        print(state['log_tail'], file=sys.stderr)
        raise RuntimeError(state['error'] or 'Desktop native job did not complete.')
    if args.prepare_only:
        environment = manager.environment_status()
        if not environment['dependencies']['ready']:
            raise ValueError('Desktop setup completed without verified pinned dependencies.')
        print(json.dumps({'passed': True, 'scope': 'Fresh local-venv setup through desktop job service.'}), flush=True)
        return 0
    result = manager.completed_results()
    config = result['configuration']
    if config['mode'] != args.mode or config['nativeFramesRequested'] != 12:
        raise ValueError('Saved result mode or frame count differs from requested parameters.')
    if args.modified_wing:
        expected = {'wingCase': 'Curve_Example_105_SpanOnly', 'frequencyHz': 22.,
                    'flapAmplitudeDeg': 60., 'twistAmplitudeDeg': 18.,
                    'membraneCamberScale': .5, 'effectiveBeamStiffnessScale': 3.,
                    'semiSpanM': .105}
        for name, value in expected.items():
            if config[name] != value:
                raise ValueError(f'Saved parameter {name} differs from GUI request.')
    if len(result['frames']) != 12 or len(result['csv_rows']) != 12:
        raise ValueError('Desktop result reader lost native frames or load rows.')
    print(json.dumps({'passed': True, 'mode': args.mode, 'parameters': parameters,
                      'output_dir': state['output_dir'],
                      'scope': 'Real native desktop job integration; no physical or flight qualification.'}), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
