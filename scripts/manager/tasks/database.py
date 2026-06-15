from __future__ import annotations

from pathlib import Path

from manager import config
from manager.common import info, run
from manager.delivery.ddl import export_db_ddl

ROOT = Path(__file__).resolve().parents[3]
CONFIG_MODE = config.CONFIG_MODE


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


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
