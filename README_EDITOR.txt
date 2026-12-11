PAPER SIMULATOR SOURCES AND EXECUTION CONTEXT

This package contains the actual reduced fixed-vehicle wing-calculation source
tree used for the paper, rather than a guessed latest desktop application.
The current Rev65 manuscript describes PteraSoftware UVLM aerodynamics coupled
to two persistent effective SHARPy beams. Transverse beam displacement rebuilds
the wing surface; the retained force/moment and virtual-work maps, same-time
iteration, elastic-rate treatment and stopping guards are included unchanged.

SOURCE MAP (paths below are relative to the original D:/A_paper_revision_RIE)

Simulation_Refinement_20261015/experimental_bdf2/v4/runtime_revision/
  01_sources/donor_native/ : patched PteraSoftware, its upstream data/notices,
      geometry/frame/load-transfer modules and SHARPy transport/worker sources.
  02_simulator/Hummingbird_Robot_Wing_Simulator_V2_Pure/ : fixed-wing native
      configuration and kinematics port referenced by the numerical driver.
  03_cases/ : retained case definitions where available.
Simulation_Refinement_20261015/coupling_refinement/
  v1,v2,v3 : structural worker, transactional aerodynamics, same-time interface,
      policy and development/verification identities, retained separately.
  elastic_velocity_v1,elastic_long_v1,elastic_dt_v1_20261018 : elastic-rate
      adapter and bounded reference/long/temporal drivers.
  family_ops_v1,components640_v1,ar_f_v1_20261018,
  ar_parallel_v1_20261018_a19b27,camber_p_v1_20261018 : numerical verification,
      parameter-study drivers, source readiness and case inputs.
Nan_Five_Families_20261021T144241Z_1ec5d5/sources/ and Nan_Parallel_*:
      the separately identified five-family study/parallel coordinators.
Computational_Completion_20261024T030356Z_8e8107/native/stiffness_*:
      stiffness variants, continuation driver and postprocessing.
Controlled_Old_New_20261020T223925Z_e923ef/ : prescribed-history aerodynamic
      comparisons and separate coupled confirmations; not one uniform tier.

The audit ties 43 actual native case manifests to 1,905 source files whose current
bytes all match their recorded hashes. These comprise the 12-cycle elastic-rate
reference, 9 fixed-area cases, 3 camber cases, 28 Nan designs and 2 additional stiffness
variants, with reused identities counted only once. Additional available input
configs and verification-study sources are also retained. Frozen prospective
notes and failed attempts are provenance, not new successful calculations.

UDF AND CFD SOURCE CONTEXT
ANSYS_Current_Elastic12_Replay_20261017_231433Z_58369d/ contains the baseline
motion generator/registration source, recorded_surface_grid_motion_elastic12_v1.c,
the 176 MB generated recorded_surface_table.h, reference geometry and compact arrays.
Fluent_Extension_20261021T110615Z_e79eee/sources/ contains the nine-case export,
registration and replay drivers with explicitly preserved executed variants.
Its motion/r060_f20 ... motion/r080_f30 folders retain each generated header,
compact motion arrays and reference files. These are existing saved inputs;
they have not been regenerated or recompiled during this packaging task.
Q7_CFD_20261024/sources/ and the frozen Computational_Completion fluent helpers
preserve the startup-control/geometry-capture/file-freshness/diagnostic-omission
drivers. Distinct source versions and failures stay separate; no old owner,
container, lock or process identity is an instruction to resume a calculation.
The native ANSYS Fluent case/data/mesh files are delivered separately. No Workbench project was found in the audited current-study roots; no .wbpj project is fabricated.

DEPENDENCIES AND REPRODUCTION RECIPE
1. Start with the source index, actual case.json/resolved_config.json and source
   bindings. Use the branch corresponding to the requested result; the named
   drivers are not scientifically interchangeable. Small retained case metadata
   identifies clocks, panel/beam settings, model assumptions and actual outcomes.
2. Read the retained requirements.lock.txt, upstream requirements_min.txt and
   ENVIRONMENT_PINS.json/requirements.observed_versions.txt. The used host native
   environment was Python 3.13.7 with the separately recorded dependency builds.
   These records are supplied; installed Python environments are not an installer.
3. The SHARPy bridge uses Docker with the exact pinned Linux/amd64 image
   ghcr.io/imperialcollegelondon/sharpy@sha256:
   638f4ef8764a0f5e189f992ad18053b9390f53b093836bb3ad7884372e547c2f.
   A separately packaged existing Docker-save export is optional. Its archive
   bytes and OCI manifest were checked offline; it was not loaded or executed.
4. Restore the original relative source tree and review the original fixedD
   imports, source hashes, fresh-case admission, memory/disk floors, external
   files and output paths. Do not merely rename a folder then claim a working
   installation. Original drivers deliberately reject altered dependencies and
   old closed owner identities. Their READ_FIRST/README/dry-plan files document
   the original per-study entry points and guards.
5. Any prospective execution must use new inputs/output/owner identities and
   fresh environment/numerical qualification. This delivery runs no simulation,
   repeats no completed case and claims no new solver portability or validation.
   The original command recipes are preserved as provenance; they are not an
   authorization or an auto-run installer.

LICENSE AND SCOPE
The copied PteraSoftware upstream MIT notice, third-party font/colormap notices
and all existing source notices are preserved. The exact patched source hashes,
not the PteraSoftware 5.1.0 version string alone, identify the paper code. No new
license is assigned to author/custom code here. Licensed ANSYS binaries and
Docker Desktop/WSL2 are external. The historical smallS1 and optional expanded
Rev39 archives are retained separately as earlier implementation/data context;
they do not substitute for the present source closure.

Full raw native accepted/trial gzip recordings are large external retained data.
The paper's compact histories/analyses are in the Rev65 retained-evidence archive;
the source index gives original paths. Missing historical overset scheme/order,
transient transfer-error evidence and physical calibration are not reconstructed.
Historical source-preparation documents can record earlier file versions. Their
version references are preserved, not silently asserted equal to every current
file. The separately verified 43-case/1,905-source closure is the stated exact audit.

No clean-machine native execution, complete full-wing mechanics, matched physical
validation, journal acceptance or public release is claimed by this archive.
