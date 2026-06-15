from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GENERATED_DIR = ROOT / ".generated"
BACKEND_GENERATED_DIR = ROOT / "backend" / ".generated"
FRONTEND_GENERATED_DIR = ROOT / "frontend" / ".generated"
DOCKER_GENERATED_DIR = ROOT / "docker" / ".generated"
LOCAL_SECRET_ENV = ROOT / "backend" / ".env"
CONFIG_MODE = "dev"
DEFAULT_CONFIG_PATH = ROOT / "config" / "dev.toml"
BACKEND_CONTAINER_PORT = 8000
FRONTEND_CONTAINER_PORT = 8080


def resolve_config_path(config_path: str | Path | None = None, mode: str = CONFIG_MODE) -> Path:
    if config_path is None:
        return (ROOT / "config" / f"{mode}.toml").resolve()
    path = Path(config_path)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def backend_env_path(mode: str | None = None) -> Path:
    return BACKEND_GENERATED_DIR / "bootstrap.env"


def backend_config_path(config_format: str = "toml", mode: str | None = None) -> Path:
    suffix = "yaml" if config_format == "yaml" else config_format
    return BACKEND_GENERATED_DIR / f"backend.{suffix}"


def frontend_env_path(mode: str | None = None) -> Path:
    return FRONTEND_GENERATED_DIR / "env"


def docker_env_path(mode: str | None = None) -> Path:
    return DOCKER_GENERATED_DIR / "env"


def runtime_path(mode: str | None = None) -> Path:
    return GENERATED_DIR / "runtime.json"
