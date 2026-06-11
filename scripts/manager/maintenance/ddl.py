from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .. import config
from ..command import info

ROOT = Path(__file__).resolve().parents[3]
DDL_DIR = ROOT / "db" / "ddl"
CONFIG_MODE = config.CONFIG_MODE


@dataclass(frozen=True)
class DdlExportResult:
    path: Path
    mode: str
    revision_spec: str
    resolved_to_revision: str


def export_db_ddl(
    mode: str = "init",
    revisions: list[str] | None = None,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> DdlExportResult:
    mode = (mode or "init").strip().lower()
    revisions = revisions or []
    if mode == "init":
        return _export_init_ddl(revisions, config_path=config_path, output_dir=output_dir)
    if mode == "upgrade":
        return _export_upgrade_ddl(revisions, config_path=config_path, output_dir=output_dir)
    raise SystemExit(f"Unknown db-ddl mode: {mode}. Available: init, upgrade")


def _export_init_ddl(
    revisions: list[str],
    *,
    config_path: str | Path | None,
    output_dir: str | Path | None,
) -> DdlExportResult:
    if len(revisions) > 1:
        raise SystemExit("Usage: db-ddl init [to_revision=head]")
    to_revision = revisions[0] if revisions else "head"
    resolved_to_revision = _resolve_revision_label(to_revision)
    filename = f"init_schema_{_safe_filename_part(resolved_to_revision)}.sql"
    revision_spec = to_revision
    return _write_alembic_sql(
        mode="init",
        revision_spec=revision_spec,
        resolved_to_revision=resolved_to_revision,
        output_path=_output_dir(output_dir) / filename,
        config_path=config_path,
    )


def _export_upgrade_ddl(
    revisions: list[str],
    *,
    config_path: str | Path | None,
    output_dir: str | Path | None,
) -> DdlExportResult:
    if not revisions or len(revisions) > 2:
        raise SystemExit("Usage: db-ddl upgrade <from_revision> [to_revision=head]")
    from_revision = revisions[0]
    to_revision = revisions[1] if len(revisions) == 2 else "head"
    resolved_to_revision = _resolve_revision_label(to_revision)
    filename = (
        f"upgrade_{_safe_filename_part(from_revision)}"
        f"_to_{_safe_filename_part(resolved_to_revision)}.sql"
    )
    revision_spec = f"{from_revision}:{to_revision}"
    return _write_alembic_sql(
        mode="upgrade",
        revision_spec=revision_spec,
        resolved_to_revision=resolved_to_revision,
        output_path=_output_dir(output_dir) / filename,
        config_path=config_path,
    )


def _write_alembic_sql(
    *,
    mode: str,
    revision_spec: str,
    resolved_to_revision: str,
    output_path: Path,
    config_path: str | Path | None,
) -> DdlExportResult:
    resolved_config_path = config.resolve_config_path(config_path)
    env = config.merged_env(
        CONFIG_MODE,
        config_path=resolved_config_path,
        update_runtime=False,
    )
    sql = _run_alembic_sql(revision_spec, env)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        _sql_header(
            mode=mode,
            revision_spec=revision_spec,
            resolved_to_revision=resolved_to_revision,
            config_path=resolved_config_path,
        )
        + sql.rstrip()
        + "\n",
        encoding="utf-8",
    )
    info(f"db-ddl generated {_display_path(output_path)}")
    return DdlExportResult(
        path=output_path,
        mode=mode,
        revision_spec=revision_spec,
        resolved_to_revision=resolved_to_revision,
    )


def _run_alembic_sql(revision_spec: str, env: dict[str, str]) -> str:
    cmd = ["uv", "run", "alembic", "upgrade", revision_spec, "--sql"]
    info(f"running alembic offline sql: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        cwd=ROOT / "backend",
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, end="", flush=True)
        if result.stdout:
            print(result.stdout, end="", flush=True)
        raise SystemExit(result.returncode)
    if result.stderr.strip():
        for line in result.stderr.strip().splitlines():
            info(line)
    return result.stdout


def _resolve_revision_label(revision: str) -> str:
    value = (revision or "head").strip()
    if value == "head":
        return _current_head_revision()
    return value


def _current_head_revision() -> str:
    result = subprocess.run(
        ["uv", "run", "alembic", "heads"],
        cwd=ROOT / "backend",
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, end="", flush=True)
        raise SystemExit(result.returncode)
    heads = [line.split()[0] for line in result.stdout.splitlines() if line.strip()]
    if len(heads) != 1:
        raise SystemExit(f"Expected exactly one alembic head, got: {heads}")
    return heads[0]


def _output_dir(output_dir: str | Path | None) -> Path:
    if output_dir is None:
        return DDL_DIR
    path = Path(output_dir)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def _safe_filename_part(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z_.-]+", "_", value).strip("_") or "unknown"


def _sql_header(
    *,
    mode: str,
    revision_spec: str,
    resolved_to_revision: str,
    config_path: Path,
) -> str:
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        "\n".join(
            [
                "-- Scene Map Platform DMS SQL",
                f"-- Generated at: {generated_at}",
                f"-- Mode: {mode}",
                f"-- Alembic revision spec: {revision_spec}",
                f"-- Resolved target revision: {resolved_to_revision}",
                f"-- Config source: {_display_path(config_path)}",
                "-- Execute this SQL in DMS against the selected target schema.",
                "",
                "SET NAMES utf8mb4;",
                "",
            ]
        )
        + "\n"
    )


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)
