from __future__ import annotations

import json
import os
import time
import tomllib
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GENERATED_DIR = ROOT / ".generated"
BACKEND_GENERATED_DIR = ROOT / "backend" / ".generated"
FRONTEND_GENERATED_DIR = ROOT / "frontend" / ".generated"
DOCKER_GENERATED_DIR = ROOT / "docker" / ".generated"
LOCAL_SECRET_ENV = ROOT / "backend" / ".env"
CONFIG_MODE = "dev"
DEFAULT_CONFIG_PATH = ROOT / "config" / "dev.toml"


@dataclass(frozen=True)
class RenderedEnvPaths:
    backend: Path
    backend_config: Path
    frontend: Path
    docker: Path
    runtime: Path


def resolve_config_path(config_path: str | Path | None = None, mode: str = CONFIG_MODE) -> Path:
    if config_path is None:
        return (ROOT / "config" / f"{mode}.toml").resolve()
    path = Path(config_path)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def active_config_path() -> Path:
    runtime = read_runtime()
    raw_path = runtime.get("run_config_path") or runtime.get("config_path")
    if isinstance(raw_path, str) and raw_path.strip():
        return resolve_config_path(raw_path)
    return DEFAULT_CONFIG_PATH.resolve()


def generated_config_path() -> Path:
    runtime = read_runtime()
    raw_path = runtime.get("generated_config_path")
    if isinstance(raw_path, str) and raw_path.strip():
        return resolve_config_path(raw_path)
    return DEFAULT_CONFIG_PATH.resolve()


def load_config(mode: str = CONFIG_MODE, config_path: str | Path | None = None) -> dict:
    path = resolve_config_path(config_path, mode=mode)
    if not path.exists():
        raise SystemExit(f"Config file does not exist: {path}")
    with path.open("rb") as f:
        return tomllib.load(f)


def runtime_config(cfg: dict) -> dict:
    return cfg["runtime"]


def local_config(cfg: dict) -> dict:
    return cfg["local"]


