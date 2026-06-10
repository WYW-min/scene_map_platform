from __future__ import annotations

import asyncio
import time
from contextlib import suppress
from dataclasses import dataclass

from app.core.config import settings
from app.core.health.dependencies import build_dependency_health_registry
from app.core.health.result import DependencyHealthResult
from app.core.logging import logger


@dataclass
class _DependencyHealthLogState:
    last_status: str | None = None
    last_success_at: float = 0.0
    last_warning_at: float = 0.0
    consecutive_failures: int = 0


_LOG_STATES: dict[str, _DependencyHealthLogState] = {}


async def start_dependency_health_task() -> asyncio.Task | None:
    if not settings.dependency_health_check_enabled:
        logger.bind(component="dependency_health").info("dependency health check disabled")
        return None
    task = asyncio.create_task(_health_check_loop(), name="dependency-health-check")
    logger.bind(
        component="dependency_health",
        interval_seconds=settings.dependency_health_check_interval_seconds,
        success_log_interval_seconds=settings.dependency_health_success_log_interval_seconds,
        failure_log_interval_seconds=settings.dependency_health_failure_log_interval_seconds,
    ).info("dependency health check scheduled")
    return task


async def stop_dependency_health_task(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    logger.bind(component="dependency_health").info("dependency health check stopped")


async def _health_check_loop() -> None:
    await _sleep(settings.dependency_health_check_initial_delay_seconds)
    while True:
        results = await run_dependency_health_check_once()
        log_periodic_dependency_health_results(results)
        await _sleep(settings.dependency_health_check_interval_seconds)


async def run_dependency_health_check_once() -> list[DependencyHealthResult]:
    return await asyncio.to_thread(build_dependency_health_registry().check_all)


def log_periodic_dependency_health_results(results: list[DependencyHealthResult]) -> None:
    now = time.monotonic()
    for result in results:
        key = f"{result.name}:{result.provider}"
        state = _LOG_STATES.setdefault(key, _DependencyHealthLogState())
        event = logger.bind(
            component="dependency_health",
            consecutive_failures=state.consecutive_failures,
            **result.to_log_extra(),
        )
        if result.healthy:
            if state.last_status == "unhealthy":
                event.success("dependency health check recovered")
                state.last_success_at = now
            elif state.last_status is None:
                event.info("dependency health check healthy")
                state.last_success_at = now
            elif (
                now - state.last_success_at
                >= settings.dependency_health_success_log_interval_seconds
            ):
                event.info("dependency health check healthy")
                state.last_success_at = now
            state.last_status = "healthy"
            state.consecutive_failures = 0
            state.last_warning_at = 0.0
            continue

        state.consecutive_failures += 1
        should_log = (
            state.last_status != "unhealthy"
            or now - state.last_warning_at >= settings.dependency_health_failure_log_interval_seconds
        )
        state.last_status = "unhealthy"
        if should_log:
            logger.bind(
                component="dependency_health",
                consecutive_failures=state.consecutive_failures,
                **result.to_log_extra(),
            ).warning("dependency health check unhealthy")
            state.last_warning_at = now


async def _sleep(seconds: int | float) -> None:
    if seconds > 0:
        await asyncio.sleep(seconds)
