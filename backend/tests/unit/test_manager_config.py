from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager import config as manager_config  # noqa: E402


def test_secret_map_uses_configured_source_without_target_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        manager_config,
        "_local_secret_env",
        lambda: {
            "SCENE_MAP_MYSQL_USER": "standard-mysql-user",
            "SCENE_MAP_MYSQL_PASSWORD": "standard-mysql-password",
            "SCENE_MAP_CLICKHOUSE_USER": "standard-clickhouse-user",
            "CK_USER_ALIAS": "configured-clickhouse-user",
            "AUTH_ID_ALIAS": "configured-auth-client",
        },
    )
    cfg = {
        "runtime": {
            "database": {
                "mysql": {
                    "username_env": "<MYSQL_USERNAME_ENV>",
                    "password_env": "<MYSQL_PASSWORD_ENV>",
                },
            },
            "datasource": {
                "default": "ck_local",
                "connections": {
                    "ck_local": {
                        "provider": "clickhouse",
                        "root": "scene_map_platform_adapter",
                        "host": "127.0.0.1",
                        "username_env": "CK_USER_ALIAS",
                        "password_env": "CK_PASS_ALIAS",
                    }
                },
            },
            "auth": {
                "unified": {
                    "client_id_env": "AUTH_ID_ALIAS",
                    "client_secret_env": "AUTH_SECRET_ALIAS",
                },
            },
        }
    }

    values = manager_config._secret_map(cfg)

    assert values["SCENE_MAP_MYSQL_USER"] == ""
    assert values["SCENE_MAP_MYSQL_PASSWORD"] == ""
    assert values["CK_USER_ALIAS"] == "configured-clickhouse-user"
    assert values["CK_PASS_ALIAS"] == ""
    assert values["SCENE_MAP_AUTH_CLIENT_ID"] == "configured-auth-client"
    assert values["SCENE_MAP_AUTH_CLIENT_SECRET"] == ""


def test_secret_map_defaults_to_target_name_when_source_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        manager_config,
        "_local_secret_env",
        lambda: {"SCENE_MAP_MYSQL_USER": "standard-mysql-user"},
    )
    cfg = {
        "runtime": {
            "database": {"mysql": {}},
            "datasource": {"connections": {}},
            "auth": {"unified": {}},
        }
    }

    values = manager_config._secret_map(cfg)

    assert values["SCENE_MAP_MYSQL_USER"] == "standard-mysql-user"


def test_nacos_bootstrap_uses_configured_source_without_target_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        manager_config,
        "_local_secret_env",
        lambda: {
            "NACOS_USERNAME": "standard-nacos-user",
            "NACOS_ACCESS_KEY": "standard-ak",
            "NACOS_USER_ALIAS": "configured-nacos-user",
            "NACOS_PASS_ALIAS": "configured-nacos-password",
        },
    )
    cfg = {
        "config": {
            "backend": {"format": "yaml"},
            "nacos": {
                "server_addr": "127.0.0.1:8848",
                "namespace": "namespace-id",
                "group": "SCENE_MAP_PLATFORM",
                "data_id": "backend.yaml",
                "username_env": "NACOS_USER_ALIAS",
                "password_env": "NACOS_PASS_ALIAS",
                "access_key_env": "<NACOS_AK_ENV>",
                "secret_key_env": "<NACOS_SK_ENV>",
            },
        }
    }

    lines = manager_config._nacos_bootstrap_lines(cfg)

    assert "SCENE_MAP_BACKEND_CONFIG_FORMAT=yaml" in lines
    assert "NACOS_USERNAME=configured-nacos-user" in lines
    assert "NACOS_PASSWORD=configured-nacos-password" in lines
    assert all(not line.startswith("NACOS_ACCESS_KEY=") for line in lines)
    assert all(not line.startswith("NACOS_SECRET_KEY=") for line in lines)


