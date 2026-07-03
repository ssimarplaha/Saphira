from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypeAlias

import numpy as np

from athena.paths import model_path

if TYPE_CHECKING:
    import mujoco


def _require_mujoco():
    try:
        import mujoco
    except ImportError as exc:
        raise RuntimeError(
            "MuJoCo kinematics dependencies are not installed. "
            "Install runtime dependencies with: pip install -r requirements.txt"
        ) from exc
    return mujoco


DEFAULT_MODEL_PATH = model_path()
NumericVector: TypeAlias = Sequence[float] | np.ndarray
JointPositionInput: TypeAlias = Mapping[Any, float] | NumericVector

LEFT_TCP_SITE = "left/tcp"
RIGHT_TCP_SITE = "right/tcp"
TCP_SITE_NAMES = {
    "left": LEFT_TCP_SITE,
    "right": RIGHT_TCP_SITE,
}

LEFT_JOINT_NAMES = (
    "left/L_Shoulder",
    "left/L_UpperArm",
    "left/L_Elbow",
    "left/L_LowerArm",
    "left/L_Wrist",
    "left/L_Hand",
)
RIGHT_JOINT_NAMES = (
    "right/R_Shoulder",
    "right/R_UpperArm",
    "right/R_Elbow",
    "right/R_LowerArm",
    "right/R_Wrist",
    "right/R_Hand",
)
SIDE_JOINT_NAMES = {
    "left": LEFT_JOINT_NAMES,
    "right": RIGHT_JOINT_NAMES,
}


@dataclass(frozen=True)
class TcpPose:
    side: str
    site_name: str
    position_m: np.ndarray
    rotation_matrix: np.ndarray
    quaternion_wxyz: np.ndarray

    def as_dict(self) -> dict:
        return {
            "side": self.side,
            "site_name": self.site_name,
            "position_m": self.position_m.tolist(),
            "rotation_matrix": self.rotation_matrix.tolist(),
            "quaternion_wxyz": self.quaternion_wxyz.tolist(),
        }


@dataclass(frozen=True)
class IkResult:
    side: str
    success: bool
    iterations: int
    error_norm: float
    position_error_norm: float
    orientation_error_norm: float
    target_position_m: np.ndarray
    target_quaternion_wxyz: np.ndarray | None
    tcp_pose: TcpPose
    joint_positions: dict[str, float]

    def as_dict(self) -> dict:
        return {
            "side": self.side,
            "success": self.success,
            "iterations": self.iterations,
            "error_norm": self.error_norm,
            "position_error_norm": self.position_error_norm,
            "orientation_error_norm": self.orientation_error_norm,
            "target_position_m": self.target_position_m.tolist(),
            "target_quaternion_wxyz": (
                None
                if self.target_quaternion_wxyz is None
                else self.target_quaternion_wxyz.tolist()
            ),
            "tcp_pose": self.tcp_pose.as_dict(),
            "joint_positions": self.joint_positions,
        }


def load_model(model_path: Path = DEFAULT_MODEL_PATH) -> tuple[mujoco.MjModel, mujoco.MjData]:
    mujoco = _require_mujoco()
    model = mujoco.MjModel.from_xml_path(str(model_path))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)
    return model, data


def normalize_side(side: str) -> str:
    normalized = side.lower()
    if normalized not in TCP_SITE_NAMES:
        raise ValueError("side must be 'left' or 'right'.")
    return normalized


def site_id_for_side(model: mujoco.MjModel, side: str) -> int:
    mujoco = _require_mujoco()
    normalized = normalize_side(side)
    site_name = TCP_SITE_NAMES[normalized]
    site_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, site_name)
    if site_id == -1:
        raise ValueError(f"TCP site '{site_name}' was not found in the model.")
    return site_id


def joint_id_for_name(model: mujoco.MjModel, joint_name: str) -> int:
    mujoco = _require_mujoco()
    joint_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, joint_name)
    if joint_id == -1:
        raise ValueError(f"Joint '{joint_name}' was not found in the model.")
    return joint_id


def joint_names_for_side(side: str) -> tuple[str, ...]:
    return SIDE_JOINT_NAMES[normalize_side(side)]


def side_joint_position_mapping(side: str, values: NumericVector) -> dict[str, float]:
    names = joint_names_for_side(side)
    qpos = np.asarray(values, dtype=float)
    if qpos.shape != (len(names),):
        raise ValueError(
            f"Expected {len(names)} joint values for the {normalize_side(side)} arm, "
            f"got shape {qpos.shape}."
        )
    return dict(zip(names, (float(value) for value in qpos), strict=True))


