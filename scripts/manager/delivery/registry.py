from __future__ import annotations

from collections.abc import Iterable

from manager.common.registry import ClassScanRegistry, RegistryKeyNotFoundError
from manager.delivery import impl
from manager.delivery.base import DeliveryExporter


class DeliveryExporterRegistry(ClassScanRegistry[DeliveryExporter]):
    @classmethod
    def build(cls) -> "DeliveryExporterRegistry":
        registry = cls(
            impl_package=impl,
            base_type=DeliveryExporter,
        )
        registry.discover()
        registry.validate_not_empty()
        return registry

    def get_key(self, impl: DeliveryExporter) -> str:
        return impl.kind

    def get_aliases(self, impl: DeliveryExporter) -> Iterable[str]:
        return impl.aliases

    def validate_impl(self, impl: DeliveryExporter) -> None:
        if not str(impl.kind).strip():
            raise RuntimeError(f"{impl.__class__.__name__}.kind must not be empty")

    def validate_not_empty(self) -> None:
        if not self.keys():
            raise RuntimeError("No delivery exporters were discovered")


DELIVERY_EXPORTER_REGISTRY = DeliveryExporterRegistry.build()


def available_delivery_exporters() -> tuple[str, ...]:
    return DELIVERY_EXPORTER_REGISTRY.keys()


def resolve_delivery_exporter(kind: str) -> DeliveryExporter:
    try:
        return DELIVERY_EXPORTER_REGISTRY.resolve(kind)
    except RegistryKeyNotFoundError as exc:
        available = ", ".join(DELIVERY_EXPORTER_REGISTRY.keys())
        raise SystemExit(f"Unknown delivery exporter: {kind}. Available: {available}") from exc
