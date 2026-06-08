from __future__ import annotations

from functools import cached_property
from typing import ClassVar
from urllib.parse import quote_plus

from pydantic import BaseModel, Field, ConfigDict

from app.adapters.config import get_config_provider


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    clickhouse_scheme: ClassVar[str] = "http"
    runtime_instance_env: ClassVar[str] = "default"
    scene_map_process_name: ClassVar[str] = "backend"
    session_cookie_name: ClassVar[str] = "scene_map_session"

    public_base_url: str = Field(
        default="http://127.0.0.1:8081", validation_alias="APP_PUBLIC_BASE_URL"
    )
    scene_map_log_level: str = Field(
        default="INFO", validation_alias="SCENE_MAP_LOG_LEVEL"
    )
    scene_map_datasource_provider: str = Field(
        validation_alias="SCENE_MAP_DATASOURCE_PROVIDER",
        min_length=1,
    )
    dependency_health_check_enabled: bool = Field(
        default=True, validation_alias="DEPENDENCY_HEALTH_CHECK_ENABLED"
    )
    dependency_health_check_interval_seconds: int = Field(
        default=60, validation_alias="DEPENDENCY_HEALTH_CHECK_INTERVAL_SECONDS"
    )
    dependency_health_check_initial_delay_seconds: int = Field(
        default=5, validation_alias="DEPENDENCY_HEALTH_CHECK_INITIAL_DELAY_SECONDS"
    )
    dependency_health_success_log_interval_seconds: int = Field(
        default=1800, validation_alias="DEPENDENCY_HEALTH_SUCCESS_LOG_INTERVAL_SECONDS"
    )
    dependency_health_failure_log_interval_seconds: int = Field(
        default=300, validation_alias="DEPENDENCY_HEALTH_FAILURE_LOG_INTERVAL_SECONDS"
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
    import_job_item_cleanup_enabled: bool = Field(
        default=True, validation_alias="IMPORT_JOB_ITEM_CLEANUP_ENABLED"
    )
    import_job_item_cleanup_interval_seconds: int = Field(
        default=3600, ge=1, validation_alias="IMPORT_JOB_ITEM_CLEANUP_INTERVAL_SECONDS"
    )
    import_job_item_cleanup_retain_days: int = Field(
        default=7, ge=0, validation_alias="IMPORT_JOB_ITEM_CLEANUP_RETAIN_DAYS"
    )
    import_job_item_cleanup_batch_job_limit: int = Field(
        default=50, ge=1, validation_alias="IMPORT_JOB_ITEM_CLEANUP_BATCH_JOB_LIMIT"
    )
    import_job_item_cleanup_item_count_threshold: int = Field(
        default=1_000_000, ge=0, validation_alias="IMPORT_JOB_ITEM_CLEANUP_ITEM_COUNT_THRESHOLD"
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
    annotation_sampling_max_sample_count: int = Field(
        default=10000, ge=1, validation_alias="ANNOTATION_SAMPLING_MAX_SAMPLE_COUNT"
    )
    annotation_sampling_candidate_multiplier: int = Field(
        default=20, ge=1, validation_alias="ANNOTATION_SAMPLING_CANDIDATE_MULTIPLIER"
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


def _nested_get(payload: dict, path: str, default: object = "") -> object:
    current: object = payload
    for part in path.split("."):
        if not isinstance(current, dict):
            return default
        current = current.get(part, default)
    return current


def _settings_input_from_provider_config(payload: dict) -> dict[str, object]:
    return {
        "APP_PUBLIC_BASE_URL": _nested_get(payload, "app.public_base_url", "http://127.0.0.1:8081"),
        "SCENE_MAP_LOG_LEVEL": _nested_get(payload, "app.log_level", "INFO"),
        "SCENE_MAP_DATASOURCE_PROVIDER": _nested_get(payload, "datasource.provider"),
        "DEPENDENCY_HEALTH_CHECK_ENABLED": _nested_get(payload, "dependency_health.enabled", True),
        "DEPENDENCY_HEALTH_CHECK_INTERVAL_SECONDS": _nested_get(
            payload, "dependency_health.interval_seconds", 60
        ),
        "DEPENDENCY_HEALTH_CHECK_INITIAL_DELAY_SECONDS": _nested_get(
            payload, "dependency_health.initial_delay_seconds", 5
        ),
        "DEPENDENCY_HEALTH_SUCCESS_LOG_INTERVAL_SECONDS": _nested_get(
            payload, "dependency_health.success_log_interval_seconds", 1800
        ),
        "DEPENDENCY_HEALTH_FAILURE_LOG_INTERVAL_SECONDS": _nested_get(
            payload, "dependency_health.failure_log_interval_seconds", 300
        ),
        "RUNTIME_INSTANCE_RECORD_ENABLED": _nested_get(payload, "runtime_instance.record_enabled", False),
        "RUNTIME_INSTANCE_HEARTBEAT_INTERVAL_SECONDS": _nested_get(
            payload, "runtime_instance.heartbeat_interval_seconds", 30
        ),
        "RUNTIME_INSTANCE_STALE_AFTER_SECONDS": _nested_get(
            payload, "runtime_instance.stale_after_seconds", 90
        ),
        "IMPORT_JOB_ITEM_CLEANUP_ENABLED": _nested_get(
            payload, "import_job_item_cleanup.enabled", True
        ),
        "IMPORT_JOB_ITEM_CLEANUP_INTERVAL_SECONDS": _nested_get(
            payload, "import_job_item_cleanup.interval_seconds", 3600
        ),
        "IMPORT_JOB_ITEM_CLEANUP_RETAIN_DAYS": _nested_get(
            payload, "import_job_item_cleanup.retain_days", 7
        ),
        "IMPORT_JOB_ITEM_CLEANUP_BATCH_JOB_LIMIT": _nested_get(
            payload, "import_job_item_cleanup.batch_job_limit", 50
        ),
        "IMPORT_JOB_ITEM_CLEANUP_ITEM_COUNT_THRESHOLD": _nested_get(
            payload, "import_job_item_cleanup.item_count_threshold", 1_000_000
        ),
        "MYSQL_HOST": _nested_get(payload, "mysql.host", "127.0.0.1"),
        "MYSQL_PORT": _nested_get(payload, "mysql.port", 3306),
        "MYSQL_DATABASE": _nested_get(payload, "mysql.database", "scene_map_dev"),
        "SCENE_MAP_MYSQL_USER": _nested_get(payload, "mysql.user"),
        "SCENE_MAP_MYSQL_PASSWORD": _nested_get(payload, "mysql.password"),
        "CLICKHOUSE_HOST": _nested_get(payload, "clickhouse.host", "127.0.0.1"),
        "CLICKHOUSE_PORT": _nested_get(payload, "clickhouse.port", 8123),
        "CLICKHOUSE_DATABASE": _nested_get(payload, "clickhouse.database", "default"),
        "SCENE_MAP_CLICKHOUSE_USER": _nested_get(payload, "clickhouse.user"),
        "SCENE_MAP_CLICKHOUSE_PASSWORD": _nested_get(payload, "clickhouse.password"),
        "CLICKHOUSE_REQUEST_TIMEOUT_SECONDS": _nested_get(
            payload, "clickhouse.request_timeout_seconds", 5.0
        ),
        "ANNOTATION_SAMPLING_MAX_SAMPLE_COUNT": _nested_get(
            payload, "annotation_sampling.max_sample_count", 10000
        ),
        "ANNOTATION_SAMPLING_CANDIDATE_MULTIPLIER": _nested_get(
            payload, "annotation_sampling.candidate_multiplier", 20
        ),
        "SCENE_MAP_AUTH_BASE_URL": _nested_get(
            payload, "auth.base_url", "https://passport.jc-test.cn"
        ),
        "SCENE_MAP_AUTH_HTTP_TIMEOUT_SECONDS": _nested_get(payload, "auth.http_timeout_seconds", 5.0),
        "SCENE_MAP_AUTH_PROVIDER": _nested_get(payload, "auth.provider"),
        "SCENE_MAP_AUTH_CLIENT_ID": _nested_get(payload, "auth.client_id"),
        "SCENE_MAP_AUTH_CLIENT_SECRET": _nested_get(payload, "auth.client_secret"),
        "SCENE_MAP_AUTH_TEST_REDIRECT_URI": _nested_get(payload, "auth.test.redirect_uri"),
        "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME": _nested_get(payload, "auth.test.general_username"),
        "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD": _nested_get(payload, "auth.test.general_password"),
        "SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME": _nested_get(payload, "auth.test.operator_username"),
        "SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD": _nested_get(payload, "auth.test.operator_password"),
        "SCENE_MAP_AUTH_TEST_ADMIN_USERNAME": _nested_get(payload, "auth.test.admin_username"),
        "SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD": _nested_get(payload, "auth.test.admin_password"),
        "SESSION_COOKIE_MAX_AGE_SECONDS": _nested_get(payload, "session.cookie_max_age_seconds", 36000),
    }


def load_settings() -> Settings:
    provider_payload = get_config_provider().load()
    values = _settings_input_from_provider_config(provider_payload)
    return Settings.model_validate(values)


settings = load_settings()
