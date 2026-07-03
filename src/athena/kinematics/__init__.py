"""Kinematics utilities and experiments."""

_EXPORTS = {
    "LEFT_TCP_SITE",
    "RIGHT_TCP_SITE",
    "IkResult",
    "TcpPose",
    "forward_kinematics",
    "joint_positions",
    "load_model",
    "set_joint_positions",
    "set_side_joint_positions",
    "solve_tcp_ik",
    "solve_tcp_position_ik",
    "tcp_jacobian",
    "tcp_pose",
    "tcp_poses",
}

__all__ = [
    "LEFT_TCP_SITE",
    "RIGHT_TCP_SITE",
    "IkResult",
    "TcpPose",
    "forward_kinematics",
    "joint_positions",
    "load_model",
    "set_joint_positions",
    "set_side_joint_positions",
    "solve_tcp_ik",
    "solve_tcp_position_ik",
    "tcp_jacobian",
    "tcp_pose",
    "tcp_poses",
]


def __getattr__(name: str):
    if name not in _EXPORTS:
        raise AttributeError(name)
    from athena.kinematics import tcp_kinematics

    return getattr(tcp_kinematics, name)
