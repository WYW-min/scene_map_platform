from __future__ import annotations

from abc import ABC
from collections.abc import Iterable
from typing import TypeVar

from manager.common.registry.base import BaseImplRegistry

T = TypeVar("T")


class PassiveImplRegistry(BaseImplRegistry[T], ABC):
    def register_many(self, impls: Iterable[T]) -> tuple[T, ...]:
        return tuple(self.register(impl) for impl in impls)


class DecoratorRegistry(PassiveImplRegistry[T], ABC):
    def register_impl(self, impl: T) -> T:
        return self.register(impl)
