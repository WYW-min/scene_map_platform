from __future__ import annotations

from typing import Any

from pydantic import RootModel, model_validator


class SecretStore(RootModel[dict[str, Any]]):
    @model_validator(mode="after")
    def validate_secret_values(self) -> SecretStore:
        self._validate_node("", self.root)
        return self

    def flattened(self) -> dict[str, str]:
        values: dict[str, str] = {}

        def collect(prefix: str, node: dict[str, Any]) -> None:
            for key, value in node.items():
                name = f"{prefix}.{key}" if prefix else str(key)
                if isinstance(value, dict):
                    collect(name, value)
                elif value is not None:
                    values[name] = str(value)

        collect("", self.root)
        return values

    @classmethod
    def _validate_node(cls, prefix: str, node: dict[str, Any]) -> None:
        for key, value in node.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            if not str(key).strip():
                raise ValueError("密钥路径中不能包含空键名")
            if isinstance(value, dict):
                cls._validate_node(name, value)
                continue
            if value is None:
                continue
            if not isinstance(value, str | int | float | bool):
                raise ValueError(f"{name} 必须是字符串、数字或布尔值")
