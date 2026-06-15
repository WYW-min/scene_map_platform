from __future__ import annotations

from collections.abc import Iterable

from manager.common.registry import ClassScanRegistry, RegistryKeyNotFoundError
from manager.testing.targets import impl
from manager.testing.targets.base import TestTargetStrategy


class TestTargetStrategyRegistry(ClassScanRegistry[TestTargetStrategy]):
    @classmethod
    def build(cls) -> "TestTargetStrategyRegistry":
        registry = cls(
            impl_package=impl,
            base_type=TestTargetStrategy,
        )
        registry.discover()
        registry.validate_not_empty()
        return registry

    def get_key(self, impl: TestTargetStrategy) -> str:
        return self._target_names(impl)[0]

    def get_aliases(self, impl: TestTargetStrategy) -> Iterable[str]:
        return self._target_names(impl)[1:]

    def validate_impl(self, impl: TestTargetStrategy) -> None:
        self._target_names(impl)

    def _target_names(self, strategy: TestTargetStrategy) -> tuple[str, ...]:
        target_names = strategy.target_names
        strategy_name = strategy.__class__.__name__
        if not isinstance(target_names, tuple):
            raise RuntimeError(f"{strategy_name}.target_names must be tuple[str, ...]")
        normalized = tuple(target.strip() for target in target_names if isinstance(target, str))
        if len(normalized) != len(target_names) or not normalized:
            raise RuntimeError(f"{strategy_name}.target_names must contain non-empty strings")
        return normalized

    def validate_not_empty(self) -> None:
        if not self.keys():
            raise RuntimeError("No test target strategies were discovered")


TEST_TARGET_STRATEGY_REGISTRY = TestTargetStrategyRegistry.build()


def available_test_targets() -> tuple[str, ...]:
    return TEST_TARGET_STRATEGY_REGISTRY.keys()


def resolve_test_strategy(target: str) -> TestTargetStrategy:
    try:
        return TEST_TARGET_STRATEGY_REGISTRY.resolve(target)
    except RegistryKeyNotFoundError as exc:
        available = ", ".join(TEST_TARGET_STRATEGY_REGISTRY.keys())
        raise SystemExit(f"Unknown test target: {target}. Available: {available}") from exc
