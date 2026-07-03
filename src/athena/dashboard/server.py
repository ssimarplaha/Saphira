"""Local dashboard server for MuJoCo joint telemetry.

Run from the repository root:

    python3 src/dashboard_server.py
"""

from __future__ import annotations

import argparse
import json
import mimetypes
from collections import deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from athena.dashboard.commands import normalize_command
from athena.paths import (
    RuntimePaths,
    dashboard_index_path,
    dashboard_static_path,
    runtime_paths,
    source_path,
)

DASHBOARD_ROUTE = "/openaxis/saphira"
OPENAXIS_ROUTE = "/saphira"
INDEX_PATH = dashboard_index_path()
LOGO_PATH = source_path("data", "logo.png") or dashboard_static_path("data", "logo.png")
RUNTIME_PATHS = runtime_paths()
DATA_DIR = RUNTIME_PATHS.data_dir
STATE_PATH = RUNTIME_PATHS.state_path
HISTORY_PATH = RUNTIME_PATHS.history_path
COMMAND_PATH = RUNTIME_PATHS.command_path
VIEW_FRAME_PATH = RUNTIME_PATHS.view_frame_path
MAX_HISTORY_READ_BYTES = 512 * 1024
CLIENT_DISCONNECT_ERRORS = (BrokenPipeError, ConnectionAbortedError, ConnectionResetError)


def configure_runtime_paths(data_dir: Path | str | None = None) -> RuntimePaths:
    global RUNTIME_PATHS, DATA_DIR, STATE_PATH, HISTORY_PATH, COMMAND_PATH, VIEW_FRAME_PATH

    RUNTIME_PATHS = runtime_paths(data_dir)
    DATA_DIR = RUNTIME_PATHS.data_dir
    STATE_PATH = RUNTIME_PATHS.state_path
    HISTORY_PATH = RUNTIME_PATHS.history_path
    COMMAND_PATH = RUNTIME_PATHS.command_path
    VIEW_FRAME_PATH = RUNTIME_PATHS.view_frame_path
    return RUNTIME_PATHS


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

    lines: deque[dict] = deque(maxlen=max(limit, 1))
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


def resolve_dashboard_static_asset(request_path: str) -> Path | None:
    """Resolve a dashboard `/assets/...` request under the packaged static root."""
    if not request_path.startswith("/assets/"):
        return None

    decoded_path = unquote(request_path)
    relative_path = decoded_path.removeprefix("/")
    parts = relative_path.split("/")
    if any(part in ("", ".", "..") or "\\" in part for part in parts):
        return None
    if parts[0] != "assets":
        return None

    static_root = dashboard_static_path().resolve(strict=False)
    resolved_path = static_root.joinpath(*parts).resolve(strict=False)
    if resolved_path == static_root or not resolved_path.is_relative_to(static_root):
        return None
    return resolved_path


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
            self.serve_file(LOGO_PATH, "image/png")
            return

        if parsed.path.startswith("/assets/"):
            static_path = resolve_dashboard_static_asset(parsed.path)
            if static_path is None:
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return
            content_type = mimetypes.guess_type(static_path.name)[0] or "application/octet-stream"
            self.serve_file(static_path, content_type)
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
            command = normalize_command(payload)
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

    def serve_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.serve_body(body, "application/json; charset=utf-8", status)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="athena dashboard",
        description="Run the local joint telemetry dashboard.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind.")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Directory for Athena command, telemetry, history, and frame files.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    configure_runtime_paths(args.data_dir)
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
