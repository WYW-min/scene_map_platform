from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DeliveryManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    env: str
    generated_at: datetime
    contains_secrets: bool
    source_paths: list[str]
    paths: list[str]
    metadata: dict[str, Any] = Field(default_factory=dict)
