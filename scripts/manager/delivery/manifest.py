from __future__ import annotations

from datetime import datetime
from pathlib import Path

from manager.delivery.base import DeliveryRequest, DeliveryResult
from manager.delivery.schema import DeliveryManifest


def write_manifest(
    *,
    output_dir: Path,
    request: DeliveryRequest,
    kind: str,
    paths: list[Path],
    contains_secrets: bool,
    metadata: dict | None = None,
) -> DeliveryResult:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    manifest = DeliveryManifest(
        kind=kind,
        env=request.env,
        generated_at=datetime.now(),
        contains_secrets=contains_secrets,
        source_paths=[str(path) for path in request.source_paths],
        paths=[str(path) for path in paths],
        metadata={**request.metadata, **(metadata or {})},
    )
    manifest_path.write_text(
        manifest.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )
    return DeliveryResult(
        kind=kind,
        paths=[*paths, manifest_path],
        manifest_path=manifest_path,
        contains_secrets=contains_secrets,
        metadata=manifest.metadata,
    )
