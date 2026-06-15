from __future__ import annotations

import importlib
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.common.registry import (  # noqa: E402
    BaseImplRegistry,
    ClassScanRegistry,
    DecoratorRegistry,
    ModuleConstantRegistry,
    RegistryDuplicateKeyError,
    RegistryError,
    RegistryKeyNotFoundError,
)


@dataclass(frozen=True)
class NamedItem:
    key: str
    aliases: tuple[str, ...] = ()


class NamedRegistry(BaseImplRegistry[NamedItem]):
    def get_key(self, impl: NamedItem) -> str:
        return impl.key

    def get_aliases(self, impl: NamedItem) -> tuple[str, ...]:
        return impl.aliases

    def validate_impl(self, impl: NamedItem) -> None:
        if impl.key == "invalid":
            raise RegistryError("invalid item")


def test_base_registry_registers_keys_aliases_and_rejects_duplicates() -> None:
    registry = NamedRegistry()
    item = registry.register(NamedItem("primary", aliases=("alias",)))

    assert registry.resolve("primary") is item
    assert registry.resolve("alias") is item
    assert registry.keys() == ("alias", "primary")
    assert "primary" in registry
    assert "" not in registry

    with pytest.raises(RegistryDuplicateKeyError):
        registry.register(NamedItem("primary"))
    with pytest.raises(RegistryKeyNotFoundError):
        registry.resolve("missing")
    with pytest.raises(RegistryError, match="invalid item"):
        registry.register(NamedItem("invalid"))


def test_class_scan_registry_discovers_concrete_impl_classes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_package(
        tmp_path,
        {
            "demo_registry/__init__.py": "",
            "demo_registry/base.py": """
                from abc import ABC, abstractmethod

                class StrategyBase(ABC):
                    target_names = ()

                    @abstractmethod
                    def run(self):
                        pass
            """,
            "demo_registry/impl/__init__.py": "",
            "demo_registry/impl/_hidden.py": """
                from demo_registry.base import StrategyBase

                class HiddenStrategy(StrategyBase):
                    target_names = ("hidden",)

                    def run(self):
                        pass
            """,
            "demo_registry/impl/alpha.py": """
                from demo_registry.base import StrategyBase

                class AbstractStrategy(StrategyBase):
                    pass

                class AlphaStrategy(StrategyBase):
                    target_names = ("alpha", "a")

                    def run(self):
                        pass
            """,
        },
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    impl_package = importlib.import_module("demo_registry.impl")
    base_type = importlib.import_module("demo_registry.base").StrategyBase

    class StrategyRegistry(ClassScanRegistry[object]):
        def get_key(self, impl: object) -> str:
            return impl.target_names[0]

        def get_aliases(self, impl: object) -> tuple[str, ...]:
            return impl.target_names[1:]

    registry = StrategyRegistry(impl_package=impl_package, base_type=base_type)
    registry.discover()

    assert registry.keys() == ("a", "alpha")
    assert registry.resolve("alpha").__class__.__name__ == "AlphaStrategy"


def test_module_constant_registry_discovers_tuple_items(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_package(
        tmp_path,
        {
            "demo_constants/__init__.py": "",
            "demo_constants/impl/__init__.py": "",
            "demo_constants/impl/core.py": 'COMMANDS = ("start", "stop")\n',
        },
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    importlib.invalidate_caches()
    impl_package = importlib.import_module("demo_constants.impl")

    class CommandRegistry(ModuleConstantRegistry[str]):
        def get_key(self, impl: str) -> str:
            return impl

    registry = CommandRegistry(
        impl_package=impl_package,
        constant_name="COMMANDS",
        item_type=str,
    )
    registry.discover()

    assert registry.keys() == ("start", "stop")
    assert registry.resolve("start") == "start"


def test_decorator_registry_registers_passive_impls() -> None:
    class PassiveNamedRegistry(DecoratorRegistry[NamedItem]):
        def get_key(self, impl: NamedItem) -> str:
            return impl.key

    registry = PassiveNamedRegistry()
    item = registry.register_impl(NamedItem("decorated"))
    more_items = registry.register_many((NamedItem("extra"),))

    assert item is registry.resolve("decorated")
    assert more_items[0] is registry.resolve("extra")


def _write_package(tmp_path: Path, files: dict[str, str]) -> None:
    for relative_path, content in files.items():
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")
