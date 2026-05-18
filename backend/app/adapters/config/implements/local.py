from __future__ import annotations

import tomllib
from pathlib import Path

from app.adapters.config.base import ConfigProvider


class LocalConfigProvider(ConfigProvider):
    provider_name = "local"

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> dict:
        with self.path.open("rb") as f:
            payload = tomllib.load(f)
        if not isinstance(payload, dict):
            raise ValueError("local config must be a TOML object")
        return payload
