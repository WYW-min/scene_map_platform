from __future__ import annotations

import os
import shutil
from pathlib import Path

from .. import config
from ..command import info, run
from ..env_schema import check_env_contract
from ..http_utils import check_url
from ..runtime import stop
from .ddl import DDL_DIR, export_db_ddl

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


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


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


def _remove_generated_ddl_files() -> None:
    if not DDL_DIR.exists():
        return
    for path in sorted(DDL_DIR.glob("*.sql")):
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


def config_check(config_path: str | Path | None = None) -> None:
    resolved_config_path = config.resolve_config_path(config_path)
    cfg = config.load_config(CONFIG_MODE, config_path=resolved_config_path)
    env_paths = config.render_env(
        CONFIG_MODE,
        run_kind="local",
        config_path=resolved_config_path,
    )
    result = check_env_contract()
    info(f"config source {_display_path(resolved_config_path)}")
    for path in (env_paths.backend, env_paths.backend_config, env_paths.frontend, env_paths.docker):
        info(f"rendered {path.relative_to(ROOT)}")
    for path in result.rendered_paths:
        info(f"rendered {path.relative_to(ROOT)}")
    max_size = config.runtime_config(cfg).get("file_storage", {}).get("upload_max_size", "10M")
    info(
        f"warning: 文件上传最大大小配置为 {max_size}；请确认统一网关/Nginx/Ingress "
        "请求体大小限制不小于该值"
    )
    info(f"check-config passed ({result.checked_items} items)")


def clear() -> None:
    info("clear stopping current local run before removing generated files")
    stop()
    for path in CLEAR_PATHS:
        _remove_path(path)
    _remove_generated_ddl_files()
    _remove_python_caches()
    info("clear completed")


def health() -> None:
    cfg = config.load_config(CONFIG_MODE)
    url = f"{config.public_base_url(cfg)}/api/health"
    ok = check_url(url)
    info(f"{url} -> {'ok' if ok else 'unreachable'}")


def db_revision(message: str, config_path: str | Path | None = None) -> None:
    resolved_config_path = config.resolve_config_path(config_path)
    env = config.merged_env(CONFIG_MODE, config_path=resolved_config_path, update_runtime=False)
    info(f"Using {_display_path(resolved_config_path)} for alembic revision")
    run(
        ["uv", "run", "alembic", "revision", "--autogenerate", "-m", message],
        cwd=ROOT / "backend",
        env=env,
    )


def db_upgrade(config_path: str | Path | None = None) -> None:
    resolved_config_path = config.resolve_config_path(config_path)
    env = config.merged_env(CONFIG_MODE, config_path=resolved_config_path, update_runtime=False)
    info(f"Using {_display_path(resolved_config_path)} for alembic upgrade")
    run(["uv", "run", "alembic", "upgrade", "head"], cwd=ROOT / "backend", env=env)


def db_downgrade(revision: str, config_path: str | Path | None = None) -> None:
    resolved_config_path = config.resolve_config_path(config_path)
    env = config.merged_env(CONFIG_MODE, config_path=resolved_config_path, update_runtime=False)
    info(f"Using {_display_path(resolved_config_path)} for alembic downgrade")
    run(["uv", "run", "alembic", "downgrade", revision], cwd=ROOT / "backend", env=env)


def db_ddl(
    mode: str = "init",
    revisions: list[str] | None = None,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> None:
    result = export_db_ddl(
        mode=mode,
        revisions=revisions or [],
        config_path=config_path,
        output_dir=output_dir,
    )
    info(
        "db-ddl completed: "
        f"mode={result.mode}, revision={result.revision_spec}, "
        f"target={result.resolved_to_revision}"
    )
