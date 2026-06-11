from __future__ import annotations

from app.adapters.interfaces import ExternalDependencyProvider
from app.adapters.registry import iter_active_adapter_providers
from app.core.config import settings
from app.core.health.registry import DependencyHealthRegistry
from app.core.health.result import DependencyHealthResult, summarize_dependency_health_results
from app.core.logging import logger


def build_dependency_health_registry() -> DependencyHealthRegistry:
    registry = DependencyHealthRegistry(
        timeout_seconds=settings.dependency_health_check_timeout_seconds
    )
    for provider in iter_active_adapter_providers():
        if isinstance(provider, ExternalDependencyProvider):
            name = provider.adapter_type
            connection_code = getattr(provider, "connection_code", "")
            if connection_code:
                name = f"{name}.{connection_code}"
            registry.add(name, provider)
    return registry


def run_startup_dependency_checks() -> list[DependencyHealthResult]:
    logger.bind(component="dependency_health").info("启动期外部依赖健康检查开始")
    results = build_dependency_health_registry().check_required()
    summary = summarize_dependency_health_results(results)
    for item in results:
        logger.bind(component="dependency_health", **item.to_log_extra()).info(
            "启动期外部依赖健康检查通过"
        )
    logger.bind(component="dependency_health", **summary).success("启动期外部依赖健康检查全部通过")
    return results


def log_runtime_dependency_health_results(results: list[DependencyHealthResult]) -> None:
    unhealthy = [item for item in results if not item.healthy]
    if unhealthy:
        logger.bind(
            component="dependency_health",
            **summarize_dependency_health_results(results),
        ).warning("运行期外部依赖健康检查发现异常依赖")
    for item in unhealthy:
        logger.bind(component="dependency_health", **item.to_log_extra()).warning(
            "运行期外部依赖健康检查未通过"
        )
