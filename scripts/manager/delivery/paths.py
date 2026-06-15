from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)
