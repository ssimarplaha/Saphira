# 0001 Package Resource And Data Directory Layout

## Context

Athena started as a source-checkout workspace with runnable scripts under
`src/dashboard_server.py`, `src/mujoco/joint_teleop.py`, `src/kinematics/`, and
`src/hardware/`. That made local development simple, but it tied runtime behavior
to repository-relative paths and made installed wheels depend on files outside
the Python package.

The simulator also imported MuJoCo and GLFW at module import time, so help output
and lightweight command checks could fail before the user actually started the
simulation.

## Decision

The implementation now lives under the `athena` package:

- `athena.dashboard` owns the HTTP server, command normalization, and packaged
  dashboard static assets.
- `athena.simulation` owns the MuJoCo teleop loop and simulator/dashboard bridge.
- `athena.kinematics` owns FK, IK, Jacobian, and orientation helpers.
- `athena.hardware` owns Arduino/PWM configuration and serial output.
- `athena.paths` owns source-checkout detection, package resource lookup, and
  runtime data directory resolution.

The source checkout still defaults to the repository `data/` directory. Operators
can override that write path with `ATHENA_DATA_DIR` or `--data-dir`. Packaged
dashboard, model, and hardware config resources live under `src/athena/` so a
wheel can be installed without relying on repository-relative files.

Legacy script paths remain as thin compatibility wrappers. Public console scripts
remain `athena`, `athena-sim`, and `athena-dashboard`.

## Consequences

`athena sim --help` and `athena dashboard --help` are lightweight checks and do
not require MuJoCo graphics dependencies to import. Starting the simulation still
requires MuJoCo, GLFW, NumPy, and any requested hardware dependencies.

When the simulator and dashboard run as separate processes, they must use the
same data directory. The default source-checkout behavior preserves existing
student workflows, while `--data-dir` enables isolated tests and installed
deployments.

Frontend source now lives under `frontend/` and builds into
`src/athena/dashboard/static/`, which is an intentional package asset directory.
The maintained dashboard source is the Vite/TypeScript frontend under
`frontend/src/`. The old monolithic dashboard transplant has been decomposed
into typed feature modules, and `dashboard/index.html` is only a compatibility
note that points contributors back to `frontend/`.
