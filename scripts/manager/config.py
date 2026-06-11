from __future__ import annotations

import json
import os
import re
import shutil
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
BACKEND_CONTAINER_PORT = 8000
FRONTEND_CONTAINER_PORT = 8080
BACKEND_CONFIG_FORMATS = {"toml", "json", "yaml"}
_DURATION_PATTERN = re.compile(r"^(?P<number>[1-9]\d*)(?P<unit>S|M|H|D|W|m|Y)$")
_DURATION_UNIT_SECONDS = {
    "S": 1,
    "M": 60,
    "H": 60 * 60,
    "D": 24 * 60 * 60,
    "W": 7 * 24 * 60 * 60,
    "m": 30 * 24 * 60 * 60,
    "Y": 365 * 24 * 60 * 60,
}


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


def local_backend_port(cfg: dict) -> int:
    return int(local_config(cfg)["hot_reload"]["backend_port"])


def local_frontend_port(cfg: dict) -> int:
    return int(local_config(cfg)["hot_reload"]["frontend_port"])


def local_container_name(cfg: dict, target: str) -> str:
    return str(local_config(cfg)["containers"][target])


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


def apply_config_provider_override(cfg: dict, provider: str | None = None) -> dict:
    if not provider:
        return cfg
    next_cfg = deepcopy(cfg)
    next_cfg.setdefault("config", {})["provider"] = provider
    return next_cfg


EXTERNAL_TEST_RUNTIME_OVERRIDES = {
    "auth": {"provider": "unified"},
    "datasource": {"default_connection": "ck_local"},
}
EXTERNAL_TEST_RUNTIME_OVERRIDE_LABEL = "auth.provider=unified,datasource.default_connection=ck_local"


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
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def local_secret_env() -> dict[str, str]:
    return _local_secret_env()


def _local_test_role_env_name(role_code: str, suffix: str) -> str:
    normalized_role = re.sub(r"[^A-Za-z0-9]+", "_", role_code).strip("_").upper()
    if not normalized_role:
        raise SystemExit("local.test.auth account role code must not be empty")
    return f"SCENE_MAP_AUTH_TEST_{normalized_role}_{suffix}"


def _local_test_auth_account_sources(
    cfg: dict,
    *,
    provider: str = "unified",
) -> dict[str, str]:
    local = local_config(cfg)
    provider_config = local.get("test", {}).get("auth", {}).get(provider, {})
    if not isinstance(provider_config, dict):
        raise SystemExit(f"local.test.auth.{provider} must be a table")
    if not provider_config.get("enabled", False):
        return {}
    accounts = provider_config.get("accounts", {})
    if not isinstance(accounts, dict):
        raise SystemExit(f"local.test.auth.{provider}.accounts must be a table")

    sources: dict[str, str] = {}
    for role_code, raw_account in accounts.items():
        if not isinstance(raw_account, dict):
            raise SystemExit(f"local.test.auth.{provider}.accounts.{role_code} must be a table")
        for key, suffix in (("username_env", "USERNAME"), ("password_env", "PASSWORD")):
            source_name = str(raw_account.get(key) or "").strip()
            if not source_name:
                raise SystemExit(
                    f"local.test.auth.{provider}.accounts.{role_code}.{key} must not be empty"
                )
            sources[_local_test_role_env_name(str(role_code), suffix)] = source_name
    return sources


def local_test_auth_account_env(
    cfg: dict,
    *,
    provider: str = "unified",
) -> dict[str, str]:
    local_values = _local_secret_env()
    result: dict[str, str] = {}
    for target_name, source_name in _local_test_auth_account_sources(
        cfg,
        provider=provider,
    ).items():
        value = _secret_source_value(target_name, source_name, local_values)
        if value:
            result[target_name] = value
    return result


def _duration_seconds(value: object, *, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} 格式不正确：{value}")
    if isinstance(value, int | float):
        if value <= 0:
            raise ValueError(f"{field_name} 必须大于 0")
        return int(value)
    raw = str(value or "").strip()
    matched = _DURATION_PATTERN.match(raw)
    if matched is None:
        raise ValueError(f"{field_name} 格式不正确：{value}，请使用 30S、10M、1H、7D、2W、1m 或 1Y")
    return int(matched.group("number")) * _DURATION_UNIT_SECONDS[matched.group("unit")]


