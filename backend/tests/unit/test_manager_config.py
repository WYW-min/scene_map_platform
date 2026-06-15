from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager import config as manager_config  # noqa: E402
from manager.config.artifacts import paths as config_paths  # noqa: E402
from manager.config.compile.payload import _backend_config_payload  # noqa: E402
from manager.config.compile.renderers import _render_backend_toml  # noqa: E402
from manager.config.schema.values import _nginx_client_max_body_size  # noqa: E402
from manager.config.source import secrets as config_secrets  # noqa: E402
from manager.config.source.secrets import _secret_map  # noqa: E402
from manager.config.source.startup import _nacos_bootstrap_lines  # noqa: E402
from manager.run import state as run_state  # noqa: E402


def test_manager_config_facade_does_not_export_internal_helpers() -> None:
    assert not hasattr(manager_config, "secrets")
    assert not hasattr(manager_config, "paths")
    assert not hasattr(manager_config, "_secret_map")
    assert not hasattr(manager_config, "_backend_config_payload")


def test_secret_map_uses_configured_source_without_target_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        config_secrets,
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
                "default_connection": "ck_local",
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

    values = _secret_map(cfg)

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
        config_secrets,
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

    values = _secret_map(cfg)

    assert values["SCENE_MAP_MYSQL_USER"] == "standard-mysql-user"


def test_secret_map_reads_configured_secret_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_path = tmp_path / "dev.secret.toml"
    secret_path.write_text(
        "\n".join(
            [
                'MYSQL_ALIAS = "secret-file-mysql-user"',
                'CLICKHOUSE_ALIAS = "secret-file-clickhouse-user"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        config_secrets,
        "_local_secret_env",
        lambda: {
            "MYSQL_ALIAS": "env-file-mysql-user",
            "CLICKHOUSE_ALIAS": "env-file-clickhouse-user",
        },
    )
    cfg = {
        "secrets": {"path": str(secret_path)},
        "runtime": {
            "database": {
                "mysql": {
                    "username_env": "MYSQL_ALIAS",
                    "password_env": "MYSQL_PASSWORD_ALIAS",
                },
            },
            "datasource": {
                "connections": {
                    "ck_local": {
                        "username_env": "CLICKHOUSE_ALIAS",
                    }
                },
            },
            "auth": {"unified": {}},
        },
    }

    values = _secret_map(cfg)

    assert values["SCENE_MAP_MYSQL_USER"] == "secret-file-mysql-user"
    assert values["CLICKHOUSE_ALIAS"] == "secret-file-clickhouse-user"


def test_local_test_auth_account_env_uses_configured_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        config_secrets,
        "_local_secret_env",
        lambda: {
            "GENERAL_USER_ENV": "general-user",
            "GENERAL_PASS_ENV": "general-password",
            "ADMIN_USER_ENV": "admin-user-from-env-file",
        },
    )
    monkeypatch.setenv("ADMIN_USER_ENV", "admin-user-from-shell")
    cfg = {
        "local": {
            "test": {
                "auth": {
                    "unified": {
                        "enabled": True,
                        "accounts": {
                            "general": {
                                "username_env": "GENERAL_USER_ENV",
                                "password_env": "GENERAL_PASS_ENV",
                            },
                            "admin": {
                                "username_env": "ADMIN_USER_ENV",
                                "password_env": "ADMIN_PASS_ENV",
                            },
                        },
                    }
                }
            }
        }
    }

    values = manager_config.local_test_auth_account_env(cfg)

    assert values == {
        "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME": "general-user",
        "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD": "general-password",
        "SCENE_MAP_AUTH_TEST_ADMIN_USERNAME": "admin-user-from-shell",
    }


def test_test_auth_account_env_uses_top_level_test_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        config_secrets,
        "_local_secret_env",
        lambda: {
            "GENERAL_USER_ENV": "general-user",
            "GENERAL_PASS_ENV": "general-password",
        },
    )
    cfg = {
        "test": {
            "auth": {
                "unified": {
                    "enabled": True,
                    "accounts": {
                        "general": {
                            "username_env": "GENERAL_USER_ENV",
                            "password_env": "GENERAL_PASS_ENV",
                        },
                    },
                }
            }
        }
    }

    assert manager_config.local_test_auth_account_env(cfg) == {
        "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME": "general-user",
        "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD": "general-password",
    }


