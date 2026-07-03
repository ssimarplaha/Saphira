from __future__ import annotations

import os
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

DATA_DIR_ENV_VAR = "ATHENA_DATA_DIR"
DEFAULT_DASHBOARD_STATIC_PACKAGE = "athena.dashboard.static"
DEFAULT_RESOURCES_PACKAGE = "athena.resources"


@dataclass(frozen=True)
class RuntimePaths:
    data_dir: Path
    state_path: Path
    history_path: Path
    command_path: Path
    view_frame_path: Path


def project_root() -> Path | None:
    """Return the source checkout root when Athena is running from the repo."""
    candidates = [Path.cwd(), *Path(__file__).resolve().parents]
    for candidate in candidates:
        if (
            (candidate / "pyproject.toml").is_file()
            and (candidate / "model").is_dir()
            and (candidate / "dashboard").is_dir()
        ):
            return candidate
    return None


def source_path(*parts: str) -> Path | None:
    root = project_root()
    if root is None:
        return None
    path = root.joinpath(*parts)
    return path if path.exists() else None


def package_resource_path(package: str, *parts: str) -> Path:
    resource = resources.files(package).joinpath(*parts)
    if isinstance(resource, Path):
        return resource
    # Athena wheels are expected to install package data as files. This fallback
    # keeps the failure explicit if a zip-style importer is used for model assets.
    return Path(str(resource))


def dashboard_index_path() -> Path:
    source_build_index = source_path("src", "athena", "dashboard", "static", "index.html")
    if source_build_index is not None:
        return source_build_index
    source_index = source_path("dashboard", "index.html")
    if source_index is not None:
        return source_index
    return package_resource_path(DEFAULT_DASHBOARD_STATIC_PACKAGE, "index.html")


def dashboard_static_path(*parts: str) -> Path:
    source_build_static = source_path("src", "athena", "dashboard", "static", *parts)
    if source_build_static is not None:
        return source_build_static
    source_static = source_path("dashboard", *parts)
    if source_static is not None:
        return source_static
    return package_resource_path(DEFAULT_DASHBOARD_STATIC_PACKAGE, *parts)


def model_path(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)
    source_model = source_path("model", "scene.xml")
    if source_model is not None:
        return source_model
    return package_resource_path(DEFAULT_RESOURCES_PACKAGE, "model", "scene.xml")


def hardware_config_path(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)
    source_config = source_path("config", "robot_hardware.json")
    if source_config is not None:
        return source_config
    return package_resource_path(DEFAULT_RESOURCES_PACKAGE, "config", "robot_hardware.json")


def data_dir(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)

    env_value = os.environ.get(DATA_DIR_ENV_VAR)
    if env_value:
        return Path(env_value)

    root = project_root()
    if root is not None:
        return root / "data"

    return Path.cwd() / "data"


def runtime_paths(path: Path | str | None = None) -> RuntimePaths:
    resolved_data_dir = data_dir(path)
    return RuntimePaths(
        data_dir=resolved_data_dir,
        state_path=resolved_data_dir / "joint_teleop_state.json",
        history_path=resolved_data_dir / "joint_teleop_history.jsonl",
        command_path=resolved_data_dir / "joint_teleop_command.json",
        view_frame_path=resolved_data_dir / "mujoco_view.png",
    )
