from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = ["TestRunner", "test"]

if TYPE_CHECKING:
    from manager.testing.runner import TestRunner


def __getattr__(name: str):
    if name == "TestRunner":
        from manager.testing.runner import TestRunner

        return TestRunner
    if name == "test":
        from manager.testing.runner import test

        return test
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
