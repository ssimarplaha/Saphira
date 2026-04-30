from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from types import ModuleType


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = PROJECT_ROOT / "src"


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_module_main(module_name: str, path: Path, args: list[str]) -> None:
    old_argv = sys.argv[:]
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))

    try:
        sys.argv = [module_name, *args]
        module = _load_module(module_name, path)
        module.main()
    finally:
        sys.argv = old_argv


def run_sim(args: list[str]) -> None:
    _run_module_main(
        "athena_joint_teleop",
        SRC_DIR / "mujoco" / "joint_teleop.py",
        args,
    )


def run_dashboard(args: list[str]) -> None:
    _run_module_main(
        "athena_dashboard_server",
        SRC_DIR / "dashboard_server.py",
        args,
    )


def sim_main() -> None:
    run_sim(sys.argv[1:])


def dashboard_main() -> None:
    run_dashboard(sys.argv[1:])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="athena",
        description="Run Athena robot simulation and dashboard tools.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("sim", "dashboard"),
        default="sim",
        help="Command to run. Defaults to sim.",
    )
    parser.add_argument(
        "args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded to the selected command.",
    )

    parsed = parser.parse_args(argv)
    forwarded_args = parsed.args
    if forwarded_args and forwarded_args[0] == "--":
        forwarded_args = forwarded_args[1:]

    if parsed.command == "dashboard":
        run_dashboard(forwarded_args)
        return

    run_sim(forwarded_args)


if __name__ == "__main__":
    main()
