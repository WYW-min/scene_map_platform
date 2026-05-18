from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from sqlalchemy import text

from app.adapters.auth import get_auth_provider
from app.adapters.config import get_config_provider
from app.adapters.datasource import get_data_source_provider
from app.core.logging import logger
from app.db import SessionLocal

EXTERNAL_CONFIG_PROVIDERS = {"nacos"}
EXTERNAL_DATASOURCE_PROVIDERS = {"clickhouse"}
EXTERNAL_AUTH_PROVIDERS = {"unified"}


@dataclass(frozen=True)
class DependencyHealthResult:
    name: str
    provider: str
    status: Literal["healthy", "unhealthy"]
    latency_ms: float
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    required: bool = True

    @property
    def healthy(self) -> bool:
        return self.status == "healthy"

    def to_public_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["checked_at"] = self.checked_at.isoformat()
        return data

    def to_log_extra(self) -> dict[str, Any]:
        return self.to_public_dict()


class DependencyHealthCheckable(Protocol):
    provider_name: str

    def health_check(self) -> object:
        ...


class MysqlHealthChecker:
    provider_name = "mysql"

    def health_check(self) -> DependencyHealthResult:
        start = time.perf_counter()
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception as exc:  # pragma: no cover - defensive dependency boundary
            return DependencyHealthResult(
                name="mysql",
                provider=self.provider_name,
                status="unhealthy",
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                message="MySQL ping failed.",
                details={"error_type": type(exc).__name__},
            )
        return DependencyHealthResult(
            name="mysql",
            provider=self.provider_name,
            status="healthy",
            latency_ms=round((time.perf_counter() - start) * 1000, 2),
            message="MySQL ping succeeded.",
        )


class DependencyHealthRegistry:
    def __init__(self) -> None:
        self._items: list[tuple[str, DependencyHealthCheckable, bool]] = []

    def add(
        self,
        name: str,
        checker: DependencyHealthCheckable,
        *,
        required: bool = True,
    ) -> None:
        self._items.append((name, checker, required))

    def check_all(self) -> list[DependencyHealthResult]:
        results: list[DependencyHealthResult] = []
        for name, checker, required in self._items:
            started_at = time.perf_counter()
            try:
                raw_result = checker.health_check()
                result = normalize_dependency_health_result(
                    name=name,
                    raw_result=raw_result,
                    required=required,
                    fallback_provider=getattr(checker, "provider_name", name),
                )
            except Exception as exc:  # pragma: no cover - defensive startup boundary
                result = DependencyHealthResult(
                    name=name,
                    provider=getattr(checker, "provider_name", name),
                    status="unhealthy",
                    latency_ms=round((time.perf_counter() - started_at) * 1000, 2),
                    message=f"{name} health check crashed.",
                    details={"error_type": type(exc).__name__},
                    required=required,
                )
            results.append(result)
        return results

    def check_required(self) -> list[DependencyHealthResult]:
        results = self.check_all()
        unhealthy = [item for item in results if item.required and not item.healthy]
        if unhealthy:
            summary = summarize_dependency_health_results(results)
            for item in results:
                log = logger.bind(component="dependency_health", **item.to_log_extra())
                if item.healthy:
                    log.info("dependency health check healthy")
                else:
                    log.error("dependency health check unhealthy")
            names = ", ".join(f"{item.name}({item.provider})" for item in unhealthy)
            logger.bind(
                component="dependency_health",
                **summary,
            ).error("startup dependency health checks failed")
            raise RuntimeError(f"Required dependency health check failed: {names}")
        return results


def normalize_dependency_health_result(
    *,
    name: str,
    raw_result: object,
    required: bool,
    fallback_provider: str,
) -> DependencyHealthResult:
    if isinstance(raw_result, DependencyHealthResult):
        return DependencyHealthResult(
            name=raw_result.name or name,
            provider=raw_result.provider or fallback_provider,
            status=raw_result.status,
            latency_ms=raw_result.latency_ms,
            checked_at=raw_result.checked_at,
            message=raw_result.message,
            details=raw_result.details,
            required=required,
        )

    provider = str(getattr(raw_result, "provider", fallback_provider))
    status = str(getattr(raw_result, "status", "unhealthy"))
    normalized_status: Literal["healthy", "unhealthy"] = (
        "healthy" if status == "healthy" else "unhealthy"
    )
    message = str(getattr(raw_result, "message", "") or "")
    details = getattr(raw_result, "details", None)
    if details is None:
        details = getattr(raw_result, "detail", None)
    if not isinstance(details, dict):
        details = {}
    checked_at = getattr(raw_result, "checked_at", None)
    if not isinstance(checked_at, datetime):
        checked_at = datetime.now(UTC)
    return DependencyHealthResult(
        name=name,
        provider=provider,
        status=normalized_status,
        latency_ms=float(getattr(raw_result, "latency_ms", 0.0) or 0.0),
        checked_at=checked_at,
        message=message,
        details=details,
        required=required,
    )


def _add_external_if_checkable(
    registry: DependencyHealthRegistry,
    *,
    name: str,
    checker: object,
    external_provider_names: set[str],
) -> None:
    provider_name = str(getattr(checker, "provider_name", "")).strip().lower()
    health_check = getattr(checker, "health_check", None)
    if provider_name in external_provider_names and callable(health_check):
        registry.add(name, checker)


def build_dependency_health_registry() -> DependencyHealthRegistry:
    registry = DependencyHealthRegistry()
    registry.add("mysql", MysqlHealthChecker())
    _add_external_if_checkable(
        registry,
        name="config",
        checker=get_config_provider(),
        external_provider_names=EXTERNAL_CONFIG_PROVIDERS,
    )
    _add_external_if_checkable(
        registry,
        name="datasource",
        checker=get_data_source_provider(),
        external_provider_names=EXTERNAL_DATASOURCE_PROVIDERS,
    )
    _add_external_if_checkable(
        registry,
        name="auth",
        checker=get_auth_provider(),
        external_provider_names=EXTERNAL_AUTH_PROVIDERS,
    )
    return registry


def summarize_dependency_health_results(results: list[DependencyHealthResult]) -> dict[str, Any]:
    failed = [item for item in results if not item.healthy]
    failed_dependencies = [f"{item.name}({item.provider})" for item in failed]
    return {
        "total_dependencies": len(results),
        "successful_dependencies": len(results) - len(failed),
        "failed_dependencies": failed_dependencies,
        "failed_dependency_count": len(failed),
    }


def run_startup_dependency_checks() -> list[DependencyHealthResult]:
    logger.bind(component="dependency_health").info("startup dependency health checks started")
    results = build_dependency_health_registry().check_required()
    summary = summarize_dependency_health_results(results)
    for item in results:
        logger.bind(component="dependency_health", **item.to_log_extra()).info(
            "dependency health check healthy"
        )
    logger.bind(component="dependency_health", **summary).success(
        "startup dependency health checks passed"
    )
    return results


def log_runtime_dependency_health_results(results: list[DependencyHealthResult]) -> None:
    unhealthy = [item for item in results if not item.healthy]
    if unhealthy:
        logger.bind(
            component="dependency_health",
            **summarize_dependency_health_results(results),
        ).warning("runtime dependency health checks found unhealthy dependencies")
    for item in unhealthy:
        logger.bind(component="dependency_health", **item.to_log_extra()).warning(
            "runtime dependency health check unhealthy"
        )
