from __future__ import annotations

from pathlib import Path

from manager.logs.paths import current_view_path, run_view_path


def write_view(scope: str, run_id: str | None, lines: list[str]) -> Path:
    text = "\n".join(lines).rstrip() + "\n"
    if run_id:
        scoped_path = run_view_path(scope, run_id)
        scoped_path.parent.mkdir(parents=True, exist_ok=True)
        scoped_path.write_text(text, encoding="utf-8")
    current_path = current_view_path(scope)
    current_path.parent.mkdir(parents=True, exist_ok=True)
    current_path.write_text(text, encoding="utf-8")
    return current_path
