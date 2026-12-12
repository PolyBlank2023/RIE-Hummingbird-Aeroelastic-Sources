"""Pure geometry and signed-field helpers; no GUI or numerical dependencies."""
from __future__ import annotations

import math


def signed_color(value, limit):
    """A symmetric blue/white/red scale for signed normal-load density."""
    t = min(1.0, abs(float(value))/max(float(limit), 1e-15))
    endpoint = (192, 57, 51) if value >= 0 else (45, 99, 178)
    return '#' + ''.join(f'{round(247+(c-247)*t):02x}' for c in endpoint)


def mesh_cells(frame):
    """Pair each saved mesh cell with its native panel record by centre.

    Left/right native panel ordering differs. Match the recorded world centres
    to the cell centroids instead of assuming either side's array ordering.
    Ambiguous or unmatched cells remain uncoloured; no load is interpolated.
    """
    result = []
    for side in ('left', 'right'):
        mesh = frame.get('meshesWorldM', {}).get(side, [])
        panels = frame.get('wings', {}).get(side, {}).get('panels', [])
        candidates = []
        for i in range(max(0, len(mesh)-1)):
            for j in range(max(0, min(len(mesh[i]), len(mesh[i+1]))-1)):
                corners = [mesh[i][j], mesh[i+1][j], mesh[i+1][j+1], mesh[i][j+1]]
                centre = [sum(p[k] for p in corners)/4 for k in range(3)]
                candidates.append((corners, centre))
        used = set()
        for panel in panels:
            centre = panel.get('centerWorldM')
            if not centre or not candidates:
                continue
            distances = [sum((c[k]-centre[k])**2 for k in range(3))
                         if index not in used else math.inf
                         for index, (_, c) in enumerate(candidates)]
            index = min(range(len(distances)), key=distances.__getitem__)
            if distances[index] <= 1e-14:
                used.add(index)
                result.append((side, candidates[index][0], panel.get('signedPteraNormalPressurePa')))
        for index, (corners, _) in enumerate(candidates):
            if index not in used:
                result.append((side, corners, None))
    return result


