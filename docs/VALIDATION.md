# Download and execution checks

The subsequent [desktop GUI](GUI.md) adds editable parameters, recorded mesh/wake
playback and saved-result inspection. Its regression and integration scope is
documented in that guide. The current workflow prepares and runs the native
example through the same job service as the GUI. The specific earlier evidence
below remains tied to its recorded engine commit.

The portable example passed fresh-download and fresh-environment checks,
separately from the original author's installed simulation environments.
The tested engine commit is `bd0480413aba64264350523c550c93a1beb90778`.
See [machine-readable results](VALIDATION_RESULTS.json) for exact script hashes.

## Windows native checks

On 11 December 2026, the updated public GitHub ZIP was downloaded anonymously
and extracted to a new directory. A separate new virtual environment used
Python 3.13.7 without system-site packages and installed the pinned example
requirements in one pass. The example was run directly from that download,
without overlaying files from the working project. Python isolation mode (`-I`)
and disabled user-site imports kept the author environment out of import
resolution; an audit hook blocked access to original private project roots.

The following public-download checks completed with actual CLI exit code zero:

- Rigid-wing mode: 12 native aerodynamic frames over 0.011 s, finite nonzero
  signed loads, separate left/right wing outputs and a generated load plot.
- Coupled mode: the same 12 aerodynamic frames, 44 paired SHARPy structural
  substeps (88 individual wing-beam advances), nonzero beam-Z displacement and
  clean exit of the example's own SHARPy worker.
- `pip check`: no broken requirements.

The coupled run's maximum beam-Z displacement was approximately 0.158 mm.
These are short cold-start execution checks, not converged design results.
The calculation uses a fixed rig, coarse 4 × 2 panels per wing, two beam elements,
1 ms aerodynamic intervals and four 0.25 ms structural substeps per interval.
Loads are held across each interval and successor beam-Z geometry updates the
aerodynamic surface. It does not reproduce the full same-time-iterative
Native-F5 campaign or establish flight/physical validation.

Initial clean-environment attempts exposed the frozen Ptera package's eager
imports of PyVista/VTK, WebP and MuJoCo. The final example requirements include
those real dependencies. They are installed even in rigid mode; this does not
mean that the example integrates MuJoCo flight dynamics.

## Public continuous checks

[GitHub Actions](https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources/actions/workflows/native-example.yml)
checks fresh hosted environments for Windows rigid mode and Linux rigid/coupled
modes. Each job creates its own virtual environment, checks preserved source
bytes, runs the actual example and validates the resulting frames, loads and
structural receipts. Compact outputs are retained as workflow artifacts.
All three jobs passed in [run 48819777683](https://github.com/PolyBlank2023/RIE-Hummingbird-Aeroelastic-Sources/actions/runs/48819777683).
For later commits, read the latest run's actual status; the existence of a
workflow file alone is not a passing test.

macOS commands are provided in the setup guide but have not been executed here.
No claim is made that every operating system, historical paper campaign or
archived driver runs without further environment and external-data work.

## Repeat locally

Follow [SETUP.md](SETUP.md), then run the output checker after the example:

```text
python -B examples/check_output.py outputs/minimal --expected-frames 12
```

Use the Python executable from your new virtual environment. Source-integrity
checks and numerical/physical qualification are distinct from this native
execution smoke test.
