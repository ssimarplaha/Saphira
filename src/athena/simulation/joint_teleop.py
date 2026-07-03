from __future__ import annotations

import argparse
import json
import struct
import threading
import time
import webbrowser
import zlib
from contextlib import suppress
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import numpy as np

from athena.hardware.arduino_pwm import ArduinoPwmBridge, HardwareConfigError
from athena.kinematics.tcp_kinematics import (
    TCP_SITE_NAMES,
    joint_id_for_name,
    joint_names_for_side,
    solve_tcp_position_ik,
    tcp_jacobian,
    tcp_poses,
)
from athena.paths import (
    hardware_config_path,
    model_path,
    runtime_paths,
)

glfw: Any = None
mujoco: Any = None


def load_runtime_dependencies() -> None:
    global glfw, mujoco

    try:
        import glfw as loaded_glfw

        import mujoco as loaded_mujoco
    except ImportError as exc:
        raise RuntimeError(
            "MuJoCo simulation dependencies are not installed. "
            "Install runtime dependencies with: pip install -r requirements.txt"
        ) from exc

    glfw = loaded_glfw
    mujoco = loaded_mujoco


DEFAULT_MODEL_PATH = model_path()
DEFAULT_HARDWARE_CONFIG_PATH = hardware_config_path()
RUNTIME_PATHS = runtime_paths()
DATA_DIR = RUNTIME_PATHS.data_dir
STATE_PATH = RUNTIME_PATHS.state_path
HISTORY_PATH = RUNTIME_PATHS.history_path
COMMAND_PATH = RUNTIME_PATHS.command_path
VIEW_FRAME_PATH = RUNTIME_PATHS.view_frame_path


def configure_runtime_paths(data_dir: Path | str | None = None) -> None:
    global RUNTIME_PATHS, DATA_DIR, STATE_PATH, HISTORY_PATH, COMMAND_PATH, VIEW_FRAME_PATH

    RUNTIME_PATHS = runtime_paths(data_dir)
    DATA_DIR = RUNTIME_PATHS.data_dir
    STATE_PATH = RUNTIME_PATHS.state_path
    HISTORY_PATH = RUNTIME_PATHS.history_path
    COMMAND_PATH = RUNTIME_PATHS.command_path
    VIEW_FRAME_PATH = RUNTIME_PATHS.view_frame_path
DEFAULT_STEP = 0.05
MIN_STEP = 0.005
DEFAULT_SMOOTHING = 0.0
DEFAULT_TELEMETRY_HZ = 20.0
DEFAULT_DASHBOARD_HOST = "127.0.0.1"
DEFAULT_DASHBOARD_PORT = 8765
DEFAULT_VIEWER_MODE = "browser"
DEFAULT_BROWSER_VIEW_WIDTH = 960
DEFAULT_BROWSER_VIEW_HEIGHT = 720
DEFAULT_BROWSER_VIEW_FPS = 24.0
WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 1000
MAX_FRAME_DT = 0.05
TELEMETRY_MOTION_EPSILON = 2e-4
PLAYBACK_REACHED_EPSILON = 0.02
DEFAULT_PLAYBACK_SPEED = 1.0
MIN_PLAYBACK_SPEED = 0.05
MAX_PLAYBACK_SPEED = 8.0
MAX_TCP_DELTA_M = 0.03
MAX_TCP_SPEED_MPS = 0.08
MAX_TCP_ANGULAR_SPEED_RAD_S = 1.2
MAX_TCP_JOINT_SPEED_RAD_S = 6.0
MAX_TCP_TARGET_JOINT_STEP_RAD = 0.08
TCP_CONTROL_TIMEOUT_S = 0.25
TCP_DEADBAND_MPS = 1e-4
TCP_ANGULAR_DEADBAND_RAD_S = 1e-4
TCP_DAMPING = 1e-6
TCP_LINEAR_WEIGHT = 1.0
TCP_ORIENTATION_HOLD_WEIGHT = 0.25
TCP_REORIENT_POSITION_HOLD_WEIGHT = 1.0
TCP_REORIENT_ANGULAR_WEIGHT = 0.35
ARM_LINK_BODY_NAMES = {
    "left": (
        "left/Shoulder_Link",
        "left/UpperArm_Link",
        "left/Elbow_Link",
        "left/LowerArm_Link",
        "left/Hand_Link",
        "left/gripper_base",
    ),
    "right": (
        "right/Shoulder_Link",
        "right/UpperArm_Link",
        "right/Elbow_Link",
        "right/LowerArm_Link",
        "right/Hand_Link",
        "right/gripper_base",
    ),
}
DASHBOARD_HAND_JOINT_LIMITS_RAD = {
    "left/L_Hand": (0.0, float(np.deg2rad(50.0))),
    "right/R_Hand": (float(np.deg2rad(-50.0)), 0.0),
}
OPENAXIS_BANNER = r"""
   ____                               _
  / __ \                             (_)
 | |  | |_ __   ___ _ __   __ _ __  ___  ___
 | |  | | '_ \ / _ \ '_ \ / _` |\ \/ / |/ __|
 | |__| | |_) |  __/ | | | (_| | >  <| |\__\
 \____/| .__/ \___|_| |_|\__,_|/_/\_\_||___/
        | |
        |_|
 -------------------------------------------------
        _____             _     _
       / ____|           | |   (_)
      | (___   __ _ _ __ | |__  _ _ __ __ _
       \___ \ / _` | '_ \| '_ \| | '__/ _` |
       ____) | (_| | |_) | | | | | | | (_| |
      |_____/ \__,_| .__/|_| |_|_|_|  \__,_|
                   | |
                   |_|
""".strip("\n")


def start_dashboard_server(
    host: str,
    port: int,
    open_browser: bool,
    data_dir: Path | str | None = None,
    port_attempts: int = 20,
) -> tuple[ThreadingHTTPServer, str]:
    from athena.dashboard.server import (
        DashboardHandler,
    )
    from athena.dashboard.server import (
        configure_runtime_paths as configure_dashboard_runtime_paths,
    )

    configure_dashboard_runtime_paths(data_dir)
    last_error = None
    for candidate_port in range(port, port + port_attempts):
        try:
            server = ThreadingHTTPServer((host, candidate_port), DashboardHandler)
            break
        except OSError as error:
            last_error = error
    else:
        raise RuntimeError(
            f"Could not start dashboard server on ports {port}-{port + port_attempts - 1}."
        ) from last_error

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    url = f"http://{host}:{server.server_port}"
    if open_browser:
        webbrowser.open(url)

    return server, url


def encode_png_rgb(rgb: np.ndarray) -> bytes:
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("PNG encoding requires an RGB image array.")

    height, width, _channels = rgb.shape
    rows = []
    for row_index in range(height):
        rows.append(b"\x00" + np.ascontiguousarray(rgb[row_index]).tobytes())
    raw = b"".join(rows)

    def chunk(chunk_type: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + chunk_type
            + payload
            + struct.pack(">I", zlib.crc32(chunk_type + payload) & 0xFFFFFFFF)
        )

    return b"".join(
        (
            b"\x89PNG\r\n\x1a\n",
            chunk(
                b"IHDR",
                struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0),
            ),
            chunk(b"IDAT", zlib.compress(raw, level=1)),
            chunk(b"IEND", b""),
        )
    )


