from __future__ import annotations

from pathlib import Path

TestStep = tuple[list[str], Path, dict[str, str] | None]
