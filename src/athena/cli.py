from __future__ import annotations

import argparse
import sys


def run_sim(args: list[str]) -> None:
    from athena.simulation.joint_teleop import main as simulation_main

    simulation_main(args)


def run_dashboard(args: list[str]) -> None:
    from athena.dashboard.server import main as dashboard_main_impl

    dashboard_main_impl(args)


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
