from __future__ import annotations

import json
import time
from pathlib import Path

from manager.common.constants import BACKEND_CONFIG_FORMATS
from manager.config.artifacts import paths as config_paths
from manager.config.schema.models import RenderedEnvPaths
from manager.config.schema.runtime_state import ManagerRuntimeState
from pydantic import ValidationError


def active_config_path() -> Path:
    runtime = read_runtime()
    raw_path = runtime.get("run_config_path") or runtime.get("config_path")
    if isinstance(raw_path, str) and raw_path.strip():
        return config_paths.resolve_config_path(raw_path)
    return config_paths.DEFAULT_CONFIG_PATH.resolve()


def generated_config_path() -> Path:
    runtime = read_runtime()
    raw_path = runtime.get("generated_config_path")
    if isinstance(raw_path, str) and raw_path.strip():
        return config_paths.resolve_config_path(raw_path)
    return config_paths.DEFAULT_CONFIG_PATH.resolve()


def generated_backend_config_path() -> Path:
    runtime = read_runtime()
    raw_path = runtime.get("backend_config_path")
    if isinstance(raw_path, str) and raw_path.strip():
        return Path(raw_path).resolve()
    for config_format in BACKEND_CONFIG_FORMATS:
        path = config_paths.backend_config_path(config_format)
        if path.exists():
            return path
    return config_paths.backend_config_path()


def _read_runtime(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    try:
        return ManagerRuntimeState.model_validate(data).model_dump(
            mode="python",
            exclude_none=True,
        )
    except ValidationError:
        return {}


def read_runtime() -> dict:
    return _read_runtime(config_paths.runtime_path())


def update_runtime(values: dict) -> None:
    path = config_paths.runtime_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    runtime = _read_runtime(path)
    for key, value in values.items():
        if value is None:
            runtime.pop(key, None)
        else:
            runtime[key] = value
    runtime["runtime_updated_at_epoch"] = time.time()
    runtime = ManagerRuntimeState.model_validate(runtime).model_dump(
        mode="python",
        exclude_none=True,
    )
    path.write_text(
        json.dumps(runtime, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _update_runtime_paths(
    mode: str,
    run_kind: str,
    paths: RenderedEnvPaths,
    config_path: Path,
) -> None:
    path = paths.runtime
    path.parent.mkdir(parents=True, exist_ok=True)
    runtime = _read_runtime(path)
    runtime.pop("env_path", None)
    runtime.pop("config_path", None)
    runtime.update(
        {
            "mode": mode,
            "run_kind": run_kind,
            "generated_config_path": str(config_path.resolve()),
            "backend_env_path": str(paths.backend),
            "backend_config_path": str(paths.backend_config),
            "frontend_env_path": str(paths.frontend),
            "docker_env_path": str(paths.docker),
            "runtime_path": str(paths.runtime),
            "runtime_updated_at_epoch": time.time(),
        }
    )
    runtime = ManagerRuntimeState.model_validate(runtime).model_dump(
        mode="python",
        exclude_none=True,
    )
    path.write_text(
        json.dumps(runtime, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
