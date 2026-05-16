from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Literal


@dataclass(frozen=True)
class DataSourceHealthStatus:
    provider: str
    status: Literal["healthy", "unhealthy"]
    latency_ms: float
    checked_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    message: str = ""
    details: dict[str, str | int | float | bool] = field(default_factory=dict)

    @property
    def healthy(self) -> bool:
        return self.status == "healthy"

    def to_log_extra(self) -> dict:
        data = asdict(self)
        data["checked_at"] = self.checked_at.isoformat()
        return data


class DataSourceProvider(ABC):
    provider_name: str

    def build_health_status(
        self,
        *,
        status: Literal["healthy", "unhealthy"],
        latency_ms: float,
        message: str = "",
        details: dict[str, str | int | float | bool] | None = None,
    ) -> DataSourceHealthStatus:
        return DataSourceHealthStatus(
            provider=self.provider_name,
            status=status,
            latency_ms=latency_ms,
            message=message,
            details=details or {},
        )

    @abstractmethod
    def list_fields(self, data_source: str) -> list[dict]:
        ...

    @abstractmethod
    def list_data_sources(self) -> list[dict]:
        ...

    @abstractmethod
    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        ...
