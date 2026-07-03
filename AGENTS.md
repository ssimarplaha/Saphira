# Athena Agent Engineering Standards

Use this file as the entrypoint for agent-assisted work in this repository.
It combines the portable engineering standards in `.agents/` with the local
contracts for Athena: an educational robotics workspace with a Python package,
browser dashboard, MuJoCo simulation, telemetry files, saved motion programs,
and optional Arduino/PCA9685 hardware output.

These instructions are for contributors and agents. User-facing project
orientation belongs in `README.md` and `Docs/`.

## Reading Order

Before important edits, read the docs and code that define the affected
contract:

- `README.md` for the project overview, quick start, feature map, and command
  examples.
- `Docs/README.md` for the extended educational overview.
- `Docs/dashboard.md` before changing `dashboard/index.html` or the dashboard
  server contract.
- `Docs/kinematics.md` before changing TCP, Jacobian, frame, or inverse
  kinematics behavior.
- `Docs/arduino.md` before changing hardware mirroring, PWM calibration, serial
  output, or firmware.
- `Docs/features.md` before changing documented feature behavior.
- `pyproject.toml`, `requirements.txt`, and `bin/athena` before changing
  packaging, dependencies, console scripts, or launcher behavior.
- The owning implementation files under `src/`, plus callers and public
  entrypoints that depend on the behavior.
- The owning assets/configuration under `dashboard/`, `model/`, `config/`,
  `firmware/`, and `data/` when those surfaces are affected.
- The detailed standards under `.agents/`.

If a needed contract is not documented yet, keep the code change scoped and add
the missing documentation in the same work.

## Project Contracts

Treat these surfaces as public or operator-facing unless a future ADR says
otherwise:

- CLI commands: `./bin/athena`, `athena`, `athena-sim`, and
  `athena-dashboard`.
- CLI subcommands and forwarded arguments for `sim` and `dashboard`.
- Dashboard behavior and browser/server endpoints used by `dashboard/index.html`
  and `src/dashboard_server.py`.
- Telemetry and command files in `data/`, especially
  `joint_teleop_command.json`, `joint_teleop_state.json`, and
  `joint_teleop_history.jsonl`.
- MuJoCo model files in `model/`, including XML structure, actuator names,
  mesh references, and keyframes.
- Kinematics behavior in `src/kinematics/tcp_kinematics.py`, including frame
  conventions, TCP targets, Jacobian control, and safety limits.
- Hardware configuration in `config/robot_hardware.json`, serial/PWM behavior
  in `src/hardware/arduino_pwm.py`, and firmware under `firmware/arduino/`.
- Documentation examples that students or operators may copy into a terminal.

When a change intentionally updates one of these contracts, update tests and
docs in the same work and make compatibility or migration expectations clear.

## Working Standard

- Keep changes focused on the requested behavior and the subsystem that owns it.
- Preserve user changes and unrelated worktree state.
- Prefer existing project shape over new conventions: Python under `src/`,
  static dashboard files under `dashboard/`, models under `model/`, docs under
  `Docs/`, and local launch through `bin/athena`.
- Keep imports side-effect-light. Importing a Python module should not start the
  simulator, open a browser, connect to serial hardware, mutate files, or
  require live hardware.
- Keep hardware behavior explicit and safe. Do not send real PWM/serial output
  unless the command path makes that intent clear.
- Keep generated runtime files out of source unless they are intentional
  fixtures or assets. The current `.gitignore` excludes `data/*.json` and
  `data/*.jsonl` while keeping `data/.gitkeep`.
- Avoid broad formatting churn, import churn, generated-file churn, and
  opportunistic rewrites outside the requested scope.
- Keep examples synthetic and local-development safe. Do not add secrets,
  private hostnames, machine-specific credential paths, or real customer data.

## Before Implementation

For non-trivial work, identify and state:

- Subsystem: CLI, dashboard, simulation loop, kinematics, model, telemetry,
  hardware bridge, firmware, docs, packaging, or config.
- Contract impact: command behavior, file formats, dashboard/server interface,
  generated paths, model names, hardware calibration, package metadata, or
  documented examples.
- Compatibility impact: what existing students, scripts, saved data, docs, or
  hardware setups expect to keep working.
- Safety impact: whether the change can move simulated joints, write telemetry,
  open a browser, access serial hardware, or affect PWM output.
- Test plan: focused checks, smoke commands, compile checks, and any manual
  simulator/dashboard verification needed before handoff.
- Docs impact: which `README.md` or `Docs/*.md` file must change with the
  behavior.

## Local Commands

Current setup:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Useful local commands:

```bash
./bin/athena --help
./bin/athena sim
./bin/athena dashboard
python3 src/kinematics/tcp_kinematics.py --side both
```

Installed console scripts from `pyproject.toml`:

```bash
athena
athena-sim
athena-dashboard
```

Use `./bin/athena --help` as the lowest-cost CLI smoke check. Running the full
simulation may require MuJoCo, graphics support, browser access, and installed
runtime dependencies.

## Quality Gate

This checkout now includes `tests/`, `Makefile`, Ruff, mypy, pytest, frontend
typecheck/test/build commands, Python package build checks, a wheel-content
smoke check, and a dependency audit over `requirements.txt`. Use `make check`
when the Python and Node development dependencies are installed.

Use the closest available checks for the change:

- Docs-only changes: run `git diff --check` and verify links/paths manually.
- CLI/package changes: run `./bin/athena --help`, `./bin/athena sim --help`,
  `./bin/athena dashboard --help`, `python3 -m build`, the wheel-content smoke
  check, and a Python compile check for touched Python files or `src/`.
- Python logic changes: run `python3 -m ruff check src tests`,
  `python3 -m mypy`, `python3 -m pytest --cov=athena --cov-report=term-missing`,
  and `python3 -m compileall src`; add focused tests if the change introduces
  testable behavior.
- Dashboard changes: run `npm run typecheck`, `npm run test`, `npm run build`,
  and verify the dashboard with `./bin/athena dashboard` when dependencies and
  browser access are available.
- Simulation/model changes: run the simulator when the local environment has
  MuJoCo and graphics support; otherwise report the limitation clearly.
- Hardware changes: prefer dry-run or no-hardware verification first, and state
  whether real serial/PWM output was exercised.
- Dependency changes: run `make audit`, which audits `requirements.txt` through
  the configured Python environment.

Before handoff, report exactly what ran, what could not run, and any residual
risk from missing dependencies, missing hardware, missing graphics support, or
absent test infrastructure.

## Detailed Guidance

- [.agents/principal-engineering-standard.md](.agents/principal-engineering-standard.md)
- [.agents/python-backend-standard.md](.agents/python-backend-standard.md)
- [.agents/testing-quality-gate.md](.agents/testing-quality-gate.md)
- [.agents/review-checklist.md](.agents/review-checklist.md)
- [.agents/docs-decisions.md](.agents/docs-decisions.md)
- [.agents/security-secrets.md](.agents/security-secrets.md)
- [.agents/operations-reliability.md](.agents/operations-reliability.md)
