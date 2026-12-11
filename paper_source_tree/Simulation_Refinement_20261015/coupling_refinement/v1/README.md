# Coupling diagnosis and refinement

This independent D: working directory was created for the user's requested component tests and subsequent coupling refinement. Historical source, results, failed recordings and paper files remain unchanged. Component programs import the explicitly bound, read-only BDF2 v4 source. They are diagnostic ablations, not a replacement physical model or successful coupled calculation.

Order:
1. Prescribed-geometry aerodynamic solve at the failed case's 320 intervals per 25 Hz cycle, 12 cycles, 20 x 8 panels per wing and two physical wake periods. The two wings and all signed native loads remain resolved. No structural solver or live displacement feedback is used.
2. Independent structural replay of those fresh aerodynamic loads using the original beam, root motion, gravity and four structural quarters. No displacement returns to the aerodynamic solver. A zero-aerodynamic-load structural control and a repeated bounded-cycle drive may be used to localize a failure, with separate identities and explicit labels.
3. Only after component evidence: a separately implemented same-time coupling correction, with real rollback and convergence residuals. Wake, circulation history and physical time must commit only once. A derivative-only modification does not establish this.
4. Repeat matched time refinement and inspect the full resolved high-frequency response, using the existing unchanged 2% mean / 5% waveform screens separately from boundedness.

SHARPy's prescribed-step native API has no positive convergence status output. A new I/O guard can detect native failure diagnostics and nonfinite state; absence of a message is explicitly not a proof of convergence. The original effective beam, assumed materials and prescribed inviscid wake transport remain unqualified against the physical PI/CFRP wing. No flight/PID/path planning, load replacement, sign change, damping change or threshold relaxation is introduced.

Native jobs run sequentially under fresh ownership and resource admission. Retain the driver command and wait for its actual exit. A completed component does not establish a stable coupled method.
