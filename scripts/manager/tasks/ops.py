from __future__ import annotations

import os
import shutil
from pathlib import Path

from manager import config
from manager.common import check_url, info, run
from manager.run import stop

ROOT = Path(__file__).resolve().parents[3]
GENERATED_DIR = ROOT / ".generated"
LOG_DIR = ROOT / "logs"
CONFIG_MODE = config.CONFIG_MODE

CLEAR_PATHS = (
    GENERATED_DIR,
    ROOT / "backend" / ".generated",
    ROOT / "frontend" / ".generated",
    ROOT / "docker" / ".generated",
    LOG_DIR,
    ROOT / "playwright-report",
    ROOT / "test-results",
    ROOT / "frontend" / "test-results",
    ROOT / "frontend" / "dist",
    ROOT / "frontend" / ".vite",
    ROOT / ".pytest_cache",
    ROOT / ".mypy_cache",
    ROOT / ".ruff_cache",
    ROOT / "backend" / ".pytest_cache",
    ROOT / "backend" / ".mypy_cache",
    ROOT / "backend" / ".ruff_cache",
    ROOT / "frontend" / ".pytest_cache",
    ROOT / "frontend" / ".mypy_cache",
    ROOT / "frontend" / ".ruff_cache",
)

SKIP_CLEAR_DIRS = {
    ROOT / ".git",
    ROOT / ".venv",
    ROOT / "backend" / ".venv",
    ROOT / "frontend" / "node_modules",
}


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


def _should_skip_clear_path(path: Path) -> bool:
    resolved = path.resolve()
    return any(
        resolved == item.resolve() or _is_relative_to(resolved, item) for item in SKIP_CLEAR_DIRS
    )


def _remove_path(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    if _should_skip_clear_path(path):
        info(f"clear skipped protected path: {path.relative_to(ROOT)}")
        return
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()
    info(f"clear removed: {path.relative_to(ROOT)}")


def _remove_python_caches() -> None:
    for dirpath, dirnames, filenames in os.walk(ROOT):
        current = Path(dirpath)
        if _should_skip_clear_path(current):
            dirnames[:] = []
            continue
        for dirname in list(dirnames):
            path = current / dirname
            if _should_skip_clear_path(path):
                dirnames.remove(dirname)
                continue
            if dirname == "__pycache__":
                _remove_path(path)
                dirnames.remove(dirname)
        for filename in filenames:
            if filename.endswith((".pyc", ".pyo")):
                _remove_path(current / filename)
    for path in sorted((ROOT / "frontend").glob("*.tsbuildinfo")):
        _remove_path(path)


def install(target: str) -> None:
    if target in ("all", "backend"):
        run(["uv", "sync"], cwd=ROOT / "backend")
    if target in ("all", "frontend"):
        run(["npm", "install"], cwd=ROOT / "frontend")
    if target not in ("all", "backend", "frontend"):
        raise SystemExit(f"Unknown install target: {target}")


def fmt(target: str = "all") -> None:
    target = target.strip() or "all"
    if target not in {"all", "backend", "manager"}:
        raise SystemExit(f"Unknown fmt target: {target}. Available: all/backend/manager")
    if target in {"all", "backend"}:
        _run_ruff_format(ROOT / "backend", ".")
    if target in {"all", "manager"}:
        _run_ruff_format(ROOT, "scripts")
    info(f"fmt completed: target={target}")


def _run_ruff_format(cwd: Path, path: str) -> None:
    run(["uv", "run", "ruff", "check", path, "--fix"], cwd=cwd)
    run(["uv", "run", "ruff", "format", path], cwd=cwd)
    run(["uv", "run", "ruff", "check", path], cwd=cwd)


def clear() -> None:
    info("clear stopping current local run before removing generated files")
    stop()
    for path in CLEAR_PATHS:
        _remove_path(path)
    _remove_python_caches()
    info("clear completed")


def health() -> None:
    cfg = config.load_config(CONFIG_MODE)
    url = f"{config.public_base_url(cfg)}/api/health"
    ok = check_url(url)
    info(f"{url} -> {'ok' if ok else 'unreachable'}")
