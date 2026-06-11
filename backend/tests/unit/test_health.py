from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from app.core import dependency_health as dependency_health_task
from app.core.config import Settings, _settings_input_from_provider_config
from app.core.health.registry import DependencyHealthRegistry
from app.core.health.result import DependencyHealthResult
from app.core.health import dependencies as dependency_health
from app.adapters.interfaces import ExternalDependencyProvider
from app.main import app
from app.routers import health


def test_health_check() -> None:
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "ok"


def test_dependency_health_check(monkeypatch) -> None:
    registry = DependencyHealthRegistry()
    registry.check_all = lambda: [
        DependencyHealthResult(
            name="config",
            provider="local",
            status="healthy",
            latency_ms=1.0,
        ),
        DependencyHealthResult(
            name="database",
            provider="mysql",
            status="healthy",
            latency_ms=1.0,
        ),
        DependencyHealthResult(
            name="datasource",
            provider="clickhouse",
            status="healthy",
            latency_ms=1.0,
        ),
        DependencyHealthResult(
            name="auth",
            provider="unified",
            status="healthy",
            latency_ms=1.0,
        ),
    ]
    monkeypatch.setattr(health, "build_dependency_health_registry", lambda: registry)

    client = TestClient(app)
    resp = client.get("/api/health/dependencies")

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "healthy"
    assert data["items"]["database"]["status"] == "healthy"
    assert data["items"]["config"]["provider"] == "local"
    assert data["items"]["datasource"]["provider"] == "clickhouse"
    assert data["items"]["auth"]["provider"] == "unified"


def test_settings_reads_dependency_health_section() -> None:
    values = _settings_input_from_provider_config(
        {
            "datasource": {
                "default_connection": "static_local",
                "connections": {
                    "static_local": {
                        "display_name": "本地静态数据源",
                        "provider": "static",
                        "root": "",
                    }
                },
            },
            "auth": {"provider": "mock"},
            "dependency_health": {
                "enabled": False,
                "check_interval": "11S",
                "initial_delay": "2S",
                "check_timeout": "3S",
                "success_log_interval": "22S",
                "failure_log_interval": "33S",
            },
            "import_job_item_cleanup": {
                "enabled": False,
                "scan_interval": "12S",
                "finished_item_retention": "3D",
                "job_batch_limit": 4,
            },
            "file_asset_cleanup": {
                "enabled": False,
                "scan_interval": "2H",
                "unreferenced_retention": "2W",
                "batch_limit": 12,
            },
            "file_storage": {
                "provider": "oss",
                "upload_max_size": "20M",
                "local": {"root": "local_storage/object-storage-test"},
                "oss": {
                    "root": "scene-map-nonprod/fat",
                    "endpoint": "oss-cn-test.aliyuncs.com",
                    "access_key_id": "ak",
                    "access_key_secret": "sk",
                    "connect_timeout": "7S",
                },
            },
        }
    )

    settings = Settings.model_validate(values)

    assert settings.dependency_health_check_enabled is False
    assert settings.dependency_health_check_interval_seconds == 11
    assert settings.dependency_health_check_initial_delay_seconds == 2
    assert settings.dependency_health_check_timeout_seconds == 3
    assert settings.dependency_health_success_log_interval_seconds == 22
    assert settings.dependency_health_failure_log_interval_seconds == 33
    assert settings.import_job_item_cleanup_enabled is False
    assert settings.import_job_item_cleanup_scan_interval == "12S"
    assert settings.import_job_item_cleanup_finished_item_retention == "3D"
    assert settings.import_job_item_cleanup_job_batch_limit == 4
    assert settings.file_asset_cleanup_enabled is False
    assert settings.file_asset_cleanup_scan_interval == "2H"
    assert settings.file_asset_cleanup_unreferenced_retention == "2W"
    assert settings.file_asset_cleanup_batch_limit == 12
    assert settings.database_provider == "mysql"
    assert settings.sqlite_database_path == "local_storage/database/scene_map.db"
    assert settings.file_storage_provider == "oss"
    assert settings.file_upload_max_size == "20M"
    assert settings.file_storage_local_root == "local_storage/object-storage-test"
    assert settings.file_storage_oss_root == "scene-map-nonprod/fat"
    assert settings.file_storage_oss_endpoint == "oss-cn-test.aliyuncs.com"
    assert settings.file_storage_oss_access_key_id == "ak"
    assert settings.file_storage_oss_access_key_secret == "sk"
    assert settings.file_storage_oss_connect_timeout_seconds == 7
    assert settings.datasource_default == "static_local"
    assert settings.datasource_connections["static_local"]["provider"] == "static"


