from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Literal
from typing import Protocol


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


class DataSourceProvider(Protocol):
    def list_fields(self, data_source: str) -> list[dict]:
        ...

    def list_data_sources(self) -> list[dict]:
        ...

    def health_check(self, timeout_seconds: float | None = None) -> DataSourceHealthStatus:
        ...
