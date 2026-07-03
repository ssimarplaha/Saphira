from __future__ import annotations

import sys
import zipfile
from pathlib import Path

FORBIDDEN_TOP_LEVEL_PACKAGES = ("mujoco", "hardware", "kinematics")
REQUIRED_MEMBERS = (
    "athena/__init__.py",
    "athena/dashboard/static/index.html",
    "athena/resources/config/robot_hardware.json",
    "athena/resources/model/scene.xml",
)


def main(argv: list[str] | None = None) -> int:
    wheel_paths = [Path(arg) for arg in (argv if argv is not None else sys.argv[1:])]
    if not wheel_paths:
        print("usage: check_wheel_contents.py dist/*.whl", file=sys.stderr)
        return 2

    failed = False
    for wheel_path in wheel_paths:
        with zipfile.ZipFile(wheel_path) as wheel:
            members = set(wheel.namelist())

        missing = [member for member in REQUIRED_MEMBERS if member not in members]
        forbidden = [
            member
            for member in sorted(members)
            if member.split("/", 1)[0] in FORBIDDEN_TOP_LEVEL_PACKAGES
        ]

        if missing or forbidden:
            failed = True
            print(f"{wheel_path} failed content checks:", file=sys.stderr)
            for member in missing:
                print(f"  missing required member: {member}", file=sys.stderr)
            for member in forbidden:
                print(f"  forbidden top-level package member: {member}", file=sys.stderr)

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
