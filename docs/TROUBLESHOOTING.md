# Troubleshooting

Use these checks from the repository root. Report the exact command, Python
version and error message when requesting help. Keep source-verification and
actual numerical-simulation results separate.

## Git or ZIP extraction reports a filename is too long

The archived source tree contains long relative paths. On Windows, use a short
writable destination and clone with long-path support from the start:

```powershell
git clone -c core.longpaths=true -c core.autocrlf=false https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources.git C:\RIE
```

A ZIP extractor must also support those paths. Do not rename or flatten files
inside the archive: drivers and source records depend on the original layout.
The selected Python runtime and Windows must be able to open the resulting
paths, not only Git.

## Git reports “dubious ownership” on a removable drive

Some removable filesystems do not record Windows ownership. First confirm that
the checkout is the one you intentionally created. Trust only that specific
directory for the command, for example:

```powershell
git -c safe.directory=F:/RIE -C F:/RIE status
```

Change `F:/RIE` to your actual checkout. Do not set `safe.directory=*` globally.
You can instead clone to an owned NTFS directory. This is a Git ownership issue,
not a scientific-source verification failure.

## PowerShell refuses to activate the virtual environment

Activation is optional. Use the virtual environment's Python directly:

```powershell
& .\.venv\Scripts\python.exe -B tools/verify_source.py
```

This does not require changing a machine-wide execution policy.

## `ModuleNotFoundError` after a dependency installation

Confirm that installation and execution use the same interpreter:

```powershell
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m pip --version
```

On Linux/macOS, use `.venv/bin/python` for both. Install only the requirements
for the entry point you are actually running. The static source verifier uses
the standard library and does not need Ptera, NumPy, SHARPy or Docker.

For archived imports such as `scripts`, `experiments` or
`hummingbird_simulator`, inspect the documented entry point and its original
path assumptions. Installing an unrelated package of the same name or the
latest PyPI Ptera does not resolve a source-bound historical layout.

Errors naming `pyvista`, `vtk`, `mujoco` or `webp` can occur even in headless
rigid mode: the preserved Ptera geometry/problem modules import those packages
eagerly. Install the complete 11-pin `examples/requirements.txt` with the same
interpreter. Do not replace missing libraries with dummy modules or modify the
frozen imports to make a smoke test pass. Importing MuJoCo does not mean that
this example runs a free-flight model.

## `No matching distribution found` while installing requirements

Check the selected Python version, operating system and architecture. The
paper's host was Python 3.13.7. The historical lock file and the observed
installed-version list are different snapshots; neither is an independently
tested installer for every platform. Do not silently mix their versions.

Use the requirements supplied with the portable example when running that
example. A different dependency set is a new execution environment; record it
instead of labelling it identical to the paper host.

## The output directory already exists

Choose a new path, for example `--output outputs/minimal-2`. The example refuses
to overwrite an existing directory, including a failed or partial run. Inspect
that run's `summary.json` and console error before starting a separate test.
Use `--debug` when you need a traceback. Do not edit a partial result into a
successful-looking summary.

## The example exits successfully but I want to check its numerical output

Run the output checker against the directory you just generated:

```powershell
& .\.venv\Scripts\python.exe -B examples/check_output.py outputs/minimal --expected-frames 12
```

For a coupled run, use its own output path. The saved files include the load
CSV/plot, native frame records, configuration and summary, plus structural
quarter-step records and the owned worker's closure information in coupled
mode. A source-hash check alone does not verify these solver outputs.

For `--steps 12`, expect 12 recorded frames across 11 integration intervals
(0.011 s). A 12-frame smoke test is not a complete settled flapping cycle or a
reproduction of the paper's converged same-time Native-F5 calculation.

## Source verification reports a missing or changed file

Run the check on a complete fresh download. Keep `.gitattributes` intact and do
not let an editor or formatter rewrite archived files or line endings. Restore
an accidentally changed file from the release before repeating the check.

The original file hashes are part of scientific provenance. Do not update the
expected hashes to hide an unexplained change, and do not disable a source
guard merely to make a driver start. New portable wrappers can be added
separately without modifying the frozen sources.

## The verifier reports invalid-escape `SyntaxWarning` messages

The current archived Python files have five known invalid-escape warnings and
zero syntax errors in the checked Python 3.13 environment. Warnings are listed
separately in the JSON output. Confirm the final `passed` value and actual exit
code. Warnings are not numerical-solver results, and a passing parse check
does not establish that a solver ran.

## Docker commands cannot connect to an engine

Start the intended Docker engine and check `docker version` and
`docker info --format "{{.OSType}}"`. For this SHARPy workflow the container
operating system must be Linux. On Windows, check Docker Desktop's WSL2/Linux
container configuration. Do not stop other people's containers or workloads to
make a test start.

## Docker reports an unknown image manifest or denied image access

Check whether the supplied pin is a registry digest or only a local image ID.
Do not replace an unavailable pinned image with the mutable `main`/`latest` tag
and claim an equivalent paper result. A historical image export or separately
verified distribution may be required. The source release does not include
Docker Desktop, WSL2 or the SHARPy runtime image.

## A historical driver asks for `D:\A_paper_revision_RIE` or closed-reference files

That driver retains the original author's layout and source/evidence guards.
This is different from downloading an installable GUI. Do not blindly replace
every path inside `paper_source_tree/`, and do not reuse old case IDs or owner
records. Use a separately documented portable entry point, or reconcile a new
working copy against the original branch and required external evidence.

The public source repository intentionally excludes bulk raw trial records,
large generated tables, native CFD fields and installed runtimes. Check the
exclusion manifest before assuming a missing external file is a broken download.

## An old command requests a long run or resumes an existing identity

Do not launch it blindly. The recorded reproduction commands describe past
campaigns, including wall budgets measured in hours and completed identities.
A new machine needs fresh outputs and ownership. Keep failed and partial cases
distinct rather than relabelling them as completed reproductions.

## There is no flight animation or a Fluent/Workbench project

The paper release concerns a fixed-vehicle wing calculation, not the later V5
MuJoCo hovering/path-planning simulator. ANSYS Fluent is a separate licensed,
one-way downstream replay workflow; no Workbench project or ANSYS installation
is fabricated by this source release. The README's figure previews are retained
paper illustrations and recorded results, not a promise that every example is
a GUI or a complete free-flight simulation.
