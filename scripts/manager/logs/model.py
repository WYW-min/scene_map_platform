from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from manager.common.constants import LogScope


@dataclass(frozen=True)
class LogRef:
    scope: LogScope
    target: str
    path: Path
    view: bool = False
