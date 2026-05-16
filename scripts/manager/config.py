from __future__ import annotations

import json
import os
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATED_DIR = ROOT / ".generated"
BACKEND_GENERATED_DIR = ROOT / "backend" / ".generated"
FRONTEND_GENERATED_DIR = ROOT / "frontend" / ".generated"
DOCKER_GENERATED_DIR = ROOT / "docker" / ".generated"
LOCAL_SECRET_ENV = ROOT / "backend" / ".env"
CONFIG_MODE = "dev"


@dataclass(frozen=True)
class RenderedEnvPaths:
    backend: Path
    frontend: Path
    docker: Path
    runtime: Path


def load_config(mode: str = CONFIG_MODE) -> dict:
    path = ROOT / "config" / f"{mode}.toml"
    if not path.exists():
        raise SystemExit(
            f"Unknown local manager mode: {mode}. Only config/dev.toml is supported."
        )
    with path.open("rb") as f:
        return tomllib.load(f)


def public_base_url(cfg: dict) -> str:
    app = cfg["app"]
    if app.get("public_base_url"):
        return str(app["public_base_url"]).rstrip("/")
    scheme = app.get("public_scheme", "http")
    host = app["public_host"]
    port = int(cfg["nginx"]["port"])
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        return f"{scheme}://{host}"
    return f"{scheme}://{host}:{port}"


def _local_secret_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if not LOCAL_SECRET_ENV.exists():
        return values
    for raw_line in LOCAL_SECRET_ENV.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if (
            (value.startswith('"') and value.endswith('"'))
            or (value.startswith("'") and value.endswith("'"))
        ):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _secret_value(name: str, local_values: dict[str, str]) -> str:
    return os.environ.get(name) or local_values.get(name, "")


def _secret_line(
    target_name: str,
    source_name: str | None,
    local_values: dict[str, str],
) -> str | None:
    source = source_name or target_name
    value = _secret_value(source, local_values)
    if not value and source != target_name:
        value = _secret_value(target_name, local_values)
    if not value:
        return None
    return f"{target_name}={value}"


def _secret_lines(cfg: dict) -> list[str]:
    local_values = _local_secret_env()
    mysql = cfg.get("mysql", {})
    clickhouse = cfg.get("clickhouse", {})
    auth = cfg.get("auth", {})
    candidates = [
        ("SCENE_MAP_MYSQL_USER", mysql.get("username_env")),
        ("SCENE_MAP_MYSQL_PASSWORD", mysql.get("password_env")),
        ("SCENE_MAP_CLICKHOUSE_USER", clickhouse.get("username_env")),
        ("SCENE_MAP_CLICKHOUSE_PASSWORD", clickhouse.get("password_env")),
        ("SCENE_MAP_AUTH_CLIENT_ID", auth.get("client_id_env")),
        ("SCENE_MAP_AUTH_CLIENT_SECRET", auth.get("client_secret_env")),
    ]
    lines: list[str] = []
    for target_name, source_name in candidates:
        line = _secret_line(target_name, source_name, local_values)
        if line is not None:
            lines.append(line)
    return lines


def _backend_upstream(cfg: dict) -> str:
    backend_port = int(cfg["backend"]["port"])
    backend_upstream = cfg.get("backend", {}).get("upstream")
    if backend_upstream:
        return str(backend_upstream)
    return f"host.docker.internal:{backend_port}"


def _frontend_port(cfg: dict) -> int:
    return int(cfg.get("frontend", {}).get("port", 8080))


def _frontend_upstream(cfg: dict) -> str:
    frontend_port = _frontend_port(cfg)
    frontend_upstream = cfg.get("frontend", {}).get("upstream")
    if frontend_upstream:
        return str(frontend_upstream)
    return f"host.docker.internal:{frontend_port}"


