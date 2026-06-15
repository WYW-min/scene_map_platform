from __future__ import annotations

from collections.abc import Iterable


class RegistryError(RuntimeError):
    """Base error for manager registry infrastructure."""


class RegistryDuplicateKeyError(RegistryError):
    def __init__(self, key: str, existing: object, incoming: object) -> None:
        super().__init__(
            f"Duplicate registry key: {key} "
            f"({_registry_item_label(existing)}, {_registry_item_label(incoming)})"
        )
        self.key = key
        self.existing = existing
        self.incoming = incoming


class RegistryKeyNotFoundError(RegistryError):
    def __init__(self, key: str, available: Iterable[str]) -> None:
        available_text = ", ".join(sorted(available))
        suffix = f". Available: {available_text}" if available_text else ""
        super().__init__(f"Unknown registry key: {key}{suffix}")
        self.key = key


def _registry_item_label(item: object) -> str:
    if isinstance(item, type):
        return item.__name__
    return item.__class__.__name__
