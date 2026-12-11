"""Explicit preserved wing orientation and outer-only reversal after Prime meshing."""
import json
from pathlib import Path
import actual_carrier
from refined_geometry import binding,OUTER

class Initial:
    OUTER=OUTER
initial=Initial()

def validate(actual,groups,map_path):
    proof=actual_carrier.validate(actual,groups,post_volume=True)
    path=Path(map_path)
    with path.open('x',encoding='utf8') as stream:json.dump(proof,stream,indent=2);stream.write('\n')
    return dict(proof,actualCompleteCarrierProof=binding(path))
