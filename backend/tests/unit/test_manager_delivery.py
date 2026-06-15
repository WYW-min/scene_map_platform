from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.delivery import DeliveryExporter  # noqa: E402
from manager.delivery.registry import (  # noqa: E402
    DELIVERY_EXPORTER_REGISTRY,
    available_delivery_exporters,
    resolve_delivery_exporter,
)
import manager.delivery.alembic as ddl_alembic  # noqa: E402
import manager.delivery.ddl as ddl_delivery  # noqa: E402
from manager.delivery.impl import ddl as ddl_impl  # noqa: E402
from manager.delivery.impl.config import ConfigDeliveryExporter, export_nacos_config  # noqa: E402


def test_delivery_exporters_share_common_abstraction() -> None:
    assert isinstance(ConfigDeliveryExporter(), DeliveryExporter)
    assert isinstance(ddl_impl.DdlDeliveryExporter(), DeliveryExporter)


def test_delivery_exporter_registry_resolves_kinds_and_aliases() -> None:
    assert available_delivery_exporters() == ("db-ddl", "ddl", "nacos", "nacos-config")
    assert DELIVERY_EXPORTER_REGISTRY.resolve("nacos-config").__class__ is ConfigDeliveryExporter
    assert resolve_delivery_exporter("nacos").__class__ is ConfigDeliveryExporter
    assert resolve_delivery_exporter("db-ddl").__class__ is ddl_impl.DdlDeliveryExporter
    assert resolve_delivery_exporter("ddl").__class__ is ddl_impl.DdlDeliveryExporter


def test_config_delivery_exports_nacos_package(tmp_path: Path) -> None:
    result = export_nacos_config(output_dir=tmp_path)

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))

    assert result.path == tmp_path / "backend.yaml"
    assert result.path.exists()
    assert manifest["kind"] == "nacos-config"
    assert manifest["contains_secrets"] is True
    assert str(result.path) in manifest["paths"]


def test_ddl_delivery_writes_sql_and_manifest(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(ddl_alembic, "current_head_revision", lambda: "abc123")
    monkeypatch.setattr(ddl_alembic, "run_alembic_sql", lambda _revision, _env: "SELECT 1;\n")

    result = ddl_delivery.export_db_ddl(output_dir=tmp_path)
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))

    assert result.path == tmp_path / "init_schema_abc123.sql"
    assert "SELECT 1;" in result.path.read_text(encoding="utf-8")
    assert manifest["kind"] == "db-ddl"
    assert manifest["contains_secrets"] is False
    assert manifest["metadata"]["resolved_to_revision"] == "abc123"
