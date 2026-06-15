from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from manager import config
from manager.common import info
from manager.common.constants import ConfigExportTarget, DeliveryKind, RunMode
from manager.delivery.base import DeliveryExporter, DeliveryRequest, DeliveryResult
from manager.delivery.manifest import write_manifest

ROOT = Path(__file__).resolve().parents[4]
EXPORT_ROOT = ROOT / "exports" / "config" / ConfigExportTarget.NACOS.value


@dataclass(frozen=True)
class ConfigDeliveryExportResult:
    path: Path
    manifest_path: Path
    env: str
    config_format: str


class ConfigDeliveryExporter(DeliveryExporter):
    kind = DeliveryKind.NACOS_CONFIG.value
    aliases = (ConfigExportTarget.NACOS.value,)

    def export(self, request: DeliveryRequest) -> DeliveryResult:
        config_path = request.source_paths[0] if request.source_paths else None
        result = _export_nacos_config_core(
            config_path=config_path,
            output_dir=request.output_root,
        )
        return DeliveryResult(
            kind=self.kind,
            paths=[result.path, result.manifest_path],
            manifest_path=result.manifest_path,
            contains_secrets=True,
            metadata={"env": result.env, "config_format": result.config_format},
        )


def export_nacos_config(
    *,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> ConfigDeliveryExportResult:
    from manager.delivery.registry import resolve_delivery_exporter

    resolved_config_path = config.resolve_config_path(config_path)
    env = _env_name(resolved_config_path)
    target_dir = _output_dir(env, output_dir)
    exporter = resolve_delivery_exporter(DeliveryKind.NACOS_CONFIG.value)
    result = exporter.export(
        DeliveryRequest(
            env=env,
            output_root=target_dir,
            source_paths=[resolved_config_path],
            metadata={},
        )
    )
    output_path = _single_payload_path(result)
    return ConfigDeliveryExportResult(
        path=output_path,
        manifest_path=result.manifest_path,
        env=str(result.metadata["env"]),
        config_format=str(result.metadata["config_format"]),
    )


def _export_nacos_config_core(
    *,
    config_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> ConfigDeliveryExportResult:
    resolved_config_path = config.resolve_config_path(config_path)
    env = _env_name(resolved_config_path)
    bundle = config.build_config_bundle(
        mode=config.CONFIG_MODE,
        run_kind=RunMode.LOCAL.value,
        config_path=resolved_config_path,
    )
    target_dir = _output_dir(env, output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    output_path = target_dir / bundle.backend_config_filename
    output_path.write_text(bundle.backend_config_text, encoding="utf-8")
    request = DeliveryRequest(
        env=env,
        output_root=target_dir,
        source_paths=[resolved_config_path],
        metadata={
            "config_format": bundle.backend_config_format,
            "config_provider": bundle.metadata.get("config_provider"),
            "public_base_url": bundle.metadata.get("public_base_url"),
        },
    )
    result = write_manifest(
        output_dir=target_dir,
        request=request,
        kind=DeliveryKind.NACOS_CONFIG.value,
        paths=[output_path],
        contains_secrets=True,
    )
    info(f"config-export generated {_display_path(output_path)}")
    info(f"config-export manifest {_display_path(result.manifest_path)}")
    return ConfigDeliveryExportResult(
        path=output_path,
        manifest_path=result.manifest_path,
        env=env,
        config_format=bundle.backend_config_format,
    )


def _single_payload_path(result: DeliveryResult) -> Path:
    for path in result.paths:
        if path != result.manifest_path:
            return path
    raise RuntimeError(f"Delivery result missing payload path: {result.kind}")


def _output_dir(env: str, output_dir: str | Path | None) -> Path:
    if output_dir is not None:
        path = Path(output_dir)
        if not path.is_absolute():
            path = ROOT / path
        return path.resolve()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
    return EXPORT_ROOT / env / run_id


def _env_name(config_path: Path) -> str:
    return config_path.stem or config.CONFIG_MODE


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)
