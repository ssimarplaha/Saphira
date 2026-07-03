# Python Backend Standard

Use this profile for Python backend projects unless the repository defines a
stricter local standard. The default target is Python 3.12 with Ruff, mypy,
pytest, build smoke tests, coverage, dependency audit, and compile checks.

## Runtime And Project Shape

- Target Python 3.12 or newer for new backend work unless the project contract
  requires another version.
- Keep project metadata, tool configuration, and package discovery in
  `pyproject.toml` where practical.
- Prefer a `src/` layout for import hygiene in packaged applications.
- Keep tests in a top-level `tests/` tree unless the repository has an explicit
  different convention.
- Expose command-line behavior through installed console scripts or a clear
  `python -m package` entrypoint.
- Keep runtime dependencies and development dependencies separated.
- Lock production/runtime dependencies when deployment repeatability matters.

## Imports And Startup

- Imports must be side-effect-light. Importing a module should not require
  secrets, network access, database connections, queue connections, filesystem
  mutation, thread startup, service startup, or environment-specific paths.
- Put environment loading in explicit config factories such as `from_env()`, not
  at package import time.
- Put external connections in explicit client, repository, or service startup
  methods.
- Keep CLI parsing and process setup near entrypoints. Keep business logic
  importable and testable without running the process.
- Avoid circular imports by keeping shared types, schemas, and utilities in
  narrow modules with no runtime side effects.

## Typing

- Type public functions, methods, dataclasses, protocols, and complex return
  values.
- Prefer precise built-in generics such as `list[str]`, `dict[str, int]`, and
  `Path` over loose `Any` or stringly typed paths.
- Use `TypedDict`, dataclasses, pydantic models, or explicit validators for
  structured data when the shape is a contract.
- Run mypy with `check_untyped_defs = true` for backend code where feasible.
- Do not silence type errors broadly. Narrow ignores to specific lines and keep
  the reason obvious.

## Formatting And Linting

- Use Ruff for formatting, import sorting, and linting unless the project has an
  established alternative.
- Keep line length and selected rules in `pyproject.toml`.
- Treat Ruff fixes as scoped edits. Do not reformat unrelated files merely
  because the formatter is available.
- Prefer the standard library unless a dependency clearly improves correctness,
  security, or maintainability.

## Error Handling And Logging

- Raise specific exceptions or return explicit result types when callers need to
  distinguish failure modes.
- Preserve original exception context with `raise ... from exc` when wrapping
  lower-level failures.
- Use structured logging for production behavior. Include stable identifiers and
  state needed for debugging, but never secrets or full credential-bearing
  config.
- Make retries, timeouts, and backoff explicit at external boundaries.
- Make idempotency keys and dedupe identifiers deterministic where repeated
  processing is possible.

## Package And Build Hygiene

- The package should build into a wheel without relying on repository-relative
  runtime files unless those files are intentionally packaged resources.
- Add install smoke tests for console scripts, package imports, and required
  package data.
- Keep generated artifacts out of source unless they are canonical fixtures or
  release assets.
- Run `python -m compileall` or an equivalent compile check before handoff for
  broad Python changes.
- Keep modules cohesive. Split files when they become hard to review or test;
  use any project-specific file-length guardrail if one exists.

## Testing Defaults

- Use pytest for unit and integration tests unless the project already standardizes
  on another runner.
- Mark optional live integration tests separately from unit tests.
- Keep focused tests close to the behavior being changed.
- Add regression tests for compatibility bugs, parsing/routing changes, config
  rendering, retries, transactions, and generated output.
- Use temporary directories, fake clients, and local fixtures instead of live
  services for unit tests.
