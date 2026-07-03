from __future__ import annotations

import pytest

from athena.dashboard.commands import normalize_command


def test_normalize_command_preserves_expected_tcp_jog_shape() -> None:
    command = normalize_command(
        {
            "command_id": "abc",
            "command": "set_tcp_jog",
            "side": "LEFT",
            "mode": "reorient",
            "frame": "tool",
            "linear_velocity_mps": ["0", "0.01", "0"],
            "angular_velocity_rad_s": [0.1, 0.0, 0.0],
        }
    )

    assert command["command_id"] == "abc"
    assert command["command"] == "set_tcp_jog"
    assert command["side"] == "left"
    assert command["mode"] == "reorient"
    assert command["frame"] == "tool"
    assert command["linear_velocity_mps"] == [0.0, 0.01, 0.0]
    assert command["angular_velocity_rad_s"] == [0.1, 0.0, 0.0]
    assert isinstance(command["created_at"], float)


def test_normalize_command_rejects_bad_tcp_side() -> None:
    with pytest.raises(ValueError, match="side must be left or right"):
        normalize_command({"command": "move_tcp", "side": "center", "delta_m": [0, 0, 0]})


def test_normalize_command_validates_playback_positions() -> None:
    command = normalize_command(
        {
            "command": "play_sequence",
            "positions": [{"name": "A", "joints": [{"joint_id": "1", "value_rad": "0.2"}]}],
            "speed_rad_per_sec": "1.2",
            "loop": True,
        }
    )

    assert command["command"] == "play_sequence"
    assert command["speed_rad_per_sec"] == 1.2
    assert command["loop"] is True
    assert command["positions"] == [{"name": "A", "joints": [{"joint_id": 1, "value_rad": 0.2}]}]