def _deep_merge(base: dict, overrides: dict) -> dict:
    result = deepcopy(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def apply_runtime_overrides(cfg: dict, overrides: dict | None = None) -> dict:
    if not overrides:
        return cfg
    next_cfg = deepcopy(cfg)
    next_cfg["runtime"] = _deep_merge(next_cfg["runtime"], overrides)
    return next_cfg


EXTERNAL_TEST_RUNTIME_OVERRIDES = {
    "auth": {"provider": "unified"},
    "datasource": {"provider": "clickhouse"},
}


def public_base_url(cfg: dict) -> str:
    app = runtime_config(cfg)["app"]
    if app.get("public_base_url"):
        return str(app["public_base_url"]).rstrip("/")
    scheme = app.get("public_scheme", "http")
    host = app["public_host"]
    port = int(local_config(cfg)["gateway"]["port"])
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


def _backend_upstream(cfg: dict) -> str:
    backend = local_config(cfg)["backend"]
    backend_port = int(backend["port"])
    backend_upstream = backend.get("upstream")
    if backend_upstream:
        return str(backend_upstream)
    return f"host.docker.internal:{backend_port}"


def _frontend_port(cfg: dict) -> int:
    return int(local_config(cfg)["frontend"]["port"])


def _frontend_upstream(cfg: dict) -> str:
    frontend = local_config(cfg)["frontend"]
    frontend_port = _frontend_port(cfg)
    frontend_upstream = frontend.get("upstream")
    if frontend_upstream:
        return str(frontend_upstream)
    return f"host.docker.internal:{frontend_port}"


def _write_env(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _toml_string(value: object) -> str:
    return json.dumps("" if value is None else str(value), ensure_ascii=False)


def _toml_bool(value: object) -> str:
    return "true" if bool(value) else "false"


def _toml_line(key: str, value: object) -> str:
    if isinstance(value, bool):
        rendered = _toml_bool(value)
    elif isinstance(value, int | float):
        rendered = str(value)
    else:
        rendered = _toml_string(value)
    return f"{key} = {rendered}"


def _secret_map(cfg: dict) -> dict[str, str]:
    values = _local_secret_env()
    runtime = runtime_config(cfg)
    mysql = runtime.get("mysql", {})
    clickhouse = runtime.get("clickhouse", {})
    auth = runtime.get("auth", {})
    source_by_target = {
        "SCENE_MAP_MYSQL_USER": mysql.get("username_env"),
        "SCENE_MAP_MYSQL_PASSWORD": mysql.get("password_env"),
        "SCENE_MAP_CLICKHOUSE_USER": clickhouse.get("username_env"),
        "SCENE_MAP_CLICKHOUSE_PASSWORD": clickhouse.get("password_env"),
        "SCENE_MAP_AUTH_CLIENT_ID": auth.get("client_id_env"),
        "SCENE_MAP_AUTH_CLIENT_SECRET": auth.get("client_secret_env"),
        "SCENE_MAP_AUTH_TEST_REDIRECT_URI": "SCENE_MAP_AUTH_TEST_REDIRECT_URI",
        "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME": "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME",
        "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD": "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD",
        "SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME": "SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME",
        "SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD": "SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD",
        "SCENE_MAP_AUTH_TEST_ADMIN_USERNAME": "SCENE_MAP_AUTH_TEST_ADMIN_USERNAME",
        "SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD": "SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD",
    }
    return {
        target: _secret_value(source or target, values) or _secret_value(target, values)
        for target, source in source_by_target.items()
    }


def _config_provider(cfg: dict) -> str:
    provider = str(cfg.get("config", {}).get("provider", "local")).strip().lower()
    if provider not in {"local", "nacos"}:
        raise SystemExit(f"Unknown config.provider: {provider}. Available: local, nacos")
    return provider


def _nacos_bootstrap_lines(cfg: dict) -> list[str]:
    config = cfg.get("config", {})
    nacos = config.get("nacos", {})
    local_values = _local_secret_env()
    lines = [
        "SCENE_MAP_CONFIG_PROVIDER=nacos",
        f"NACOS_SERVER_ADDR={nacos.get('server_addr', '')}",
        f"NACOS_NAMESPACE={nacos.get('namespace', '')}",
        f"NACOS_GROUP={nacos.get('group', 'DEFAULT_GROUP')}",
        f"NACOS_DATA_ID={nacos.get('data_id', 'backend')}",
        f"NACOS_TIMEOUT_SECONDS={nacos.get('timeout_seconds', 5)}",
    ]
    secret_sources = [
        ("NACOS_USERNAME", nacos.get("username_env")),
        ("NACOS_PASSWORD", nacos.get("password_env")),
        ("NACOS_ACCESS_KEY", nacos.get("access_key_env")),
        ("NACOS_SECRET_KEY", nacos.get("secret_key_env")),
    ]
    for target_name, source_name in secret_sources:
        line = _secret_line(target_name, source_name, local_values)
        if line is not None:
            lines.append(line)
    return lines


def _render_backend_toml(
    cfg: dict,
    backend_port: int,
    dependency_health: dict,
    runtime_instance: dict,
) -> str:
    runtime = runtime_config(cfg)
    app = runtime["app"]
    mysql = runtime["mysql"]
    datasource = runtime["datasource"]
    clickhouse = runtime["clickhouse"]
    auth = runtime["auth"]
    session = runtime.get("session", {})
    secrets = _secret_map(cfg)
    lines = [
        "[app]",
        _toml_line("public_base_url", public_base_url(cfg)),
        _toml_line("log_level", app.get("log_level", "INFO")),
        "",
        "[backend]",
        _toml_line("listen_port", backend_port),
        "",
        "[mysql]",
        _toml_line("host", mysql["host"]),
        _toml_line("port", int(mysql["port"])),
        _toml_line("database", mysql["database"]),
        _toml_line("user", secrets.get("SCENE_MAP_MYSQL_USER", "")),
        _toml_line("password", secrets.get("SCENE_MAP_MYSQL_PASSWORD", "")),
        "",
        "[datasource]",
        _toml_line("provider", datasource["provider"]),
        "",
        "[dependency_health]",
        _toml_line("enabled", dependency_health.get("enabled", True)),
        _toml_line("interval_seconds", int(dependency_health.get("interval_seconds", 60))),
        _toml_line(
            "initial_delay_seconds",
            int(dependency_health.get("initial_delay_seconds", 5)),
        ),
        _toml_line(
            "success_log_interval_seconds",
            int(dependency_health.get("success_log_interval_seconds", 1800)),
        ),
        _toml_line(
            "failure_log_interval_seconds",
            int(dependency_health.get("failure_log_interval_seconds", 300)),
        ),
        "",
        "[runtime_instance]",
        _toml_line("record_enabled", runtime_instance.get("enabled", False)),
        _toml_line("heartbeat_interval_seconds", int(runtime_instance.get("heartbeat_interval_seconds", 30))),
        _toml_line("stale_after_seconds", int(runtime_instance.get("stale_after_seconds", 90))),
        "",
        "[clickhouse]",
        _toml_line("host", clickhouse["host"]),
        _toml_line("port", int(clickhouse["port"])),
        _toml_line("database", clickhouse["database"]),
        _toml_line("user", secrets.get("SCENE_MAP_CLICKHOUSE_USER", "")),
        _toml_line("password", secrets.get("SCENE_MAP_CLICKHOUSE_PASSWORD", "")),
        _toml_line("request_timeout_seconds", float(clickhouse.get("request_timeout_seconds", 5))),
        "",
        "[auth]",
        _toml_line("provider", auth["provider"]),
        _toml_line("base_url", auth["base_url"]),
        _toml_line("http_timeout_seconds", float(auth.get("timeout_seconds", 5))),
        _toml_line("client_id", secrets.get("SCENE_MAP_AUTH_CLIENT_ID", "")),
        _toml_line("client_secret", secrets.get("SCENE_MAP_AUTH_CLIENT_SECRET", "")),
        "",
        "[auth.test]",
        _toml_line("redirect_uri", secrets.get("SCENE_MAP_AUTH_TEST_REDIRECT_URI", "")),
        _toml_line("general_username", secrets.get("SCENE_MAP_AUTH_TEST_GENERAL_USERNAME", "")),
        _toml_line("general_password", secrets.get("SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD", "")),
        _toml_line("operator_username", secrets.get("SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME", "")),
        _toml_line("operator_password", secrets.get("SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD", "")),
        _toml_line("admin_username", secrets.get("SCENE_MAP_AUTH_TEST_ADMIN_USERNAME", "")),
        _toml_line("admin_password", secrets.get("SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD", "")),
        "",
        "[session]",
        _toml_line("cookie_max_age_seconds", int(session.get("cookie_max_age_seconds", 36000))),
        "",
    ]
    return "\n".join(lines)


def backend_env_path(mode: str | None = None) -> Path:
    return BACKEND_GENERATED_DIR / "bootstrap.env"


def backend_config_path(mode: str | None = None) -> Path:
    return BACKEND_GENERATED_DIR / "backend.toml"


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
    for key, value in values.items():
        if value is None:
            runtime.pop(key, None)
        else:
            runtime[key] = value
    runtime["runtime_updated_at_epoch"] = time.time()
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
    path.write_text(
        json.dumps(runtime, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _remove_legacy_env(mode: str) -> None:
    candidates = [
        GENERATED_DIR / mode / "env",
        GENERATED_DIR / f"{mode}.env",
        BACKEND_GENERATED_DIR / mode / "env",
        BACKEND_GENERATED_DIR / "env",
        FRONTEND_GENERATED_DIR / mode / "env",
        DOCKER_GENERATED_DIR / mode / "env",
    ]
    for path in candidates:
        if path.exists():
            path.unlink()


def render_env(
    mode: str = CONFIG_MODE,
    run_kind: str = "local",
    runtime_overrides: dict | None = None,
    config_path: str | Path | None = None,
    update_runtime: bool = True,
) -> RenderedEnvPaths:
    if run_kind not in {"local", "docker"}:
        raise SystemExit(f"Unknown local run kind: {run_kind}. Available: local, docker")
    resolved_config_path = resolve_config_path(config_path, mode=mode)
    cfg = apply_runtime_overrides(
        load_config(mode, config_path=resolved_config_path),
        runtime_overrides,
    )
    config_provider = _config_provider(cfg)
    local = local_config(cfg)
    runtime = runtime_config(cfg)
    dependency_health = runtime.get("dependency_health", {})
    runtime_instance = runtime.get("runtime_instance", {})
    backend_port = int(local["backend"]["port"])
    frontend_port = _frontend_port(cfg)
    frontend_container_port = int(local["frontend"].get("container_port", 8080))
    if run_kind == "docker":
        backend_upstream = f"backend:{backend_port}"
        frontend_upstream = f"frontend:{frontend_container_port}"
        frontend_runtime_port = frontend_container_port
    else:
        backend_upstream = _backend_upstream(cfg)
        frontend_upstream = _frontend_upstream(cfg)
        frontend_runtime_port = frontend_port
    gateway_port = int(local["gateway"]["port"])
    if config_provider == "nacos":
        backend_lines = _nacos_bootstrap_lines(cfg)
    else:
        backend_runtime_config_path = (
            "/app/.generated/backend.toml" if run_kind == "docker" else str(backend_config_path())
        )
        backend_lines = [
            "SCENE_MAP_CONFIG_PROVIDER=local",
            f"SCENE_MAP_LOCAL_CONFIG_PATH={backend_runtime_config_path}",
        ]
    backend_config = _render_backend_toml(cfg, backend_port, dependency_health, runtime_instance)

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
        backend_config=backend_config_path(),
        frontend=frontend_env_path(),
        docker=docker_env_path(),
        runtime=runtime_path(),
    )
    _write_env(paths.backend, backend_lines)
    paths.backend_config.parent.mkdir(parents=True, exist_ok=True)
    paths.backend_config.write_text(backend_config, encoding="utf-8")
    _write_env(paths.frontend, frontend_lines)
    _write_env(paths.docker, docker_lines)
    _remove_legacy_env(mode)
    if update_runtime:
        _update_runtime_paths(mode, run_kind, paths, resolved_config_path)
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
            backend=backend_env_path(),
            backend_config=backend_config_path(),
            frontend=frontend_env_path(),
            docker=docker_env_path(),
            runtime=runtime_path(),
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
