# ‘PteraSoftware–SHARPy’ framework for deformation-informed hummingbird wing design

Research source release accompanying the Results in Engineering paper.
Repository: https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources

**Start here:** [Desktop GUI](docs/GUI.md) · [Setup guide](docs/SETUP.md) · [Small runnable example](examples/run_minimal_simulation.py)
· [Troubleshooting](docs/TROUBLESHOOTING.md) · [Validation results](docs/VALIDATION.md)

## Open the desktop GUI

On Windows, install Python 3.13 with Tcl/Tk, extract this repository, and
double-click **Launch_GUI.pyw** (or **Launch_GUI.cmd**). Click **Prepare
environment**, choose a 70 mm or 105 mm wing, adjust the flapping settings, and
run the calculation. View signed load plots and replay the calculated wing mesh
and wake inside the window. Coupled mode uses real SHARPy beams and requires
Docker. [GUI guide and limits](docs/GUI.md).

The GUI controls the portable fixed-body example below. It is separate from
the later V5 hovering/path-control simulator. Python and native dependencies
remain prerequisites; the launcher prepares an isolated local environment.

## Run a small example

The portable example runs genuine two-wing UVLM aerodynamics, with an optional
live SHARPy structural coupling. It uses the preserved kernels through a new
repository-relative entry point; it does not resume historical campaigns.

Windows PowerShell, from a short writable directory:

```powershell
git clone -c core.longpaths=true -c core.autocrlf=false https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources.git RIE
Set-Location RIE
py -3.13 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r examples/requirements.txt
& .\.venv\Scripts\python.exe -B examples/run_minimal_simulation.py --mode rigid --steps 12 --output outputs/minimal
& .\.venv\Scripts\python.exe -B examples/check_output.py outputs/minimal --expected-frames 12
```

Open `outputs/minimal/loads.png` for the signed-load plot. The same directory
contains `loads.csv`, `frames.jsonl`, `configuration.json` and `summary.json`.
Output directories are never overwritten: choose a new name for another run.
The [setup guide](docs/SETUP.md) includes Linux/macOS command forms and the
Docker-backed `--mode coupled` example. That mode advances two real SHARPy beams.

This coarse 12-frame cold-start example is a runnable engine demonstration,
not a reproduction of every paper result, a convergence study or a flight test.
The original paper campaigns have separate historical data and source guards.

**Download-and-run checks passed:** an anonymous public ZIP in a clean Windows
environment ran both modes with private author folders blocked. Fresh
GitHub-hosted Windows rigid, Linux rigid and Linux coupled jobs also passed.
See the [tested scope and CI evidence](docs/VALIDATION.md).

