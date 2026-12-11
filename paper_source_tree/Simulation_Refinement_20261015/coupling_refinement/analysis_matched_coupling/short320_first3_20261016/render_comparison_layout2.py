"""Layout refinement from preserved derived CSV only; no new scientific analysis."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
LABELS = ("Held-load coupling (later failed)", "Same-time iterative coupling")
COLORS = ("#D55E00", "#17669C")
with (HERE/"matched_first_three_cycles_six_signed_loads.csv").open(newline="", encoding="utf-8") as stream:
    traces = list(csv.DictReader(stream))
with (HERE/"matched_six_signed_band_rms.csv").open(newline="", encoding="utf-8") as stream:
    bands = list(csv.DictReader(stream))
report = json.loads((HERE/"matched_comparison.json").read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
    "axes.spines.right": False, "axes.labelcolor": "#243746", "text.color": "#243746",
    "axes.titleweight": "semibold", "svg.fonttype": "none"})
fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.05), gridspec_kw={"width_ratios": [1.65, 1.]})
for label, color in zip(LABELS, COLORS):
    selected = [r for r in traces if r["case"] == label and 320 <= int(r["native_step"]) <= 960]
    axes[0].plot([float(r["recorded_time_s"]) for r in selected], [1000*float(r["Fz_N"]) for r in selected],
                 color=color, lw=1.15, label=label, alpha=.9)
    rms = [1000*float(r["rms"]) for r in bands if r["case"] == label and r["component"] == "Fz_N"]
    axes[1].semilogy([1, 2, 3], rms, "o-", color=color, lw=1.7, ms=5)
    axes[1].text(3.10, rms[-1], f"{rms[-1]:.3f}" if label == LABELS[0] else f"{rms[-1]:.4f}", color=color, va="center", fontsize=9)
axes[0].set(title="(a) Actual native vertical force: cycles 2–3", xlabel="Recorded time (s)", ylabel=r"Signed total $F_z$ (mN)", xlim=(.04, .12))
axes[0].axvline(.08, color="#94A3AD", lw=.8, linestyle="--", zorder=0)
axes[0].axhline(0, color="#94A3AD", lw=.7, zorder=0)
for x, text in ((.0598, "Cycle 2"), (.0998, "Cycle 3")):
    axes[0].text(x, .97, text, transform=axes[0].get_xaxis_transform(), ha="center", va="top", color="#647785", fontsize=9)
axes[1].set(title="(b) Inclusive 3.0–3.5 kHz band", xlabel="Complete flapping cycle", ylabel=r"Native $F_z$ band RMS (mN)", xticks=[1, 2, 3], xlim=(.8, 3.75))
axes[1].text(.60, .49, f"Cycle 3\n{report['cycle3OldDividedByNewRms']:.1f}× lower RMS", transform=axes[1].transAxes,
             color=COLORS[1], fontsize=10, fontweight="semibold", ha="center", va="center", linespacing=1.4)
for ax in axes:
    ax.grid(True, color="#DBE5EC", linewidth=.6, alpha=.8)
    ax.set_axisbelow(True)
handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, 1.01), ncol=2, frameon=False, fontsize=9)
fig.text(.5, .015, "Same physical setup and native kernels; coupling policy and endpoint-clock handling differ. Cycle 1 includes start-up.", ha="center", fontsize=8.6, color="#647785")
fig.subplots_adjust(top=.83, bottom=.19, left=.075, right=.97, wspace=.30)
for suffix, options in (("png", {"dpi": 210}), ("svg", {})):
    target = HERE/("matched_coupling_first_three_cycles_layout2."+suffix)
    if target.exists():
        raise FileExistsError(target)
    fig.savefig(target, facecolor="white", **options)
plt.close(fig)
print("LAYOUT2_RENDERED_FROM_PRESERVED_DERIVED_CSV_NO_NATIVE")
