from __future__ import annotations

import tomllib

from manager.config.schema.env_contract.constants import SCHEMA_TARGETS
from manager.config.schema.env_contract.models import EnvVar
from manager.config.schema.env_contract.paths import SCHEMA_PATH


def _load_raw_schema() -> dict:
    with SCHEMA_PATH.open("rb") as f:
        return tomllib.load(f)


def load_schema() -> list[EnvVar]:
    return _schema_items(_load_raw_schema())


def _schema_items(raw: dict) -> list[EnvVar]:
    items: list[EnvVar] = []
    for target in SCHEMA_TARGETS:
        section = raw.get(target, {})
        for name, meta in section.items():
            items.append(
                EnvVar(
                    target=target,
                    name=name,
                    required=bool(meta.get("required", False)),
                    secret=bool(meta.get("secret", False)),
                    description=str(meta.get("description", "")),
                    default=_optional_string(meta.get("default")),
                    example=_optional_string(meta.get("example")),
                    local_only=bool(meta.get("local_only", False)),
                )
            )
    return items


def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    return str(value)
