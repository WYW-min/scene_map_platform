from __future__ import annotations

from manager.common.constants import LogScope
import manager.run.log_view as log_view


class LogsWorkflow:
    def run(
        self,
        scope: str = LogScope.SERVER.value,
        *,
        target: str = "view",
        lines: int = 200,
        follow: bool = True,
    ) -> None:
        log_view.run_logs(scope, target=target, lines=lines, follow=follow)
