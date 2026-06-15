from __future__ import annotations

from pathlib import Path

from manager.common.constants import LogScope
from manager.logs.writer import write_view


class ServerViewLogger:
    scope = LogScope.SERVER.value

    def write(self, lines: list[str], *, run_id: str | None = None) -> Path:
        return write_view(self.scope, run_id, [f"[scene-map] {line}" for line in lines])
