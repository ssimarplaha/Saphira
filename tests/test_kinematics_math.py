from __future__ import annotations

import numpy as np
import pytest

from athena.kinematics.tcp_kinematics import (
    normalize_quaternion_wxyz,
    normalize_side,
    parse_joint_assignments,
    quaternion_wxyz_to_rotation_matrix,
    rotation_matrix_to_quaternion_wxyz,
    side_joint_position_mapping,
)


def test_normalize_side_rejects_unknown_side() -> None:
    assert normalize_side("LEFT") == "left"
    with pytest.raises(ValueError, match="side must be"):
        normalize_side("center")


def test_quaternion_rotation_round_trip() -> None:
    quat = normalize_quaternion_wxyz([0.9238795, 0.0, 0.3826834, 0.0])
    rotation = quaternion_wxyz_to_rotation_matrix(quat)
    round_trip = rotation_matrix_to_quaternion_wxyz(rotation)

    assert np.allclose(np.abs(round_trip), np.abs(quat), atol=1e-6)


def test_parse_joint_assignments_supports_degrees() -> None:
    assignments = parse_joint_assignments(["left/L_Elbow=90"], degrees=True)

    assert assignments["left/L_Elbow"] == pytest.approx(np.pi / 2)


def test_side_joint_position_mapping_validates_shape() -> None:
    mapping = side_joint_position_mapping("right", [0, 1, 2, 3, 4, 5])

    assert mapping["right/R_Shoulder"] == 0.0
    assert mapping["right/R_Hand"] == 5.0
    with pytest.raises(ValueError, match="Expected 6"):
        side_joint_position_mapping("right", [0, 1])
