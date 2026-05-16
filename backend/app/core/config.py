from __future__ import annotations

from functools import cached_property
from typing import ClassVar
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    clickhouse_scheme: ClassVar[str] = "http"
    runtime_instance_env: ClassVar[str] = "default"
    scene_map_process_name: ClassVar[str] = "backend"
    session_cookie_name: ClassVar[str] = "scene_map_session"

    public_base_url: str = Field(
        default="http://127.0.0.1:8081", validation_alias="APP_PUBLIC_BASE_URL"
    )
    backend_listen_port: int = Field(
        default=8000, validation_alias="BACKEND_LISTEN_PORT"
    )
    scene_map_log_level: str = Field(
        default="INFO", validation_alias="SCENE_MAP_LOG_LEVEL"
    )
    scene_map_datasource_provider: str = Field(
        validation_alias="SCENE_MAP_DATASOURCE_PROVIDER",
        min_length=1,
    )
    datasource_health_check_enabled: bool = Field(
        default=True, validation_alias="DATASOURCE_HEALTH_CHECK_ENABLED"
    )
    datasource_health_check_interval_seconds: int = Field(
        default=60, validation_alias="DATASOURCE_HEALTH_CHECK_INTERVAL_SECONDS"
    )
    datasource_health_check_initial_delay_seconds: int = Field(
        default=5, validation_alias="DATASOURCE_HEALTH_CHECK_INITIAL_DELAY_SECONDS"
    )
    datasource_health_check_timeout_seconds: float = Field(
        default=3.0, validation_alias="DATASOURCE_HEALTH_CHECK_TIMEOUT_SECONDS"
    )
    runtime_instance_record_enabled: bool = Field(
        default=False, validation_alias="RUNTIME_INSTANCE_RECORD_ENABLED"
    )
    runtime_instance_heartbeat_interval_seconds: int = Field(
        default=30, validation_alias="RUNTIME_INSTANCE_HEARTBEAT_INTERVAL_SECONDS"
    )
    runtime_instance_stale_after_seconds: int = Field(
        default=90, validation_alias="RUNTIME_INSTANCE_STALE_AFTER_SECONDS"
    )

    mysql_host: str = Field(default="127.0.0.1", validation_alias="MYSQL_HOST")
    mysql_port: int = Field(default=3306, validation_alias="MYSQL_PORT")
    mysql_database: str = Field(
        default="scene_map_dev", validation_alias="MYSQL_DATABASE"
    )
    scene_map_mysql_user: str = Field(
        default="", validation_alias="SCENE_MAP_MYSQL_USER"
    )
    scene_map_mysql_password: str = Field(
        default="", validation_alias="SCENE_MAP_MYSQL_PASSWORD"
    )

    clickhouse_host: str = Field(
        default="127.0.0.1", validation_alias="CLICKHOUSE_HOST"
    )
    clickhouse_port: int = Field(default=8123, validation_alias="CLICKHOUSE_PORT")
    clickhouse_database: str = Field(
        default="default", validation_alias="CLICKHOUSE_DATABASE"
    )
    scene_map_clickhouse_user: str = Field(
        default="", validation_alias="SCENE_MAP_CLICKHOUSE_USER"
    )
    scene_map_clickhouse_password: str = Field(
        default="", validation_alias="SCENE_MAP_CLICKHOUSE_PASSWORD"
    )
    clickhouse_request_timeout_seconds: float = Field(
        default=5.0, validation_alias="CLICKHOUSE_REQUEST_TIMEOUT_SECONDS"
    )

    auth_base_url: str = Field(
        default="https://passport.jc-test.cn",
        validation_alias="SCENE_MAP_AUTH_BASE_URL",
    )
    auth_http_timeout_seconds: float = Field(
        default=5.0, validation_alias="SCENE_MAP_AUTH_HTTP_TIMEOUT_SECONDS"
    )
    scene_map_auth_provider: str = Field(
        validation_alias="SCENE_MAP_AUTH_PROVIDER",
        min_length=1,
    )
    scene_map_auth_client_id: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_CLIENT_ID"
    )
    scene_map_auth_client_secret: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_CLIENT_SECRET"
    )
    scene_map_auth_test_redirect_uri: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_REDIRECT_URI"
    )
    scene_map_auth_test_general_username: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_GENERAL_USERNAME"
    )
    scene_map_auth_test_general_password: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD"
    )
    scene_map_auth_test_operator_username: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME"
    )
    scene_map_auth_test_operator_password: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD"
    )
    scene_map_auth_test_admin_username: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_ADMIN_USERNAME"
    )
    scene_map_auth_test_admin_password: str = Field(
        default="", validation_alias="SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD"
    )
    session_cookie_max_age_seconds: int = Field(
        default=10 * 60 * 60, validation_alias="SESSION_COOKIE_MAX_AGE_SECONDS"
    )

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
