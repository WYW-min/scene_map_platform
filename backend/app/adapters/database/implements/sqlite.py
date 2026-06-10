from __future__ import annotations

from app.adapters.database.base import DatabaseProvider
from app.core.config import settings


class SqliteDatabaseProvider(DatabaseProvider):
    provider_name = "sqlite"

    def sqlalchemy_url(self) -> str:
        return f"sqlite+pysqlite:///{settings.sqlite_database_file}"

    def engine_kwargs(self) -> dict:
        return {"connect_args": {"check_same_thread": False}}

    def prepare_storage(self) -> None:
        settings.sqlite_database_file.parent.mkdir(parents=True, exist_ok=True)
