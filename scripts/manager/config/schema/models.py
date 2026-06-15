from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RenderedEnvPaths:
    backend: Path
    backend_config: Path
    frontend: Path
    docker: Path
    runtime: Path


@dataclass(frozen=True)
class ConfigBundle:
    mode: str
    run_kind: str
    config_path: Path
    backend_config_format: str
    backend_config_filename: str
    backend_env_lines: list[str]
    backend_config_text: str
    frontend_env_lines: list[str]
    docker_env_lines: list[str]
    metadata: dict
