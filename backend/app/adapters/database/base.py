from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.adapters.base import AdapterProvider


class DatabaseProvider(AdapterProvider, ABC):
    adapter_type = "database"

    @abstractmethod
    def sqlalchemy_url(self) -> str:
        ...

    def engine_kwargs(self) -> dict[str, Any]:
        return {"pool_pre_ping": True}

    def prepare_storage(self) -> None:
        return None
