from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

from manager.config.artifacts import paths as config_paths
from manager.config.schema.common import raise_config_error
from manager.config.schema.secrets import SecretStore
from manager.config.source.loader import runtime_config, test_config
from pydantic import ValidationError


def _local_secret_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if not config_paths.LOCAL_SECRET_ENV.exists():
        return values
    for raw_line in config_paths.LOCAL_SECRET_ENV.read_text(encoding="utf-8").splitlines():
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


def _secret_file_env(cfg: dict) -> dict[str, str]:
    raw_path = str(cfg.get("secrets", {}).get("path") or "").strip()
    if not raw_path:
        return {}
    path = Path(raw_path)
    if not path.is_absolute():
        path = config_paths.ROOT / path
    if not path.exists():
        return {}
    with path.open("rb") as f:
        data = tomllib.load(f)
    try:
        return SecretStore.model_validate(data).flattened()
    except ValidationError as exc:
        raise_config_error(str(path), exc)


def _secret_env(cfg: dict) -> dict[str, str]:
    values = _local_secret_env()
    values.update(_secret_file_env(cfg))
    return values


def _local_test_role_env_name(role_code: str, suffix: str) -> str:
    normalized_role = re.sub(r"[^A-Za-z0-9]+", "_", role_code).strip("_").upper()
    if not normalized_role:
        raise SystemExit("test.auth account role code must not be empty")
    return f"SCENE_MAP_AUTH_TEST_{normalized_role}_{suffix}"


def _local_test_auth_account_sources(
    cfg: dict,
    *,
    provider: str = "unified",
) -> dict[str, str]:
    test = test_config(cfg)
    provider_config = test.get("auth", {}).get(provider, {})
    prefix = "test.auth" if "test" in cfg else "local.test.auth"
    if not isinstance(provider_config, dict):
        raise SystemExit(f"{prefix}.{provider} must be a table")
    if not provider_config.get("enabled", False):
        return {}
    accounts = provider_config.get("accounts", {})
    if not isinstance(accounts, dict):
        raise SystemExit(f"{prefix}.{provider}.accounts must be a table")

    sources: dict[str, str] = {}
    for role_code, raw_account in accounts.items():
        if not isinstance(raw_account, dict):
            raise SystemExit(f"{prefix}.{provider}.accounts.{role_code} must be a table")
        for key, suffix in (("username_env", "USERNAME"), ("password_env", "PASSWORD")):
            source_name = str(raw_account.get(key) or "").strip()
            if not source_name:
                raise SystemExit(
                    f"{prefix}.{provider}.accounts.{role_code}.{key} must not be empty"
                )
            sources[_local_test_role_env_name(str(role_code), suffix)] = source_name
    return sources


def local_test_auth_account_env(
    cfg: dict,
    *,
    provider: str = "unified",
) -> dict[str, str]:
    local_values = _secret_env(cfg)
    result: dict[str, str] = {}
    for target_name, source_name in _local_test_auth_account_sources(
        cfg,
        provider=provider,
    ).items():
        value = _secret_source_value(target_name, source_name, local_values)
        if value:
            result[target_name] = value
    return result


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


def _secret_map(cfg: dict) -> dict[str, str]:
    values = _secret_env(cfg)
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
