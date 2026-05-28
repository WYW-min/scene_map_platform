from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal, Sequence

if TYPE_CHECKING:
    from app.schemas.annotation import AnnotationConditionPayload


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


@dataclass(frozen=True)
class DataSourceSample:
    source_sample_id: str
    values: dict[str, Any]
    prediction_method: str
    predicted_level_2: str
    predicted_level_3: str

    @property
    def prediction_result(self) -> str:
        return self.predicted_level_3


class DataSourceProvider(ABC):
    provider_name: str

    @abstractmethod
    def list_fields(self, data_source: str) -> list[dict]:
        ...

    @abstractmethod
    def list_data_sources(self) -> list[dict]:
        ...

    @abstractmethod
    def matching_sample_count(
        self,
        data_source: str,
        conditions: Sequence[AnnotationConditionPayload],
        *,
        limit: int,
    ) -> int:
        ...

    @abstractmethod
    def matching_samples(
        self,
        data_source: str,
        conditions: Sequence[AnnotationConditionPayload],
        *,
        limit: int,
        fields: Sequence[str] | None = None,
    ) -> list[DataSourceSample]:
        ...
