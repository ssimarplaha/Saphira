"""Compatibility entry point for the TCP kinematics tool."""

from __future__ import annotations

try:
    from .tcp_kinematics import main
except ImportError:
    from tcp_kinematics import main


if __name__ == "__main__":
    main()
