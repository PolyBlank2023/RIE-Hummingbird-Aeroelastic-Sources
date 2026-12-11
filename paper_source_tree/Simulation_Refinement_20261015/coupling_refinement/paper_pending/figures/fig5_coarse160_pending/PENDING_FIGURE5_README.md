# Pending Figure 5: closed coarse-160 native geometry

**PENDING. The main manuscript and its figures have not been replaced.** Use
`render_layout3/pending_fig5_right_wing_20_states.png` for review, with the
matching PDF and editable vector SVG. `render_layout3/PENDING_CAPTION.txt` is a
proposed caption only. `PENDING_FIGURE5_QA.json` binds the viewed final artifacts.

The plate shows the right wing of S6 C1 baseline in the final recorded cycle12
of the completed160-interval/cycle native child. Twenty exact saved frames are
1760,1768,...,1912, at0.4400-0.4780s and0-342degrees in18degree increments.
The native step is0.25ms, with four0.0625ms structural quarters. Each right-wing
surface has20x8 quadrilateral panels and21x9 vertices.

Every displayed surface is the actual recorded world-coordinate geometry. The
unchanged frozen map reconstructed all20 selected meshes bit-for-bit. The
reference is evaluated geometrically as G(q_z=0,m) at the same recorded time and
phase, with the same prescribed camber, feathering, flap, root constraint and
fixed rig. This is not a new feedback-suppressed native run. Vertex colour is
the Euclidean distance from that reference; each panel uses its four-corner
mean. The selected-vertex maximum is0.1472555824mm, and the common colour scale
is0-0.15mm. This is a selected-frame maximum, not the entire trajectory maximum.

Large visible pose/shape changes include prescribed motion and camber. The colour
isolates the small represented SHARPy-driven effective-beam Z contribution; it
does not represent a full SHARPy membrane solution, measured film strain or
validated polyimide/carbon-rod mechanics. No viscous pressure or wake field is
inferred. Geometry and deformation magnifications are both one.

Display coordinates first apply the named inverse fixed body transform:
`X_body_rig=((X_world-r_world) @ R_body_to_world)+cg_body`. Body X is fore-aft,
Y points to the right wing, and Z is vertical for this identity fixture pose.
An orthonormal camera with elevation20degrees and azimuth5degrees projects
those real coordinates onto common horizontal/vertical millimetre axes. The
camera matrix and all actual/reference3D arrays are retained. Flapping and
feathering remain in the geometry; no wing pose is invented or amplified.

The Figure4/Figure5 style was read from the Rev11 editable working ZIP. All256
RdBu_r palette colours match the Figure4 SVG surface palette. Earlier trial
layouts and their source remain alongside the final layout; layout3 corrects a
degree-label encoding issue observed in the PDF render.

`extract_closed_geometry.py` read only the completed160 accepted-frame archive,
once sequentially, verifying596849858compressed bytes and SHA256
650a24ca56b4de3c83b3ddd41cf6b4c06c16f60f01281b35e31f72ad500ce832.
It did not read the active320child or all-trial archive, and it imported/executed
no aerodynamic or structural engine. Re-rendering reads only the selected NPZ.

## Reuse after the final320child has closed and been assessed

Run `extract_closed_geometry.py --closed-case <completed320child> --output
<new-extraction-directory>`, then `render_pending_montage_layout3.py
--geometry-directory <new-extraction-directory> --output <new-render-directory>
--reference-zip <Rev11-editable-ZIP>`. Both commands require new output
directories. The extractor rejects incomplete/prefix recordings or unclosed
workers, verifies the recorded source interface and formula closure, and selects
20exact final-cycle phases. At320intervals/cycle it selects every16th native
frame. It never runs a simulation or installs the candidate into the manuscript.
Keep that future output pending until the full scientific assessment authorizes
the replacement.
