from __future__ import annotations

from app.adapters.database.base import DatabaseProvider
from app.adapters.database.implements.mysql import MysqlDatabaseProvider
from app.adapters.database.implements.sqlite import SqliteDatabaseProvider
from app.core.config import settings
from app.core.exceptions import SceneMapError


def get_database_provider() -> DatabaseProvider:
    provider = settings.database_provider.strip().lower()
    if provider == "mysql":
        return MysqlDatabaseProvider()
    if provider == "sqlite":
        sqlite = SqliteDatabaseProvider()
        sqlite.prepare_storage()
        return sqlite
    raise SceneMapError("CONFIG_ERROR", f"未知数据库适配器：{settings.database_provider}")


__all__ = [
    "DatabaseProvider",
    "MysqlDatabaseProvider",
    "SqliteDatabaseProvider",
    "get_database_provider",
]
