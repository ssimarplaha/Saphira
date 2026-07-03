from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Any


def _command_id(payload: Mapping[str, Any]) -> str:
    return str(payload.get("command_id") or time.time_ns())


def _created_at() -> float:
    return time.time()


def normalize_positions(raw_positions: object) -> list[dict[str, object]]:
    if not isinstance(raw_positions, list) or not raw_positions:
        raise ValueError("play_sequence requires at least one saved position.")

    positions: list[dict[str, object]] = []
    for position_index, raw_position in enumerate(raw_positions, start=1):
        if not isinstance(raw_position, dict):
            raise ValueError(f"Position {position_index} must be an object.")

        raw_joints = raw_position.get("joints")
        if not isinstance(raw_joints, list) or not raw_joints:
            raise ValueError(f"Position {position_index} must include joints.")

        joints: list[dict[str, float | int]] = []
        for joint_index, raw_joint in enumerate(raw_joints, start=1):
            if not isinstance(raw_joint, dict):
                raise ValueError(
                    f"Position {position_index}, joint {joint_index} must be an object."
                )
            try:
                joint_id = int(raw_joint["joint_id"])
                value_rad = float(raw_joint["value_rad"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    f"Position {position_index}, joint {joint_index} "
                    "requires joint_id and value_rad."
                ) from exc

            joints.append({"joint_id": joint_id, "value_rad": value_rad})

        positions.append(
            {
                "name": str(raw_position.get("name") or f"Position {position_index}"),
                "joints": joints,
            }
        )

    return positions


def normalize_command(payload: Mapping[str, Any]) -> dict[str, object]:
    command_type = payload.get("command")
    if command_type == "set_joint":
        try:
            joint_id = int(payload["joint_id"])
            value_rad = float(payload["value_rad"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("set_joint requires joint_id and value_rad.") from exc

        return {
            "command_id": _command_id(payload),
            "command": "set_joint",
            "joint_id": joint_id,
            "value_rad": value_rad,
            "created_at": _created_at(),
        }

    if command_type == "reset_pose":
        try:
            speed_rad_per_sec = float(payload.get("speed_rad_per_sec", 1.0))
        except (TypeError, ValueError) as exc:
            raise ValueError("reset_pose speed_rad_per_sec must be a number.") from exc

        return {
            "command_id": _command_id(payload),
            "command": "reset_pose",
            "speed_rad_per_sec": speed_rad_per_sec,
            "created_at": _created_at(),
        }

    if command_type == "stop_motion":
        return {
            "command_id": _command_id(payload),
            "command": "stop_motion",
            "created_at": _created_at(),
        }

    if command_type == "play_sequence":
        positions = normalize_positions(payload.get("positions"))
        try:
            speed_rad_per_sec = float(payload.get("speed_rad_per_sec", 1.0))
        except (TypeError, ValueError) as exc:
            raise ValueError("play_sequence speed_rad_per_sec must be a number.") from exc
        loop = bool(payload.get("loop", False))

        return {
            "command_id": _command_id(payload),
            "command": "play_sequence",
            "positions": positions,
            "speed_rad_per_sec": speed_rad_per_sec,
            "loop": loop,
            "created_at": _created_at(),
        }

    if command_type == "stop_playback":
        return {
            "command_id": _command_id(payload),
            "command": "stop_playback",
            "created_at": _created_at(),
        }

    if command_type == "set_playback_speed":
        try:
            speed_rad_per_sec = float(payload["speed_rad_per_sec"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("set_playback_speed requires speed_rad_per_sec.") from exc

        return {
            "command_id": _command_id(payload),
            "command": "set_playback_speed",
            "speed_rad_per_sec": speed_rad_per_sec,
            "created_at": _created_at(),
        }

    if command_type == "set_playback_loop":
        return {
            "command_id": _command_id(payload),
            "command": "set_playback_loop",
            "loop": bool(payload.get("loop", False)),
            "created_at": _created_at(),
        }

    if command_type == "set_arduino_output":
        return {
            "command_id": _command_id(payload),
            "command": "set_arduino_output",
            "enabled": bool(payload.get("enabled", False)),
            "created_at": _created_at(),
        }

    if command_type == "move_tcp":
        side = str(payload.get("side", "")).lower()
        if side not in ("left", "right"):
            raise ValueError("move_tcp side must be left or right.")

        raw_delta = payload.get("delta_m")
        if not isinstance(raw_delta, list) or len(raw_delta) != 3:
            raise ValueError("move_tcp requires delta_m with three values.")

        try:
            delta_m = [float(value) for value in raw_delta]
        except (TypeError, ValueError) as exc:
            raise ValueError("move_tcp delta_m values must be numbers.") from exc

        return {
            "command_id": _command_id(payload),
            "command": "move_tcp",
            "side": side,
            "delta_m": delta_m,
            "created_at": _created_at(),
        }

    if command_type == "set_tcp_velocity":
        side = str(payload.get("side", "")).lower()
        if side not in ("left", "right"):
            raise ValueError("set_tcp_velocity side must be left or right.")

        frame = str(payload.get("frame", "world")).lower()
        if frame not in ("world", "tool"):
            raise ValueError("set_tcp_velocity frame must be world or tool.")

        raw_velocity = payload.get("velocity_mps")
        if not isinstance(raw_velocity, list) or len(raw_velocity) != 3:
            raise ValueError("set_tcp_velocity requires velocity_mps with three values.")

        try:
            velocity_mps = [float(value) for value in raw_velocity]
        except (TypeError, ValueError) as exc:
            raise ValueError("set_tcp_velocity values must be numbers.") from exc

        return {
            "command_id": _command_id(payload),
            "command": "set_tcp_velocity",
            "side": side,
            "frame": frame,
            "velocity_mps": velocity_mps,
            "created_at": _created_at(),
        }

    if command_type == "set_tcp_jog":
        side = str(payload.get("side", "")).lower()
        if side not in ("left", "right"):
            raise ValueError("set_tcp_jog side must be left or right.")

        mode = str(payload.get("mode", "linear")).lower()
        if mode not in ("linear", "reorient"):
            raise ValueError("set_tcp_jog mode must be linear or reorient.")

        frame = str(payload.get("frame", "world")).lower()
        if frame not in ("world", "tool"):
            raise ValueError("set_tcp_jog frame must be world or tool.")

        raw_linear_velocity = payload.get("linear_velocity_mps", [0.0, 0.0, 0.0])
        if not isinstance(raw_linear_velocity, list) or len(raw_linear_velocity) != 3:
            raise ValueError("set_tcp_jog requires linear_velocity_mps with three values.")

        raw_angular_velocity = payload.get("angular_velocity_rad_s", [0.0, 0.0, 0.0])
        if not isinstance(raw_angular_velocity, list) or len(raw_angular_velocity) != 3:
            raise ValueError("set_tcp_jog requires angular_velocity_rad_s with three values.")

        try:
            linear_velocity_mps = [float(value) for value in raw_linear_velocity]
            angular_velocity_rad_s = [float(value) for value in raw_angular_velocity]
        except (TypeError, ValueError) as exc:
            raise ValueError("set_tcp_jog velocity values must be numbers.") from exc

        return {
            "command_id": _command_id(payload),
            "command": "set_tcp_jog",
            "side": side,
            "mode": mode,
            "frame": frame,
            "linear_velocity_mps": linear_velocity_mps,
            "angular_velocity_rad_s": angular_velocity_rad_s,
            "created_at": _created_at(),
        }

    raise ValueError("Unsupported command.")
