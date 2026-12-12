# Setup and running the paper source release

This repository contains the paper's fixed-vehicle wing-calculation sources.
Use a fresh checkout and a fresh Python environment. The existing
`paper_source_tree/` is an archival scientific source tree; its historical
campaign commands are not a portable installer or a ready-to-resume job.

For an interface without simulation commands, use the new [desktop GUI](GUI.md).
On Windows, double-click `Launch_GUI.pyw` or `Launch_GUI.cmd`, then prepare the
environment and run from its controls. The steps below remain available for
command-line use and detailed dependency setup.

## 1. Download the repository

Git is recommended because it preserves the layout and lets you update the
release. On Windows, choose a short writable destination and enable long paths:

```powershell
git clone -c core.longpaths=true -c core.autocrlf=false https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources.git C:\RIE
Set-Location C:\RIE
```

If `C:\RIE` is not writable, choose another short directory. The archived tree
contains long filenames: enabling Git's long-path handling does not change
Windows' operating-system settings. The checkout must be accessible to Python
as well. The root `.gitattributes` preserves scientific source bytes and line
endings.

On Linux or macOS:

```bash
git clone https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources.git RIE
cd RIE
```

You can also use GitHub's **Code → Download ZIP**, or download
[`main.zip`](https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources/archive/refs/heads/main.zip).
Extract the whole ZIP, keep its relative directories intact, and open a terminal
in the extracted repository root. On Windows, a short extraction destination
helps avoid the same path-length problem. A ZIP download has no Git history;
`git pull` is not available in that copy.

## 2. Create an isolated Python environment

The recorded paper host used Python **3.13.7**. Start with Python 3.13 for the
public example's environment rather than reusing a copied author virtual
environment. Exact dependency versions used by a tested example should be
installed from that example's requirements, not inferred from a version string
on an installed Ptera package.

Windows PowerShell:

```powershell
py -3.13 -m venv .venv
& .\.venv\Scripts\python.exe --version
```

Linux or macOS with Python 3.13 installed:

```bash
python3.13 -m venv .venv
.venv/bin/python --version
```

The commands in this guide use the environment's Python executable directly.
Activating the environment is optional, so PowerShell's activation-script policy
does not need to be changed.

## 3. Install and run the small aerodynamic example

You can inspect the command-line options before installing its dependencies:

```powershell
& .\.venv\Scripts\python.exe -B examples/run_minimal_simulation.py --help
```

