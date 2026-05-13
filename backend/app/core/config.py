from __future__ import annotations

from functools import cached_property
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    public_base_url: str = "http://127.0.0.1:8081"
    scene_map_mode: str = "dev"
    scene_map_log_level: str = "INFO"
    scene_map_datasource_provider: str = "static"
    datasource_health_check_enabled: bool = True
    datasource_health_check_interval_seconds: int = 60
    datasource_health_check_initial_delay_seconds: int = 5
    datasource_health_check_timeout_seconds: float = 3.0

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "scene_map_dev"
    scene_map_mysql_user: str = ""
    scene_map_mysql_password: str = ""

    clickhouse_host: str = "127.0.0.1"
    clickhouse_port: int = 8123
    clickhouse_database: str = "default"
    scene_map_clickhouse_user: str = ""
    scene_map_clickhouse_password: str = ""
    clickhouse_scheme: str = "http"
    clickhouse_timeout_seconds: float = 5.0

    auth_base_url: str = "https://passport.jc-test.cn"
    scene_map_auth_provider: str = "mock"
    scene_map_auth_client_id: str = ""
    scene_map_auth_client_secret: str = ""
    session_cookie_name: str = "scene_map_session"
    session_cookie_max_age_seconds: int = 10 * 60 * 60

    @property
    def cors_origins(self) -> list[str]:
        return [self.public_base_url]

    @cached_property
    def mysql_url(self) -> str:
        user = quote_plus(self.scene_map_mysql_user)
        password = quote_plus(self.scene_map_mysql_password)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )


settings = Settings()
