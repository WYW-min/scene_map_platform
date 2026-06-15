from __future__ import annotations

from pathlib import Path

from manager.common.constants import LogScope
from manager.run.flow.logs import LogsWorkflow
from manager.run.flow.restart import RestartWorkflow
from manager.run.flow.start import StartWorkflow
from manager.run.flow.status import StatusWorkflow
from manager.run.flow.stop import StopWorkflow


def start(
    kind: str | None = None,
    *,
    generate: bool = True,
    config_path: str | Path | None = None,
) -> None:
    StartWorkflow().run(kind, generate=generate, config_path=config_path)


def stop(*, fallback_config_path: str | Path | None = None) -> None:
    StopWorkflow().run(fallback_config_path=fallback_config_path)


def status() -> None:
    StatusWorkflow().run()


def logs(
    scope: str = LogScope.SERVER.value,
    *,
    target: str = "view",
    lines: int = 200,
    follow: bool = True,
) -> None:
    LogsWorkflow().run(scope, target=target, lines=lines, follow=follow)


def restart(
    *,
    generate: bool = True,
    config_path: str | Path | None = None,
) -> None:
    RestartWorkflow().run(generate=generate, config_path=config_path)