class JointTeleop:
    def __init__(
        self,
        model_path: Path,
        step: float,
        smoothing: float,
        telemetry_hz: float,
        viewer_mode: str,
        browser_view_width: int,
        browser_view_height: int,
        browser_view_fps: float,
        dashboard_url: str | None = None,
        hardware_bridge: ArduinoPwmBridge | None = None,
    ) -> None:
        self.model_path = model_path
        self.step = max(step, MIN_STEP)
        self.smoothing = max(smoothing, 0.0)
        self.telemetry_interval = 1.0 / max(telemetry_hz, 1.0)
        self.viewer_mode = (
            viewer_mode
            if viewer_mode in ("browser", "native", "both", "none")
            else DEFAULT_VIEWER_MODE
        )
        self.native_view_enabled = self.viewer_mode in ("native", "both")
        self.browser_view_enabled = self.viewer_mode in ("browser", "both")
        self.rendering_enabled = self.viewer_mode != "none"
        self.browser_view_width = max(int(browser_view_width), 240)
        self.browser_view_height = max(int(browser_view_height), 180)
        self.browser_view_interval = 1.0 / max(browser_view_fps, 1.0)
        self.last_browser_view_frame_time = 0.0
        self.dashboard_url = dashboard_url
        self.hardware_bridge = hardware_bridge
        self.hardware_output_enabled = hardware_bridge is not None

        self.model = mujoco.MjModel.from_xml_path(str(model_path))
        self.data = mujoco.MjData(self.model)

        if self.model.nkey > 0:
            mujoco.mj_resetDataKeyframe(self.model, self.data, 0)
        else:
            mujoco.mj_resetData(self.model, self.data)
        mujoco.mj_forward(self.model, self.data)

        self.editable_joints = [
            joint_id
            for joint_id in range(self.model.njnt)
            if self.model.jnt_type[joint_id]
            in (mujoco.mjtJoint.mjJNT_HINGE, mujoco.mjtJoint.mjJNT_SLIDE)
        ]
        if not self.editable_joints:
            raise RuntimeError("The model does not expose any hinge or slide joints.")

        self.joint_actuator_ids = self.position_actuators_by_joint()
        self.selected_joint_index = 0
        self.reset_qpos = self.data.qpos.copy()
        self.target_qpos = self.data.qpos.copy()
        self.control_qpos = self.data.qpos.copy()
        self.sim_time_accumulator = 0.0
        self.ik_data = mujoco.MjData(self.model)
        self.tcp_joint_cache = self.build_tcp_joint_cache()
        self.tcp_velocity_side: str | None = None
        self.tcp_velocity_mps = np.zeros(3, dtype=float)
        self.tcp_angular_velocity_rad_s = np.zeros(3, dtype=float)
        self.tcp_velocity_frame = "world"
        self.tcp_motion_mode = "linear"
        self.tcp_velocity_expires_at = 0.0
        self.playback_waypoints: list[np.ndarray] = []
        self.playback_index = 0
        self.playback_speed = DEFAULT_PLAYBACK_SPEED
        self.playback_loop = False
        self.playback_active = False
        self.sync_actuator_controls()
        mujoco.mj_forward(self.model, self.data)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        HISTORY_PATH.write_text("", encoding="utf-8")
        self.clear_browser_view_frame()
        self.last_command_id = self.current_command_id()
        self.last_command_mtime_ns = self.current_command_mtime_ns()
        self.last_telemetry_time = 0.0

        self.window = None
        self.context = None
        self.scene = None
        self.option = None
        self.camera = None
        self.perturb = None

        self.button_left = False
        self.button_right = False
        self.button_middle = False
        self.last_x = 0.0
        self.last_y = 0.0

    def clear_browser_view_frame(self) -> None:
        for path in (VIEW_FRAME_PATH, VIEW_FRAME_PATH.with_suffix(".tmp")):
            with suppress(FileNotFoundError):
                path.unlink()

    def write_browser_view_frame(self, rgb: np.ndarray) -> None:
        frame_tmp_path = VIEW_FRAME_PATH.with_suffix(".tmp")
        frame_tmp_path.write_bytes(encode_png_rgb(rgb))
        frame_tmp_path.replace(VIEW_FRAME_PATH)

    def build_tcp_joint_cache(self) -> dict[str, list[tuple[int, int, int]]]:
        cache: dict[str, list[tuple[int, int, int]]] = {}
        for side in TCP_SITE_NAMES:
            cache[side] = []
            for joint_name in joint_names_for_side(side):
                joint_id = joint_id_for_name(self.model, joint_name)
                cache[side].append(
                    (
                        joint_id,
                        int(self.model.jnt_dofadr[joint_id]),
                        int(self.model.jnt_qposadr[joint_id]),
                    )
                )
        return cache

    def joint_id(self) -> int:
        return self.editable_joints[self.selected_joint_index]

    def joint_name(self, joint_id: int) -> str:
        return mujoco.mj_id2name(
            self.model,
            mujoco.mjtObj.mjOBJ_JOINT,
            joint_id,
        ) or f"joint_{joint_id}"

    def joint_qpos_address(self, joint_id: int) -> int:
        return int(self.model.jnt_qposadr[joint_id])

    def position_actuators_by_joint(self) -> dict[int, int]:
        actuator_ids: dict[int, int] = {}
        editable_joint_ids = set(self.editable_joints)
        for actuator_id in range(self.model.nu):
            if self.model.actuator_trntype[actuator_id] != mujoco.mjtTrn.mjTRN_JOINT:
                continue

            joint_id = int(self.model.actuator_trnid[actuator_id][0])
            if joint_id in editable_joint_ids and joint_id not in actuator_ids:
                actuator_ids[joint_id] = actuator_id

        missing_joint_ids = [
            joint_id
            for joint_id in self.editable_joints
            if joint_id not in actuator_ids
        ]
        if missing_joint_ids:
            missing_names = ", ".join(
                self.joint_name(joint_id) for joint_id in missing_joint_ids
            )
            raise RuntimeError(
                "Dashboard control needs joint position actuators for smooth MuJoCo "
                f"motion. Missing actuators for: {missing_names}"
            )

        return actuator_ids

    def actuator_ctrl_range(self, joint_id: int) -> tuple[float, float]:
        actuator_id = self.joint_actuator_ids[joint_id]
        if self.model.actuator_ctrllimited[actuator_id]:
            lo, hi = self.model.actuator_ctrlrange[actuator_id]
        else:
            lo, hi = self.model.jnt_range[joint_id]
        return float(lo), float(hi)

    def clamp_joint_target(self, joint_id: int, value_rad: float) -> float:
        lo, hi = self.actuator_ctrl_range(joint_id)
        return float(np.clip(value_rad, lo, hi))

    def clamp_dashboard_joint_target(self, joint_id: int, value_rad: float) -> float:
        joint_name = self.joint_name(joint_id)
        limited_range = DASHBOARD_HAND_JOINT_LIMITS_RAD.get(joint_name)
        if limited_range is not None:
            lo, hi = limited_range
            value_rad = float(np.clip(value_rad, lo, hi))
        return self.clamp_joint_target(joint_id, value_rad)

    def sync_actuator_controls(self) -> None:
        for joint_id, actuator_id in self.joint_actuator_ids.items():
            qpos_address = self.joint_qpos_address(joint_id)
            self.data.ctrl[actuator_id] = self.clamp_joint_target(
                joint_id,
                float(self.control_qpos[qpos_address]),
            )

    def hardware_status_snapshot(self) -> dict:
        if self.hardware_bridge is None:
            return {
                "enabled": False,
                "connected": False,
                "output_enabled": False,
                "dry_run": False,
                "port": None,
                "enabled_joint_count": 0,
                "enabled_joints": [],
            }

        snapshot = self.hardware_bridge.status_snapshot()
        snapshot["output_enabled"] = bool(
            self.hardware_output_enabled and snapshot.get("connected", False)
        )
        return snapshot

    def hardware_joint_targets(self) -> dict[str, float]:
        targets = {}
        for joint_id in self.editable_joints:
            qpos_address = self.joint_qpos_address(joint_id)
            targets[self.joint_name(joint_id)] = float(self.control_qpos[qpos_address])
        return targets

    def sync_hardware_controls(self, *, force: bool = False) -> None:
        if self.hardware_bridge is None or not self.hardware_output_enabled:
            return
        try:
            self.hardware_bridge.send_joint_targets(
                self.hardware_joint_targets(),
                force=force,
            )
        except Exception as error:
            print(f"[arduino] output disabled after write error: {error}")
            self.hardware_output_enabled = False
            with suppress(Exception):
                self.hardware_bridge.close()
            self.hardware_bridge = None

    def joint_target_error(self) -> float:
        errors = []
        for joint_id in self.editable_joints:
            qpos_address = self.joint_qpos_address(joint_id)
            errors.append(abs(self.target_qpos[qpos_address] - self.data.qpos[qpos_address]))
        return float(max(errors, default=0.0))

    def editable_qpos_delta(self, target_qpos: np.ndarray, source_qpos: np.ndarray) -> np.ndarray:
        delta = np.zeros_like(source_qpos)
        for joint_id in self.editable_joints:
            qpos_address = self.joint_qpos_address(joint_id)
            delta[qpos_address] = target_qpos[qpos_address] - source_qpos[qpos_address]
        return delta

    def print_startup_banner(self) -> None:
        print("")
        print(OPENAXIS_BANNER)
        print("")
        print("Openaxis Athena")
        if self.dashboard_url:
            print(f"Dashboard: {self.dashboard_url}")
        print(f"Viewer: {self.viewer_mode}")
        print("")

    def print_help(self) -> None:
        if self.native_view_enabled:
            print("\nManual joint controls")
            print("  N / B         : select next or previous joint")
            print("  K / J         : increase or decrease selected joint")
            print("  U / D         : double or halve the step size")
            print("  P             : print current joint values")
            print("  R             : reset to the initial pose")
            print("  Q or Esc      : quit")
            print("  Mouse drag    : rotate, pan, zoom camera")
            print("  Mouse wheel   : zoom camera")
        else:
            self.print_startup_banner()
        if self.native_view_enabled and self.browser_view_enabled:
            print("  Browser view  : live MuJoCo render in the dashboard")
        print("")

    def print_selected_joint(self) -> None:
        if not self.native_view_enabled:
            return

        joint_id = self.joint_id()
        qpos_address = self.joint_qpos_address(joint_id)
        target_rad = float(self.target_qpos[qpos_address])
        target_deg = float(np.degrees(target_rad))
        actual_rad = float(self.data.qpos[qpos_address])
        actual_deg = float(np.degrees(actual_rad))
        lo, hi = self.model.jnt_range[joint_id]
        print(
            f"[selected] {self.selected_joint_index + 1:02d}/{len(self.editable_joints):02d} "
            f"{self.joint_name(joint_id)} "
            f"target={target_rad: .4f} rad ({target_deg: .2f} deg) "
            f"actual={actual_rad: .4f} rad ({actual_deg: .2f} deg) "
            f"range=({lo: .4f}, {hi: .4f}) step={self.step: .4f}"
        )

    def print_joint_values(self) -> None:
        print("\nCurrent joint values")
        for display_index, joint_id in enumerate(self.editable_joints, start=1):
            qpos_address = self.joint_qpos_address(joint_id)
            value_rad = float(self.data.qpos[qpos_address])
            value_deg = float(np.degrees(value_rad))
            print(
                f"  {display_index:02d}. {self.joint_name(joint_id):<20} "
                f"{value_rad: .4f} rad  {value_deg: .2f} deg"
            )
        print("")

    def build_snapshot(self, event: str) -> dict:
        joints = []
        for display_index, joint_id in enumerate(self.editable_joints, start=1):
            qpos_address = self.joint_qpos_address(joint_id)
            value_rad = float(self.data.qpos[qpos_address])
            value_deg = float(np.degrees(value_rad))
            target_rad = float(self.target_qpos[qpos_address])
            target_deg = float(np.degrees(target_rad))
            actuator_id = self.joint_actuator_ids[joint_id]
            control_rad = float(self.data.ctrl[actuator_id])
            control_deg = float(np.degrees(control_rad))
            lo, hi = self.model.jnt_range[joint_id]
            joints.append(
                {
                    "index": display_index,
                    "joint_id": int(joint_id),
                    "name": self.joint_name(joint_id),
                    "qpos_address": qpos_address,
                    "value_rad": value_rad,
                    "value_deg": value_deg,
                    "target_rad": target_rad,
                    "target_deg": target_deg,
                    "control_rad": control_rad,
                    "control_deg": control_deg,
                    "range_min": float(lo),
                    "range_max": float(hi),
                    "selected": display_index - 1 == self.selected_joint_index,
                }
            )

        selected_joint = joints[self.selected_joint_index]
        tcp_snapshot = self.build_tcp_snapshot()
        return {
            "available": True,
            "timestamp": time.time(),
            "event": event,
            "model_path": str(self.model_path),
            "view": {
                "mode": self.viewer_mode,
                "browser_enabled": self.browser_view_enabled,
                "native_enabled": self.native_view_enabled,
                "frame_url": "/api/view/frame.png",
                "width": self.browser_view_width,
                "height": self.browser_view_height,
                "fps": 1.0 / self.browser_view_interval,
            },
            "step": self.step,
            "smoothing": self.smoothing,
            "playback": {
                "active": self.playback_active,
                "index": self.playback_index + 1 if self.playback_active else 0,
                "count": len(self.playback_waypoints),
                "speed_rad_per_sec": self.playback_speed,
                "loop": self.playback_loop,
            },
            "hardware": self.hardware_status_snapshot(),
            "tcp": tcp_snapshot,
            "arms": self.build_arm_snapshot(tcp_snapshot),
            "joint_count": len(joints),
            "selected_joint": selected_joint,
            "joints": joints,
        }

    def build_tcp_snapshot(self) -> dict:
        poses = tcp_poses(self.model, self.data)
        return {
            side: {
                "site_name": pose.site_name,
                "position_m": pose.position_m.tolist(),
                "quaternion_wxyz": pose.quaternion_wxyz.tolist(),
            }
            for side, pose in poses.items()
        }

    def build_arm_snapshot(self, tcp_snapshot: dict[str, dict]) -> dict:
        arms = {}
        for side, body_names in ARM_LINK_BODY_NAMES.items():
            points = []
            side_joint_names = joint_names_for_side(side)
            for body_index, body_name in enumerate(body_names):
                body_id = mujoco.mj_name2id(
                    self.model,
                    mujoco.mjtObj.mjOBJ_BODY,
                    body_name,
                )
                if body_id == -1:
                    continue

                point = {
                    "name": body_name,
                    "role": "link",
                    "position_m": self.data.xpos[body_id].tolist(),
                }
                if body_index < len(side_joint_names):
                    joint_name = side_joint_names[body_index]
                    joint_id = joint_id_for_name(self.model, joint_name)
                    qpos_address = self.joint_qpos_address(joint_id)
                    range_min, range_max = self.actuator_ctrl_range(joint_id)
                    point["joint"] = {
                        "joint_id": int(joint_id),
                        "name": joint_name,
                        "value_rad": float(self.data.qpos[qpos_address]),
                        "target_rad": float(self.target_qpos[qpos_address]),
                        "range_min": range_min,
                        "range_max": range_max,
                    }

                points.append(point)

            tcp = tcp_snapshot.get(side, {})
            tcp_position = tcp.get("position_m")
            if isinstance(tcp_position, list) and len(tcp_position) == 3:
                points.append(
                    {
                        "name": tcp.get("site_name", f"{side}/tcp"),
                        "role": "tcp",
                        "position_m": tcp_position,
                    }
                )

            arms[side] = {"points": points}
        return arms

    def export_snapshot(self, event: str, append_history: bool = True) -> None:
        snapshot = self.build_snapshot(event)
        state_tmp_path = STATE_PATH.with_suffix(".tmp")
        state_tmp_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        state_tmp_path.replace(STATE_PATH)
        if not append_history:
            return
        with HISTORY_PATH.open("a", encoding="utf-8") as history_file:
            history_file.write(json.dumps(snapshot) + "\n")

    def current_command_mtime_ns(self) -> int | None:
        try:
            return COMMAND_PATH.stat().st_mtime_ns
        except FileNotFoundError:
            return None

    def current_command_id(self) -> str | None:
        if not COMMAND_PATH.exists():
            return None
        try:
            command = json.loads(COMMAND_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
        return command.get("command_id")

    def poll_dashboard_command(self) -> None:
        command_mtime_ns = self.current_command_mtime_ns()
        if command_mtime_ns is None:
            return
        if command_mtime_ns == self.last_command_mtime_ns:
            return
        self.last_command_mtime_ns = command_mtime_ns

        try:
            command = json.loads(COMMAND_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return

        command_id = command.get("command_id")
        if not command_id or command_id == self.last_command_id:
            return

        self.last_command_id = command_id
        command_type = command.get("command")
        if command_type == "set_joint":
            self.apply_dashboard_joint_command(command)
        elif command_type == "reset_pose":
            self.reset_pose(command)
        elif command_type == "stop_motion":
            self.stop_motion()
        elif command_type == "play_sequence":
            self.start_playback(command)
        elif command_type == "stop_playback":
            self.stop_playback("dashboard_stop")
        elif command_type == "set_playback_speed":
            self.set_playback_speed(command)
        elif command_type == "set_playback_loop":
            self.set_playback_loop(command)
        elif command_type == "set_arduino_output":
            self.set_hardware_output(command)
        elif command_type == "move_tcp":
            self.apply_tcp_delta_command(command)
        elif command_type == "set_tcp_velocity":
            self.apply_tcp_velocity_command(command)
        elif command_type == "set_tcp_jog":
            self.apply_tcp_jog_command(command)

    def apply_dashboard_joint_command(self, command: dict) -> None:
        try:
            joint_id = int(command["joint_id"])
            value_rad = float(command["value_rad"])
        except (KeyError, TypeError, ValueError):
            return

        if joint_id not in self.editable_joints:
            return

        self.stop_playback(export=False)
        self.stop_tcp_velocity_control()
        self.selected_joint_index = self.editable_joints.index(joint_id)
        qpos_address = self.joint_qpos_address(joint_id)
        self.target_qpos[qpos_address] = self.clamp_dashboard_joint_target(
            joint_id,
            value_rad,
        )
        self.export_snapshot("dashboard_target", append_history=False)

    def stop_tcp_velocity_control(self) -> None:
        self.tcp_velocity_side = None
        self.tcp_velocity_mps[:] = 0.0
        self.tcp_angular_velocity_rad_s[:] = 0.0
        self.tcp_velocity_expires_at = 0.0

    def apply_tcp_delta_command(self, command: dict) -> None:
        try:
            side = str(command["side"]).lower()
            delta_m = np.asarray(command["delta_m"], dtype=float)
        except (KeyError, TypeError, ValueError):
            return

        if side not in TCP_SITE_NAMES or delta_m.shape != (3,):
            return

        delta_norm = float(np.linalg.norm(delta_m))
        if delta_norm > MAX_TCP_DELTA_M:
            delta_m = delta_m * (MAX_TCP_DELTA_M / delta_norm)

        self.stop_playback(export=False)
        self.stop_tcp_velocity_control()
        ik_data = mujoco.MjData(self.model)
        ik_data.qpos[:] = self.target_qpos
        ik_data.qvel[:] = 0.0
        mujoco.mj_forward(self.model, ik_data)

        current_pose = tcp_poses(self.model, ik_data)[side]
        target_position = current_pose.position_m + delta_m
        result = solve_tcp_position_ik(
            self.model,
            ik_data,
            side,
            target_position,
            tolerance=1e-4,
            max_iterations=60,
            damping=1e-4,
            step_scale=0.8,
            max_joint_step=0.06,
        )

        if not result.success and result.error_norm > 0.02:
            return

        solved_qpos = self.target_qpos.copy()
        for joint_name in joint_names_for_side(side):
            joint_id = joint_id_for_name(self.model, joint_name)
            qpos_address = self.joint_qpos_address(joint_id)
            solved_qpos[qpos_address] = self.clamp_joint_target(
                joint_id,
                float(ik_data.qpos[qpos_address]),
            )

        target_delta = self.editable_qpos_delta(solved_qpos, self.target_qpos)
        max_target_delta = float(np.max(np.abs(target_delta)))
        if max_target_delta > MAX_TCP_TARGET_JOINT_STEP_RAD:
            solved_qpos = self.target_qpos + (
                target_delta * (MAX_TCP_TARGET_JOINT_STEP_RAD / max_target_delta)
            )
        self.target_qpos[:] = solved_qpos

        self.export_snapshot("tcp_target", append_history=False)

    def apply_tcp_velocity_command(self, command: dict) -> None:
        self.apply_tcp_jog_command(
            {
                "side": command.get("side"),
                "mode": "linear",
                "frame": command.get("frame", "world"),
                "linear_velocity_mps": command.get("velocity_mps"),
                "angular_velocity_rad_s": [0.0, 0.0, 0.0],
            }
        )

    def apply_tcp_jog_command(self, command: dict) -> None:
        try:
            side = str(command["side"]).lower()
            mode = str(command.get("mode", "linear")).lower()
            frame = str(command.get("frame", "world")).lower()
            linear_velocity_mps = np.asarray(
                command.get("linear_velocity_mps", [0.0, 0.0, 0.0]),
                dtype=float,
            )
            angular_velocity_rad_s = np.asarray(
                command.get("angular_velocity_rad_s", [0.0, 0.0, 0.0]),
                dtype=float,
            )
        except (KeyError, TypeError, ValueError):
            return

        if side not in TCP_SITE_NAMES:
            return
        if mode not in ("linear", "reorient"):
            return
        if frame not in ("world", "tool"):
            return
        if linear_velocity_mps.shape != (3,) or angular_velocity_rad_s.shape != (3,):
            return

        linear_speed = float(np.linalg.norm(linear_velocity_mps))
        angular_speed = float(np.linalg.norm(angular_velocity_rad_s))
        if linear_speed <= TCP_DEADBAND_MPS and angular_speed <= TCP_ANGULAR_DEADBAND_RAD_S:
            self.stop_tcp_velocity_control()
            return
        if linear_speed > MAX_TCP_SPEED_MPS:
            linear_velocity_mps = linear_velocity_mps * (MAX_TCP_SPEED_MPS / linear_speed)
        if angular_speed > MAX_TCP_ANGULAR_SPEED_RAD_S:
            angular_velocity_rad_s = (
                angular_velocity_rad_s * (MAX_TCP_ANGULAR_SPEED_RAD_S / angular_speed)
            )

        self.stop_playback(export=False)
        self.tcp_velocity_side = side
        self.tcp_motion_mode = mode
        self.tcp_velocity_mps[:] = linear_velocity_mps
        self.tcp_angular_velocity_rad_s[:] = angular_velocity_rad_s
        self.tcp_velocity_frame = frame
        self.tcp_velocity_expires_at = time.monotonic() + TCP_CONTROL_TIMEOUT_S

    def advance_tcp_velocity_target(self, timestep: float) -> bool:
        side = self.tcp_velocity_side
        if side is None:
            return False
        if time.monotonic() > self.tcp_velocity_expires_at:
            self.stop_tcp_velocity_control()
            return False

        self.ik_data.qpos[:] = self.target_qpos
        self.ik_data.qvel[:] = 0.0
        mujoco.mj_forward(self.model, self.ik_data)

        pose = tcp_poses(self.model, self.ik_data)[side]
        linear_velocity_world = self.tcp_velocity_mps.copy()
        angular_velocity_world = self.tcp_angular_velocity_rad_s.copy()
        if self.tcp_velocity_frame == "tool":
            linear_velocity_world = pose.rotation_matrix @ linear_velocity_world
            angular_velocity_world = pose.rotation_matrix @ angular_velocity_world

        linear_speed = float(np.linalg.norm(linear_velocity_world))
        angular_speed = float(np.linalg.norm(angular_velocity_world))
        if linear_speed <= TCP_DEADBAND_MPS and angular_speed <= TCP_ANGULAR_DEADBAND_RAD_S:
            return False
        if linear_speed > MAX_TCP_SPEED_MPS:
            linear_velocity_world *= MAX_TCP_SPEED_MPS / linear_speed
        if angular_speed > MAX_TCP_ANGULAR_SPEED_RAD_S:
            angular_velocity_world *= MAX_TCP_ANGULAR_SPEED_RAD_S / angular_speed

        jacp, jacr = tcp_jacobian(self.model, self.ik_data, side)
        joint_cache = self.tcp_joint_cache[side]
        dof_addresses = [dof_address for _joint_id, dof_address, _qpos_address in joint_cache]
        qpos_addresses = [
            qpos_address for _joint_id, _dof_address, qpos_address in joint_cache
        ]
        joint_ids = [joint_id for joint_id, _dof_address, _qpos_address in joint_cache]

        jacp_side = jacp[:, dof_addresses]
        jacr_side = jacr[:, dof_addresses]
        if self.tcp_motion_mode == "reorient":
            jacobian = np.vstack(
                (
                    TCP_REORIENT_POSITION_HOLD_WEIGHT * jacp_side,
                    TCP_REORIENT_ANGULAR_WEIGHT * jacr_side,
                )
            )
            target_velocity = np.concatenate(
                (
                    np.zeros(3, dtype=float),
                    TCP_REORIENT_ANGULAR_WEIGHT * angular_velocity_world,
                )
            )
        else:
            jacobian = np.vstack(
                (
                    TCP_LINEAR_WEIGHT * jacp_side,
                    TCP_ORIENTATION_HOLD_WEIGHT * jacr_side,
                )
            )
            target_velocity = np.concatenate(
                (
                    TCP_LINEAR_WEIGHT * linear_velocity_world,
                    np.zeros(3, dtype=float),
                )
            )

        lhs = jacobian @ jacobian.T + TCP_DAMPING * np.eye(jacobian.shape[0])
        try:
            qvel = jacobian.T @ np.linalg.solve(lhs, target_velocity)
        except np.linalg.LinAlgError:
            return False

        if not np.all(np.isfinite(qvel)):
            return False

        qvel = np.clip(qvel, -MAX_TCP_JOINT_SPEED_RAD_S, MAX_TCP_JOINT_SPEED_RAD_S)
        qpos_delta = qvel * timestep
        changed = False
        for joint_id, qpos_address, delta in zip(
            joint_ids,
            qpos_addresses,
            qpos_delta,
            strict=True,
        ):
            updated = float(self.target_qpos[qpos_address] + delta)
            if self.model.jnt_limited[joint_id]:
                lo, hi = self.model.jnt_range[joint_id]
                updated = float(np.clip(updated, lo, hi))

            if abs(updated - self.target_qpos[qpos_address]) > 1e-8:
                self.target_qpos[qpos_address] = updated
                changed = True

        return changed

    def build_waypoint(self, position: dict) -> np.ndarray | None:
        waypoint = self.target_qpos.copy()
        joints = position.get("joints")
        if not isinstance(joints, list):
            return None

        valid_joint_count = 0
        for item in joints:
            if not isinstance(item, dict):
                continue
            try:
                joint_id = int(item["joint_id"])
                value_rad = float(item["value_rad"])
            except (KeyError, TypeError, ValueError):
                continue
            if joint_id not in self.editable_joints:
                continue

            qpos_address = self.joint_qpos_address(joint_id)
            waypoint[qpos_address] = self.clamp_dashboard_joint_target(joint_id, value_rad)
            valid_joint_count += 1

        if valid_joint_count == 0:
            return None
        return waypoint

    def start_playback(self, command: dict) -> None:
        positions = command.get("positions")
        if not isinstance(positions, list) or not positions:
            return

        waypoints = []
        for position in positions:
            if not isinstance(position, dict):
                continue
            waypoint = self.build_waypoint(position)
            if waypoint is not None:
                waypoints.append(waypoint)

        if not waypoints:
            return

        self.stop_tcp_velocity_control()
        try:
            requested_speed = float(command.get("speed_rad_per_sec", DEFAULT_PLAYBACK_SPEED))
        except (TypeError, ValueError):
            requested_speed = DEFAULT_PLAYBACK_SPEED

        self.playback_waypoints = waypoints
        self.playback_index = 0
        self.playback_speed = float(
            np.clip(requested_speed, MIN_PLAYBACK_SPEED, MAX_PLAYBACK_SPEED)
        )
        self.playback_loop = bool(command.get("loop", False))
        self.playback_active = True
        print(
            f"[playback] {len(waypoints)} saved positions at "
            f"{self.playback_speed:.2f} rad/s"
            f"{' looped' if self.playback_loop else ''}"
        )
        self.export_snapshot("playback_start")

    def set_playback_speed(self, command: dict) -> None:
        try:
            requested_speed = float(command["speed_rad_per_sec"])
        except (KeyError, TypeError, ValueError):
            return

        self.playback_speed = float(
            np.clip(requested_speed, MIN_PLAYBACK_SPEED, MAX_PLAYBACK_SPEED)
        )
        self.export_snapshot("playback_speed", append_history=False)

    def set_playback_loop(self, command: dict) -> None:
        self.playback_loop = bool(command.get("loop", False))
        self.export_snapshot("playback_loop_mode", append_history=False)

    def set_hardware_output(self, command: dict) -> None:
        enabled = bool(command.get("enabled", False))
        if self.hardware_bridge is None:
            self.hardware_output_enabled = False
            self.export_snapshot("arduino_unavailable", append_history=False)
            return

        self.hardware_output_enabled = enabled
        if enabled:
            self.sync_hardware_controls(force=True)
            if self.hardware_bridge is not None:
                print("[arduino] dashboard output enabled")
                self.export_snapshot("arduino_output_enabled", append_history=False)
            else:
                self.export_snapshot("arduino_unavailable", append_history=False)
            return

        try:
            self.hardware_bridge.stop_output()
        except Exception as error:
            print(f"[arduino] output disabled after stop error: {error}")
            with suppress(Exception):
                self.hardware_bridge.close()
            self.hardware_bridge = None
            self.hardware_output_enabled = False
        else:
            print("[arduino] dashboard output disabled")

        self.export_snapshot("arduino_output_disabled", append_history=False)

    def stop_playback(self, event: str = "playback_stop", export: bool = True) -> None:
        was_active = self.playback_active
        self.playback_active = False
        self.playback_waypoints = []
        self.playback_index = 0
        self.playback_loop = False
        if was_active and export:
            print("[playback] stopped")
            self.export_snapshot(event)

    def advance_playback_target(self, timestep: float) -> bool:
        if not self.playback_active:
            return False

        if self.playback_index >= len(self.playback_waypoints):
            if self.playback_loop and self.playback_waypoints:
                self.playback_index = 0
                self.export_snapshot("playback_loop")
            else:
                self.stop_playback("playback_complete")
            return True

        waypoint = self.playback_waypoints[self.playback_index]
        target_delta = self.editable_qpos_delta(waypoint, self.target_qpos)
        max_step = self.playback_speed * timestep
        target_distance = float(np.max(np.abs(target_delta)))

        if target_distance > max_step:
            self.target_qpos[:] = self.target_qpos + np.clip(
                target_delta,
                -max_step,
                max_step,
            )
            return True

        self.target_qpos[:] = waypoint
        actual_delta = self.editable_qpos_delta(waypoint, self.data.qpos)
        actual_distance = float(np.max(np.abs(actual_delta)))
        if actual_distance > PLAYBACK_REACHED_EPSILON:
            return True

        self.playback_index += 1
        if self.playback_index >= len(self.playback_waypoints):
            if self.playback_loop:
                self.playback_index = 0
                self.export_snapshot("playback_loop")
            else:
                self.stop_playback("playback_complete")
        else:
            self.export_snapshot("playback_waypoint")
        return True

    def apply_pose(self) -> None:
        self.data.qpos[:] = self.target_qpos
        self.data.qvel[:] = 0
        self.control_qpos[:] = self.target_qpos
        self.sim_time_accumulator = 0.0
        self.sync_actuator_controls()
        mujoco.mj_forward(self.model, self.data)
        self.sync_hardware_controls(force=True)

    def step_simulation(self, dt: float) -> bool:
        if dt <= 0:
            return False

        frame_dt = min(dt, MAX_FRAME_DT)
        self.sim_time_accumulator += frame_dt
        timestep = float(self.model.opt.timestep)
        previous_qpos = self.data.qpos.copy()

        while self.sim_time_accumulator >= timestep:
            self.advance_playback_target(timestep)
            self.advance_tcp_velocity_target(timestep)
            if self.smoothing > 0:
                alpha = 1.0 - np.exp(-self.smoothing * timestep)
                self.control_qpos[:] = self.control_qpos + (
                    (self.target_qpos - self.control_qpos) * alpha
                )
            else:
                self.control_qpos[:] = self.target_qpos

            self.sync_actuator_controls()
            self.sync_hardware_controls()
            mujoco.mj_step(self.model, self.data)
            self.sim_time_accumulator -= timestep

        moved = float(np.max(np.abs(self.data.qpos - previous_qpos))) > TELEMETRY_MOTION_EPSILON
        return moved

    def export_motion_snapshot_if_due(self, event: str) -> None:
        now = time.monotonic()
        if now - self.last_telemetry_time < self.telemetry_interval:
            return
        self.last_telemetry_time = now
        self.export_snapshot(event)

    def select_next_joint(self, direction: int) -> None:
        joint_count = len(self.editable_joints)
        self.selected_joint_index = (self.selected_joint_index + direction) % joint_count
        self.print_selected_joint()
        self.export_snapshot("select_joint")

    def change_selected_joint(self, direction: float) -> None:
        self.stop_playback(export=False)
        self.stop_tcp_velocity_control()
        joint_id = self.joint_id()
        qpos_address = self.joint_qpos_address(joint_id)
        updated = self.target_qpos[qpos_address] + (direction * self.step)
        self.target_qpos[qpos_address] = self.clamp_joint_target(joint_id, updated)
        self.print_selected_joint()
        self.export_snapshot("keyboard_target")

    def change_step(self, scale: float) -> None:
        self.step = max(MIN_STEP, self.step * scale)
        self.print_selected_joint()
        self.export_snapshot("step_size")

    def reset_pose(self, command: dict | None = None) -> None:
        self.stop_playback(export=False)
        self.stop_tcp_velocity_control()
        try:
            requested_speed = float(
                (command or {}).get("speed_rad_per_sec", DEFAULT_PLAYBACK_SPEED)
            )
        except (TypeError, ValueError):
            requested_speed = DEFAULT_PLAYBACK_SPEED

        self.playback_waypoints = [self.reset_qpos.copy()]
        self.playback_index = 0
        self.playback_speed = float(
            np.clip(requested_speed, MIN_PLAYBACK_SPEED, MAX_PLAYBACK_SPEED)
        )
        self.playback_loop = False
        self.playback_active = True
        print(f"[reset] moving to initial pose at {self.playback_speed:.2f} rad/s")
        self.print_selected_joint()
        self.export_snapshot("reset_pose_start")

    def stop_motion(self) -> None:
        self.stop_playback(export=False)
        self.stop_tcp_velocity_control()
        self.target_qpos[:] = self.data.qpos
        self.apply_pose()
        print("[stop] holding current pose")
        self.export_snapshot("stop_motion", append_history=False)

    def key_callback(self, window, key: int, _scancode: int, action: int, _mods: int) -> None:
        if action not in (glfw.PRESS, glfw.REPEAT):
            return

        if key in (glfw.KEY_ESCAPE, glfw.KEY_Q):
            glfw.set_window_should_close(window, True)
        elif key == glfw.KEY_N:
            self.select_next_joint(1)
        elif key == glfw.KEY_B:
            self.select_next_joint(-1)
        elif key == glfw.KEY_K:
            self.change_selected_joint(1.0)
        elif key == glfw.KEY_J:
            self.change_selected_joint(-1.0)
        elif key == glfw.KEY_U:
            self.change_step(2.0)
        elif key == glfw.KEY_D:
            self.change_step(0.5)
        elif key == glfw.KEY_P:
            self.print_joint_values()
            self.export_snapshot("print_snapshot")
        elif key == glfw.KEY_R:
            self.reset_pose()
        elif key == glfw.KEY_H:
            self.print_help()

    def mouse_button_callback(self, window, button: int, action: int, _mods: int) -> None:
        if button == glfw.MOUSE_BUTTON_LEFT:
            self.button_left = action == glfw.PRESS
        elif button == glfw.MOUSE_BUTTON_RIGHT:
            self.button_right = action == glfw.PRESS
        elif button == glfw.MOUSE_BUTTON_MIDDLE:
            self.button_middle = action == glfw.PRESS

        self.last_x, self.last_y = glfw.get_cursor_pos(window)

    def cursor_pos_callback(self, _window, xpos: float, ypos: float) -> None:
        dx = xpos - self.last_x
        dy = ypos - self.last_y
        self.last_x = xpos
        self.last_y = ypos

        sensitivity = 0.005
        if self.button_left:
            action = mujoco.mjtMouse.mjMOUSE_ROTATE_V
        elif self.button_right:
            action = mujoco.mjtMouse.mjMOUSE_ZOOM
        elif self.button_middle:
            action = mujoco.mjtMouse.mjMOUSE_MOVE_V
        else:
            return

        mujoco.mjv_moveCamera(
            self.model,
            action,
            dx * sensitivity,
            dy * sensitivity,
            self.scene,
            self.camera,
        )

    def scroll_callback(self, _window, _x_offset: float, y_offset: float) -> None:
        mujoco.mjv_moveCamera(
            self.model,
            mujoco.mjtMouse.mjMOUSE_ZOOM,
            0.0,
            -0.05 * y_offset,
            self.scene,
            self.camera,
        )

    def setup_window(self) -> None:
        if not glfw.init():
            raise RuntimeError("Could not initialize GLFW")

        glfw.window_hint(
            glfw.DOUBLEBUFFER,
            glfw.TRUE if self.native_view_enabled else glfw.FALSE,
        )
        glfw.window_hint(
            glfw.VISIBLE,
            glfw.TRUE if self.native_view_enabled else glfw.FALSE,
        )
        window_width = WINDOW_WIDTH if self.native_view_enabled else self.browser_view_width
        window_height = WINDOW_HEIGHT if self.native_view_enabled else self.browser_view_height
        self.window = glfw.create_window(
            window_width,
            window_height,
            "Athena Joint Teleop",
            None,
            None,
        )
        if not self.window:
            glfw.terminate()
            raise RuntimeError("Could not create GLFW window")

        glfw.make_context_current(self.window)
        glfw.swap_interval(1 if self.native_view_enabled else 0)

        glfw.set_key_callback(self.window, self.key_callback)
        glfw.set_mouse_button_callback(self.window, self.mouse_button_callback)
        glfw.set_cursor_pos_callback(self.window, self.cursor_pos_callback)
        glfw.set_scroll_callback(self.window, self.scroll_callback)

        self.context = mujoco.MjrContext(
            self.model,
            mujoco.mjtFontScale.mjFONTSCALE_150.value,
        )
        self.scene = mujoco.MjvScene(self.model, maxgeom=2000)
        self.option = mujoco.MjvOption()
        self.camera = mujoco.MjvCamera()
        self.perturb = None

        mujoco.mjv_defaultOption(self.option)
        mujoco.mjv_defaultCamera(self.camera)
        self.camera.azimuth = 110
        self.camera.elevation = -5
        self.camera.distance = 3.5
        self.camera.lookat[0] = -0.9
        self.camera.lookat[1] = 2.5
        self.camera.lookat[2] = 0.0

    def render_frame(self) -> None:
        if self.window is None:
            return

        fb_width, fb_height = glfw.get_framebuffer_size(self.window)
        if fb_width <= 0 or fb_height <= 0:
            return

        viewport = mujoco.MjrRect(0, 0, fb_width, fb_height)

        mujoco.mjv_updateScene(
            self.model,
            self.data,
            self.option,
            self.perturb,
            self.camera,
            mujoco.mjtCatBit.mjCAT_ALL.value,
            self.scene,
        )
        mujoco.mjr_render(viewport, self.scene, self.context)

        now = time.monotonic()
        if (
            self.browser_view_enabled
            and now - self.last_browser_view_frame_time >= self.browser_view_interval
        ):
            rgb = np.empty((fb_height, fb_width, 3), dtype=np.uint8)
            depth = np.empty((fb_height, fb_width), dtype=np.float32)
            mujoco.mjr_readPixels(rgb, depth, viewport, self.context)
            self.write_browser_view_frame(np.flipud(rgb))
            self.last_browser_view_frame_time = now

        if self.native_view_enabled:
            glfw.swap_buffers(self.window)

    def should_keep_running(self) -> bool:
        if self.native_view_enabled and self.window is not None:
            return not glfw.window_should_close(self.window)
        return True

    def run(self) -> None:
        if self.rendering_enabled:
            self.setup_window()
        self.apply_pose()
        self.print_startup_banner()
        self.export_snapshot("startup")

        try:
            last_frame_time = time.monotonic()
            while self.should_keep_running():
                now = time.monotonic()
                dt = now - last_frame_time
                last_frame_time = now

                self.poll_dashboard_command()
                pose_changed = self.step_simulation(dt)
                if pose_changed:
                    self.export_motion_snapshot_if_due("smooth_move")

                if self.rendering_enabled:
                    glfw.poll_events()
                    self.render_frame()
                time.sleep(0.01)
        finally:
            if self.window is not None:
                glfw.destroy_window(self.window)
                glfw.terminate()

        print("Program ended.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="athena sim",
        description="Move MuJoCo joints through position actuators and print values.",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help=f"Path to the MuJoCo XML scene (default: {DEFAULT_MODEL_PATH}).",
    )
    parser.add_argument(
        "--step",
        type=float,
        default=DEFAULT_STEP,
        help=f"Initial joint step size in radians (default: {DEFAULT_STEP}).",
    )
    parser.add_argument(
        "--smoothing",
        type=float,
        default=DEFAULT_SMOOTHING,
        help=(
            "Optional extra smoothing on actuator targets in 1/s. "
            f"Use 0 for native MuJoCo actuator response (default: {DEFAULT_SMOOTHING})."
        ),
    )
    parser.add_argument(
        "--telemetry-hz",
        type=float,
        default=DEFAULT_TELEMETRY_HZ,
        help=f"Dashboard telemetry export rate while moving (default: {DEFAULT_TELEMETRY_HZ}).",
    )
    parser.add_argument(
        "--viewer",
        choices=("browser", "native", "both", "none"),
        default=DEFAULT_VIEWER_MODE,
        help=(
            "Where to render MuJoCo. Use browser for the dashboard viewport, "
            "native for the original desktop window, both for both views, or none "
            f"for telemetry-only simulation (default: {DEFAULT_VIEWER_MODE})."
        ),
    )
    parser.add_argument(
        "--browser-view-width",
        type=int,
        default=DEFAULT_BROWSER_VIEW_WIDTH,
        help=(
            "Browser MuJoCo frame width in pixels "
            f"(default: {DEFAULT_BROWSER_VIEW_WIDTH})."
        ),
    )
    parser.add_argument(
        "--browser-view-height",
        type=int,
        default=DEFAULT_BROWSER_VIEW_HEIGHT,
        help=(
            "Browser MuJoCo frame height in pixels "
            f"(default: {DEFAULT_BROWSER_VIEW_HEIGHT})."
        ),
    )
    parser.add_argument(
        "--browser-view-fps",
        type=float,
        default=DEFAULT_BROWSER_VIEW_FPS,
        help=(
            "Maximum browser MuJoCo frame export rate "
            f"(default: {DEFAULT_BROWSER_VIEW_FPS})."
        ),
    )
    parser.add_argument(
        "--dashboard",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Start the local dashboard server automatically (default: enabled).",
    )
    parser.add_argument(
        "--dashboard-host",
        default=DEFAULT_DASHBOARD_HOST,
        help=f"Dashboard host to bind (default: {DEFAULT_DASHBOARD_HOST}).",
    )
    parser.add_argument(
        "--dashboard-port",
        type=int,
        default=DEFAULT_DASHBOARD_PORT,
        help=f"Dashboard port to try first (default: {DEFAULT_DASHBOARD_PORT}).",
    )
    parser.add_argument(
        "--open-dashboard",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Open the dashboard in the default browser (default: enabled).",
    )
    parser.add_argument(
        "--arduino",
        action="store_true",
        help="Send joint targets to an Arduino/PCA9685 PWM bridge.",
    )
    parser.add_argument(
        "--arduino-port",
        help="Serial port for the Arduino, for example /dev/cu.usbmodem1101.",
    )
    parser.add_argument(
        "--arduino-baud",
        type=int,
        help="Override the Arduino baud rate from the hardware config.",
    )
    parser.add_argument(
        "--arduino-config",
        type=Path,
        default=DEFAULT_HARDWARE_CONFIG_PATH,
        help=f"Path to hardware calibration JSON (default: {DEFAULT_HARDWARE_CONFIG_PATH}).",
    )
    parser.add_argument(
        "--arduino-rate-hz",
        type=float,
        help="Override the hardware output rate from the hardware config.",
    )
    parser.add_argument(
        "--arduino-ack",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Read Arduino OK/ERR responses after writes.",
    )
    parser.add_argument(
        "--dry-run-hardware",
        action="store_true",
        help="Print Arduino PWM commands without opening a serial port.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Directory for Athena command, telemetry, history, and frame files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    configure_runtime_paths(args.data_dir)
    load_runtime_dependencies()
    dashboard_server = None
    dashboard_url = None
    hardware_bridge = None
    hardware_requested = args.arduino or args.dry_run_hardware
    if hardware_requested:
        try:
            hardware_bridge = ArduinoPwmBridge.from_config_file(
                args.arduino_config.resolve(),
                port=args.arduino_port,
                dry_run=args.dry_run_hardware,
                baud=args.arduino_baud,
                read_ack=args.arduino_ack,
                rate_hz=args.arduino_rate_hz,
            )
            hardware_bridge.connect()
        except HardwareConfigError as error:
            raise SystemExit(f"Arduino bridge did not start: {error}") from error

        if not hardware_bridge.enabled_joint_names:
            print(
                "[arduino] no joints are enabled in the hardware config; "
                "set enabled=true after calibrating each channel."
            )

    if args.dashboard:
        try:
            dashboard_server, dashboard_url = start_dashboard_server(
                host=args.dashboard_host,
                port=args.dashboard_port,
                open_browser=args.open_dashboard,
                data_dir=args.data_dir,
            )
        except RuntimeError as error:
            print(f"Dashboard did not start: {error}")

    try:
        JointTeleop(
            model_path=args.model.resolve(),
            step=args.step,
            smoothing=args.smoothing,
            telemetry_hz=args.telemetry_hz,
            viewer_mode=args.viewer,
            browser_view_width=args.browser_view_width,
            browser_view_height=args.browser_view_height,
            browser_view_fps=args.browser_view_fps,
            dashboard_url=dashboard_url,
            hardware_bridge=hardware_bridge,
        ).run()
    finally:
        if hardware_bridge is not None:
            hardware_bridge.close()
        if dashboard_server is not None:
            dashboard_server.shutdown()
            dashboard_server.server_close()


if __name__ == "__main__":
    main()