def rotation_matrix_to_quaternion_wxyz(rotation_matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(rotation_matrix, dtype=float).reshape(3, 3)
    trace = float(np.trace(matrix))

    if trace > 0.0:
        scale = np.sqrt(trace + 1.0) * 2.0
        quat = np.array(
            [
                0.25 * scale,
                (matrix[2, 1] - matrix[1, 2]) / scale,
                (matrix[0, 2] - matrix[2, 0]) / scale,
                (matrix[1, 0] - matrix[0, 1]) / scale,
            ],
            dtype=float,
        )
    else:
        diagonal_index = int(np.argmax(np.diag(matrix)))
        if diagonal_index == 0:
            scale = np.sqrt(1.0 + matrix[0, 0] - matrix[1, 1] - matrix[2, 2]) * 2.0
            quat = np.array(
                [
                    (matrix[2, 1] - matrix[1, 2]) / scale,
                    0.25 * scale,
                    (matrix[0, 1] + matrix[1, 0]) / scale,
                    (matrix[0, 2] + matrix[2, 0]) / scale,
                ],
                dtype=float,
            )
        elif diagonal_index == 1:
            scale = np.sqrt(1.0 + matrix[1, 1] - matrix[0, 0] - matrix[2, 2]) * 2.0
            quat = np.array(
                [
                    (matrix[0, 2] - matrix[2, 0]) / scale,
                    (matrix[0, 1] + matrix[1, 0]) / scale,
                    0.25 * scale,
                    (matrix[1, 2] + matrix[2, 1]) / scale,
                ],
                dtype=float,
            )
        else:
            scale = np.sqrt(1.0 + matrix[2, 2] - matrix[0, 0] - matrix[1, 1]) * 2.0
            quat = np.array(
                [
                    (matrix[1, 0] - matrix[0, 1]) / scale,
                    (matrix[0, 2] + matrix[2, 0]) / scale,
                    (matrix[1, 2] + matrix[2, 1]) / scale,
                    0.25 * scale,
                ],
                dtype=float,
            )

    norm = float(np.linalg.norm(quat))
    if norm == 0.0:
        return np.array([1.0, 0.0, 0.0, 0.0], dtype=float)
    return quat / norm


def normalize_quaternion_wxyz(quaternion_wxyz: NumericVector) -> np.ndarray:
    quat = np.asarray(quaternion_wxyz, dtype=float)
    if quat.shape != (4,):
        raise ValueError("quaternion_wxyz must contain exactly four values.")

    norm = float(np.linalg.norm(quat))
    if norm == 0.0:
        raise ValueError("quaternion_wxyz cannot be the zero quaternion.")
    return quat / norm


def quaternion_wxyz_to_rotation_matrix(quaternion_wxyz: NumericVector) -> np.ndarray:
    w, x, y, z = normalize_quaternion_wxyz(quaternion_wxyz)
    return np.array(
        [
            [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)],
            [2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)],
            [2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)],
        ],
        dtype=float,
    )


def roll_pitch_yaw_to_rotation_matrix(roll_pitch_yaw: NumericVector) -> np.ndarray:
    roll, pitch, yaw = np.asarray(roll_pitch_yaw, dtype=float)
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cy, sy = np.cos(yaw), np.sin(yaw)

    rotation_x = np.array(
        [[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]],
        dtype=float,
    )
    rotation_y = np.array(
        [[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]],
        dtype=float,
    )
    rotation_z = np.array(
        [[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]],
        dtype=float,
    )
    return rotation_z @ rotation_y @ rotation_x


def orientation_error_vector(
    current_rotation_matrix: np.ndarray,
    target_rotation_matrix: np.ndarray,
) -> np.ndarray:
    current = np.asarray(current_rotation_matrix, dtype=float).reshape(3, 3)
    target = np.asarray(target_rotation_matrix, dtype=float).reshape(3, 3)
    return 0.5 * np.sum(
        [np.cross(current[:, axis], target[:, axis]) for axis in range(3)],
        axis=0,
    )


