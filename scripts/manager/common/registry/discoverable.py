from __future__ import annotations

import importlib
import inspect
import pkgutil
from abc import ABC, abstractmethod
from collections.abc import Iterable
from types import ModuleType
from typing import Any, Generic, TypeVar, cast

from manager.common.registry.base import BaseImplRegistry
from manager.common.registry.errors import RegistryError

T = TypeVar("T")


class DiscoverableImplRegistry(BaseImplRegistry[T], ABC):
    def discover(self) -> None:
        for impl in self.iter_impls():
            self.register(impl)

    @abstractmethod
    def iter_impls(self) -> Iterable[T]:
        raise NotImplementedError


class ClassScanRegistry(DiscoverableImplRegistry[T], ABC):
    def __init__(
        self,
        *,
        impl_package: ModuleType,
        base_type: type[Any],
        instantiate: bool = True,
    ) -> None:
        super().__init__()
        self.impl_package = impl_package
        self.base_type = base_type
        self.instantiate = instantiate

    def iter_impls(self) -> Iterable[T]:
        for module in _iter_impl_modules(self.impl_package):
            for _, item in inspect.getmembers(module, inspect.isclass):
                if item is self.base_type or item.__module__ != module.__name__:
                    continue
                if not issubclass(item, self.base_type):
                    continue
                if inspect.isabstract(item):
                    continue
                yield cast(T, item() if self.instantiate else item)


class ModuleConstantRegistry(DiscoverableImplRegistry[T], Generic[T], ABC):
    def __init__(
        self,
        *,
        impl_package: ModuleType,
        constant_name: str,
        item_type: type[Any],
    ) -> None:
        super().__init__()
        self.impl_package = impl_package
        self.constant_name = constant_name
        self.item_type = item_type

    def iter_impls(self) -> Iterable[T]:
        for module in _iter_impl_modules(self.impl_package):
            if not hasattr(module, self.constant_name):
                continue
            raw_items = getattr(module, self.constant_name)
            if not isinstance(raw_items, tuple):
                raise RegistryError(f"{module.__name__}.{self.constant_name} must be a tuple")
            for item in raw_items:
                if not isinstance(item, self.item_type):
                    raise RegistryError(
                        f"{module.__name__}.{self.constant_name} contains "
                        f"non-{self.item_type.__name__} item"
                    )
                yield item


def _iter_impl_modules(impl_package: ModuleType) -> tuple[ModuleType, ...]:
    modules: list[ModuleType] = []
    package_path = getattr(impl_package, "__path__", None)
    if package_path is None:
        raise RegistryError(f"{impl_package.__name__} must be a package")
    for module_info in sorted(
        pkgutil.iter_modules(package_path, prefix=f"{impl_package.__name__}."),
        key=lambda item: item.name,
    ):
        module_name = module_info.name.rsplit(".", 1)[-1]
        if module_info.ispkg or module_name.startswith("_"):
            continue
        modules.append(importlib.import_module(module_info.name))
    return tuple(modules)
