from __future__ import annotations

import json
import tomllib
from typing import Any

import yaml

SUPPORTED_CONFIG_FORMATS = {"toml", "json", "yaml"}


def normalize_config_format(config_format: str | None) -> str:
    normalized = (config_format or "toml").strip().lower()
    if normalized not in SUPPORTED_CONFIG_FORMATS:
        supported = ", ".join(sorted(SUPPORTED_CONFIG_FORMATS))
        raise ValueError(f"unsupported backend config format: {normalized}; available: {supported}")
    return normalized


def parse_config_text(content: str, config_format: str | None) -> dict[str, Any]:
    normalized = normalize_config_format(config_format)
    if normalized == "toml":
        payload = tomllib.loads(content)
    elif normalized == "json":
        payload = json.loads(content)
    else:
        payload = yaml.safe_load(content)
    if not isinstance(payload, dict):
        raise ValueError(f"{normalized} config must be an object")
    return payload
