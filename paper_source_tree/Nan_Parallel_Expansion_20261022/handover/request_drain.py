"""Request the fresh scheduler's supported admission stop; never stop a solver."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

PACKET = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign-owner', type=Path, required=True)
    args = parser.parse_args(argv)
    path = args.campaign_owner.resolve()
    module_path = PACKET / 'workers/worker_common.py'
    spec = importlib.util.spec_from_file_location('request_drain_common', module_path)
    common = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(common)
    owner = common.read(path)
    if owner.get('status') != 'running' or owner.get('maximumWorkers') != 3:
        raise ValueError('Only this fresh running three-worker owner can receive a request')
    registration = common.read(PACKET / 'coordinator_owner.json')
    if Path(registration['owner']).resolve() != path:
        raise ValueError('Owner differs from this packet registration')
    common.require_live_identity(owner['coordinatorIdentity'])
    request = dict(schema='isolated-nan-supported-drain-request-v1',
                   campaignToken=owner['campaignToken'],
                   coordinatorIdentity=owner['coordinatorIdentity'], requestedUtc=common.utc(),
                   stopNewAdmissionsOnly=True, terminateOwnedChildren=False)
    target = PACKET / 'evidence/drain_request.json'
    common.write_new(target, request)
    print(json.dumps({'request': str(target), 'newAdmissionsWillStop': True,
                      'ownedChildrenWillBeRetainedUntilActualExit': True}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
