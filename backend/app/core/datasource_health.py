from __future__ import annotations

import asyncio
from contextlib import suppress

from app.adapters.datasource import DataSourceHealthStatus, get_data_source_provider
from app.core.config import settings
from app.core.logging import logger


async def start_datasource_health_task() -> asyncio.Task | None:
    if not settings.datasource_health_check_enabled:
        logger.bind(component="datasource_health").info("datasource health check disabled")
        return None
    task = asyncio.create_task(_health_check_loop(), name="datasource-health-check")
    logger.bind(
        component="datasource_health",
        interval_seconds=settings.datasource_health_check_interval_seconds,
        timeout_seconds=settings.datasource_health_check_timeout_seconds,
    ).info("datasource health check scheduled")
    return task


async def stop_datasource_health_task(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


async def _health_check_loop() -> None:
    await _sleep(settings.datasource_health_check_initial_delay_seconds)
    while True:
        result = await run_datasource_health_check_once()
        log_datasource_health_result(result)
        await _sleep(settings.datasource_health_check_interval_seconds)


async def run_datasource_health_check_once() -> DataSourceHealthStatus:
    try:
        provider = get_data_source_provider()
        return await asyncio.to_thread(
            provider.health_check,
            settings.datasource_health_check_timeout_seconds,
        )
    except Exception as exc:  # pragma: no cover - defensive guard for background task survival
        logger.bind(component="datasource_health", error_type=type(exc).__name__).exception(
            "datasource health check crashed"
        )
        return DataSourceHealthStatus(
            provider=settings.scene_map_datasource_provider,
            status="unhealthy",
            latency_ms=0.0,
            message="Datasource health check crashed.",
            details={"error_type": type(exc).__name__},
        )


def log_datasource_health_result(result: DataSourceHealthStatus) -> None:
    event = logger.bind(component="datasource_health", **result.to_log_extra())
    if result.healthy:
        event.info("datasource health check healthy")
    else:
        event.warning("datasource health check unhealthy")


async def _sleep(seconds: int | float) -> None:
    if seconds > 0:
        await asyncio.sleep(seconds)
