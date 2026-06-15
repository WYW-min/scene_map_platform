from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from manager import config
from manager.common import info
from manager.common.constants import DeliveryKind
from manager.delivery import alembic as ddl_alembic
from manager.delivery import sql as ddl_sql
from manager.delivery.base import DeliveryRequest, DeliveryResult
from manager.delivery.manifest import write_manifest
from manager.delivery.paths import ROOT, display_path

EXPORT_ROOT = ROOT / "exports" / "db" / "ddl"
CONFIG_MODE = config.CONFIG_MODE


@dataclass(frozen=True)
class DdlExportResult:
    path: Path
    manifest_path: Path
    mode: str
    revision_spec: str
    resolved_to_revision: str


def export_db_ddl(
    mode: str = "init",
    revisions: list[str] | None = None,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> DdlExportResult:
    from manager.delivery.registry import resolve_delivery_exporter

    mode = (mode or "init").strip().lower()
    revisions = revisions or []
    resolved_config_path = config.resolve_config_path(config_path)
    exporter = resolve_delivery_exporter(DeliveryKind.DB_DDL.value)
    result = exporter.export(
        DeliveryRequest(
            env=env_name(resolved_config_path),
            output_root=output_dir_for(resolved_config_path, output_dir),
            source_paths=[resolved_config_path],
            metadata={"mode": mode, "revisions": revisions},
        )
    )
    output_path = single_payload_path(result)
    return DdlExportResult(
        path=output_path,
        manifest_path=result.manifest_path,
        mode=str(result.metadata["mode"]),
        revision_spec=str(result.metadata["revision_spec"]),
        resolved_to_revision=str(result.metadata["resolved_to_revision"]),
    )


def export_db_ddl_core(
    mode: str = "init",
    revisions: list[str] | None = None,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> DdlExportResult:
    mode = (mode or "init").strip().lower()
    revisions = revisions or []
    if mode == "init":
        return export_init_ddl(revisions, config_path=config_path, output_dir=output_dir)
    if mode == "upgrade":
        return export_upgrade_ddl(revisions, config_path=config_path, output_dir=output_dir)
    raise SystemExit(f"Unknown db-ddl mode: {mode}. Available: init, upgrade")


def export_init_ddl(
    revisions: list[str],
    *,
    config_path: str | Path | None,
    output_dir: str | Path | None,
) -> DdlExportResult:
    if len(revisions) > 1:
        raise SystemExit("Usage: db-ddl init [to_revision=head]")
    to_revision = revisions[0] if revisions else "head"
    resolved_to_revision = ddl_alembic.resolve_revision_label(to_revision)
    filename = f"init_schema_{ddl_sql.safe_filename_part(resolved_to_revision)}.sql"
    return write_alembic_sql(
        mode="init",
        revision_spec=to_revision,
        resolved_to_revision=resolved_to_revision,
        output_dir=output_dir_for(config_path, output_dir),
        filename=filename,
        config_path=config_path,
    )


def export_upgrade_ddl(
    revisions: list[str],
    *,
    config_path: str | Path | None,
    output_dir: str | Path | None,
) -> DdlExportResult:
    if not revisions or len(revisions) > 2:
        raise SystemExit("Usage: db-ddl upgrade <from_revision> [to_revision=head]")
    from_revision = revisions[0]
    to_revision = revisions[1] if len(revisions) == 2 else "head"
    resolved_to_revision = ddl_alembic.resolve_revision_label(to_revision)
    filename = (
        f"upgrade_{ddl_sql.safe_filename_part(from_revision)}"
        f"_to_{ddl_sql.safe_filename_part(resolved_to_revision)}.sql"
    )
    return write_alembic_sql(
        mode="upgrade",
        revision_spec=f"{from_revision}:{to_revision}",
        resolved_to_revision=resolved_to_revision,
        output_dir=output_dir_for(config_path, output_dir),
        filename=filename,
        config_path=config_path,
    )


def write_alembic_sql(
    *,
    mode: str,
    revision_spec: str,
    resolved_to_revision: str,
    output_dir: Path,
    filename: str,
    config_path: str | Path | None,
) -> DdlExportResult:
    resolved_config_path = config.resolve_config_path(config_path)
    env = config.merged_env(
        CONFIG_MODE,
        config_path=resolved_config_path,
        update_runtime=False,
    )
    sql = ddl_alembic.run_alembic_sql(revision_spec, env)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename
    output_path.write_text(
        ddl_sql.sql_header(
            mode=mode,
            revision_spec=revision_spec,
            resolved_to_revision=resolved_to_revision,
            config_path=resolved_config_path,
        )
        + sql.rstrip()
        + "\n",
        encoding="utf-8",
    )
    request = DeliveryRequest(
        env=env_name(resolved_config_path),
        output_root=output_dir,
        source_paths=[resolved_config_path],
        metadata={
            "mode": mode,
            "revision_spec": revision_spec,
            "resolved_to_revision": resolved_to_revision,
        },
    )
    delivery = write_manifest(
        output_dir=output_dir,
        request=request,
        kind=DeliveryKind.DB_DDL.value,
        paths=[output_path],
        contains_secrets=False,
    )
    info(f"db-ddl generated {display_path(output_path)}")
    info(f"db-ddl manifest {display_path(delivery.manifest_path)}")
    return DdlExportResult(
        path=output_path,
        manifest_path=delivery.manifest_path,
        mode=mode,
        revision_spec=revision_spec,
        resolved_to_revision=resolved_to_revision,
    )


def output_dir_for(config_path: str | Path | None, output_dir: str | Path | None) -> Path:
    if output_dir is not None:
        path = Path(output_dir)
        if not path.is_absolute():
            path = ROOT / path
        return path.resolve()
    env = env_name(config.resolve_config_path(config_path))
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return EXPORT_ROOT / env / run_id


def single_payload_path(result: DeliveryResult) -> Path:
    for path in result.paths:
        if path != result.manifest_path:
            return path
    raise RuntimeError(f"Delivery result missing payload path: {result.kind}")


def env_name(config_path: Path) -> str:
    return config_path.stem or CONFIG_MODE
