# Wing laboratory: no command-line simulation controls

The desktop GUI edits the portable example's parameters, runs the real native
calculation and displays its recorded results. It uses Python's standard Tk
interface; there is no web server, account or separate GUI framework to install.

## Open it on Windows

1. Install **Python 3.13, 64-bit**, with **Tcl/Tk** and the **Python Launcher**
   from [python.org](https://www.python.org/downloads/). The official Python
   installer includes the Tk option; see the
   [Python Windows guide](https://docs.python.org/3.13/using/windows.html).
2. Download this repository using **Code → Download ZIP**, extract the whole
   archive to a short writable folder, and keep all its subfolders together.
   A Git clone also works. Do not run the launcher from inside the ZIP.
3. Double-click **Launch_GUI.pyw** in the repository root. If Windows associates
   it with another Python version or an editor, double-click **Launch_GUI.cmd**.
4. Click **Prepare / repair environment**. The GUI creates the local `.venv` and installs
   the pinned example requirements. This first step needs Internet access and
   disk space for the numerical dependencies, including VTK and MuJoCo. Its
   actual installer output appears in the log. Wait for setup to finish.
5. Select a wing and edit its settings. Start with **rigid** mode and **12 frames**,
   then click **Run simulation**. The GUI remains responsive during calculation.
6. Inspect the completed result, load plot and recorded wing/wake frames. Each
   run has its own directory under `outputs/gui/`; earlier runs are retained.

No terminal command is needed for these steps. Python itself is a prerequisite;
this source release is not a standalone Windows executable installer.

On Linux or macOS, install Python 3.13 with Tk support, then open the launcher
with that Python, or run `python3.13 -B -m gui` from the repository root.
Some Linux distributions package Tk separately as `python3-tk`. The desktop GUI
is visually tested on Windows; macOS native execution remains untested.

## What can be changed

| Setting | Meaning |
| --- | --- |
| Wing design | Archived 70 mm S6 baseline or the 105 mm span-only design, including their actual planform control points |
| Flapping frequency | 1–40 Hz |
| Stroke amplitude | 1–85 degrees, sinusoidal half-amplitude |
| Twist amplitude | 0–85 degrees, prescribed wing twist half-amplitude |
| Camber scale | 0.01–1, the example's prescribed membrane-shape flexibility parameter |
| Beam stiffness scale | 0.1–20, effective SHARPy beam stiffness; active only in coupled mode |
| Frames | 2–96 recorded native states, including the initial state |
| Mode | Rigid prescribed shape, or genuine two-beam SHARPy structural feedback |

These ranges bound this demonstrator's input controls. They do not establish
numerical convergence or physical validity throughout the range. A design
change uses the complete selected fixture; it does not stretch only a span
label. The completed result records the settings actually used. Editing the
form afterwards does not change an older result.

## Read the results

The body is fixed. Mesh positions and wake geometry come from the recorded
Ptera frames; the viewer does not animate a fabricated flight path. Wing colours
represent **signed normal force divided by panel area, in Pa**. They are a
panel load-density visualization, not a measured pressure field. The wake is a
UVLM vortex-sheet mesh with prescribed marker transport, not a full viscous
flow-field simulation.

Loads retain their signs and include separate left/right results. The plot shows
the short native load history. A completed run also undergoes the independent
recorded-output consistency check. Failure, cancellation and incomplete output
are reported separately; a failed coupled run is never replaced with rigid
results. The output folder contains the configuration, JSONL frames, CSV loads,
PNG plot, summary and structural receipts.

The native aerodynamic interval is **1 ms**. Twelve frames cover **0.011 s**;
96 frames cover **0.095 s**. Playback is slowed for inspection. These short,
coarse cold-start calculations are engine demonstrations, not settled lift
predictions, hover tests or complete paper reproductions. Increasing the frame
count does not establish convergence.

## Coupled mode

Install and start Docker with Linux containers, then click **Recheck** and
**Prepare SHARPy image**. This downloads the digest-pinned public image, or
verifies the existing image without downloading it again. Docker installation
itself is a host prerequisite; the GUI does not install Docker or change its
settings. [SETUP.md](SETUP.md) also gives the command-line image setup.
The GUI checks Docker before running coupled mode. It advances two actual beams
through four structural quarter steps per aerodynamic interval, then feeds
the successor deformation back to the mesh. It uses the same explicit example
coupling as the command-line route, not the paper's full converged same-time
iteration.

The GUI only cancels its own run. Cancellation requests are checked at safe
solver boundaries, so a native solve or Docker request can finish before it
takes effect. Keep the window open until cleanup completes. It does not stop
Docker Desktop or unrelated containers.

## If it cannot run

- **Nothing opens:** try `Launch_GUI.cmd`; check `outputs/gui-launch-error.txt`.
  Reinstall Python 3.13 with Tcl/Tk if Tk is missing.
- **Setup fails:** read the install log, check Internet access and free disk
  space, and retry preparation. Packages are installed locally in `.venv`.
- **Low Windows memory reserve:** free memory or increase available commit
  capacity through your normal system administration, then retry. The GUI
  requires at least 2 GiB of available commit before a native calculation.
- **Docker missing:** use rigid mode, or install/start Docker and prepare the
  exact image. Coupled mode never silently falls back.
- **Calculation fails:** keep its output directory and inspect the error log
  and `summary.json`. Wider input ranges or more frames can expose native
  numerical limits. A failed result is not a design recommendation.

For command-line equivalents and dependency details, see [SETUP.md](SETUP.md).

## Checks included in this release

Twenty-seven standard-library regression checks cover parameter bounds, fixture
geometry preservation, cancellation, isolated installation, job ownership,
saved-result consistency and native widget construction. The Windows visual
check loaded a real completed coupled recording, displayed its wing/wake mesh
and load plot, and independently verified all twelve saved frames.

The [continuous native checks](https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources/actions/workflows/native-example.yml)
also prepare a fresh `.venv` through the same desktop job service and run actual
engines. Windows rigid mode exercises the 105 mm wing at 22 Hz with changed
stroke, twist and camber; Linux rigid and coupled modes exercise the baseline.
Read the latest run's actual conclusion for current pass/fail status. Tk tests
skip when no display exists; pure field-mapping tests and native jobs still run.

All three native jobs passed in [run 48902547295](https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources/actions/runs/48902547295),
testing engine commit `15eeb45dc19dedfaa49ef2b3f7998c0f064fdf44`. That run
included 26 regression tests; the subsequent failure-label regression brings
the locally passing suite to 27. The solver, job service and requirements are
unchanged by that display correction. [Exact validation record](GUI_VALIDATION.json).
