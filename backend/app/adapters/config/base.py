from __future__ import annotations

from abc import ABC, abstractmethod

from app.adapters.base import AdapterProvider
from app.core.health.result import DependencyHealthResult


ConfigHealthStatus = DependencyHealthResult


class ConfigProvider(AdapterProvider, ABC):
    adapter_type = "config"

    @abstractmethod
    def load(self) -> dict:
        ...
