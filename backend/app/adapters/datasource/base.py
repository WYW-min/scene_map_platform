from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Mapping, Sequence

from app.adapters.base import AdapterProvider
from app.core.health.result import DependencyHealthResult

if TYPE_CHECKING:
    from app.schemas.annotation import AnnotationConditionPayload


DataSourceHealthStatus = DependencyHealthResult


@dataclass(frozen=True)
class DataSourceConnectionConfig:
    connection_code: str
    provider: str
    display_name: str = ""
    root: str = ""
    options: Mapping[str, Any] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return self.display_name or self.connection_code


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


class DataSourceProvider(AdapterProvider, ABC):
    adapter_type = "datasource"

    connection_code: str
    display_name: str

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
