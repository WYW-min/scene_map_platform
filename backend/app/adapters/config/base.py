from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal


@dataclass(frozen=True)
class ConfigHealthStatus:
    provider: str
    status: Literal["healthy", "unhealthy"]
    latency_ms: float
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    message: str = ""
    details: dict[str, str | int | float | bool] = field(default_factory=dict)


class ConfigProvider(ABC):
    provider_name: str

    @abstractmethod
    def load(self) -> dict:
        ...