**Paper:** [Read on ScienceDirect](https://www.sciencedirect.com/science/article/pii/S2590123026055106)
| [DOI: 10.1016/j.rineng.2026.114503](https://doi.org/10.1016/j.rineng.2026.114503)

An, J., Zou, J., Nan, Y., Lakany, H., Luo, Y., Zhu, Y., & Chen, Y. (2027).
*Results in Engineering, 33*, 114503. The issue year is 2027; the DOI contains 2026.

## Framework preview

![Surface reconstruction schematic showing the prescribed geometry, mapped beam response and aerodynamic update](docs/images/surface-reconstruction.png)

*Schematic surface reconstruction: prescribed cambered geometry, mapped beam
response and the resulting aerodynamic surface. Shapes and arrows illustrate
the method; they are not measured deformation.*

## What this repository contains

This is the paper's **fixed-vehicle coupled wing-design code**, based on the
verified `Simulator_Source_and_Inputs_Rev65_v2.zip` archival delivery. It is not
the later V5 MuJoCo hovering/path-control simulator. A new desktop GUI wraps the
portable example; it is separate from the archived study interfaces.
Rev66 changed authorship/declarations, while retaining the scientific
results; the November journal packaging also retained those results.

The original `paper_source_tree/` relative layout and scientific file bytes are
preserved. Patched PteraSoftware, two persistent effective SHARPy beam interfaces,
force/moment and virtual-work transfer, BDF2/telemetry branches, same-time coupling,
elastic-rate variants, case inputs and study sources retain their distinct
identities. The upstream Ptera version string alone does not identify the
patched paper implementation.

The selected tree contains **2,727 archived files** and retains all **1,905
source-guard-required scientific bindings** identified in the archived audit.
That claim concerns the selected file bindings, not all raw study data or a new
solver validation. `provenance/RELEASE_CONTENTS.json` gives every selected file's
archive path, original source path, byte size and SHA256.

## Recorded wing loading and wake

![Recorded Native-F5 wing loading and UVLM wake in oblique, top and front views](docs/images/wing-loading-and-wake.png)

*Recorded Native-F5 state at 0.470 s, cycle 12, phase 270°. Wing colours show
signed normal-load density; wake colours show age. This fixed-rig calculation
uses zero physical ambient velocity and prescribed wake-marker transport
(0, 0, −2) m/s. It is a UVLM result, not a viscous flow-field visualization.*

These unmodified author-original figure previews accompany the linked article
and are credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See [image attribution and provenance](docs/images/README.md). The figure licence
is separate from the MIT licence for code.

## Inspect and verify without running a solver

Use Python 3.13, the tested setup target, with its standard library only:

```text
python -B tools/verify_source.py
```

The verifier checks byte hashes, selected/excluded coverage, all required
scientific bindings and Python syntax. It imports no archived payload modules,
starts no native solver, creates no process ownership and needs no Docker.
Known invalid-escape SyntaxWarnings are reported separately from parse errors.

On Windows, use a short checkout directory and enable Git's long-path support:

```text
git clone -c core.longpaths=true -c core.autocrlf=false https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources.git C:\RIE
```

The repository's `.gitattributes` preserves original line endings and scientific
file hashes. Windows and the chosen Python runtime must also support the long
paths used by this archived tree; this repository changes no operating-system
settings. These checkout settings are separate from native-solver portability.

## Find the relevant implementation

- `paper_source_tree/Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/01_sources/donor_native/`: patched aerodynamic code, source notices, geometry/frame/load maps and structural transport.
- The adjacent `02_simulator/.../hummingbird_simulator/revision_native/`: the paper's native fixed-vehicle configuration and kinematics port, not a full independent GUI distribution.
- `paper_source_tree/Simulation_Refinement_20261015/coupling_refinement/`: separately frozen v1/v2/v3 interfaces, elastic-rate/long/time-step and numerical-study branches.
- The Nan, controlled-comparison, stiffness and Fluent/UDF subtrees retain their own case identities and limitations.
- `external_context/`: recorded environment pins, requirements, policies and historical reproduction-command context.
- `README_EDITOR_SIMULATOR_SOURCES.txt`: original archival source-map and detailed scope notes.

## Execution and scientific limits

The new `examples/` route is separate from the archived campaign launchers.
Many historical drivers contain original absolute `D:` paths, strict source
bindings and completed ownership identities. Do not run old recorded commands
blindly or replace all paths inside sealed sources/receipts. Relocation requires
a separately qualified working copy with fresh inputs, output/owner identities
and source/environment checks. The portable demonstration does not supply those
missing campaign references or establish Fluent reopening, a UDF rebuild,
paper-result reproduction or portability of the archived GUI applications.

SHARPy remains an external digest-pinned Linux container; Python/runtime records
are dependency evidence, not redistributed installers. Install authorized host
dependencies separately. No ANSYS binaries or licence material are included.

The effective structural model does not identify complete membrane/rod mechanics
or establish matched physical validation. The paper's failed, partial and
provisional studies remain distinct; source packaging does not repair missing
historical evidence or numerical convergence.

## Data, omissions and retained fixtures

`provenance/EXCLUDED_ARCHIVE_MEMBERS.json` explicitly lists every omitted member
of the source archive and its reason. Bulk generated motion headers/arrays,
nested historical ZIPs, native campaign fields and operational records are not
ordinary Git source payloads. Large Fluent case/data files and the optional Docker
export remain in the separate author archive and are not in this repository.
This repository does not claim that all data needed for every archived run are
present or that the historical campaign drivers can execute without external
retained evidence. Use the new portable example for the small self-contained run.

Seven small source-required regression fixtures are deliberately retained: one
9.8 MB compressed accepted-frame reference and six tiny numeric NPY files.
The directory name `Reviewer_Remaining_Evidence` for six of those numerical
fixtures is historical: the files are regression arrays, not reviewer
correspondence. Some fixture bytes repeat under different guarded paths; retain
those paths to preserve the original source bindings. See
`provenance/REGRESSION_FIXTURES.json` for their purpose and exact hashes.

## Licence and citation

Original author/custom code and release tooling are available under the MIT
License in `LICENSE`, as authorized by PolyBlank2023 on 11 December 2026.
Third-party components retain their existing licences, including PteraSoftware
MIT, CMOcean MIT and Liberation Fonts SIL OFL 1.1. Their notices remain
byte-for-byte intact; `THIRD_PARTY_NOTICES.md` identifies them.
`LICENSE_STATUS.md` explains scope and the older archived packaging notes that
predate this licence authorization.

For citation, use **‘PteraSoftware–SHARPy’ framework for deformation-informed
hummingbird wing design**, *Results in Engineering, 33* (2027), 114503,
[doi:10.1016/j.rineng.2026.114503](https://doi.org/10.1016/j.rineng.2026.114503).
See `CITATION.bib` for a BibTeX entry and `provenance/PAPER_METADATA.json` for the
verified Crossref metadata. That DOI identifies the article; this source
repository has not been assigned a separate DOI.