def set_joint_positions(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    joint_positions: JointPositionInput,
) -> None:
    mujoco = _require_mujoco()
    if isinstance(joint_positions, Mapping):
        for joint_key, value in joint_positions.items():
            joint_id = (
                int(joint_key)
                if isinstance(joint_key, int)
                else joint_id_for_name(model, str(joint_key))
            )
            qpos_address = int(model.jnt_qposadr[joint_id])
            value_rad = float(value)
            if model.jnt_limited[joint_id]:
                lo, hi = model.jnt_range[joint_id]
                value_rad = float(np.clip(value_rad, lo, hi))
            data.qpos[qpos_address] = value_rad
    else:
        qpos = np.asarray(joint_positions, dtype=float)
        if qpos.shape != data.qpos.shape:
            raise ValueError(f"Expected qpos shape {data.qpos.shape}, got {qpos.shape}.")
        data.qpos[:] = qpos

    data.qvel[:] = 0.0
    mujoco.mj_forward(model, data)


def set_side_joint_positions(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str,
    joint_values: NumericVector,
) -> None:
    set_joint_positions(model, data, side_joint_position_mapping(side, joint_values))


def joint_positions(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str | None = None,
) -> dict[str, float]:
    names = LEFT_JOINT_NAMES + RIGHT_JOINT_NAMES if side is None else joint_names_for_side(side)

    values = {}
    for joint_name in names:
        joint_id = joint_id_for_name(model, joint_name)
        qpos_address = int(model.jnt_qposadr[joint_id])
        values[joint_name] = float(data.qpos[qpos_address])
    return values


def forward_kinematics(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str,
    joint_values: JointPositionInput | None = None,
) -> TcpPose:
    normalized = normalize_side(side)
    if joint_values is not None:
        if isinstance(joint_values, Mapping):
            set_joint_positions(model, data, joint_values)
        else:
            qpos = np.asarray(joint_values, dtype=float)
            side_joint_count = len(joint_names_for_side(normalized))
            if qpos.shape == (side_joint_count,):
                set_side_joint_positions(model, data, normalized, qpos)
            elif qpos.shape == data.qpos.shape:
                set_joint_positions(model, data, qpos)
            else:
                raise ValueError(
                    f"Expected {side_joint_count} {normalized} arm joint values "
                    f"or full qpos shape {data.qpos.shape}, got shape {qpos.shape}."
                )

    return tcp_pose(model, data, normalized)


def tcp_pose(model: mujoco.MjModel, data: mujoco.MjData, side: str) -> TcpPose:
    mujoco = _require_mujoco()
    normalized = normalize_side(side)
    site_id = site_id_for_side(model, normalized)
    mujoco.mj_forward(model, data)

    rotation_matrix = data.site_xmat[site_id].reshape(3, 3).copy()
    return TcpPose(
        side=normalized,
        site_name=TCP_SITE_NAMES[normalized],
        position_m=data.site_xpos[site_id].copy(),
        rotation_matrix=rotation_matrix,
        quaternion_wxyz=rotation_matrix_to_quaternion_wxyz(rotation_matrix),
    )


def tcp_poses(model: mujoco.MjModel, data: mujoco.MjData) -> dict[str, TcpPose]:
    return {
        "left": tcp_pose(model, data, "left"),
        "right": tcp_pose(model, data, "right"),
    }


def tcp_jacobian(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str,
) -> tuple[np.ndarray, np.ndarray]:
    mujoco = _require_mujoco()
    site_id = site_id_for_side(model, side)
    jacp = np.zeros((3, model.nv), dtype=float)
    jacr = np.zeros((3, model.nv), dtype=float)
    mujoco.mj_jacSite(model, data, jacp, jacr, site_id)
    return jacp, jacr


