"""Local dashboard server for MuJoCo joint telemetry.

Run from the repository root:

    python3 src/dashboard_server.py
"""

from __future__ import annotations

import argparse
import json
import time
from collections import deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
INDEX_PATH = DASHBOARD_DIR / "index.html"
DATA_DIR = PROJECT_ROOT / "data"
DASHBOARD_ROUTE = "/openaxis/saphira"
OPENAXIS_ROUTE = "/saphira"
STATE_PATH = DATA_DIR / "joint_teleop_state.json"
HISTORY_PATH = DATA_DIR / "joint_teleop_history.jsonl"
COMMAND_PATH = DATA_DIR / "joint_teleop_command.json"
VIEW_FRAME_PATH = DATA_DIR / "mujoco_view.png"
MAX_HISTORY_READ_BYTES = 512 * 1024
CLIENT_DISCONNECT_ERRORS = (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)


def read_state() -> dict:
    if not STATE_PATH.exists():
        return {
            "available": False,
            "message": "No MuJoCo telemetry yet. Start joint_teleop to stream data.",
        }
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {
            "available": False,
            "message": "MuJoCo telemetry is updating. Waiting for the next frame.",
        }


def read_history(limit: int) -> dict:
    if not HISTORY_PATH.exists():
        return {"available": False, "items": []}

    lines = deque(maxlen=max(limit, 1))
    with HISTORY_PATH.open("rb") as history_file:
        history_file.seek(0, 2)
        file_size = history_file.tell()
        history_file.seek(max(0, file_size - MAX_HISTORY_READ_BYTES))
        for line in history_file.read().decode("utf-8", errors="ignore").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            try:
                lines.append(json.loads(stripped))
            except json.JSONDecodeError:
                continue

    return {"available": bool(lines), "items": list(lines)}


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "AthenaDashboard/0.1"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html", "/openaxis", "/openaxis/"):
            self.redirect_to(self.dashboard_route_for_host())
            return

        if parsed.path in (
            DASHBOARD_ROUTE,
            f"{DASHBOARD_ROUTE}/",
            OPENAXIS_ROUTE,
            f"{OPENAXIS_ROUTE}/",
        ):
            self.serve_file(INDEX_PATH, "text/html; charset=utf-8")
            return

        if parsed.path == "/data/logo.png":
            self.serve_file(DATA_DIR / "logo.png", "image/png")
            return

        if parsed.path == "/api/state":
            self.serve_json(read_state())
            return

        if parsed.path == "/api/history":
            query = parse_qs(parsed.query)
            try:
                limit = int(query.get("limit", ["240"])[0])
            except ValueError:
                limit = 240
            self.serve_json(read_history(limit))
            return

        if parsed.path == "/api/view/frame.png":
            self.serve_file(VIEW_FRAME_PATH, "image/png")
            return

        if parsed.path == "/api/health":
            self.serve_json({"ok": True})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def redirect_to(self, location: str) -> None:
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def dashboard_route_for_host(self) -> str:
        host = self.headers.get("Host", "").split(":", 1)[0].lower()
        if host == "openaxis":
            return OPENAXIS_ROUTE
        return DASHBOARD_ROUTE

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/command":
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        try:
            payload = self.read_json_body()
            command = self.normalize_command(payload)
        except ValueError as error:
            self.serve_json({"ok": False, "error": str(error)}, HTTPStatus.BAD_REQUEST)
            return

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        command_tmp_path = COMMAND_PATH.with_suffix(".tmp")
        command_tmp_path.write_text(json.dumps(command, indent=2), encoding="utf-8")
        command_tmp_path.replace(COMMAND_PATH)
        self.serve_json({"ok": True, "command": command})

    def log_message(self, _format: str, *_args) -> None:
        return

    def serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        body = path.read_bytes()
        self.serve_body(body, content_type)

    def serve_body(
        self,
        body: bytes,
        content_type: str,
        status: HTTPStatus = HTTPStatus.OK,
    ) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except CLIENT_DISCONNECT_ERRORS:
            self.close_connection = True

    def read_json_body(self) -> dict:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc

        if content_length <= 0:
            raise ValueError("Missing JSON request body.")

        raw_body = self.rfile.read(content_length)
        try:
            return json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("Request body must be valid JSON.") from exc

    def normalize_command(self, payload: dict) -> dict:
        command_type = payload.get("command")
        if command_type == "set_joint":
            try:
                joint_id = int(payload["joint_id"])
                value_rad = float(payload["value_rad"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError("set_joint requires joint_id and value_rad.") from exc

            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "set_joint",
                "joint_id": joint_id,
                "value_rad": value_rad,
                "created_at": time.time(),
            }

        if command_type == "reset_pose":
            try:
                speed_rad_per_sec = float(payload.get("speed_rad_per_sec", 1.0))
            except (TypeError, ValueError) as exc:
                raise ValueError("reset_pose speed_rad_per_sec must be a number.") from exc

            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "reset_pose",
                "speed_rad_per_sec": speed_rad_per_sec,
                "created_at": time.time(),
            }

        if command_type == "stop_motion":
            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "stop_motion",
                "created_at": time.time(),
            }

        if command_type == "play_sequence":
            positions = self.normalize_positions(payload.get("positions"))
            try:
                speed_rad_per_sec = float(payload.get("speed_rad_per_sec", 1.0))
            except (TypeError, ValueError) as exc:
                raise ValueError("play_sequence speed_rad_per_sec must be a number.") from exc
            loop = bool(payload.get("loop", False))

            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "play_sequence",
                "positions": positions,
                "speed_rad_per_sec": speed_rad_per_sec,
                "loop": loop,
                "created_at": time.time(),
            }

        if command_type == "stop_playback":
            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "stop_playback",
                "created_at": time.time(),
            }

        if command_type == "set_playback_speed":
            try:
                speed_rad_per_sec = float(payload["speed_rad_per_sec"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(
                    "set_playback_speed requires speed_rad_per_sec."
                ) from exc

            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "set_playback_speed",
                "speed_rad_per_sec": speed_rad_per_sec,
                "created_at": time.time(),
            }

        if command_type == "set_playback_loop":
            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "set_playback_loop",
                "loop": bool(payload.get("loop", False)),
                "created_at": time.time(),
            }

        if command_type == "set_arduino_output":
            return {
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "set_arduino_output",
                "enabled": bool(payload.get("enabled", False)),
                "created_at": time.time(),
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
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "move_tcp",
                "side": side,
                "delta_m": delta_m,
                "created_at": time.time(),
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
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "set_tcp_velocity",
                "side": side,
                "frame": frame,
                "velocity_mps": velocity_mps,
                "created_at": time.time(),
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
                "command_id": payload.get("command_id") or str(time.time_ns()),
                "command": "set_tcp_jog",
                "side": side,
                "mode": mode,
                "frame": frame,
                "linear_velocity_mps": linear_velocity_mps,
                "angular_velocity_rad_s": angular_velocity_rad_s,
                "created_at": time.time(),
            }

        raise ValueError("Unsupported command.")

    def normalize_positions(self, raw_positions: object) -> list[dict]:
        if not isinstance(raw_positions, list) or not raw_positions:
            raise ValueError("play_sequence requires at least one saved position.")

        positions = []
        for position_index, raw_position in enumerate(raw_positions, start=1):
            if not isinstance(raw_position, dict):
                raise ValueError(f"Position {position_index} must be an object.")

            raw_joints = raw_position.get("joints")
            if not isinstance(raw_joints, list) or not raw_joints:
                raise ValueError(f"Position {position_index} must include joints.")

            joints = []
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

    def serve_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.serve_body(body, "application/json; charset=utf-8", status)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the local joint telemetry dashboard.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind.")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Dashboard running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
