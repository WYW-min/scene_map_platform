from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.core.health.result import DependencyHealthResult


class ExternalDependencyProvider(ABC):
    @abstractmethod
    def health_check(self, timeout_seconds: float | None = None) -> DependencyHealthResult: ...
