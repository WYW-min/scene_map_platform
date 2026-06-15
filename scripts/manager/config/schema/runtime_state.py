from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ManagerRuntimeState(BaseModel):
    model_config = ConfigDict(extra="allow")

    mode: str | None = None
    run_kind: str | None = None
    run_id: str | None = None
    config_path: str | None = None
    generated_config_path: str | None = None
    backend_env_path: str | None = None
    backend_config_path: str | None = None
    frontend_env_path: str | None = None
    docker_env_path: str | None = None
    runtime_path: str | None = None
    runtime_updated_at_epoch: float | None = None
    processes: dict[str, dict[str, Any]] = Field(default_factory=dict)