def solve_tcp_ik(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str,
    target_position_m: NumericVector,
    *,
    target_quaternion_wxyz: NumericVector | None = None,
    target_rotation_matrix: Sequence[Sequence[float]] | np.ndarray | None = None,
    tolerance: float = 1e-4,
    orientation_tolerance: float = 1e-3,
    max_iterations: int = 200,
    damping: float = 1e-4,
    step_scale: float = 0.7,
    max_joint_step: float = 0.08,
    position_weight: float = 1.0,
    orientation_weight: float = 0.25,
) -> IkResult:
    mujoco = _require_mujoco()
    normalized = normalize_side(side)
    target = np.asarray(target_position_m, dtype=float)
    if target.shape != (3,):
        raise ValueError("target_position_m must contain exactly three values.")
    if target_quaternion_wxyz is not None and target_rotation_matrix is not None:
        raise ValueError("Use either target_quaternion_wxyz or target_rotation_matrix, not both.")

    target_rotation = None
    target_quaternion = None
    if target_quaternion_wxyz is not None:
        target_quaternion = normalize_quaternion_wxyz(target_quaternion_wxyz)
        target_rotation = quaternion_wxyz_to_rotation_matrix(target_quaternion)
    elif target_rotation_matrix is not None:
        target_rotation = np.asarray(target_rotation_matrix, dtype=float).reshape(3, 3)
        target_quaternion = rotation_matrix_to_quaternion_wxyz(target_rotation)

    if position_weight <= 0.0:
        raise ValueError("position_weight must be greater than zero.")
    if target_rotation is not None and orientation_weight <= 0.0:
        raise ValueError(
            "orientation_weight must be greater than zero when orientation IK is enabled."
        )

    joint_ids = [joint_id_for_name(model, name) for name in joint_names_for_side(normalized)]
    dof_addresses = [int(model.jnt_dofadr[joint_id]) for joint_id in joint_ids]
    qpos_addresses = [int(model.jnt_qposadr[joint_id]) for joint_id in joint_ids]

    position_error_norm = float("inf")
    orientation_error_norm = 0.0
    iterations = 0
    for iteration in range(1, max_iterations + 1):
        iterations = iteration
        mujoco.mj_forward(model, data)
        pose = tcp_pose(model, data, normalized)
        position_error = target - pose.position_m
        position_error_norm = float(np.linalg.norm(position_error))

        errors = [position_weight * position_error]
        jacp, jacr = tcp_jacobian(model, data, normalized)
        jacobian_blocks = [position_weight * jacp[:, dof_addresses]]

        if target_rotation is None:
            orientation_error_norm = 0.0
        else:
            orientation_error = orientation_error_vector(pose.rotation_matrix, target_rotation)
            orientation_error_norm = float(np.linalg.norm(orientation_error))
            errors.append(orientation_weight * orientation_error)
            jacobian_blocks.append(orientation_weight * jacr[:, dof_addresses])

        error = np.concatenate(errors)
        jacobian = np.vstack(jacobian_blocks)
        if (
            position_error_norm <= tolerance
            and orientation_error_norm <= orientation_tolerance
        ):
            break

        lhs = jacobian @ jacobian.T + damping * np.eye(jacobian.shape[0])
        delta = jacobian.T @ np.linalg.solve(lhs, error)
        delta *= step_scale

        max_delta = float(np.max(np.abs(delta)))
        if max_delta > max_joint_step:
            delta *= max_joint_step / max_delta

        for joint_id, qpos_address, qpos_delta in zip(
            joint_ids,
            qpos_addresses,
            delta,
            strict=True,
        ):
            updated = float(data.qpos[qpos_address] + qpos_delta)
            if model.jnt_limited[joint_id]:
                lo, hi = model.jnt_range[joint_id]
                updated = float(np.clip(updated, lo, hi))
            data.qpos[qpos_address] = updated

    mujoco.mj_forward(model, data)
    final_pose = tcp_pose(model, data, normalized)
    final_position_error = target - final_pose.position_m
    final_position_error_norm = float(np.linalg.norm(final_position_error))
    final_orientation_error_norm = 0.0
    final_error_components = [position_weight * final_position_error]
    if target_rotation is not None:
        final_orientation_error = orientation_error_vector(
            final_pose.rotation_matrix,
            target_rotation,
        )
        final_orientation_error_norm = float(np.linalg.norm(final_orientation_error))
        final_error_components.append(orientation_weight * final_orientation_error)
    final_error = float(np.linalg.norm(np.concatenate(final_error_components)))
    return IkResult(
        side=normalized,
        success=(
            final_position_error_norm <= tolerance
            and final_orientation_error_norm <= orientation_tolerance
        ),
        iterations=iterations,
        error_norm=final_error,
        position_error_norm=final_position_error_norm,
        orientation_error_norm=final_orientation_error_norm,
        target_position_m=target,
        target_quaternion_wxyz=target_quaternion,
        tcp_pose=final_pose,
        joint_positions=joint_positions(model, data, normalized),
    )


def solve_tcp_position_ik(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str,
    target_position_m: NumericVector,
    *,
    tolerance: float = 1e-4,
    max_iterations: int = 200,
    damping: float = 1e-4,
    step_scale: float = 0.7,
    max_joint_step: float = 0.08,
) -> IkResult:
    return solve_tcp_ik(
        model,
        data,
        side,
        target_position_m,
        tolerance=tolerance,
        max_iterations=max_iterations,
        damping=damping,
        step_scale=step_scale,
        max_joint_step=max_joint_step,
    )


def print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2))


