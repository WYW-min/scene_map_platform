from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Generic, TypeVar

from manager.common.registry.errors import (
    RegistryDuplicateKeyError,
    RegistryError,
    RegistryKeyNotFoundError,
)

T = TypeVar("T")


class BaseImplRegistry(Generic[T], ABC):
    def __init__(self) -> None:
        self._items: dict[str, T] = {}

    def register(self, impl: T) -> T:
        self.validate_impl(impl)
        for key in self._register_keys(impl):
            existing = self._items.get(key)
            if existing is not None:
                raise RegistryDuplicateKeyError(key, existing, impl)
            self._items[key] = impl
        return impl

    @abstractmethod
    def get_key(self, impl: T) -> str:
        raise NotImplementedError

    def get_aliases(self, impl: T) -> Iterable[str]:
        return ()

    def validate_impl(self, impl: T) -> None:
        return

    def normalize_key(self, key: str) -> str:
        normalized = key.strip()
        if not normalized:
            raise RegistryError("Registry key must not be empty")
        return normalized

    def resolve(self, key: str) -> T:
        normalized = self.normalize_key(key)
        item = self._items.get(normalized)
        if item is None:
            raise RegistryKeyNotFoundError(normalized, self._items)
        return item

    def keys(self) -> tuple[str, ...]:
        return tuple(sorted(self._items))

    def values(self) -> tuple[T, ...]:
        return tuple(self._items[key] for key in self.keys())

    def items(self) -> tuple[tuple[str, T], ...]:
        return tuple((key, self._items[key]) for key in self.keys())

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        try:
            normalized = self.normalize_key(key)
        except RegistryError:
            return False
        return normalized in self._items

    def _register_keys(self, impl: T) -> tuple[str, ...]:
        raw_keys = (self.get_key(impl), *tuple(self.get_aliases(impl)))
        normalized_keys = tuple(self.normalize_key(key) for key in raw_keys)
        if len(set(normalized_keys)) != len(normalized_keys):
            raise RegistryError(f"Registry keys must be unique for {impl.__class__.__name__}")
        return normalized_keys
