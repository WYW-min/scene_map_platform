from __future__ import annotations

import asyncio
import os
import re
import socket
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.logging import logger
from app.db import SessionLocal
from app.domains.enums import RuntimeHealthStatus, RuntimeInstanceStatus
from app.models.logs import SysLogRuntimeInstance


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def _stale_after_seconds() -> int:
    stale_after = int(settings.runtime_instance_stale_after_seconds)
    if stale_after > 0:
        return stale_after
    interval = max(int(settings.runtime_instance_heartbeat_interval_seconds), 1)
    return interval * 3


def _container_id() -> str:
    candidates: list[str] = []
    for path in ("/proc/self/cgroup", "/proc/1/cpuset"):
        try:
            candidates.extend(Path(path).read_text(encoding="utf-8").splitlines())
        except OSError:
            continue
    for line in candidates:
        for part in re.split(r"[/:\s]+", line):
            value = part.strip()
            if re.fullmatch(r"[0-9a-f]{12,128}", value):
                return value[:128]
    return ""


@dataclass
class RuntimeInstanceHandle:
    recorder: RuntimeInstanceRecorder
    task: asyncio.Task | None


class RuntimeInstanceRecorder:
    def __init__(self) -> None:
        self.env = settings.runtime_instance_env
        self.run_id = _new_run_id()
        self.service_name = (settings.scene_map_process_name or "backend").strip()[:64]
        self.service_role = "api"
        self.instance_id: int | None = None

    def mark_started(self) -> None:
        now = _utc_now()
        expires_at = now + timedelta(seconds=_stale_after_seconds())
        with SessionLocal() as db:
            instance = db.scalar(
                select(SysLogRuntimeInstance).where(
                    SysLogRuntimeInstance.env == self.env,
                    SysLogRuntimeInstance.service_name == self.service_name,
                    SysLogRuntimeInstance.run_id == self.run_id,
                )
            )
            if instance is None:
                instance = SysLogRuntimeInstance(
                    env=self.env,
                    run_id=self.run_id,
                    service_name=self.service_name,
                    service_role=self.service_role,
                    started_at=now,
                    created_at=now,
                )
                db.add(instance)
            instance.service_role = self.service_role
            instance.host_name = socket.gethostname()[:128]
            instance.process_id = os.getpid()
            instance.container_id = _container_id()
            instance.status = RuntimeInstanceStatus.RUNNING.value
            instance.stopped_at = None
            instance.last_heartbeat_at = now
            instance.heartbeat_expires_at = expires_at
            instance.last_health_status = RuntimeHealthStatus.HEALTHY.value
            instance.last_error_message = ""
            instance.updated_at = now
            db.commit()
            self.instance_id = instance.id

    def mark_heartbeat(self) -> None:
        now = _utc_now()
        expires_at = now + timedelta(seconds=_stale_after_seconds())
        with SessionLocal() as db:
            instance = self._load_instance(db)
            if instance is None:
                return
            instance.status = RuntimeInstanceStatus.RUNNING.value
            instance.last_heartbeat_at = now
            instance.heartbeat_expires_at = expires_at
            instance.last_health_status = RuntimeHealthStatus.HEALTHY.value
            instance.last_error_message = ""
            instance.updated_at = now
            db.commit()

    def mark_stopped(self) -> None:
        now = _utc_now()
        with SessionLocal() as db:
            instance = self._load_instance(db)
            if instance is None:
                return
            instance.status = RuntimeInstanceStatus.STOPPED.value
            instance.stopped_at = now
            instance.last_heartbeat_at = now
            instance.heartbeat_expires_at = now
            instance.last_health_status = RuntimeHealthStatus.STOPPED.value
            instance.updated_at = now
            db.commit()

    def _load_instance(self, db) -> SysLogRuntimeInstance | None:
        if self.instance_id is not None:
            instance = db.get(SysLogRuntimeInstance, self.instance_id)
            if instance is not None:
                return instance
        instance = db.scalar(
            select(SysLogRuntimeInstance).where(
                SysLogRuntimeInstance.env == self.env,
                SysLogRuntimeInstance.service_name == self.service_name,
                SysLogRuntimeInstance.run_id == self.run_id,
            )
        )
        if instance is not None:
            self.instance_id = instance.id
        return instance


async def start_runtime_instance_task() -> RuntimeInstanceHandle | None:
    if not settings.runtime_instance_record_enabled:
        logger.bind(component="runtime_instance").info("runtime instance logging disabled")
        return None
    recorder = RuntimeInstanceRecorder()
    try:
        await asyncio.to_thread(recorder.mark_started)
    except SQLAlchemyError as exc:
        logger.bind(
            component="runtime_instance",
            run_id=recorder.run_id,
            error_type=type(exc).__name__,
        ).warning("runtime instance start record failed")
        return None
    task = asyncio.create_task(_heartbeat_loop(recorder), name="runtime-instance-heartbeat")
    logger.bind(
        component="runtime_instance",
        env=recorder.env,
        service_name=recorder.service_name,
        run_id=recorder.run_id,
        interval_seconds=settings.runtime_instance_heartbeat_interval_seconds,
        stale_after_seconds=_stale_after_seconds(),
    ).info("runtime instance logging started")
    return RuntimeInstanceHandle(recorder=recorder, task=task)


async def stop_runtime_instance_task(handle: RuntimeInstanceHandle | None) -> None:
    if handle is None:
        return
    if handle.task is not None:
        handle.task.cancel()
        with suppress(asyncio.CancelledError):
            await handle.task
    try:
        await asyncio.to_thread(handle.recorder.mark_stopped)
    except SQLAlchemyError as exc:
        logger.bind(
            component="runtime_instance",
            run_id=handle.recorder.run_id,
            error_type=type(exc).__name__,
        ).warning("runtime instance stop record failed")


async def _heartbeat_loop(recorder: RuntimeInstanceRecorder) -> None:
    interval = max(int(settings.runtime_instance_heartbeat_interval_seconds), 1)
    while True:
        await asyncio.sleep(interval)
        try:
            await asyncio.to_thread(recorder.mark_heartbeat)
        except SQLAlchemyError as exc:
            logger.bind(
                component="runtime_instance",
                run_id=recorder.run_id,
                error_type=type(exc).__name__,
            ).warning("runtime instance heartbeat failed")