def parse_joint_assignments(
    entries: Sequence[str],
    *,
    degrees: bool = False,
) -> dict[str, float]:
    assignments: dict[str, float] = {}
    for entry in entries:
        if "=" not in entry:
            raise ValueError(f"Joint assignment '{entry}' must use NAME=VALUE.")

        name, raw_value = entry.split("=", 1)
        name = name.strip()
        if not name:
            raise ValueError(f"Joint assignment '{entry}' is missing a joint name.")

        value = float(raw_value)
        assignments[name] = float(np.radians(value) if degrees else value)
    return assignments


def apply_cli_joint_state(
    model: mujoco.MjModel,
    data: mujoco.MjData,
    side: str,
    qpos_values: Sequence[float] | None,
    joint_assignments: Sequence[str],
    *,
    degrees: bool = False,
) -> None:
    if qpos_values is not None:
        qpos = np.asarray(qpos_values, dtype=float)
        if degrees:
            qpos = np.radians(qpos)

        if side != "both" and qpos.shape == (len(joint_names_for_side(side)),):
            set_side_joint_positions(model, data, side, qpos)
        elif qpos.shape == data.qpos.shape:
            set_joint_positions(model, data, qpos)
        else:
            expected = f"{data.qpos.size} full-model values"
            if side != "both":
                expected = f"{len(joint_names_for_side(side))} side values or {expected}"
            raise ValueError(f"--qpos expected {expected}, got {qpos.size}.")

    assignments = parse_joint_assignments(joint_assignments, degrees=degrees)
    if assignments:
        set_joint_positions(model, data, assignments)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Inspect or solve Athena TCP kinematics.")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--side", choices=("left", "right", "both"), default="both")
    parser.add_argument(
        "--qpos",
        nargs="+",
        type=float,
        help=(
            "Forward-kinematics joint values. Provide six values for the selected side "
            "or all model qpos values."
        ),
    )
    parser.add_argument(
        "--joint",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="Set one named joint before FK or IK. Can be repeated.",
    )
    parser.add_argument(
        "--degrees",
        action="store_true",
        help="Interpret --qpos, --joint, and --target-euler angle values as degrees.",
    )
    parser.add_argument(
        "--target",
        nargs=3,
        type=float,
        metavar=("X", "Y", "Z"),
        help="TCP target position in meters for IK.",
    )
    parser.add_argument(
        "--target-quat",
        nargs=4,
        type=float,
        metavar=("W", "X", "Y", "Z"),
        help="Optional target TCP orientation quaternion for pose IK.",
    )
    parser.add_argument(
        "--target-euler",
        nargs=3,
        type=float,
        metavar=("ROLL", "PITCH", "YAW"),
        help="Optional target TCP roll, pitch, yaw orientation for pose IK.",
    )
    parser.add_argument(
        "--ik-tolerance",
        type=float,
        default=1e-4,
        help="Position tolerance in meters for IK success.",
    )
    parser.add_argument(
        "--orientation-tolerance",
        type=float,
        default=1e-3,
        help="Orientation tolerance in radians for pose IK success.",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=200,
        help="Maximum IK solver iterations.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    model, data = load_model(args.model)

    try:
        apply_cli_joint_state(
            model,
            data,
            args.side,
            args.qpos,
            args.joint,
            degrees=args.degrees,
        )
    except ValueError as error:
        raise SystemExit(str(error)) from error

    if args.target is not None:
        if args.side == "both":
            raise SystemExit("--target requires --side left or --side right.")
        if args.target_quat is not None and args.target_euler is not None:
            raise SystemExit("Use either --target-quat or --target-euler, not both.")

        target_rotation_matrix = None
        if args.target_euler is not None:
            target_euler = np.asarray(args.target_euler, dtype=float)
            if args.degrees:
                target_euler = np.radians(target_euler)
            target_rotation_matrix = roll_pitch_yaw_to_rotation_matrix(target_euler)

        result = solve_tcp_ik(
            model,
            data,
            args.side,
            args.target,
            target_quaternion_wxyz=args.target_quat,
            target_rotation_matrix=target_rotation_matrix,
            tolerance=args.ik_tolerance,
            orientation_tolerance=args.orientation_tolerance,
            max_iterations=args.max_iterations,
        )
        print_json(result.as_dict())
        return

    if args.target_quat is not None or args.target_euler is not None:
        raise SystemExit("--target-quat and --target-euler require --target.")

    if args.side == "both":
        print_json(
            {
                side: forward_kinematics(model, data, side).as_dict()
                for side in TCP_SITE_NAMES
            }
        )
    else:
        print_json(forward_kinematics(model, data, args.side).as_dict())


if __name__ == "__main__":
    main()