def _secret_value(name: str, local_values: dict[str, str]) -> str:
    return os.environ.get(name) or local_values.get(name, "")


def _secret_source_value(
    target_name: str,
    source_name: str | None,
    local_values: dict[str, str],
) -> str:
    source = str(source_name).strip() if source_name else target_name
    return _secret_value(source, local_values)


def _secret_line(
    target_name: str,
    source_name: str | None,
    local_values: dict[str, str],
) -> str | None:
    value = _secret_source_value(target_name, source_name, local_values)
    if not value:
        return None
    return f"{target_name}={value}"


def _backend_upstream(cfg: dict) -> str:
    return f"host.docker.internal:{local_backend_port(cfg)}"


def _frontend_upstream(cfg: dict) -> str:
    return f"host.docker.internal:{local_frontend_port(cfg)}"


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
    database = runtime.get("database", {})
    mysql = database.get("mysql", {})
    datasource = runtime.get("datasource", {})
    file_storage = runtime.get("file_storage", {})
    file_storage_oss = file_storage.get("oss", {})
    auth = runtime.get("auth", {})
    unified_auth = auth.get("unified", {})
    source_by_target = {
        "SCENE_MAP_MYSQL_USER": mysql.get("username_env"),
        "SCENE_MAP_MYSQL_PASSWORD": mysql.get("password_env"),
        "SCENE_MAP_OSS_ACCESS_KEY_ID": file_storage_oss.get("access_key_id_env"),
        "SCENE_MAP_OSS_ACCESS_KEY_SECRET": file_storage_oss.get("access_key_secret_env"),
        "SCENE_MAP_AUTH_CLIENT_ID": unified_auth.get("client_id_env"),
        "SCENE_MAP_AUTH_CLIENT_SECRET": unified_auth.get("client_secret_env"),
    }
    for connection in datasource.get("connections", {}).values():
        if not isinstance(connection, dict):
            continue
        user_env = connection.get("username_env")
        password_env = connection.get("password_env")
        if user_env:
            source_by_target[str(user_env)] = user_env
        if password_env:
            source_by_target[str(password_env)] = password_env
    return {
        target: _secret_source_value(target, source, values)
        for target, source in source_by_target.items()
    }


def _config_provider(cfg: dict) -> str:
    provider = str(cfg.get("config", {}).get("provider", "local")).strip().lower()
    if provider not in {"local", "nacos"}:
        raise SystemExit(f"Unknown config.provider: {provider}. Available: local, nacos")
    return provider


def backend_config_format(cfg: dict) -> str:
    config = cfg.get("config", {})
    backend = config.get("backend", {})
    config_format = str(backend.get("format", "toml")).strip().lower()
    if config_format not in BACKEND_CONFIG_FORMATS:
        supported = ", ".join(sorted(BACKEND_CONFIG_FORMATS))
        raise SystemExit(f"Unknown config.backend.format: {config_format}. Available: {supported}")
    return config_format