Install the portable example's dependencies into the fresh environment:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r examples/requirements.txt
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -B examples/run_minimal_simulation.py --mode rigid --steps 12 --output outputs/minimal
& .\.venv\Scripts\python.exe -B examples/check_output.py outputs/minimal --expected-frames 12
```

Linux or macOS command form:

```bash
.venv/bin/python -m pip install -r examples/requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -B examples/run_minimal_simulation.py --mode rigid --steps 12 --output outputs/minimal
.venv/bin/python -B examples/check_output.py outputs/minimal --expected-frames 12
```

The `rigid` mode is a short, headless aerodynamic calculation using the retained
Ptera kernels and prescribed wing motion. It needs no Docker, SHARPy calculation,
ANSYS installation or display window. The preserved Ptera modules nevertheless
import PyVista/VTK, MuJoCo and WebP eagerly, so those packages must be installed
even in headless rigid mode. Installing/importing MuJoCo does not mean that the
example integrates flight dynamics.

This is a new portable demonstration, separate from the frozen historical study
drivers. Its output directory is newly generated; it does not resume or
overwrite an archived paper case. Use a new output directory for another run,
for example `outputs/minimal-2`; an existing output directory is rejected.

With `--steps 12`, the example records 12 frames and 11 one-millisecond
integration intervals, spanning 0.011 s. This is a smoke test, not a settled
flapping-cycle result or reproduction of every paper figure. Read the execution metadata
for the actual mode, time interval and solver outcome. An actual successful
solver invocation and numerical output are required to call this example run;
passing only the source verifier below is insufficient.

Use `--mode coupled` only after the Docker/SHARPy prerequisites below are ready:

```powershell
& .\.venv\Scripts\python.exe -B examples/run_minimal_simulation.py --mode coupled --steps 12 --output outputs/minimal-coupled
& .\.venv\Scripts\python.exe -B examples/check_output.py outputs/minimal-coupled --expected-frames 12
```

On Linux, substitute `.venv/bin/python`. This requests a short genuine coupled
Ptera–SHARPy calculation. A rigid run must not silently replace a failed coupled
run. Check the reported engine mode and actual outcome before describing it as
a coupled simulation.

The small coupled example is an explicit cold-start demonstration: an
aerodynamic load is held through four structural quarter steps and the beam
response updates the following wing geometry. It does not implement the full
paper's converged same-time Native-F5 trial iteration. Its outputs must not be
labelled a numerical reproduction of those Native-F5 results.

### Adjust wing and motion settings

The [desktop GUI](GUI.md) exposes the following options without typing commands.
The equivalent CLI selects a complete archived planform and overrides motion:

```text
python -B examples/run_minimal_simulation.py --wing-case Curve_Example_105_SpanOnly --frequency-hz 22 --flap-amplitude-deg 60 --twist-amplitude-deg 18 --camber-scale 0.5 --stiffness-scale 3 --mode rigid --steps 12 --output outputs/wing105
```

Use your `.venv` Python executable as in the preceding examples. Omitted motion
options retain the selected fixture's values: the 70 mm baseline uses 25 Hz,
55° stroke amplitude and 24° twist; the 105 mm design uses 25 Hz, 80° and 24°.
The camber default is 0.35 and effective stiffness default is 4.285714285714286.
The stiffness scale affects coupled mode only. Input bounds and their meaning
are listed in the GUI guide. These are short fixed-rig tests; input flexibility
does not establish valid settled loads for every combination.

The GUI also passes `--cancel-file` with an owner-created marker path. A stop
request is checked at safe native boundaries, preserves partial output and
closes the run's own structural worker. Cancelled runs exit 130 and cannot pass
the completed-output checker. An in-progress native request can take time to
return before cancellation is handled.

### Generated files and checks

The chosen output directory contains:

- `configuration.json`: mode, parameters and execution settings.
- `frames.jsonl`: recorded native frame data.
- `loads.csv`: numerical aerodynamic load history.
- `loads.png`: headless plot of the calculated loads.
- `summary.json`: actual completion/failure state, frame count and diagnostics.
- `structural_intervals.json`: structural quarter-step records; actual SHARPy
  advances are present in coupled mode.
- `worker_ownership.json` in coupled mode: the owned structural worker and
  its closure evidence.

`examples/check_output.py` checks the saved output independently of the run's
console message. Keep a failed or partial output for diagnosis rather than
overwriting it. To see options or request a traceback, use the example's
`--help` or `--debug` option.

### Tested scope

The public GitHub ZIP at engine commit
`bd0480413aba64264350523c550c93a1beb90778` was downloaded anonymously and
extracted into a new directory. A separate Python **3.13.7** Windows virtual
environment installed all 11 direct pins in one pass, without system-site
packages; `pip check` passed. Both rigid and coupled examples then completed
with CLI exit 0 and passed the independent output checker. Python isolation
and an audit hook blocked access to the original private project folders.

- Each mode completed 12 native frames over 0.011 s.
- Coupled mode completed 44 paired SHARPy quarter advances (88 individual
  wing-beam advances), with nonzero beam-Z response and owned-worker exit 0.
- Fresh GitHub-hosted Windows rigid, Linux rigid and Linux coupled jobs all
  passed. See the [verified CI run](https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources/actions/runs/48819777683).

[Validation details](VALIDATION.md) and [machine-readable evidence](VALIDATION_RESULTS.json)
record the tested engine commit and script hashes. These checks establish the
small example's download-and-run functionality, not full paper reproduction,
numerical convergence or physical/flight qualification. macOS command forms
are provided, but macOS native execution has not been tested.

## 4. Check the downloaded scientific sources

No packages, Docker or display server are needed for the offline source check.
From the repository root:

```powershell
& .\.venv\Scripts\python.exe -B tools/verify_source.py
```

On Linux or macOS:

```bash
.venv/bin/python -B tools/verify_source.py
```

A successful check exits with code `0` and reports `"passed": true`, all 2,727
archived files and all 1,905 required scientific bindings present. The number of
release-authored files can grow as documentation and examples are added.
The archived Python source currently has five invalid-escape `SyntaxWarning`
messages; these are reported separately from syntax errors.

This step checks file bytes and Python syntax. It does **not** calculate
aerodynamic loads, run SHARPy, open ANSYS Fluent, or reproduce the paper's
results. The images already in the README are retained author figures, not
outputs generated by this check.

## Dependency records: which list to use

- `examples/requirements.txt` pins the portable example's NumPy 2.3.2, Numba
  0.63.0, SciPy 1.16.1, Matplotlib 3.10.5, threadpoolctl 3.5.0, tqdm 4.66.3,
  PyVista 0.47.0, VTK 9.6.2, MuJoCo 3.8.0, WebP 0.4.0 and fonttools 4.63.0.
  PyVista/VTK and MuJoCo/WebP are required by eager imports in the preserved
  modules, even though the example opens no GUI and integrates no free-flight
  MuJoCo model. Do not remove them merely because the run is headless.
- `external_context/ENVIRONMENT_PINS.json` records the paper host and observed
  distribution versions. That environment included NumPy 2.3.2, SciPy 1.16.1,
  Numba 0.63.0 and Matplotlib 3.10.5.
- `external_context/requirements.observed_versions.txt` is an observation of
  installed metadata. It is not proof that every listed wheel installs on a new
  operating system, and not every package is needed by a small headless example.
- The archived donor `requirements.lock.txt` is a separate snapshot, with
  different versions, including NumPy 2.5.2, SciPy 1.18.1 and Numba 0.67.0. Do
  not combine it with the observed list and describe the result as the tested
  paper environment.
- The paper uses a patched Ptera source snapshot. Installing the latest
  `pterasoftware` package from PyPI does not substitute for those exact sources.

The scientific files and their notices are preserved. New portable entry points
belong outside `paper_source_tree/`; edits to frozen source files would change
the source identities that the original case records depend on.

## Coupled Ptera–SHARPy calculations

A coupled calculation additionally needs an operational Docker engine with
**Linux containers** and the explicitly selected SHARPy distribution. A full
historical paper calculation also needs that branch's original runtime,
inputs and source guards. On Windows, Docker Desktop
typically uses its WSL2 backend. Native Linux can use Docker Engine. macOS also
needs a supported Linux-container backend; this release makes no native macOS
execution claim.

The following are diagnostic commands; they do not run a simulation:

```text
docker version
docker info --format "{{.OSType}}"
```

The second command should report `linux` for this workflow. A Docker CLI on the
PATH alone does not establish that its engine is running or that the required
image is installed.

Pull the recorded SHARPy Linux/amd64 distribution before the coupled example:

```text
docker pull ghcr.io/imperialcollegelondon/sharpy@sha256:638f4ef8764a0f5e189f992ad18053b9390f53b093836bb3ad7884372e547c2f
```

This is the distribution manifest digest, as checked against the retained OCI
manifest audit. Its configuration digest is separately recorded as
`sha256:723be496809ae4a78478da62763d14c14f191fce08b38f56783a56b26fa62220`.
Do not substitute the mutable `main` or `latest` tag and claim the same runtime.
The public source repository does not bundle the image; pulling it needs
network access and sufficient Docker storage. Confirm the actual pulled image
and example outcome on the target machine before claiming a coupled run.
The pinned registry manifest was retrieved anonymously during the candidate
validation; a personal GitHub credential is not a prerequisite for reading that
public manifest.

ANSYS Fluent is an optional downstream, one-way replay workflow in the paper.
It needs a separate authorized ANSYS installation, its own inputs and UDF build
tools. It is not a prerequisite for inspecting the source release or for a
Ptera-only aerodynamic example. MuJoCo is installed to satisfy preserved eager
imports; its later flight-integration use is a separate project. This example
does not establish hovering or invoke that free-flight integration.

## Reproducing a complete paper study

Read `README_EDITOR_SIMULATOR_SOURCES.txt`, the exact case/configuration files
and their source bindings before selecting a study. The original branches use
absolute author-machine paths, independently guarded reference records and
fresh-case admission. Existing completed run IDs, containers, process IDs and
leases must not be resumed on someone else's computer.

Some large accepted/trial recordings, generated motion tables, native Fluent
fields and runtime exports are deliberately outside ordinary Git source
distribution. See `provenance/EXCLUDED_ARCHIVE_MEMBERS.json` and the paper's data
availability statement. A successful source check or short example does not
prove every full archived study can run from the public repository alone.

Keep original archived evidence unchanged. Any relocated native execution
requires its own new outputs, environment/source record and numerical checks.
Do not repair a failed source guard by deleting it, silently replacing Ptera
with a newer package, or changing physical signs or success thresholds.

For specific failures, see [Troubleshooting](TROUBLESHOOTING.md).
