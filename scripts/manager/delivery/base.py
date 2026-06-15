from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field


class DeliveryRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    env: str
    output_root: Path
    source_paths: list[Path] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)


class DeliveryResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str
    paths: list[Path]
    manifest_path: Path
    contains_secrets: bool
    metadata: dict = Field(default_factory=dict)


class DeliveryExporter(ABC):
    kind: ClassVar[str]
    aliases: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def export(self, request: DeliveryRequest) -> DeliveryResult:
        ...
