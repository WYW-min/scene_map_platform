from __future__ import annotations

from collections.abc import Callable
from threading import Lock, Thread
from typing import Any


RUNNING_JOBS: set[str] = set()
RUNNING_JOBS_LOCK = Lock()


def is_worker_running(job_code: str) -> bool:
    with RUNNING_JOBS_LOCK:
        return job_code in RUNNING_JOBS


def spawn_once(
    job_code: str, *, target: Callable[..., None], args: tuple[Any, ...], name: str
) -> None:
    with RUNNING_JOBS_LOCK:
        if job_code in RUNNING_JOBS:
            return
        RUNNING_JOBS.add(job_code)
    worker = Thread(
        target=target,
        args=args,
        daemon=True,
        name=name,
    )
    worker.start()


def discard_running_job(job_code: str) -> None:
    with RUNNING_JOBS_LOCK:
        RUNNING_JOBS.discard(job_code)
