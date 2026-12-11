"""Shared solver presets for manuscript refresh runs."""

from __future__ import annotations

UPDATED_ARTICLE_SOLVER = {
    "aeroelasticBackend": "ptera_uvlm",
    "aeroelasticSpanwisePanels": 12,
    "aeroelasticChordwisePanels": 6,
    "aeroelasticCycles": 4,
    "aeroelasticStepsPerCycle": 21,
    "aeroelasticWakeRows": 96,
    "uvlmSpanwisePanels": 12,
    "uvlmChordwisePanels": 6,
    "uvlmCycles": 4,
    "uvlmStepsPerCycle": 21,
    "uvlmWakeRows": 96,
    "aeroelasticStiffnessScale": 5.0,
    "aeroelasticScale": 10.0,
    "aeroelasticFreeWake": True,
    "uvlmFreestreamMps": 0.45,
}

PUBLICATION_SOLVER = {
    "aeroelasticBackend": "ptera_uvlm",
    "aeroelasticSpanwisePanels": 12,
    "aeroelasticChordwisePanels": 6,
    "aeroelasticCycles": 4,
    "aeroelasticStepsPerCycle": 21,
    "aeroelasticWakeRows": 96,
    "uvlmSpanwisePanels": 12,
    "uvlmChordwisePanels": 6,
    "uvlmCycles": 4,
    "uvlmStepsPerCycle": 21,
    "uvlmWakeRows": 96,
    "aeroelasticStiffnessScale": 5.0,
    "aeroelasticScale": 10.0,
    "aeroelasticFreeWake": True,
    "uvlmFreestreamMps": 0.45,
}


def solver_mesh_label(solver: dict, *, compact: bool = False) -> str:
    span = int(solver["aeroelasticSpanwisePanels"])
    chord = int(solver["aeroelasticChordwisePanels"])
    cycles = int(solver["aeroelasticCycles"])
    steps = int(solver["aeroelasticStepsPerCycle"])
    wake = int(solver["aeroelasticWakeRows"])
    sep = "x" if compact else r"\times"
    backend = str(solver.get("aeroelasticBackend") or "").strip().lower()
    if backend in {"uvlm", "ptera_uvlm", "ptera-unsteady-uvlm", "ptera_unsteady_uvlm"}:
        return (
            f"{span}{sep}{chord}, {cycles} cycles, {steps} steps/cycle, "
            f"wake cap {wake}, prescribed geometry"
        )
    stiffness = float(solver["aeroelasticStiffnessScale"])
    return (
        f"{span}{sep}{chord}, {cycles} cycles, {steps} steps/cycle, "
        f"wake cap {wake}, stiffness x{stiffness:g}"
    )


UPDATED_ARTICLE_LABEL = solver_mesh_label(UPDATED_ARTICLE_SOLVER)
UPDATED_ARTICLE_LABEL_COMPACT = solver_mesh_label(UPDATED_ARTICLE_SOLVER, compact=True)
PUBLICATION_LABEL = solver_mesh_label(PUBLICATION_SOLVER)
PUBLICATION_LABEL_COMPACT = solver_mesh_label(PUBLICATION_SOLVER, compact=True)
