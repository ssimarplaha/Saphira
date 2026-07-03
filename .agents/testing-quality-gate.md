# Testing And Quality Gate

Use focused tests while changing code, then run the gate that matches the risk.
The target for a mature Python backend is one local command, commonly:

```bash
make check
```

If the repository does not provide a single gate, run the closest available
commands and record what is missing.

## Focused Iteration

Use focused checks while implementing:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest tests/path/to/test_file.py
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -m "not integration" tests
python3 -m ruff format --check src tests
python3 -m ruff check src tests
python3 -m mypy
```

Adapt paths and commands to the repository's layout. Do not assume `src/` or
`tests/` exist without checking.

## Full Gate Expectations

A production-grade local gate should cover:

- Formatting checks.
- Linting.
- Type checking.
- Unit tests.
- Integration tests when behavior crosses external-system boundaries.
- Coverage reporting with an agreed threshold.
- Wheel or package build.
- Install smoke tests for imports, console scripts, and packaged resources.
- Dependency vulnerability audit.
- Python compile checks.
- Docs/link validation when docs or navigation change.
- Whitespace validation such as `git diff --check` when the project is a Git
  checkout.

## Risk-Based Test Selection

- Pure logic change: focused unit tests plus lint/type checks for touched code.
- Public API, CLI, config, or generated output change: add compatibility or
  golden-output tests and run package/install smoke checks.
- Schema or migration change: test forward migration, idempotency where
  required, rollback or compatibility assumptions, and failure reporting.
- Transactional persistence change: test commit, rollback, partial failure, and
  repeated processing.
- Retry, queue, or external call change: test timeout, retry, dead-letter or
  recovery behavior, duplicate delivery, and idempotency.
- Operations or deployment change: test rendering, dry-run behavior, health
  checks, permissions/write paths, and rollback documentation.
- Docs-only change: run whitespace and link checks, plus docs build checks when
  navigation, generated docs, or examples change.

## Coverage

- Coverage should protect important behavior, not reward shallow assertions.
- Add regression tests for bugs before or with the fix.
- Prefer tests of public behavior over tests that freeze private implementation
  details.
- Use integration tests when correctness depends on real database, queue,
  filesystem permission, subprocess, packaging, or service behavior.

## Handoff

Before handoff, report:

- Commands run.
- Commands that failed or could not run.
- Any environment limitation, missing dependency, or sandbox limitation.
- Residual risk if the full gate was not run.

Do not imply a gate passed if it was not executed.
