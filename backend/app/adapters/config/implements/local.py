from __future__ import annotations

from pathlib import Path

from app.adapters.config.base import ConfigProvider
from app.adapters.config.pure_functions import normalize_config_format, parse_config_text


class LocalConfigProvider(ConfigProvider):
    provider_name = "local"

    def __init__(self, path: str | Path, config_format: str = "toml") -> None:
        self.path = Path(path)
        self.config_format = normalize_config_format(config_format)

    def load(self) -> dict:
        return parse_config_text(self.path.read_text(encoding="utf-8"), self.config_format)
