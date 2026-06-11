from __future__ import annotations

import time
from typing import Protocol

from app.core.health.result import DependencyHealthResult, summarize_dependency_health_results
from app.core.logging import logger


class DependencyHealthCheckable(Protocol):
    def health_check(self, timeout_seconds: float | None = None) -> DependencyHealthResult: ...


class DependencyHealthRegistry:
    def __init__(self, *, timeout_seconds: float | None = None) -> None:
        self._items: list[tuple[str, DependencyHealthCheckable, bool]] = []
        self._timeout_seconds = timeout_seconds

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
                raw_result = self._check_one(checker)
                result = DependencyHealthResult(
                    name=raw_result.name or name,
                    provider=raw_result.provider,
                    status=raw_result.status,
                    latency_ms=raw_result.latency_ms,
                    checked_at=raw_result.checked_at,
                    message=raw_result.message,
                    details=raw_result.details,
                    required=required,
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

    def _check_one(self, checker: DependencyHealthCheckable) -> DependencyHealthResult:
        if self._timeout_seconds is None:
            return checker.health_check()
        try:
            return checker.health_check(timeout_seconds=self._timeout_seconds)
        except TypeError as exc:
            if "timeout_seconds" not in str(exc):
                raise
            return checker.health_check()

    def check_required(self) -> list[DependencyHealthResult]:
        results = self.check_all()
        unhealthy = [item for item in results if item.required and not item.healthy]
        if unhealthy:
            summary = summarize_dependency_health_results(results)
            for item in results:
                log = logger.bind(component="dependency_health", **item.to_log_extra())
                if item.healthy:
                    log.info("启动期外部依赖健康检查通过")
                else:
                    log.error("启动期外部依赖健康检查未通过")
            names = ", ".join(f"{item.name}({item.provider})" for item in unhealthy)
            logger.bind(
                component="dependency_health",
                **summary,
            ).error("启动期外部依赖健康检查失败")
            raise RuntimeError(f"Required dependency health check failed: {names}")
        return results
