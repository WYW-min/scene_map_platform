from __future__ import annotations

from manager.config.schema.backend_payload import BackendConfigPayload
from manager.config.schema.common import raise_config_error
from manager.config.source.loader import public_base_url, runtime_config
from manager.config.source.secrets import _secret_map
from pydantic import ValidationError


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
) -> BackendConfigPayload:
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
    payload = {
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
    try:
        return BackendConfigPayload.model_validate(payload)
    except ValidationError as exc:
        raise_config_error("backend runtime payload", exc)
