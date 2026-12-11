# Structural observation guard and checkpoint scope

This independent component uses the read-only experimental BDF2 v4 donor. It does
not edit the donor worker, beam law, structural integration settings, gravity
treatment, load directions or acceptance criteria.

## Native convergence status

The installed pinned-image Python module was inspected in a fresh, named,
`--rm --network none` container on 2026-10-15. No numerical integration was run.
Its actual location is
`/mamba/envs/sharpy/lib/python3.10/site-packages/sharpy/structure/utils/xbeamlib.py`;
the actual shared library is `site-packages/xbeam/libxbeam.so`.

The recovered installed source has `cbeam3_step_nlndyn` at lines 265–343. Its
Fortran call has `restype=None` and no success output. In contrast, the different
`xbeam_solv_couplednlndyn` path has a success boolean; that boolean cannot be
attributed to the prescribed-step path used here. `NonLinearDynamicPrescribedStep`
calls the former and returns the data object (installed source lines 50–69).

The image also contains `/sharpy_dir/lib/xbeam/src/cbeam3_solv.f90`. Its step
routine at lines 1086–1093 prints `Solver did not converge in ... iterations`
and exits the iteration loop; lines 1218–1219 still write q and dqdt. This
checkout is useful corroboration, but its precise identity with the installed
binary build has not been independently established.

The new guard synchronously redirects OS file descriptors 1 and 2 around each
actual native beam step, uses `GFORTRAN_UNBUFFERED_ALL=1`, and flushes C stdio and
GNU Fortran units 6 and 0 before restoring descriptors. The pinned image's
`libgfortran.so.5` exports `_gfortran_flush_i4`. Native error output is retained
on a persistent evidence mount, including output written before a Fortran STOP.
Known nonconvergence messages and nonzero DGESV-family INFO codes reject the
worker step. The complete returned array set, including accelerations and
generalized acceleration, is screened for finite values.

Absence of observed markers plus finite state is **not a positive native
convergence certificate**. Returned records explicitly retain
`nativeConvergenceFlagAvailable=false` and
`nativeConvergenceEstablished=false`. No new physical magnitude cutoff is used.

## Checkpoint scope

The frozen bounded beam subclass retains one last structural step. Its token is
the step index, a full native step copy, and applied A-frame loads. Future
`advance` calls must overwrite their dynamic-input slot before native execution;
the inherited implementation does so. Both left and right beams are restored
together. A failed mutation invalidates the worker and the client session.

`checkpoint_probe` saves both beam checkpoints, advances the same two-wing
payload twice with a restore between, compares all exposed positions,
velocities, accelerations, CRVs, generalized coordinates, frame motion and loads
exactly, then restores the original state. It accepts zero net physical steps.
The actual numerical probe is owned by the campaign runner; defining this
protocol is not evidence that it has already passed natively.

This does not checkpoint PteraSoftware, circulation derivatives, material-point
history, wake or native aerodynamic caches. A future same-time coupling loop
must roll back those histories too, or implement a pure repeated current-step
evaluation which leaves history/wake unchanged until acceptance. Calling the
streaming solver repeatedly without rollback would advance the recorded clock
and wake incorrectly. The current frozen backend holds one transferred A-frame
load set during four native structural substeps (backend lines 242–263), then
feeds geometry into the next aerodynamic step; this guard does not change that.

## Executed source/mock checks

`test_guard_utils.py` was executed with the native Windows Python: exit 0, 11
tests, one Linux-only OS-fd capture test skipped. The same suite in a fresh
pinned-image container exited 0: all 11 tests passed, including actual fd 1/2
writes, failure-marker detection, preserved capture and restored protocol
stdout. These tests invoke no beam initialization or integration and are not
native simulation results.