def test_periodic_dependency_health_uses_dependency_registry(monkeypatch) -> None:
    class Registry:
        def check_all(self) -> list[DependencyHealthResult]:
            return [
                DependencyHealthResult(
                    name="database",
                    provider="mysql",
                    status="healthy",
                    latency_ms=1.0,
                )
            ]

    monkeypatch.setattr(
        dependency_health_task,
        "build_dependency_health_registry",
        lambda: Registry(),
    )

    results = asyncio.run(dependency_health_task.run_dependency_health_check_once())

    assert [item.name for item in results] == ["database"]


def test_dependency_health_registry_passes_check_timeout() -> None:
    class TimeoutAwareChecker:
        provider_name = "fake"

        def __init__(self) -> None:
            self.timeout_seconds: float | None = None

        def health_check(self, timeout_seconds: float | None = None) -> DependencyHealthResult:
            self.timeout_seconds = timeout_seconds
            return DependencyHealthResult(
                name="fake",
                provider=self.provider_name,
                status="healthy",
                latency_ms=1.0,
            )

    checker = TimeoutAwareChecker()
    registry = DependencyHealthRegistry(timeout_seconds=2.5)
    registry.add("fake", checker)

    results = registry.check_all()

    assert results[0].healthy is True
    assert checker.timeout_seconds == 2.5


def test_dependency_registry_skips_local_mock_providers(monkeypatch) -> None:
    class LocalConfig:
        adapter_type = "config"
        provider_name = "local"

        def health_check(self) -> object:
            raise AssertionError("local config should not be checked")

    class StaticDatasource:
        adapter_type = "datasource"
        provider_name = "static"

    class MockAuth:
        adapter_type = "auth"
        provider_name = "mock"

    class MysqlDatabase(ExternalDependencyProvider):
        adapter_type = "database"
        provider_name = "mysql"

        def health_check(self) -> DependencyHealthResult:
            return DependencyHealthResult(
                name=self.adapter_type,
                provider=self.provider_name,
                status="healthy",
                latency_ms=1.0,
            )

    monkeypatch.setattr(
        dependency_health,
        "iter_active_adapter_providers",
        lambda: [MysqlDatabase(), LocalConfig(), StaticDatasource(), MockAuth()],
    )

    registry = dependency_health.build_dependency_health_registry()

    assert [item[0] for item in registry._items] == ["database"]


def test_dependency_health_summary_lists_failed_dependencies() -> None:
    summary = dependency_health.summarize_dependency_health_results(
        [
            DependencyHealthResult(
                name="mysql",
                provider="mysql",
                status="healthy",
                latency_ms=1.0,
            ),
            DependencyHealthResult(
                name="auth",
                provider="unified",
                status="unhealthy",
                latency_ms=2.0,
            ),
        ]
    )

    assert summary == {
        "total_dependencies": 2,
        "successful_dependencies": 1,
        "failed_dependencies": ["auth(unified)"],
        "failed_dependency_count": 1,
    }


def test_periodic_success_log_uses_minimum_interval(monkeypatch) -> None:
    result = DependencyHealthResult(
        name="mysql",
        provider="mysql",
        status="healthy",
        latency_ms=1.0,
    )
    dependency_health_task._LOG_STATES.clear()
    monkeypatch.setattr(
        dependency_health_task.settings,
        "dependency_health_success_log_interval_seconds",
        100,
    )

    monkeypatch.setattr(dependency_health_task.time, "monotonic", lambda: 10.0)
    dependency_health_task.log_periodic_dependency_health_results([result])
    state = dependency_health_task._LOG_STATES["mysql:mysql"]
    assert state.last_success_at == 10.0

    monkeypatch.setattr(dependency_health_task.time, "monotonic", lambda: 50.0)
    dependency_health_task.log_periodic_dependency_health_results([result])
    assert state.last_success_at == 10.0

    monkeypatch.setattr(dependency_health_task.time, "monotonic", lambda: 120.0)
    dependency_health_task.log_periodic_dependency_health_results([result])
    assert state.last_success_at == 120.0