def test_local_test_auth_account_env_returns_empty_when_disabled() -> None:
    cfg = {
        "local": {
            "test": {
                "auth": {
                    "unified": {
                        "enabled": False,
                        "accounts": {
                            "general": {
                                "username_env": "GENERAL_USER_ENV",
                                "password_env": "GENERAL_PASS_ENV",
                            },
                        },
                    }
                }
            }
        }
    }

    assert manager_config.local_test_auth_account_env(cfg) == {}


def test_nacos_bootstrap_uses_configured_source_without_target_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        config_secrets,
        "_local_secret_env",
        lambda: {
            "NACOS_USERNAME": "standard-nacos-user",
            "NACOS_ACCESS_KEY": "standard-ak",
            "NACOS_USER_ALIAS": "configured-nacos-user",
            "NACOS_PASS_ALIAS": "configured-nacos-password",
        },
    )
    cfg = {
        "startup": {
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

    lines = _nacos_bootstrap_lines(cfg)

    assert "SCENE_MAP_BACKEND_CONFIG_FORMAT=yaml" in lines
    assert "NACOS_USERNAME=configured-nacos-user" in lines
    assert "NACOS_PASSWORD=configured-nacos-password" in lines
    assert all(not line.startswith("NACOS_ACCESS_KEY=") for line in lines)
    assert all(not line.startswith("NACOS_SECRET_KEY=") for line in lines)


def test_local_config_normalizes_manager_namespace() -> None:
    cfg = {
        "manager": {
            "gateway": {
                "port": 18080,
                "container_name": "scene-map-platform-gateway-test",
            },
            "run": {
                "local": {"backend_port": 18000, "frontend_port": 15173},
                "docker": {
                    "backend_container": "scene-map-platform-backend-test",
                    "frontend_container": "scene-map-platform-frontend-test",
                },
            },
        }
    }

    assert manager_config.local_config(cfg) == {
        "gateway": {
            "port": 18080,
            "container_name": "scene-map-platform-gateway-test",
        },
        "hot_reload": {
            "backend_port": 18000,
            "frontend_port": 15173,
        },
        "containers": {
            "backend": "scene-map-platform-backend-test",
            "frontend": "scene-map-platform-frontend-test",
        },
    }


def test_default_run_kind_reads_manager_namespace() -> None:
    assert manager_config.default_run_kind({"manager": {"default_run_kind": "docker"}}) == "docker"
    assert manager_config.default_run_kind({"manager": {}}) == "local"


def test_external_test_env_forces_local_config_provider(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        config_paths,
        "BACKEND_GENERATED_DIR",
        tmp_path / "backend" / ".generated",
    )
    monkeypatch.setattr(
        config_paths,
        "FRONTEND_GENERATED_DIR",
        tmp_path / "frontend" / ".generated",
    )
    monkeypatch.setattr(
        config_paths,
        "DOCKER_GENERATED_DIR",
        tmp_path / "docker" / ".generated",
    )
    monkeypatch.setattr(config_paths, "GENERATED_DIR", tmp_path / ".generated")

    paths = manager_config.render_external_test_env("dev", update_runtime=False)

    backend_env = paths.backend.read_text(encoding="utf-8")
    backend_config = paths.backend_config.read_text(encoding="utf-8")
    assert "SCENE_MAP_CONFIG_PROVIDER=local" in backend_env
    assert "NACOS_SERVER_ADDR=" not in backend_env
    assert 'provider: "unified"' in backend_config
    assert 'default_connection: "ck_local"' in backend_config


def test_backend_config_payload_renders_import_job_item_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config_secrets, "_local_secret_env", lambda: {})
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
                "upload_max_size": "10M",
                "local": {"root": "local_storage/object-storage-test"},
                "oss": {
                    "root": "scene-map-nonprod/fat",
                    "endpoint": "oss-cn-test.aliyuncs.com",
                    "access_key_id_env": "OSS_AK",
                    "access_key_secret_env": "OSS_SK",
                    "connect_timeout": "7S",
                },
            },
            "file_asset_cleanup": {
                "enabled": False,
                "scan_interval": "2H",
                "unreferenced_retention": "2W",
                "batch_limit": 12,
            },
            "datasource": {
                "default_connection": "static_local",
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
                        "request_timeout": "5S",
                    },
                },
            },
            "dependency_health": {
                "check_interval": "1M",
                "initial_delay": "5S",
                "check_timeout": "3S",
                "success_log_interval": "30M",
                "failure_log_interval": "5M",
            },
            "runtime_instance": {
                "db_log_enabled": True,
                "heartbeat_interval": "30S",
                "stale_after": "90S",
            },
            "import_job_item_cleanup": {
                "enabled": False,
                "scan_interval": "12S",
                "finished_item_retention": "3D",
                "job_batch_limit": 4,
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

    payload = _backend_config_payload(
        cfg,
        cfg["runtime"]["dependency_health"],
        cfg["runtime"]["runtime_instance"],
    )
    rendered = _render_backend_toml(payload)

    assert payload["import_job_item_cleanup"] == {
        "enabled": False,
        "scan_interval": "12S",
        "finished_item_retention": "3D",
        "job_batch_limit": 4,
    }
    assert "[import_job_item_cleanup]" in rendered
    assert 'finished_item_retention = "3D"' in rendered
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
        "upload_max_size": "10M",
        "local": {"root": "local_storage/object-storage-test"},
        "oss": {
            "root": "scene-map-nonprod/fat",
            "endpoint": "oss-cn-test.aliyuncs.com",
            "access_key_id": "",
            "access_key_secret": "",
            "connect_timeout": "7S",
        },
    }
    assert payload["file_asset_cleanup"] == {
        "enabled": False,
        "scan_interval": "2H",
        "unreferenced_retention": "2W",
        "batch_limit": 12,
    }
    assert payload["datasource"] == {
        "default_connection": "static_local",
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
                "request_timeout": "5S",
                "user": "",
                "password": "",
            },
        },
    }
    assert payload["dependency_health"]["check_timeout"] == "3S"
    assert payload["auth"]["unified"]["base_url"] == "https://passport.example.com"
    assert "[database]" in rendered
    assert 'provider = "sqlite"' in rendered
    assert "[database.mysql]" in rendered
    assert "[database.sqlite]" in rendered
    assert 'path = "local_storage/database/test.db"' in rendered
    assert "[file_storage]" in rendered
    assert 'provider = "local"' in rendered
    assert 'upload_max_size = "10M"' in rendered
    assert "[file_storage.local]" in rendered
    assert 'root = "local_storage/object-storage-test"' in rendered
    assert "[file_storage.oss]" in rendered
    assert 'endpoint = "oss-cn-test.aliyuncs.com"' in rendered
    assert 'connect_timeout = "7S"' in rendered
    assert "[file_asset_cleanup]" in rendered
    assert 'scan_interval = "2H"' in rendered
    assert 'unreferenced_retention = "2W"' in rendered
    assert "[datasource]" in rendered
    assert 'default_connection = "static_local"' in rendered
    assert "[datasource.connections.ck_local]" in rendered
    assert 'check_timeout = "3S"' in rendered
    assert "[auth.unified]" in rendered
    assert "[auth.unified.test]" not in rendered


def test_nginx_client_max_body_size_follows_file_storage_size() -> None:
    assert _nginx_client_max_body_size("10M") == "10m"
    assert _nginx_client_max_body_size("10MB") == "10m"
    assert _nginx_client_max_body_size("1024K") == "1024k"
    assert _nginx_client_max_body_size("1048576B") == "1048576"


def test_docker_generated_upstreams_use_compose_service_names() -> None:
    assert run_state.expected_docker_upstreams_for_current_config() == {
        "BACKEND_UPSTREAM": "backend:8000",
        "FRONTEND_UPSTREAM": "frontend:8080",
    }


def test_no_generate_docker_rejects_hot_reload_upstreams(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_path = tmp_path / "docker.env"
    env_path.write_text(
        "\n".join(
            [
                "BACKEND_UPSTREAM=host.docker.internal:8000",
                "FRONTEND_UPSTREAM=host.docker.internal:5173",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(manager_config, "docker_env_path", lambda: env_path)

    with pytest.raises(SystemExit, match="不能复用本地热更新模式"):
        run_state.ensure_docker_generated_upstreams()
