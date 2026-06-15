from __future__ import annotations

import os
import shutil
from pathlib import Path

from manager.common.constants import BACKEND_CONFIG_FORMATS, ConfigProvider, RunMode
from manager.config.artifacts import paths as config_paths
from manager.config.artifacts.runtime import _update_runtime_paths, generated_backend_config_path
from manager.config.compile.bundle import build_config_bundle
from manager.config.schema.models import ConfigBundle, RenderedEnvPaths
from manager.config.source.loader import EXTERNAL_TEST_RUNTIME_OVERRIDES


def _write_env(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _remove_legacy_env(mode: str) -> None:
    candidates = [
        config_paths.GENERATED_DIR / mode / "env",
        config_paths.GENERATED_DIR / f"{mode}.env",
        config_paths.BACKEND_GENERATED_DIR / mode / "env",
        config_paths.BACKEND_GENERATED_DIR / "env",
        config_paths.FRONTEND_GENERATED_DIR / mode / "env",
        config_paths.DOCKER_GENERATED_DIR / mode / "env",
    ]
    for path in candidates:
        if path.exists():
            path.unlink()


def _remove_other_backend_configs(active_path: Path) -> None:
    for config_format in BACKEND_CONFIG_FORMATS:
        path = config_paths.backend_config_path(config_format)
        if path != active_path and path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()


def write_local_runtime_artifacts(
    bundle: ConfigBundle,
    *,
    update_runtime: bool = True,
) -> RenderedEnvPaths:
    paths = RenderedEnvPaths(
        backend=config_paths.backend_env_path(),
        backend_config=config_paths.backend_config_path(bundle.backend_config_format),
        frontend=config_paths.frontend_env_path(),
        docker=config_paths.docker_env_path(),
        runtime=config_paths.runtime_path(),
    )
    _write_env(paths.backend, bundle.backend_env_lines)
    paths.backend_config.parent.mkdir(parents=True, exist_ok=True)
    paths.backend_config.write_text(bundle.backend_config_text, encoding="utf-8")
    _remove_other_backend_configs(paths.backend_config)
    _write_env(paths.frontend, bundle.frontend_env_lines)
    _write_env(paths.docker, bundle.docker_env_lines)
    _remove_legacy_env(bundle.mode)
    if update_runtime:
        _update_runtime_paths(bundle.mode, bundle.run_kind, paths, bundle.config_path)
    return paths


def render_env(
    mode: str = config_paths.CONFIG_MODE,
    run_kind: str = RunMode.LOCAL.value,
    runtime_overrides: dict | None = None,
    config_path: str | Path | None = None,
    update_runtime: bool = True,
    config_provider_override: str | None = None,
) -> RenderedEnvPaths:
    bundle = build_config_bundle(
        mode=mode,
        run_kind=run_kind,
        runtime_overrides=runtime_overrides,
        config_path=config_path,
        config_provider_override=config_provider_override,
    )
    return write_local_runtime_artifacts(bundle, update_runtime=update_runtime)


def render_external_test_env(
    mode: str = config_paths.CONFIG_MODE,
    run_kind: str = RunMode.LOCAL.value,
    config_path: str | Path | None = None,
    update_runtime: bool = True,
) -> RenderedEnvPaths:
    return render_env(
        mode,
        run_kind=run_kind,
        runtime_overrides=EXTERNAL_TEST_RUNTIME_OVERRIDES,
        config_path=config_path,
        update_runtime=update_runtime,
        config_provider_override=ConfigProvider.LOCAL.value,
    )


def _env_file_values(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        values[key] = value
    return values


def merged_env(
    mode: str = config_paths.CONFIG_MODE,
    target: str = "backend",
    run_kind: str = RunMode.LOCAL.value,
    runtime_overrides: dict | None = None,
    generate: bool = True,
    config_path: str | Path | None = None,
    update_runtime: bool = True,
) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    paths = (
        render_env(
            mode,
            run_kind=run_kind,
            runtime_overrides=runtime_overrides,
            config_path=config_path,
            update_runtime=update_runtime,
        )
        if generate
        else RenderedEnvPaths(
            backend=config_paths.backend_env_path(),
            backend_config=generated_backend_config_path(),
            frontend=config_paths.frontend_env_path(),
            docker=config_paths.docker_env_path(),
            runtime=config_paths.runtime_path(),
        )
    )
    if target == "backend":
        env_path = paths.backend
    elif target == "frontend":
        env_path = paths.frontend
    else:
        raise ValueError(f"unknown env target: {target}")
    for key, value in _env_file_values(env_path).items():
        env[key] = value
    return env
