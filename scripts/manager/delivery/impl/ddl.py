from __future__ import annotations

from manager.common.constants import DeliveryKind
from manager.delivery.base import DeliveryExporter, DeliveryRequest, DeliveryResult
from manager.delivery.ddl import export_db_ddl_core


class DdlDeliveryExporter(DeliveryExporter):
    kind = DeliveryKind.DB_DDL.value
    aliases = ("ddl",)

    def export(self, request: DeliveryRequest) -> DeliveryResult:
        config_path = request.source_paths[0] if request.source_paths else None
        result = export_db_ddl_core(
            mode=str(request.metadata.get("mode") or "init"),
            revisions=list(request.metadata.get("revisions") or []),
            config_path=config_path,
            output_dir=request.output_root,
        )
        return DeliveryResult(
            kind=self.kind,
            paths=[result.path, result.manifest_path],
            manifest_path=result.manifest_path,
            contains_secrets=False,
            metadata={
                "mode": result.mode,
                "revision_spec": result.revision_spec,
                "resolved_to_revision": result.resolved_to_revision,
            },
        )
