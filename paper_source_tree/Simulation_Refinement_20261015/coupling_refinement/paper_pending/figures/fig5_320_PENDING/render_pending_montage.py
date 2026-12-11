"""Editable plotting source for a pending, unamplified 20-state 3D wing plate.

Reads only a prior single-pass selected-geometry extraction. The orthographic
projection is an explicit equal-unit camera transform, not geometric scaling.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import zipfile

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize, to_hex
from matplotlib.ticker import MaxNLocator


def bind(path):
    path = Path(path)
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}


def render(geometry_directory, output, reference_zip):
    geometry_directory, output = Path(geometry_directory).resolve(strict=True), Path(output).resolve()
    if output.exists():
        raise FileExistsError("Pending rendering is append-only; select a new output directory.")
    ledger_path = geometry_directory/"selected_geometry_ledger.json"
    ledger = json.loads(ledger_path.read_text())
    array_path = geometry_directory/"selected_geometry.npz"
    if bind(array_path)["sha256"] != ledger["selectedArrayFile"]["sha256"]:
        raise ValueError("Selected native geometry array binding changed.")
    with np.load(array_path, allow_pickle=False) as arrays:
        xyz = np.array(arrays["actual_body_rig_m"], copy=True)*1000
        world = np.array(arrays["actual_world_m"], copy=True)
        distance = np.array(arrays["vertex_separation_m"], copy=True)*1000
        phases = np.array(arrays["relative_phase_deg"], copy=True)
        timestamps = np.array(arrays["timestamps_s"], copy=True)
    if xyz.shape != (20, 21, 9, 3) or not np.isfinite(xyz).all() or not np.isfinite(distance).all():
        raise ValueError("The pending S6C1 plate requires 20 actual 20x8-panel right-wing meshes.")
    reference_zip = Path(reference_zip).resolve(strict=True)
    with zipfile.ZipFile(reference_zip) as archive:
        original_figure4 = archive.read("06_figures/method/fresh_campaign_v2/native_aerodynamic_state.svg").decode()
        figure5_caption = archive.read("07_manuscript/revision/cycle_deformation_method_figure.tex").decode()
    palette = matplotlib.colormaps["RdBu_r"]
    old_colors = set(re.findall(r"fill: (#[0-9a-fA-F]{6})", original_figure4))
    palette_colors = {to_hex(palette(i/255)) for i in range(256)}
    common = old_colors & palette_colors
    if len(common) < 100:
        raise ValueError("Cannot verify the intended Figure4 RdBu_r surface palette.")
    elevation, azimuth = np.deg2rad(20.), np.deg2rad(5.)
    horizontal = np.array([-np.sin(azimuth), np.cos(azimuth), 0.])
    vertical = np.array([-np.sin(elevation)*np.cos(azimuth), -np.sin(elevation)*np.sin(azimuth), np.cos(elevation)])
    view = np.cross(horizontal, vertical)
    camera = np.vstack([horizontal, vertical, view])
    if not np.allclose(camera@camera.T, np.eye(3), atol=1e-15, rtol=0):
        raise ValueError("Camera projection is not orthonormal/equal-unit.")
    projected = xyz@camera[:2].T
    depth = xyz@view
    flat = projected.reshape(-1, 2)
    low, high = flat.min(axis=0)-4., flat.max(axis=0)+4.
    width, height = high-low
    vmax = float(np.ceil(np.max(distance)/.01)*.01)
    if vmax <= 0:
        raise ValueError("No nonzero beam-feedback separation available for a gradient field.")
    norm = Normalize(0., vmax, clip=False)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5, "svg.fonttype": "none",
        "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False,
        "text.color": "#304252", "axes.labelcolor": "#304252", "xtick.color": "#637589", "ytick.color": "#637589"})
    figure_width = 16.
    # Equal millimetre axes determine panel height instead of stretching the wing.
    panel_height = (figure_width*.90/4)*(height/width)+.32
    figure_height = 5*panel_height+2.4
    fig, axes = plt.subplots(5, 4, figsize=(figure_width, figure_height))
    fig.subplots_adjust(left=.065, right=.985, top=.90, bottom=.16, hspace=.20, wspace=.065)
    face_maxima = []
    for index, ax in enumerate(axes.flat):
        polygons, scalars, depths = [], [], []
        for s in range(20):
            for c in range(8):
                corners = ((s,c), (s+1,c), (s+1,c+1), (s,c+1))
                polygons.append(np.asarray([projected[index][a,b] for a,b in corners]))
                scalars.append(float(np.mean([distance[index][a,b] for a,b in corners])))
                depths.append(float(np.mean([depth[index][a,b] for a,b in corners])))
        order = np.argsort(depths, kind="stable")
        collection = PolyCollection([polygons[i] for i in order],
            facecolors=palette(norm(np.asarray(scalars)[order])),
            edgecolors=(.30,.40,.50,.55), linewidths=.30, antialiaseds=True)
        ax.add_collection(collection)
        ax.set(xlim=(low[0],high[0]), ylim=(low[1],high[1]))
        ax.set_aspect("equal", adjustable="box")
        ax.set_title(f"{int(phases[index]):03d}" + r"$^\circ$" + f"  |  {timestamps[index]:.4f} s", fontsize=12, pad=6)
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.yaxis.set_major_locator(MaxNLocator(3))
        ax.tick_params(axis="both", labelsize=8.5, length=2.5, pad=2)
        ax.grid(False)
        if index//4 != 4:
            ax.tick_params(labelbottom=False)
        if index % 4:
            ax.tick_params(labelleft=False)
        for spine in ax.spines.values():
            spine.set_color("#CCD6DE")
            spine.set_linewidth(.55)
        face_maxima.append(max(scalars))
    # Separate orientation key; panel coordinates retain their own real mm axes.
    triad = fig.add_axes([.075,.048,.12,.065])
    triad.set(xlim=(-.45,1.25),ylim=(-.65,1.25))
    triad.set_aspect("equal",adjustable="box")
    triad.set_axis_off()
    for i,name in enumerate(("X","Y","Z")):
        vector = camera[:2,i]
        triad.annotate("",xy=vector,xytext=(0.,0.),arrowprops={"arrowstyle":"->","color":"#6B7E8F","lw":1.,"shrinkA":0,"shrinkB":0})
        triad.text(*(1.14*vector),name,fontsize=9,ha="center",va="center",color="#637589")
    triad.text(.42,-.62,"Body axes",ha="center",fontsize=8.5,color="#637589")
    resolution = ledger["sourceResolutionIntervalsPerCycle"]
    fig.suptitle(f"PENDING - closed {resolution}-interval/cycle source", y=.985, fontsize=16, fontweight="semibold", color="#7B4B31")
    fig.text(.525,.953, f"S6 C1 baseline - recorded right wing, cycle {ledger['selectedCycle']} - 20 native states at 18 deg spacing",
             ha="center", va="center", fontsize=13)
    fig.text(.525,.928, "True geometry; prescribed camber and motion retained; colour isolates the represented beam-Z feedback",
             ha="center", va="center", fontsize=10.5, color="#637589")
    fig.text(.525,.127,"Fixed orthographic horizontal coordinate (mm)",ha="center",fontsize=11)
    fig.text(.014,.535,"Fixed orthographic vertical coordinate (mm)",rotation=90,va="center",ha="center",fontsize=11)
    cax=fig.add_axes([.265,.075,.57,.016])
    scalar=matplotlib.cm.ScalarMappable(norm=norm,cmap=palette)
    bar=fig.colorbar(scalar,cax=cax,orientation="horizontal")
    ticks=MaxNLocator(5).tick_values(0,vmax)
    bar.set_ticks(ticks[(ticks>=0)&(ticks<=vmax)])
    bar.ax.tick_params(labelsize=10)
    bar.set_label(r"Mean corner distance from same-phase $G(q_z=0,m)$ reference (mm)",fontsize=11,labelpad=7)
    fig.text(.525,.017,
        f"Native step {1000*ledger['nativeDtS']:.4g} ms; four {1000*ledger['structuralQuarterDtS']:.4g} ms structural quarters. "
        "Geometry magnification = 1; full membrane/film strain accuracy remains unqualified.",
        ha="center",va="center",fontsize=9.5,color="#637589")
    output.mkdir(parents=True,exist_ok=False)
    for suffix, options in (("png",{"dpi":210}),("pdf",{}),("svg",{})):
        fig.savefig(output/("pending_fig5_right_wing_20_states."+suffix),facecolor="white",**options)
    plt.close(fig)
    caption=(f"PENDING coarse-resolution Figure 5 candidate. Twenty actual right-wing surface states of the S6 C1 baseline in cycle {ledger['selectedCycle']}, "
        f"sampled at 18-degree intervals from {timestamps[0]:.4f} to {timestamps[-1]:.4f} s. The 20 by 8 panel geometry is unamplified and shown "
        "in one fixed equal-unit orthographic body-rig view. Colour is the panel mean of corresponding-vertex distances "
        "between the recorded surface G(q_z,m) and G(0,m), using the same phase, prescribed camber, feathering, flap, root constraint and fixture; "
        f"the shared range is 0 to {vmax:.2f} mm. This isolates the represented SHARPy-driven effective-beam Z input, rather than total prescribed shape or measured film strain. "
        f"The source uses {resolution} native intervals per cycle and four structural quarters per native step; it remains pending full family assessment. "
        "No viscous pressure or wake field is inferred.")
    (output/"PENDING_CAPTION.txt").write_text(caption+"\n",encoding="utf-8")
    metadata={"schema":"pending-native-right-wing-montage-render-1","createdUtc":datetime.now(timezone.utc).isoformat(),
        "status":ledger["status"],"sourceGeometryLedger":bind(ledger_path),"sourceGeometryArrays":bind(array_path),"source":bind(__file__),
        "referenceWorkingZip":bind(reference_zip),"referenceFigure4Path":"06_figures/method/fresh_campaign_v2/native_aerodynamic_state.svg",
        "referenceFigure5CaptionPath":"07_manuscript/revision/cycle_deformation_method_figure.tex",
        "palette":{"name":"RdBu_r","sourceFigure4DistinctSurfaceFillColorsMatchingPalette":len(common),"oldFigure5CaptionAcknowledgesFigure4Palette":"palette" in figure5_caption},
        "grid":{"rows":5,"columns":4,"sequence":"left to right, then top to bottom"},
        "camera":{"kind":"fixed orthographic equal-unit projection","elevationDeg":20,"azimuthDeg":5,
            "bodyToCameraRowsHorizontalVerticalDepth":camera.tolist(),"projectedBoundsMM":[low.tolist(),high.tolist()],
            "triangleDepthOrdering":"Recorded 3D face-centroid camera depth, stable painter order", "displayUnits":"mm"},
        "geometryMagnification":1,"deformationMagnification":1,"figureSizeInches":[figure_width,figure_height],
        "colour":{"quantity":"four-corner mean of same-phase vertex separation magnitude","units":"mm","range":[0,vmax],
            "actualSelectedVertexMaximumMM":float(np.max(distance)),"actualSelectedPanelMeanMaximumMM":float(max(face_maxima)),"clipping":False},
        "fullMembraneConstitutiveAccuracyClaim":False,"pressureOrWakeOrViscousClaim":False,"manuscriptOrSchematicEdited":False,
        "nativeSolverExecuted":False,"caption":caption,
        "outputs":{p.name:bind(p) for p in output.iterdir() if p.is_file()}}
    (output/"render_receipt.json").write_text(json.dumps(metadata,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(output),"paletteMatchingColors":len(common),"maxSeparationMM":float(np.max(distance)),
        "colorRangeMM":[0,vmax],"geometryMagnification":1,"pending":True},indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry-directory",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--reference-zip",type=Path,required=True)
    args=parser.parse_args()
    render(args.geometry_directory,args.output,args.reference_zip)
