from __future__ import annotations

import time

from sqlalchemy import create_engine, text

from app.adapters.database.base import DatabaseProvider
from app.adapters.interfaces import ExternalDependencyProvider
from app.core.config import settings
from app.core.health.result import DependencyHealthResult


class MysqlDatabaseProvider(DatabaseProvider, ExternalDependencyProvider):
    provider_name = "mysql"

    def sqlalchemy_url(self) -> str:
        return settings.mysql_url

    def health_check(self, timeout_seconds: float | None = None) -> DependencyHealthResult:
        start = time.perf_counter()
        engine_kwargs = self.engine_kwargs()
        if timeout_seconds is not None:
            connect_args = dict(engine_kwargs.get("connect_args") or {})
            connect_args["connect_timeout"] = int(timeout_seconds)
            engine_kwargs["connect_args"] = connect_args
        engine = create_engine(self.sqlalchemy_url(), **engine_kwargs)
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as exc:
            return DependencyHealthResult(
                name=self.adapter_type,
                provider=self.provider_name,
                status="unhealthy",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                message="MySQL 连接检查失败。",
                details={"error_type": type(exc).__name__},
            )
        finally:
            engine.dispose()
        return DependencyHealthResult(
            name=self.adapter_type,
            provider=self.provider_name,
            status="healthy",
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            message="MySQL 连接检查通过。",
        )
