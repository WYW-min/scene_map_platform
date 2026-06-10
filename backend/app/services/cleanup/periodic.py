from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import logger


SleepFunc = Callable[[int], Awaitable[None]]
ToThreadFunc = Callable[[Callable[[], Any]], Awaitable[Any]]


@dataclass(frozen=True)
class PeriodicCleanupTaskConfig:
    enabled: bool
    interval_seconds: int
    component: str
    task_name: str
    disabled_message: str
    scheduled_message: str
    stopped_message: str
    scheduled_log_extra: dict[str, Any] = field(default_factory=dict)


async def start_periodic_cleanup_task(
    *,
    config: PeriodicCleanupTaskConfig,
    loop_factory: Callable[[], Awaitable[None]],
) -> asyncio.Task | None:
    if not config.enabled:
        logger.bind(component=config.component).info(config.disabled_message)
        return None
    task = asyncio.create_task(loop_factory(), name=config.task_name)
    logger.bind(
        component=config.component,
        interval_seconds=config.interval_seconds,
        **config.scheduled_log_extra,
    ).info(config.scheduled_message)
    return task


async def stop_periodic_cleanup_task(
    task: asyncio.Task | None,
    *,
    component: str,
    stopped_message: str,
) -> None:
    if task is None:
        return
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    logger.bind(component=component).info(stopped_message)


async def run_periodic_cleanup_loop(
    *,
    interval_seconds_provider: Callable[[], int],
    cleanup_func: Callable[[], Any],
    component: str,
    failure_message: str,
    sleep_func: SleepFunc = asyncio.sleep,
    to_thread_func: ToThreadFunc = asyncio.to_thread,
) -> None:
    while True:
        await sleep_func(interval_seconds_provider())
        try:
            await to_thread_func(cleanup_func)
        except Exception as exc:
            logger.bind(
                component=component,
                exception_type=type(exc).__name__,
            ).exception(failure_message)


__all__ = [
    "PeriodicCleanupTaskConfig",
    "SleepFunc",
    "ToThreadFunc",
    "run_periodic_cleanup_loop",
    "start_periodic_cleanup_task",
    "stop_periodic_cleanup_task",
]