def _nacos_bootstrap_lines(cfg: dict) -> list[str]:
    config = cfg.get("config", {})
    nacos = config.get("nacos", {})
    config_format = backend_config_format(cfg)
    local_values = _local_secret_env()
    lines = [
        "SCENE_MAP_CONFIG_PROVIDER=nacos",
        f"SCENE_MAP_BACKEND_CONFIG_FORMAT={config_format}",
        f"NACOS_SERVER_ADDR={nacos.get('server_addr', '')}",
        f"NACOS_NAMESPACE={nacos.get('namespace', '')}",
        f"NACOS_GROUP={nacos.get('group', 'DEFAULT_GROUP')}",
        f"NACOS_DATA_ID={nacos.get('data_id', 'backend')}",
        "NACOS_TIMEOUT_SECONDS="
        f"{_duration_seconds(nacos.get('timeout', '5S'), field_name='config.nacos.timeout')}",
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


def _datasource_payload(datasource: dict, secrets: dict[str, str]) -> dict:
    connections = datasource.get("connections", {})
    if not isinstance(connections, dict) or not connections:
        raise SystemExit("runtime.datasource.connections must not be empty")
    default_connection = str(datasource.get("default_connection") or "").strip()
    if not default_connection:
        raise SystemExit("runtime.datasource.default_connection must not be empty")
    if default_connection not in connections:
        raise SystemExit(
            f"runtime.datasource.default_connection is not registered: {default_connection}"
        )

    rendered_connections: dict[str, dict] = {}
    for connection_code, raw_connection in connections.items():
        if not isinstance(raw_connection, dict):
            raise SystemExit(f"runtime.datasource.connections.{connection_code} must be a table")
        connection = {
            key: value
            for key, value in raw_connection.items()
            if key not in {"username_env", "password_env"}
        }
        username_env = raw_connection.get("username_env")
        password_env = raw_connection.get("password_env")
        connection["user"] = secrets.get(str(username_env), "") if username_env else ""
        connection["password"] = secrets.get(str(password_env), "") if password_env else ""
        rendered_connections[str(connection_code)] = connection

    return {
        "default_connection": default_connection,
        "connections": rendered_connections,
    }


def _backend_config_payload(
    cfg: dict,
    dependency_health: dict,
    runtime_instance: dict,
) -> dict:
    runtime = runtime_config(cfg)
    app = runtime["app"]
    database = runtime["database"]
    mysql = database["mysql"]
    sqlite = database.get("sqlite", {})
    file_storage = runtime["file_storage"]
    file_storage_local = file_storage.get("local", {})
    file_storage_oss = file_storage.get("oss", {})
    file_asset_cleanup = runtime.get("file_asset_cleanup", {})
    datasource = runtime["datasource"]
    annotation_sampling = runtime.get("annotation_sampling", {})
    import_job_item_cleanup = runtime.get("import_job_item_cleanup", {})
    auth = runtime["auth"]
    unified_auth = auth.get("unified", {})
    session = runtime.get("session", {})
    secrets = _secret_map(cfg)
    return {
        "app": {
            "public_base_url": public_base_url(cfg),
            "log_level": app.get("log_level", "INFO"),
        },
        "database": {
            "provider": database.get("provider", "mysql"),
            "mysql": {
                "host": mysql["host"],
                "port": int(mysql["port"]),
                "database": mysql["database"],
                "user": secrets.get("SCENE_MAP_MYSQL_USER", ""),
                "password": secrets.get("SCENE_MAP_MYSQL_PASSWORD", ""),
            },
            "sqlite": {
                "path": sqlite.get("path", "local_storage/database/scene_map.db"),
            },
        },
        "file_storage": {
            "provider": file_storage.get("provider", "local"),
            "upload_max_size": file_storage.get("upload_max_size", "10M"),
            "local": {
                "root": file_storage_local.get("root", "local_storage/object-storage"),
            },
            "oss": {
                "root": file_storage_oss.get("root", ""),
                "endpoint": file_storage_oss.get("endpoint", ""),
                "access_key_id": secrets.get("SCENE_MAP_OSS_ACCESS_KEY_ID", ""),
                "access_key_secret": secrets.get("SCENE_MAP_OSS_ACCESS_KEY_SECRET", ""),
                "connect_timeout": file_storage_oss.get("connect_timeout", "5S"),
            },
        },
        "file_asset_cleanup": {
            "enabled": file_asset_cleanup.get("enabled", True),
            "scan_interval": file_asset_cleanup.get("scan_interval", "1H"),
            "unreferenced_retention": file_asset_cleanup.get("unreferenced_retention", "1W"),
            "batch_limit": int(file_asset_cleanup.get("batch_limit", 100)),
        },
        "datasource": _datasource_payload(datasource, secrets),
        "dependency_health": {
            "enabled": dependency_health.get("enabled", True),
            "check_interval": dependency_health.get("check_interval", "1M"),
            "initial_delay": dependency_health.get("initial_delay", "5S"),
            "check_timeout": dependency_health.get("check_timeout", "3S"),
            "success_log_interval": dependency_health.get("success_log_interval", "30M"),
            "failure_log_interval": dependency_health.get("failure_log_interval", "5M"),
        },
        "runtime_instance": {
            "db_log_enabled": runtime_instance.get("db_log_enabled", False),
            "heartbeat_interval": runtime_instance.get("heartbeat_interval", "30S"),
            "stale_after": runtime_instance.get("stale_after", "90S"),
        },
        "import_job_item_cleanup": {
            "enabled": import_job_item_cleanup.get("enabled", True),
            "scan_interval": import_job_item_cleanup.get("scan_interval", "1H"),
            "finished_item_retention": import_job_item_cleanup.get("finished_item_retention", "7D"),
            "job_batch_limit": int(import_job_item_cleanup.get("job_batch_limit", 50)),
        },
        "annotation_sampling": {
            "max_sample_count": int(annotation_sampling.get("max_sample_count", 10000)),
            "candidate_multiplier": int(annotation_sampling.get("candidate_multiplier", 20)),
        },
        "auth": {
            "provider": auth["provider"],
            "unified": {
                "base_url": unified_auth.get("base_url", "https://passport.jc-test.cn"),
                "timeout": unified_auth.get("timeout", "5S"),
                "client_id": secrets.get("SCENE_MAP_AUTH_CLIENT_ID", ""),
                "client_secret": secrets.get("SCENE_MAP_AUTH_CLIENT_SECRET", ""),
            },
        },
        "session": {
            "cookie_ttl": session.get("cookie_ttl", "10H"),
        },
    }


def _nginx_client_max_body_size(value: object) -> str:
    raw = str(value or "10M").strip().upper()
    units = (
        ("GB", "g"),
        ("G", "g"),
        ("MB", "m"),
        ("M", "m"),
        ("KB", "k"),
        ("K", "k"),
        ("B", ""),
    )
    for suffix, nginx_suffix in units:
        if raw.endswith(suffix):
            number = raw[: -len(suffix)].strip()
            break
    else:
        number = raw
        nginx_suffix = ""
    if not number.isdigit() or int(number) <= 0:
        raise ValueError(f"gateway 上传大小配置格式不正确：{value}")
    return f"{int(number)}{nginx_suffix}"


def _render_backend_toml(payload: dict) -> str:
    lines = [
        "[app]",
        _toml_line("public_base_url", payload["app"]["public_base_url"]),
        _toml_line("log_level", payload["app"]["log_level"]),
        "",
        "[database]",
        _toml_line("provider", payload["database"]["provider"]),
        "",
        "[database.mysql]",
        _toml_line("host", payload["database"]["mysql"]["host"]),
        _toml_line("port", payload["database"]["mysql"]["port"]),
        _toml_line("database", payload["database"]["mysql"]["database"]),
        _toml_line("user", payload["database"]["mysql"]["user"]),
        _toml_line("password", payload["database"]["mysql"]["password"]),
        "",
        "[database.sqlite]",
        _toml_line("path", payload["database"]["sqlite"]["path"]),
        "",
        "[file_storage]",
        _toml_line("provider", payload["file_storage"]["provider"]),
        _toml_line(
            "upload_max_size",
            payload["file_storage"].get("upload_max_size", "10M"),
        ),
        "",
        "[file_storage.local]",
        _toml_line("root", payload["file_storage"]["local"]["root"]),
        "",
        "[file_storage.oss]",
        _toml_line("root", payload["file_storage"]["oss"]["root"]),
        _toml_line("endpoint", payload["file_storage"]["oss"]["endpoint"]),
        _toml_line("access_key_id", payload["file_storage"]["oss"]["access_key_id"]),
        _toml_line(
            "access_key_secret",
            payload["file_storage"]["oss"]["access_key_secret"],
        ),
        _toml_line(
            "connect_timeout",
            payload["file_storage"]["oss"]["connect_timeout"],
        ),
        "",
        "[file_asset_cleanup]",
        _toml_line("enabled", payload["file_asset_cleanup"]["enabled"]),
        _toml_line("scan_interval", payload["file_asset_cleanup"]["scan_interval"]),
        _toml_line(
            "unreferenced_retention",
            payload["file_asset_cleanup"]["unreferenced_retention"],
        ),
        _toml_line("batch_limit", payload["file_asset_cleanup"]["batch_limit"]),
        "",
        "[datasource]",
        _toml_line("default_connection", payload["datasource"]["default_connection"]),
        "",
        *_datasource_toml_lines(payload["datasource"]),
        "[dependency_health]",
        _toml_line("enabled", payload["dependency_health"]["enabled"]),
        _toml_line("check_interval", payload["dependency_health"]["check_interval"]),
        _toml_line("initial_delay", payload["dependency_health"]["initial_delay"]),
        _toml_line("check_timeout", payload["dependency_health"]["check_timeout"]),
        _toml_line(
            "success_log_interval",
            payload["dependency_health"]["success_log_interval"],
        ),
        _toml_line(
            "failure_log_interval",
            payload["dependency_health"]["failure_log_interval"],
        ),
        "",
        "[runtime_instance]",
        _toml_line("db_log_enabled", payload["runtime_instance"]["db_log_enabled"]),
        _toml_line("heartbeat_interval", payload["runtime_instance"]["heartbeat_interval"]),
        _toml_line("stale_after", payload["runtime_instance"]["stale_after"]),
        "",
        "[import_job_item_cleanup]",
        _toml_line("enabled", payload["import_job_item_cleanup"]["enabled"]),
        _toml_line(
            "scan_interval",
            payload["import_job_item_cleanup"]["scan_interval"],
        ),
        _toml_line(
            "finished_item_retention",
            payload["import_job_item_cleanup"]["finished_item_retention"],
        ),
        _toml_line("job_batch_limit", payload["import_job_item_cleanup"]["job_batch_limit"]),
        "",
        "[annotation_sampling]",
        _toml_line("max_sample_count", payload["annotation_sampling"]["max_sample_count"]),
        _toml_line("candidate_multiplier", payload["annotation_sampling"]["candidate_multiplier"]),
        "",
        "[auth]",
        _toml_line("provider", payload["auth"]["provider"]),
        "",
        "[auth.unified]",
        _toml_line("base_url", payload["auth"]["unified"]["base_url"]),
        _toml_line("timeout", payload["auth"]["unified"]["timeout"]),
        _toml_line("client_id", payload["auth"]["unified"]["client_id"]),
        _toml_line("client_secret", payload["auth"]["unified"]["client_secret"]),
        "",
        "[session]",
        _toml_line("cookie_ttl", payload["session"]["cookie_ttl"]),
        "",
    ]
    return "\n".join(lines)


def _datasource_toml_lines(datasource: dict) -> list[str]:
    lines: list[str] = []
    for connection_code, connection in datasource["connections"].items():
        lines.append(f"[datasource.connections.{connection_code}]")
        for key, value in connection.items():
            lines.append(_toml_line(key, value))
        lines.append("")
    return lines


def _yaml_scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    if value is None:
        return '""'
    return json.dumps(str(value), ensure_ascii=False)


def _yaml_lines(data: dict, indent: int = 0) -> list[str]:
    lines: list[str] = []
    prefix = " " * indent
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{prefix}{key}:")
            lines.extend(_yaml_lines(value, indent + 2))
        else:
            lines.append(f"{prefix}{key}: {_yaml_scalar(value)}")
    return lines


def _render_backend_config(payload: dict, config_format: str) -> str:
    if config_format == "toml":
        return _render_backend_toml(payload)
    if config_format == "json":
        return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if config_format == "yaml":
        return "\n".join(_yaml_lines(payload)) + "\n"
    supported = ", ".join(sorted(BACKEND_CONFIG_FORMATS))
    raise SystemExit(f"Unknown backend config format: {config_format}. Available: {supported}")


def backend_env_path(mode: str | None = None) -> Path:
    return BACKEND_GENERATED_DIR / "bootstrap.env"


def backend_config_path(config_format: str = "toml", mode: str | None = None) -> Path:
    suffix = "yaml" if config_format == "yaml" else config_format
    return BACKEND_GENERATED_DIR / f"backend.{suffix}"


def generated_backend_config_path() -> Path:
    runtime = read_runtime()
    raw_path = runtime.get("backend_config_path")
    if isinstance(raw_path, str) and raw_path.strip():
        return Path(raw_path).resolve()
    for config_format in ("toml", "yaml", "json"):
        path = backend_config_path(config_format)
        if path.exists():
            return path
    return backend_config_path()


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


def _remove_other_backend_configs(active_path: Path) -> None:
    for config_format in BACKEND_CONFIG_FORMATS:
        path = backend_config_path(config_format)
        if path != active_path and path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()


def render_env(
    mode: str = CONFIG_MODE,
    run_kind: str = "local",
    runtime_overrides: dict | None = None,
    config_path: str | Path | None = None,
    update_runtime: bool = True,
    config_provider_override: str | None = None,
) -> RenderedEnvPaths:
    if run_kind not in {"local", "docker"}:
        raise SystemExit(f"Unknown local run kind: {run_kind}. Available: local, docker")
    resolved_config_path = resolve_config_path(config_path, mode=mode)
    cfg = apply_runtime_overrides(
        load_config(mode, config_path=resolved_config_path),
        runtime_overrides,
    )
    cfg = apply_config_provider_override(cfg, config_provider_override)
    config_provider = _config_provider(cfg)
    config_format = backend_config_format(cfg)
    backend_config_filename = backend_config_path(config_format).name
    local = local_config(cfg)
    runtime = runtime_config(cfg)
    dependency_health = runtime.get("dependency_health", {})
    runtime_instance = runtime.get("runtime_instance", {})
    backend_hot_reload_port = local_backend_port(cfg)
    if run_kind == "docker":
        backend_upstream = f"backend:{BACKEND_CONTAINER_PORT}"
        frontend_upstream = f"frontend:{FRONTEND_CONTAINER_PORT}"
    else:
        backend_upstream = _backend_upstream(cfg)
        frontend_upstream = _frontend_upstream(cfg)
    gateway_port = int(local["gateway"]["port"])
    if config_provider == "nacos":
        backend_lines = _nacos_bootstrap_lines(cfg)
    else:
        local_backend_config_path = backend_config_path(config_format)
        backend_runtime_config_path = (
            f"/app/.generated/{local_backend_config_path.name}"
            if run_kind == "docker"
            else str(local_backend_config_path)
        )
        backend_lines = [
            "SCENE_MAP_CONFIG_PROVIDER=local",
            f"SCENE_MAP_BACKEND_CONFIG_FORMAT={config_format}",
            f"SCENE_MAP_LOCAL_CONFIG_PATH={backend_runtime_config_path}",
        ]
    backend_config_payload = _backend_config_payload(
        cfg,
        dependency_health,
        runtime_instance,
    )
    backend_config = _render_backend_config(backend_config_payload, config_format)

    frontend_lines: list[str] = []
    gateway_client_max_body_size = _nginx_client_max_body_size(
        runtime.get("file_storage", {}).get("upload_max_size", "10M")
    )

    docker_lines = [
        f"GATEWAY_PORT={gateway_port}",
        f"GATEWAY_CLIENT_MAX_BODY_SIZE={gateway_client_max_body_size}",
        f"GATEWAY_CONTAINER_NAME={local['gateway']['container_name']}",
        f"BACKEND_CONTAINER_NAME={local_container_name(cfg, 'backend')}",
        f"FRONTEND_CONTAINER_NAME={local_container_name(cfg, 'frontend')}",
        f"BACKEND_CONFIG_FILE_NAME={backend_config_filename}",
        f"BACKEND_UPSTREAM={backend_upstream}",
        f"FRONTEND_UPSTREAM={frontend_upstream}",
    ]
    if run_kind == "local":
        frontend_lines.extend(
            [
                f"FRONTEND_DEV_SERVER_PORT={local_frontend_port(cfg)}",
                f"VITE_BACKEND_PROXY_TARGET=http://127.0.0.1:{backend_hot_reload_port}",
            ]
        )

    paths = RenderedEnvPaths(
        backend=backend_env_path(),
        backend_config=backend_config_path(config_format),
        frontend=frontend_env_path(),
        docker=docker_env_path(),
        runtime=runtime_path(),
    )
    _write_env(paths.backend, backend_lines)
    paths.backend_config.parent.mkdir(parents=True, exist_ok=True)
    paths.backend_config.write_text(backend_config, encoding="utf-8")
    _remove_other_backend_configs(paths.backend_config)
    _write_env(paths.frontend, frontend_lines)
    _write_env(paths.docker, docker_lines)
    _remove_legacy_env(mode)
    if update_runtime:
        _update_runtime_paths(mode, run_kind, paths, resolved_config_path)
    return paths


def render_external_test_env(
    mode: str = CONFIG_MODE,
    run_kind: str = "local",
    config_path: str | Path | None = None,
    update_runtime: bool = True,
) -> RenderedEnvPaths:
    return render_env(
        mode,
        run_kind=run_kind,
        runtime_overrides=EXTERNAL_TEST_RUNTIME_OVERRIDES,
        config_path=config_path,
        update_runtime=update_runtime,
        config_provider_override="local",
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
            backend_config=generated_backend_config_path(),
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