def _write_env(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def backend_env_path(mode: str | None = None) -> Path:
    return BACKEND_GENERATED_DIR / "env"


def frontend_env_path(mode: str | None = None) -> Path:
    return FRONTEND_GENERATED_DIR / "env"


def docker_env_path(mode: str | None = None) -> Path:
    return DOCKER_GENERATED_DIR / "env"


def runtime_path(mode: str | None = None) -> Path:
    return GENERATED_DIR / "runtime.json"


def _read_runtime(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def read_runtime() -> dict:
    return _read_runtime(runtime_path())


def update_runtime(values: dict) -> None:
    path = runtime_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    runtime = _read_runtime(path)
    runtime.update(values)
    runtime["runtime_updated_at_epoch"] = time.time()
    path.write_text(
        json.dumps(runtime, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _update_runtime_paths(mode: str, run_kind: str, paths: RenderedEnvPaths) -> None:
    path = paths.runtime
    path.parent.mkdir(parents=True, exist_ok=True)
    runtime = _read_runtime(path)
    runtime.pop("env_path", None)
    runtime.update(
        {
            "mode": mode,
            "run_kind": run_kind,
            "backend_env_path": str(paths.backend),
            "frontend_env_path": str(paths.frontend),
            "docker_env_path": str(paths.docker),
            "runtime_path": str(paths.runtime),
            "runtime_updated_at_epoch": time.time(),
        }
    )
    path.write_text(
        json.dumps(runtime, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _remove_legacy_env(mode: str) -> None:
    candidates = [
        GENERATED_DIR / mode / "env",
        GENERATED_DIR / f"{mode}.env",
        BACKEND_GENERATED_DIR / mode / "env",
        FRONTEND_GENERATED_DIR / mode / "env",
        DOCKER_GENERATED_DIR / mode / "env",
    ]
    for path in candidates:
        if path.exists():
            path.unlink()


def render_env(mode: str = CONFIG_MODE, run_kind: str = "local") -> RenderedEnvPaths:
    if run_kind not in {"local", "docker"}:
        raise SystemExit(f"Unknown local run kind: {run_kind}. Available: local, docker")
    cfg = load_config(mode)
    datasource_health = cfg.get("datasource", {}).get("health_check", {})
    runtime_instance = cfg.get("app", {}).get("runtime_instance", cfg.get("runtime_instance", {}))
    backend_port = int(cfg["backend"]["port"])
    frontend_port = _frontend_port(cfg)
    frontend_container_port = int(cfg.get("frontend", {}).get("container_port", 8080))
    if run_kind == "docker":
        backend_upstream = f"backend:{backend_port}"
        frontend_upstream = f"frontend:{frontend_container_port}"
        frontend_runtime_port = frontend_container_port
    else:
        backend_upstream = _backend_upstream(cfg)
        frontend_upstream = _frontend_upstream(cfg)
        frontend_runtime_port = frontend_port
    gateway_port = int(cfg["nginx"]["port"])
    backend_lines = [
        f"SCENE_MAP_LOG_LEVEL={cfg.get('app', {}).get('log_level', 'INFO')}",
        f"APP_PUBLIC_BASE_URL={public_base_url(cfg)}",
        f"BACKEND_LISTEN_PORT={backend_port}",
        f"MYSQL_HOST={cfg['mysql']['host']}",
        f"MYSQL_PORT={cfg['mysql']['port']}",
        f"MYSQL_DATABASE={cfg['mysql']['database']}",
        f"SCENE_MAP_DATASOURCE_PROVIDER={cfg['datasource']['provider']}",
        f"DATASOURCE_HEALTH_CHECK_ENABLED={str(datasource_health.get('enabled', True)).lower()}",
        f"DATASOURCE_HEALTH_CHECK_INTERVAL_SECONDS={datasource_health.get('interval_seconds', 60)}",
        "DATASOURCE_HEALTH_CHECK_INITIAL_DELAY_SECONDS="
        f"{datasource_health.get('initial_delay_seconds', 5)}",
        f"DATASOURCE_HEALTH_CHECK_TIMEOUT_SECONDS={datasource_health.get('timeout_seconds', 3)}",
        f"RUNTIME_INSTANCE_RECORD_ENABLED={str(runtime_instance.get('enabled', False)).lower()}",
        "RUNTIME_INSTANCE_HEARTBEAT_INTERVAL_SECONDS="
        f"{runtime_instance.get('heartbeat_interval_seconds', 30)}",
        "RUNTIME_INSTANCE_STALE_AFTER_SECONDS="
        f"{runtime_instance.get('stale_after_seconds', 90)}",
        f"CLICKHOUSE_HOST={cfg['clickhouse']['host']}",
        f"CLICKHOUSE_PORT={cfg['clickhouse']['port']}",
        f"CLICKHOUSE_DATABASE={cfg['clickhouse']['database']}",
        f"CLICKHOUSE_REQUEST_TIMEOUT_SECONDS={cfg['clickhouse'].get('timeout_seconds', 5)}",
        f"SCENE_MAP_AUTH_BASE_URL={cfg['auth']['base_url']}",
        f"SCENE_MAP_AUTH_HTTP_TIMEOUT_SECONDS={cfg.get('auth', {}).get('timeout_seconds', 5)}",
        f"SCENE_MAP_AUTH_PROVIDER={cfg['auth']['provider']}",
        "SESSION_COOKIE_MAX_AGE_SECONDS="
        f"{cfg.get('session', {}).get('cookie_max_age_seconds', 36000)}",
    ]
    backend_lines.extend(_secret_lines(cfg))

    frontend_lines = [
        f"FRONTEND_STATIC_SERVER_PORT={frontend_runtime_port}",
    ]

    docker_lines = [
        f"GATEWAY_PORT={gateway_port}",
        f"NGINX_PORT={gateway_port}",
        f"BACKEND_UPSTREAM={backend_upstream}",
        f"FRONTEND_UPSTREAM={frontend_upstream}",
        f"BACKEND_LISTEN_PORT={backend_port}",
        f"FRONTEND_STATIC_SERVER_PORT={frontend_runtime_port}",
    ]
    if run_kind == "local":
        frontend_lines.extend(
            [
                f"VITE_BACKEND_PROXY_TARGET=http://127.0.0.1:{backend_port}",
            ]
        )

    paths = RenderedEnvPaths(
        backend=backend_env_path(),
        frontend=frontend_env_path(),
        docker=docker_env_path(),
        runtime=runtime_path(),
    )
    _write_env(paths.backend, backend_lines)
    _write_env(paths.frontend, frontend_lines)
    _write_env(paths.docker, docker_lines)
    _remove_legacy_env(mode)
    _update_runtime_paths(mode, run_kind, paths)
    return paths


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
    mode: str = CONFIG_MODE,
    target: str = "backend",
    run_kind: str = "local",
) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    paths = render_env(mode, run_kind=run_kind)
    if target == "backend":
        env_path = paths.backend
    elif target == "frontend":
        env_path = paths.frontend
    else:
        raise ValueError(f"unknown env target: {target}")
    for key, value in _env_file_values(env_path).items():
        env[key] = value
    return env
