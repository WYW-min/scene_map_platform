from __future__ import annotations

import json
from typing import Any

from manager.common.constants import BACKEND_CONFIG_FORMATS


def _model_dump(value: Any) -> dict:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="python")
    return value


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

def _render_backend_toml(payload: dict) -> str:
    payload = _model_dump(payload)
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
    payload = _model_dump(payload)
    if config_format == "toml":
        return _render_backend_toml(payload)
    if config_format == "json":
        return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if config_format == "yaml":
        return "\n".join(_yaml_lines(payload)) + "\n"
    supported = ", ".join(sorted(BACKEND_CONFIG_FORMATS))
    raise SystemExit(f"Unknown backend config format: {config_format}. Available: {supported}")
