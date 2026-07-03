from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def load_line_count_module() -> ModuleType:
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "check_line_counts.py"
    spec = importlib.util.spec_from_file_location("check_line_counts", script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_line_count_guard_fails_above_hard_limit(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    module = load_line_count_module()
    oversized = tmp_path / "oversized.ts"
    oversized.write_text("\n".join("line" for _ in range(676)), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["check_line_counts.py", "oversized.ts"])

    assert module.main() == 1
    assert "exceeds hard limit 675" in capsys.readouterr().err


def test_line_count_guard_warns_but_passes_grace_window(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    module = load_line_count_module()
    warning_file = tmp_path / "warning.ts"
    warning_file.write_text("\n".join("line" for _ in range(651)), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["check_line_counts.py", "warning.ts"])

    assert module.main() == 0
    assert "exceeds warning threshold 650" in capsys.readouterr().out
