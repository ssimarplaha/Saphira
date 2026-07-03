from __future__ import annotations

import http.client
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from athena.dashboard.server import (
    DashboardHandler,
    configure_runtime_paths,
    read_history,
    read_state,
    resolve_dashboard_static_asset,
)
from athena.paths import dashboard_static_path


def test_read_state_and_history_use_configured_data_dir(tmp_path: Path) -> None:
    paths = configure_runtime_paths(tmp_path)

    assert read_state()["available"] is False
    assert read_history(10) == {"available": False, "items": []}

    paths.state_path.write_text(json.dumps({"available": True, "event": "unit"}))
    paths.history_path.write_text(
        "\n".join(
            [
                json.dumps({"timestamp": 1, "event": "first"}),
                "not-json",
                json.dumps({"timestamp": 2, "event": "second"}),
            ]
        ),
        encoding="utf-8",
    )

    assert read_state() == {"available": True, "event": "unit"}
    assert read_history(1) == {
        "available": True,
        "items": [{"timestamp": 2, "event": "second"}],
    }


def test_dashboard_server_routes_and_command_write(tmp_path: Path) -> None:
    paths = configure_runtime_paths(tmp_path)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
    except PermissionError:
        pytest.skip("local socket binding is unavailable in this sandbox")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        with urllib.request.urlopen(f"{base_url}/api/health") as response:
            assert json.loads(response.read()) == {"ok": True}

        request = urllib.request.Request(
            f"{base_url}/api/command",
            data=json.dumps(
                {"command": "set_joint", "joint_id": "2", "value_rad": "0.5"}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request) as response:
            payload = json.loads(response.read())

        assert payload["ok"] is True
        assert payload["command"]["command"] == "set_joint"
        assert paths.command_path.exists()
        written = json.loads(paths.command_path.read_text(encoding="utf-8"))
        assert written["joint_id"] == 2
        assert written["value_rad"] == 0.5
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_static_asset_resolver_stays_inside_dashboard_static_root() -> None:
    asset_path = next(dashboard_static_path("assets").iterdir())

    assert resolve_dashboard_static_asset(f"/assets/{asset_path.name}") == asset_path.resolve()
    assert resolve_dashboard_static_asset("/assets/../../../../../README.md") is None
    assert resolve_dashboard_static_asset("/assets/%2e%2e/%2e%2e/README.md") is None
    assert resolve_dashboard_static_asset("/assets//index.js") is None
    assert resolve_dashboard_static_asset("/assets/%2Fetc/passwd") is None


def test_dashboard_server_serves_static_assets_and_rejects_traversal(tmp_path: Path) -> None:
    configure_runtime_paths(tmp_path)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
    except PermissionError:
        pytest.skip("local socket binding is unavailable in this sandbox")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    asset_path = next(dashboard_static_path("assets").iterdir())
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{server.server_port}/assets/{asset_path.name}"
        ) as response:
            assert response.status == 200
            assert response.read() == asset_path.read_bytes()

        connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
        connection.request("GET", "/assets/../../../../../README.md")
        response = connection.getresponse()
        try:
            assert response.status == 404
        finally:
            response.read()
            connection.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
