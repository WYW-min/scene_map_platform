from __future__ import annotations

from functools import cached_property
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import quote_plus

from pydantic import BaseModel, Field, ConfigDict

from app.adapters.config import get_config_provider


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    runtime_instance_env: ClassVar[str] = "default"
    scene_map_process_name: ClassVar[str] = "backend"
    session_cookie_name: ClassVar[str] = "scene_map_session"

    public_base_url: str = Field(
        default="http://127.0.0.1:8081", validation_alias="APP_PUBLIC_BASE_URL"
    )
    scene_map_log_level: str = Field(
        default="INFO", validation_alias="SCENE_MAP_LOG_LEVEL"
    )
    datasource_default: str = Field(
        default="static_local",
        validation_alias="DATASOURCE_DEFAULT",
        min_length=1,
    )
    datasource_connections: dict[str, dict[str, Any]] = Field(
        default_factory=dict,
        validation_alias="DATASOURCE_CONNECTIONS",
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
    database_provider: str = Field(default="mysql", validation_alias="DATABASE_PROVIDER")
    sqlite_database_path: str = Field(
        default="local_storage/database/scene_map.db",
        validation_alias="SQLITE_DATABASE_PATH",
    )
    file_storage_provider: str = Field(default="local", validation_alias="FILE_STORAGE_PROVIDER")
    file_upload_max_size: str = Field(default="10M", validation_alias="FILE_UPLOAD_MAX_SIZE")
    file_storage_local_root: str = Field(
        default="local_storage/object-storage",
        validation_alias="FILE_STORAGE_LOCAL_ROOT",
    )
    file_storage_oss_root: str = Field(default="", validation_alias="FILE_STORAGE_OSS_ROOT")
    file_storage_oss_endpoint: str = Field(
        default="", validation_alias="FILE_STORAGE_OSS_ENDPOINT"
    )
    file_storage_oss_access_key_id: str = Field(
        default="", validation_alias="FILE_STORAGE_OSS_ACCESS_KEY_ID"
    )
    file_storage_oss_access_key_secret: str = Field(
        default="", validation_alias="FILE_STORAGE_OSS_ACCESS_KEY_SECRET"
    )
    file_storage_oss_connect_timeout_seconds: float = Field(
        default=5.0,
        validation_alias="FILE_STORAGE_OSS_CONNECT_TIMEOUT_SECONDS",
    )
    file_asset_cleanup_enabled: bool = Field(
        default=True, validation_alias="FILE_ASSET_CLEANUP_ENABLED"
    )
    file_asset_cleanup_scan_interval: str = Field(
        default="1H", validation_alias="FILE_ASSET_CLEANUP_SCAN_INTERVAL"
    )
    file_asset_cleanup_unreferenced_retain: str = Field(
        default="1W", validation_alias="FILE_ASSET_CLEANUP_UNREFERENCED_RETAIN"
    )
    file_asset_cleanup_batch_limit: int = Field(
        default=100, ge=1, validation_alias="FILE_ASSET_CLEANUP_BATCH_LIMIT"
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

    @property
    def project_root(self) -> Path:
        return Path(__file__).resolve().parents[3]

    @property
    def sqlite_database_file(self) -> Path:
        path = Path(self.sqlite_database_path)
        if not path.is_absolute():
            path = self.project_root / path
        return path

    @property
    def file_storage_local_root_path(self) -> Path:
        path = Path(self.file_storage_local_root)
        if not path.is_absolute():
            path = self.project_root / path
        return path

    @cached_property
    def file_upload_max_size_bytes(self) -> int:
        return _parse_size_bytes(self.file_upload_max_size)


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
        "DATASOURCE_DEFAULT": _nested_get(payload, "datasource.default", "static_local"),
        "DATASOURCE_CONNECTIONS": _nested_get(payload, "datasource.connections", {}),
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
        "DATABASE_PROVIDER": _nested_get(payload, "database.provider", "mysql"),
        "MYSQL_HOST": _nested_get(payload, "database.mysql.host", "127.0.0.1"),
        "MYSQL_PORT": _nested_get(payload, "database.mysql.port", 3306),
        "MYSQL_DATABASE": _nested_get(payload, "database.mysql.database", "scene_map_dev"),
        "SCENE_MAP_MYSQL_USER": _nested_get(payload, "database.mysql.user"),
        "SCENE_MAP_MYSQL_PASSWORD": _nested_get(payload, "database.mysql.password"),
        "SQLITE_DATABASE_PATH": _nested_get(
            payload, "database.sqlite.path", "local_storage/database/scene_map.db"
        ),
        "FILE_STORAGE_PROVIDER": _nested_get(payload, "file_storage.provider", "local"),
        "FILE_UPLOAD_MAX_SIZE": _nested_get(payload, "file_storage.max_size", "10M"),
        "FILE_STORAGE_LOCAL_ROOT": _nested_get(
            payload, "file_storage.local.root", "local_storage/object-storage"
        ),
        "FILE_STORAGE_OSS_ROOT": _nested_get(payload, "file_storage.oss.root", ""),
        "FILE_STORAGE_OSS_ENDPOINT": _nested_get(payload, "file_storage.oss.endpoint", ""),
        "FILE_STORAGE_OSS_ACCESS_KEY_ID": _nested_get(
            payload, "file_storage.oss.access_key_id", ""
        ),
        "FILE_STORAGE_OSS_ACCESS_KEY_SECRET": _nested_get(
            payload, "file_storage.oss.access_key_secret", ""
        ),
        "FILE_STORAGE_OSS_CONNECT_TIMEOUT_SECONDS": _nested_get(
            payload, "file_storage.oss.connect_timeout_seconds", 5.0
        ),
        "FILE_ASSET_CLEANUP_ENABLED": _nested_get(payload, "file_asset_cleanup.enabled", True),
        "FILE_ASSET_CLEANUP_SCAN_INTERVAL": _nested_get(
            payload, "file_asset_cleanup.scan_interval", "1H"
        ),
        "FILE_ASSET_CLEANUP_UNREFERENCED_RETAIN": _nested_get(
            payload, "file_asset_cleanup.unreferenced_retain", "1W"
        ),
        "FILE_ASSET_CLEANUP_BATCH_LIMIT": _nested_get(
            payload, "file_asset_cleanup.batch_limit", 100
        ),
        "ANNOTATION_SAMPLING_MAX_SAMPLE_COUNT": _nested_get(
            payload, "annotation_sampling.max_sample_count", 10000
        ),
        "ANNOTATION_SAMPLING_CANDIDATE_MULTIPLIER": _nested_get(
            payload, "annotation_sampling.candidate_multiplier", 20
        ),
        "SCENE_MAP_AUTH_BASE_URL": _nested_get(
            payload, "auth.unified.base_url", "https://passport.jc-test.cn"
        ),
        "SCENE_MAP_AUTH_HTTP_TIMEOUT_SECONDS": _nested_get(
            payload, "auth.unified.http_timeout_seconds", 5.0
        ),
        "SCENE_MAP_AUTH_PROVIDER": _nested_get(payload, "auth.provider"),
        "SCENE_MAP_AUTH_CLIENT_ID": _nested_get(payload, "auth.unified.client_id"),
        "SCENE_MAP_AUTH_CLIENT_SECRET": _nested_get(payload, "auth.unified.client_secret"),
        "SCENE_MAP_AUTH_TEST_REDIRECT_URI": _nested_get(
            payload, "auth.unified.test.redirect_uri"
        ),
        "SCENE_MAP_AUTH_TEST_GENERAL_USERNAME": _nested_get(
            payload, "auth.unified.test.general_username"
        ),
        "SCENE_MAP_AUTH_TEST_GENERAL_PASSWORD": _nested_get(
            payload, "auth.unified.test.general_password"
        ),
        "SCENE_MAP_AUTH_TEST_OPERATOR_USERNAME": _nested_get(
            payload, "auth.unified.test.operator_username"
        ),
        "SCENE_MAP_AUTH_TEST_OPERATOR_PASSWORD": _nested_get(
            payload, "auth.unified.test.operator_password"
        ),
        "SCENE_MAP_AUTH_TEST_ADMIN_USERNAME": _nested_get(
            payload, "auth.unified.test.admin_username"
        ),
        "SCENE_MAP_AUTH_TEST_ADMIN_PASSWORD": _nested_get(
            payload, "auth.unified.test.admin_password"
        ),
        "SESSION_COOKIE_MAX_AGE_SECONDS": _nested_get(payload, "session.cookie_max_age_seconds", 36000),
    }


def load_settings() -> Settings:
    provider_payload = get_config_provider().load()
    values = _settings_input_from_provider_config(provider_payload)
    return Settings.model_validate(values)


settings = load_settings()


def _parse_size_bytes(value: str) -> int:
    raw = str(value or "").strip().upper()
    if not raw:
        raise ValueError("容量配置不能为空")
    units = (
        ("GB", 1024**3),
        ("G", 1024**3),
        ("MB", 1024**2),
        ("M", 1024**2),
        ("KB", 1024),
        ("K", 1024),
        ("B", 1),
    )
    for suffix, multiplier in units:
        if raw.endswith(suffix):
            number = raw[: -len(suffix)].strip()
            break
    else:
        number = raw
        multiplier = 1
    if not number.isdigit():
        raise ValueError(f"容量配置格式不正确：{value}")
    size = int(number) * multiplier
    if size <= 0:
        raise ValueError(f"容量配置必须大于 0：{value}")
    return size
