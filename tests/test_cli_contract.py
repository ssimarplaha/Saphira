from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "athena.cli", *args],
        cwd=ROOT,
        env={"PYTHONPATH": str(ROOT / "src")},
        text=True,
        capture_output=True,
        check=False,
    )


def test_top_level_help_lists_stable_commands() -> None:
    result = run_cli("--help")

    assert result.returncode == 0
    assert "sim" in result.stdout
    assert "dashboard" in result.stdout


def test_sim_help_does_not_import_mujoco_runtime() -> None:
    result = run_cli("sim", "--help")

    assert result.returncode == 0
    assert "usage: athena sim" in result.stdout
    assert "--viewer" in result.stdout
    assert "--data-dir" in result.stdout


def test_dashboard_help_includes_data_dir() -> None:
    result = run_cli("dashboard", "--help")

    assert result.returncode == 0
    assert "usage: athena dashboard" in result.stdout
    assert "--data-dir" in result.stdout
