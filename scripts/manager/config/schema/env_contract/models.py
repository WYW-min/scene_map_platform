from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict


class EnvVar(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    target: str
    name: str
    required: bool
    secret: bool
    description: str
    default: str | None = None
    example: str | None = None
    local_only: bool = False


class EnvCheckResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rendered_paths: list[Path]
    checked_items: int
