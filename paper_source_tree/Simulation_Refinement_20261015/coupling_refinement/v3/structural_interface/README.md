# Fixed-rig structural interface, independent coupling refinement v3

This is a fresh runtime copy. Native v2 recordings and receipts remain at their
original paths and do not qualify v3. The v3 change uses the canonical native
quarter-step clock `(accepted_native_step+j)*(dt/4)` for every quarter and
`(accepted_native_step+4)*(dt/4)` for the endpoint mesh. It keeps native kernels,
loads, material parameters, numerical relaxation and acceptance criteria intact.

`fixed_rig_interface.py` imports the frozen v4 geometry, analytic moving-frame
kinematics, native beam initialization parameters and work-conjugate panel-load
map. It imports the unchanged v1 guarded session. It launches no solver itself.

```python
interface = FixedRigInterface(cfg, resolved=None)
request = interface.initialize_request(nintervals)
frame = interface.frame_at(timestamp, native_states)
nodal_loads, transfer_evidence = interface.loads_from_raw(raw, native_states, timestamp)
motion = interface.moving_frame(side, phase, timestamp)

interval = FixedStructuralInterval(interface, session, t_n, accepted_native_states, Q_n)
trial = interval.trial(Q_endpoint)
```

`cfg` may be a frozen `FixedWingConfig` or its raw input dictionary. A supplied
`resolved` dictionary must exactly match the frozen resolution. Only actual
beam-Z feedback and the fixed-port kinematics are admitted. `frame_at` returns
the original immutable `modern_external_bridge.MeshFrame`; the aerodynamic
package is imported lazily there, without running its solver.

`nodal_loads` has independent `left` and `right` arrays of shape `(2*elements+1,
6)`. The exact donor reduced map retains generalized A-frame beam-Z work, and
the transfer evidence explicitly retains the full signed native world force and
CG moment, panel sum, represented wrench and prescribed-constraint reaction.
No native forces are replaced, sign-flipped or silently projected away.

An interval checkpoints both structural beams once at accepted time `t_n`.
Every trial first restores that checkpoint and advances four actual native
`h/4` steps, with `Q_j=(1-j/4)*Q_n+(j/4)*Q_endpoint` and analytic prescribed
motion at each quarter endpoint. Its returned dictionary retains every payload
and native quarter state, the final `nativeStates`, and the endpoint `frame`.
The `frame` object is not directly JSON serializable; a caller should serialize
its mesh arrays separately. Each returned state must have the unchanged v1
native-output/finite observation guard. No positive native convergence flag is
claimed.

The caller accepts one trial by retaining its endpoint and constructing the next
interval. Repeated trials do not advance the accepted starting clock. Any failed
mutation or wrong returned state invalidates the interval and marks its session
unusable; the caller must close the owned session and preserve `last_trial` and
the persistent native diagnostic logs. There is no recovery-and-continue after
a failed native solver step.

This helper does not checkpoint aerodynamic history or update the wake. Those
operations belong to the independent aerodynamic transaction implementation.
Only the accepted physical interval may commit aerodynamic and structural
history.

The exact donor Jacobian is cached only for the current phase, with the complete
resolved configuration identity, side, phase, root displacement, topology,
flexibility and mount in its key. Arrays are read-only; changing phase discards
the previous maps. Native beam displacement is not an input to this affine map.
No approximate interpolation or changed arithmetic is used.

Executed v3 `test_fixed_rig_interface.py`: 14 tests passed, actual tool exit 0,
chunk `7b8ee9`. Tests compare zero beam-feedback geometry with the original
donor reconstruction, independent wing feedback and fixed leading edge/root,
material-index geometry derivatives with the donor Jacobian, exact generalized
loads and six-signed reaction bookkeeping with the donor map, clock rejection,
and manufactured checkpoint/trial/failure behavior, plus exact Jacobian-cache
reuse across different beam states and invalidation at a different phase. New
manufactured tests reproduce the step-10 mixed-clock exact-map false positive
and verify native-product quarter clocks across multiple intervals. No native aerodynamic or
structural solve was executed. The actual four-quarter native rollback proof
must be executed separately by the admitted campaign runner.
