from __future__ import annotations

import argparse
import sys
from pathlib import Path


DEFAULT_PATHS = (
    "frontend",
    "dashboard",
    "src/athena/dashboard",
    "scripts",
    "tests",
    "Makefile",
    "package.json",
    "pyproject.toml",
    "tsconfig.json",
    "vite.config.ts",
)
EXCLUDED_PARTS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "static",
}
EXCLUDED_FILENAMES = {"package-lock.json"}
TEXT_SUFFIXES = {
    ".css",
    ".html",
    ".js",
    ".json",
    ".md",
    ".py",
    ".toml",
    ".ts",
    ".tsx",
    ".yml",
    ".yaml",
}


def iter_files(root: Path, paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw_path in paths:
        path = root / raw_path
        if path.is_file():
            files.append(path)
            continue
        if not path.exists():
            continue
        for candidate in path.rglob("*"):
            if not candidate.is_file():
                continue
            if candidate.name in EXCLUDED_FILENAMES:
                continue
            if any(part in EXCLUDED_PARTS for part in candidate.relative_to(root).parts):
                continue
            if candidate.suffix in TEXT_SUFFIXES or candidate.name == "Makefile":
                files.append(candidate)
    return sorted(set(files))


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8", errors="ignore").splitlines())


def main() -> int:
    parser = argparse.ArgumentParser(description="Check maintained source file line counts.")
    parser.add_argument("paths", nargs="*", default=list(DEFAULT_PATHS))
    parser.add_argument("--warn", type=int, default=650)
    parser.add_argument("--fail", type=int, default=675)
    args = parser.parse_args()

    root = Path.cwd()
    warnings: list[str] = []
    failures: list[str] = []
    for path in iter_files(root, args.paths):
        count = line_count(path)
        relative_path = path.relative_to(root)
        if count > args.fail:
            failures.append(f"{relative_path}: {count} lines exceeds hard limit {args.fail}")
        elif count > args.warn:
            warnings.append(f"{relative_path}: {count} lines exceeds warning threshold {args.warn}")

    for warning in warnings:
        print(f"warning: {warning}")
    for failure in failures:
        print(f"error: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
