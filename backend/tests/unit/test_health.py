from __future__ import annotations

from fastapi.testclient import TestClient

from app.adapters.auth.base import AuthHealthStatus
from app.adapters.datasource import DataSourceHealthStatus
from app.main import app
from app.routers import health


def test_health_check() -> None:
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "ok"


def test_dependency_health_check(monkeypatch) -> None:
    def fake_mysql_health() -> dict:
        return {
            "provider": "mysql",
            "status": "healthy",
            "latency_ms": 0.0,
            "message": "ok",
            "details": {},
        }

    async def fake_datasource_health() -> DataSourceHealthStatus:
        return DataSourceHealthStatus(provider="clickhouse", status="healthy", latency_ms=1.0)

    class FakeAuthProvider:
        provider_name = "unified"

        def health_check(self) -> AuthHealthStatus:
            return AuthHealthStatus(provider="unified", status="healthy", latency_ms=1.0)

    monkeypatch.setattr(health, "_mysql_health", fake_mysql_health)
    monkeypatch.setattr(
        "app.routers.health.run_datasource_health_check_once",
        fake_datasource_health,
    )
    monkeypatch.setattr("app.routers.health.get_auth_provider", lambda: FakeAuthProvider())

    client = TestClient(app)
    resp = client.get("/api/health/dependencies")

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["status"] == "healthy"
    assert data["items"]["mysql"]["status"] == "healthy"
    assert data["items"]["datasource"]["provider"] == "clickhouse"
    assert data["items"]["auth_center"]["provider"] == "unified"
