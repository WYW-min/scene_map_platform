from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from app.core import dependency_health as dependency_health_task
from app.core.config import Settings, _settings_input_from_provider_config
from app.core.health import DependencyHealthRegistry, DependencyHealthResult
from app.core.health import dependencies as dependency_health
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
            name="mysql",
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
    assert data["items"]["mysql"]["status"] == "healthy"
    assert data["items"]["config"]["provider"] == "local"
    assert data["items"]["datasource"]["provider"] == "clickhouse"
    assert data["items"]["auth"]["provider"] == "unified"


def test_settings_reads_dependency_health_section() -> None:
    values = _settings_input_from_provider_config(
        {
            "datasource": {"provider": "static"},
            "auth": {"provider": "mock"},
            "dependency_health": {
                "enabled": False,
                "interval_seconds": 11,
                "initial_delay_seconds": 2,
                "success_log_interval_seconds": 22,
                "failure_log_interval_seconds": 33,
            },
            "import_job_item_cleanup": {
                "enabled": False,
                "interval_seconds": 12,
                "retain_days": 3,
                "batch_job_limit": 4,
                "item_count_threshold": 500,
            },
        }
    )

    settings = Settings.model_validate(values)

    assert settings.dependency_health_check_enabled is False
    assert settings.dependency_health_check_interval_seconds == 11
    assert settings.dependency_health_check_initial_delay_seconds == 2
    assert settings.dependency_health_success_log_interval_seconds == 22
    assert settings.dependency_health_failure_log_interval_seconds == 33
    assert settings.import_job_item_cleanup_enabled is False
    assert settings.import_job_item_cleanup_interval_seconds == 12
    assert settings.import_job_item_cleanup_retain_days == 3
    assert settings.import_job_item_cleanup_batch_job_limit == 4
    assert settings.import_job_item_cleanup_item_count_threshold == 500


def test_periodic_dependency_health_uses_dependency_registry(monkeypatch) -> None:
    class Registry:
        def check_all(self) -> list[DependencyHealthResult]:
            return [
                DependencyHealthResult(
                    name="mysql",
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

    assert [item.name for item in results] == ["mysql"]


def test_dependency_registry_skips_local_mock_providers(monkeypatch) -> None:
    class LocalConfig:
        provider_name = "local"

        def health_check(self) -> object:
            raise AssertionError("local config should not be checked")

    class StaticDatasource:
        provider_name = "static"

    class MockAuth:
        provider_name = "mock"

    monkeypatch.setattr(dependency_health, "get_config_provider", lambda: LocalConfig())
    monkeypatch.setattr(dependency_health, "get_data_source_provider", lambda: StaticDatasource())
    monkeypatch.setattr(dependency_health, "get_auth_provider", lambda: MockAuth())

    registry = dependency_health.build_dependency_health_registry()

    assert [item[0] for item in registry._items] == ["mysql"]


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
