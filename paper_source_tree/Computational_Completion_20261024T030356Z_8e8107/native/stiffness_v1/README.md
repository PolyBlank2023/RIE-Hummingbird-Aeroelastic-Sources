# Effective-beam stiffness follow-up

Prepared source only; no Native simulation has been launched from this packet.

This is a targeted conditional numerical sensitivity study for ATT-M1/R1-13.
It is not an identified film/carbon-rod constitutive model or physical validation.
The original Nan28-case study and all completed records remain unchanged.

The copied backend in sources/native/copied_backend.py is byte-identical to the
executed Nan backend. Its numerical function bodies are retained. The new loader
binds only the explicit configuration class, source-envelope callback and fresh
output boundary. The configuration class runs the unchanged original resolver
and admits only stiffness_scale times0.5,1,2 for nan_w46_beta18_f20. Actual
resolved nominal configuration must exactly equal the admitted full baseline.
Mass, beam thickness, geometry, kinematics, gravity/frame inertia, load map,
20x8 mesh,10 beam elements,640 steps/cycle,3-cycle requested horizon,4 structural
quarters,2-period wake and the original coupling tolerances remain unchanged.

The existing uniform beam uses m'=max(1e-5,1200*t*c); its effective EA/GA/EI/GJ
are linear in stiffness_scale. Nominal25um PI and saved rod placement do not enter
that constitutive recipe. Changing stiffness_scale tests uniform effective
stiffness; it must not be described as testing measured film thickness or rods.
Changing thickness in this recipe changes mass/inertia, not bending stiffness.

The runtime defaults to8 Numba threads per worker, compared with the earlier4;
BLAS/MKL/OpenMP stay1. This is an explicit operational change, conditional on the
fresh nominal32-interval recording matching ALL actual physical fields and129
quarter rows against the first33/129 samples of the completed full nominal at
the original1e-12 absolute/1e-10 relative tolerances. A failed8-thread comparison
stops the campaign. A4-thread retry requires a new campaign and preserves the
failed attempt; no result is overwritten and no automatic success is assumed.

Admission uses the existing original global Native locks, fresh Fluent absence,
no unrelated Native containers, floors8GiB physical/6GiB commit/50GiB D:, and
prior per-additional-worker budgets9.650504112GiB physical/9.435345650GiB commit/
6GiB disk. Before a two-worker group it reserves TWO complete budgets plus the
floors. Observed nominal memory consumption can raise these budgets, never lower
them. Maximum2 workers. Each worker has a one-use parent grant, process-private
cache/environment, separate UUID output and original private SHARPy session.
The parent retains actual Popen handles and waits for actual exits. Any failure
stops new admission and naturally drains its other child; it never kills Native.
Global leases release only after actual resource closure. An external retained
supervisor must separately record the actual coordinator Popen exit.

Prefix command (dry by default; the supervisor retains the actual driver exit):

    & 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B 'D:/A_paper_revision_RIE/Computational_Completion_20261024T030356Z_8e8107/native/stiffness_v1/launch_retained.py' --phase prefix --numba-threads 8

Actual parent-coordinated launch adds --launch AFTER source readiness review and
fresh Fluent/resource clearance. The single retained command runs nominal32
first, then the two variant32 pilots. They are diagnostic prefixes, not full
study results. Before further work all3 must actually exit0, close Native0,
pass their unchanged same-time interface gates and finite/clock/count guards;
the nominal must pass full physical-field equivalence. Two distinct Native
containers must actually overlap and all cache paths must be private.

Full continuation command, only after that prefix campaign genuinely completed:

    & 'D:/RIE_runtime_20261014_235156/native_venv/Scripts/python.exe' -B 'D:/A_paper_revision_RIE/Computational_Completion_20261024T030356Z_8e8107/native/stiffness_v1/launch_retained.py' --phase full --prefix-campaign '<actual fresh completed prefix campaign>' --numba-threads 8 --launch

This runs ONLY the two fresh full variants in parallel. The actual nominal full
recording is referenced by exact admitted identity, never rerun or republished.
Each variant must contain1920 intervals/1921 frames/7681 actual quarters and
actual child/worker/Docker exits0 with confirmed absence. Outputs include signed
six-load histories, actual native nodal displacement/velocity/acceleration,
stiffness/mass observations, full pressure/wake records, and actual interface
load/mesh residuals per accepted endpoint. C1/C2/C3 means remain dependent
startup-cycle means, not experimental replicates, uncertainty intervals or
settled periodicity. A nonzero response is descriptive, not an admission floor.

The pinned SHARPy prescribed-step API provides no Newton residual history or
positive convergence boolean. The recorded coupling residuals must not be called
structural Newton residuals. Native tangent M/C/K/Q assembly exists, but requires
a separately verified observer/Fortran-contract study to interpret Q; this packet
does not invent such residuals or alter the integrator to obtain them.

Already completed evidence to retain (do not rerun unchanged):

- The admitted nominal full case is nan_w46_beta18_f20, output
  D:/A_paper_revision_RIE/Nan_Five_Families_20261021T144241Z_1ec5d5/runs/p_9ed53f2dff174297/c_4c570efa4721439e.
  Final fresh-hash all28 admission is bound in study_common.FINAL.
- The latest elastic-rate320/64012-cycle temporal comparison passed the unchanged
  mean/waveform screens:1.172190%/1.160172%. Source:
  D:/A_paper_revision_RIE/Simulation_Refinement_20261015/coupling_refinement/elastic_velocity_v1/runs/t_105dcbb94b77/c_c0eb570d03ea/analysis_temporal/assessment.json.
  Two resolutions do not establish asymptotic order or model accuracy.
- Seven full6x6 section API static component tests passed in
  D:/A_paper_revision_RIE/RINENG_Revision_Model_Results_20261014_235156/material_followup_20261015/section_interface_v1/runs/observed_section_invariants_v2.json.
  This is component verification, not whole-wing aerodynamic coupling.
- The effective-beam native modal computation completed with append-only closure
  resolution in Simulation_Refinement_20261015/modal_component_probe/runs/
  modal_component_20261015T021238Z_37e6b6ba1826427a88d647600e8a07cc/ownership_resolution.json.
  Max eigen residual1.707812e-8; this is not nonlinear FSI convergence.
- An older40-step/12-cycle donor sensitivity found final signed lift59.376584mN
  nominal and59.291249mN double stiffness. It predates the current elastic-rate
  coupling branch and cannot substitute for these new cases.

Runtime estimate: actual recent full1920-interval case used16127s (~4.48h) with
the old4-thread setting. Two full variants may finish in roughly one such batch
when memory admits both, but8-thread speedup is unproven until measured. Prefix
startup/compile time is material and cannot be inferred only by interval count.

Still requiring new measurements: film grade/anisotropy, real rod section and
elastic properties, adhesive/joint compliance, damping/pretension, measured
force+deformation synchronized with kinematics, repetitions and calibration.
No amount of this conditional effective-beam computation identifies those data.
