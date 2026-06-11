from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, text

from app.adapters.database import (
    MysqlDatabaseProvider,
    SqliteDatabaseProvider,
    get_database_provider,
)
from app.core.config import settings


def test_database_provider_uses_mysql_by_default(monkeypatch) -> None:
    monkeypatch.setattr(settings, "database_provider", "mysql")

    provider = get_database_provider()

    assert isinstance(provider, MysqlDatabaseProvider)
    assert provider.sqlalchemy_url().startswith("mysql+pymysql://")


def test_sqlite_database_provider_creates_parent_directory(
    monkeypatch,
    tmp_path: Path,
) -> None:
    database_file = tmp_path / "database" / "scene_map.db"
    monkeypatch.setattr(settings, "database_provider", "sqlite")
    monkeypatch.setattr(settings, "sqlite_database_path", str(database_file))

    provider = get_database_provider()

    assert isinstance(provider, SqliteDatabaseProvider)
    assert database_file.parent.exists()
    engine = create_engine(provider.sqlalchemy_url(), **provider.engine_kwargs())
    try:
        with engine.connect() as connection:
            assert connection.execute(text("SELECT 1")).scalar_one() == 1
    finally:
        engine.dispose()
