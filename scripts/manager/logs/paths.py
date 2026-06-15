from __future__ import annotations

from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG_ROOT = ROOT / "logs"


def new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def scope_dir(scope: str) -> Path:
    return LOG_ROOT / scope


def current_view_path(scope: str) -> Path:
    return scope_dir(scope) / "view.log"


def run_dir(scope: str, run_id: str) -> Path:
    return scope_dir(scope) / run_id


def run_view_path(scope: str, run_id: str) -> Path:
    return run_dir(scope, run_id) / "view.log"


def run_target_path(scope: str, run_id: str, target: str) -> Path:
    return run_dir(scope, run_id) / f"{target}.log"


def latest_run_dir(scope: str) -> Path | None:
    root = scope_dir(scope)
    if not root.exists():
        return None
    candidates = [item for item in root.iterdir() if item.is_dir()]
    if not candidates:
        return None
    return sorted(candidates, key=lambda item: item.name)[-1]