def test_backend_config_payload_renders_import_job_item_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(manager_config, "_local_secret_env", lambda: {})
    cfg = {
        "runtime": {
            "app": {"public_base_url": "http://127.0.0.1:8080", "log_level": "INFO"},
            "database": {
                "provider": "sqlite",
                "mysql": {
                    "host": "127.0.0.1",
                    "port": 3306,
                    "database": "scene_map_dev",
                },
                "sqlite": {"path": "local_storage/database/test.db"},
            },
            "file_storage": {
                "provider": "local",
                "local": {"root": "local_storage/object-storage-test"},
                "oss": {
                    "root": "scene-map-nonprod/fat",
                    "endpoint": "oss-cn-test.aliyuncs.com",
                    "access_key_id_env": "OSS_AK",
                    "access_key_secret_env": "OSS_SK",
                    "connect_timeout_seconds": 7,
                },
            },
            "file_asset_cleanup": {
                "enabled": False,
                "scan_interval": "2H",
                "unreferenced_retain": "2W",
                "batch_limit": 12,
            },
            "datasource": {
                "default": "static_local",
                "connections": {
                    "static_local": {
                        "display_name": "本地静态数据源",
                        "provider": "static",
                        "root": "",
                    },
                    "ck_local": {
                        "display_name": "ClickHouse 本地适配层",
                        "provider": "clickhouse",
                        "root": "scene_map_platform_adapter",
                        "host": "127.0.0.1",
                        "port": 8123,
                        "username_env": "CK_USER_ALIAS",
                        "password_env": "CK_PASS_ALIAS",
                        "request_timeout_seconds": 5,
                    },
                },
            },
            "dependency_health": {},
            "runtime_instance": {},
            "import_job_item_cleanup": {
                "enabled": False,
                "interval_seconds": 12,
                "retain_days": 3,
                "batch_job_limit": 4,
                "item_count_threshold": 500,
            },
            "annotation_sampling": {},
            "auth": {
                "provider": "mock",
                "unified": {
                    "base_url": "https://passport.example.com",
                },
            },
            "session": {},
        }
    }

    payload = manager_config._backend_config_payload(
        cfg,
        cfg["runtime"]["dependency_health"],
        cfg["runtime"]["runtime_instance"],
    )
    rendered = manager_config._render_backend_toml(payload)

    assert payload["import_job_item_cleanup"] == {
        "enabled": False,
        "interval_seconds": 12,
        "retain_days": 3,
        "batch_job_limit": 4,
        "item_count_threshold": 500,
    }
    assert "[import_job_item_cleanup]" in rendered
    assert "item_count_threshold = 500" in rendered
    assert payload["database"] == {
        "provider": "sqlite",
        "mysql": {
            "host": "127.0.0.1",
            "port": 3306,
            "database": "scene_map_dev",
            "user": "",
            "password": "",
        },
        "sqlite": {"path": "local_storage/database/test.db"},
    }
    assert payload["file_storage"] == {
        "provider": "local",
        "max_size": "10M",
        "local": {"root": "local_storage/object-storage-test"},
        "oss": {
            "root": "scene-map-nonprod/fat",
            "endpoint": "oss-cn-test.aliyuncs.com",
            "access_key_id": "",
            "access_key_secret": "",
            "connect_timeout_seconds": 7.0,
        },
    }
    assert payload["file_asset_cleanup"] == {
        "enabled": False,
        "scan_interval": "2H",
        "unreferenced_retain": "2W",
        "batch_limit": 12,
    }
    assert payload["datasource"] == {
        "default": "static_local",
        "connections": {
            "static_local": {
                "display_name": "本地静态数据源",
                "provider": "static",
                "root": "",
                "user": "",
                "password": "",
            },
            "ck_local": {
                "display_name": "ClickHouse 本地适配层",
                "provider": "clickhouse",
                "root": "scene_map_platform_adapter",
                "host": "127.0.0.1",
                "port": 8123,
                "request_timeout_seconds": 5,
                "user": "",
                "password": "",
            },
        },
    }
    assert payload["auth"]["unified"]["base_url"] == "https://passport.example.com"
    assert "[database]" in rendered
    assert "provider = \"sqlite\"" in rendered
    assert "[database.mysql]" in rendered
    assert "[database.sqlite]" in rendered
    assert "path = \"local_storage/database/test.db\"" in rendered
    assert "[file_storage]" in rendered
    assert "provider = \"local\"" in rendered
    assert "max_size = \"10M\"" in rendered
    assert "[file_storage.local]" in rendered
    assert "root = \"local_storage/object-storage-test\"" in rendered
    assert "[file_storage.oss]" in rendered
    assert "endpoint = \"oss-cn-test.aliyuncs.com\"" in rendered
    assert "connect_timeout_seconds = 7.0" in rendered
    assert "[file_asset_cleanup]" in rendered
    assert "scan_interval = \"2H\"" in rendered
    assert "unreferenced_retain = \"2W\"" in rendered
    assert "[datasource]" in rendered
    assert "default = \"static_local\"" in rendered
    assert "[datasource.connections.ck_local]" in rendered
    assert "[auth.unified]" in rendered
    assert "[auth.unified.test]" in rendered


def test_nginx_client_max_body_size_follows_file_storage_size() -> None:
    assert manager_config._nginx_client_max_body_size("10M") == "10m"
    assert manager_config._nginx_client_max_body_size("10MB") == "10m"
    assert manager_config._nginx_client_max_body_size("1024K") == "1024k"
    assert manager_config._nginx_client_max_body_size("1048576B") == "1048576"
