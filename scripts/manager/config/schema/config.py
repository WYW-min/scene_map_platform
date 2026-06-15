from __future__ import annotations

from typing import Any

from manager.common.constants import BackendConfigFormat, ConfigProvider, RunMode
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True, validate_default=True)


class FlexibleConfigModel(BaseModel):
    model_config = ConfigDict(extra="allow", use_enum_values=True, validate_default=True)


class MetaConfig(StrictConfigModel):
    name: str = ""


class SecretsConfig(StrictConfigModel):
    path: str = ""


class ManagerGatewayConfig(StrictConfigModel):
    port: int = 8080
    container_name: str = "scene-map-platform-gateway-dev"


class ManagerRunLocalConfig(StrictConfigModel):
    backend_port: int = 8000
    frontend_port: int = 5173


class ManagerRunDockerConfig(StrictConfigModel):
    backend_container: str = "scene-map-platform-backend-dev"
    frontend_container: str = "scene-map-platform-frontend-dev"


class ManagerRunConfig(StrictConfigModel):
    local: ManagerRunLocalConfig = Field(default_factory=ManagerRunLocalConfig)
    docker: ManagerRunDockerConfig = Field(default_factory=ManagerRunDockerConfig)


class ManagerConfig(StrictConfigModel):
    default_run_kind: RunMode = RunMode.LOCAL
    gateway: ManagerGatewayConfig = Field(default_factory=ManagerGatewayConfig)
    run: ManagerRunConfig = Field(default_factory=ManagerRunConfig)


class StartupBackendConfig(StrictConfigModel):
    format: BackendConfigFormat = BackendConfigFormat.TOML


class StartupNacosConfig(StrictConfigModel):
    server_addr: str = ""
    namespace: str = ""
    group: str = "DEFAULT_GROUP"
    data_id: str = "backend"
    timeout: str = "5S"
    username_env: str = ""
    password_env: str = ""
    access_key_env: str = ""
    secret_key_env: str = ""


class StartupConfig(StrictConfigModel):
    provider: ConfigProvider = ConfigProvider.LOCAL
    backend: StartupBackendConfig = Field(default_factory=StartupBackendConfig)
    nacos: StartupNacosConfig = Field(default_factory=StartupNacosConfig)


class RuntimeAppConfig(StrictConfigModel):
    public_base_url: str = ""
    public_scheme: str = "http"
    public_host: str = ""
    log_level: str = "INFO"

    @model_validator(mode="after")
    def validate_public_entry(self) -> RuntimeAppConfig:
        if not self.public_base_url and not self.public_host:
            raise ValueError("public_base_url 或 public_host 必须至少配置一个")
        return self


class RuntimeMysqlConfig(StrictConfigModel):
    host: str
    port: int = 3306
    database: str
    username_env: str = ""
    password_env: str = ""


class RuntimeSqliteConfig(StrictConfigModel):
    path: str = "local_storage/database/scene_map.db"


class RuntimeDatabaseConfig(StrictConfigModel):
    provider: str = "mysql"
    mysql: RuntimeMysqlConfig
    sqlite: RuntimeSqliteConfig = Field(default_factory=RuntimeSqliteConfig)


class RuntimeFileStorageLocalConfig(StrictConfigModel):
    root: str = "local_storage/object-storage"


class RuntimeFileStorageOssConfig(StrictConfigModel):
    root: str = ""
    endpoint: str = ""
    access_key_id_env: str = ""
    access_key_secret_env: str = ""
    connect_timeout: str = "5S"


class RuntimeFileStorageConfig(StrictConfigModel):
    provider: str = "local"
    upload_max_size: str = "10M"
    local: RuntimeFileStorageLocalConfig = Field(default_factory=RuntimeFileStorageLocalConfig)
    oss: RuntimeFileStorageOssConfig = Field(default_factory=RuntimeFileStorageOssConfig)


class RuntimeFileAssetCleanupConfig(StrictConfigModel):
    enabled: bool = True
    scan_interval: str = "1H"
    unreferenced_retention: str = "1W"
    batch_limit: int = 100


class RuntimeDatasourceConnectionConfig(FlexibleConfigModel):
    display_name: str = ""
    provider: str
    root: str = ""
    username_env: str = ""
    password_env: str = ""


class RuntimeDatasourceConfig(StrictConfigModel):
    default_connection: str
    connections: dict[str, RuntimeDatasourceConnectionConfig]

    @model_validator(mode="after")
    def validate_default_connection(self) -> RuntimeDatasourceConfig:
        if not self.connections:
            raise ValueError("connections 不能为空")
        if self.default_connection not in self.connections:
            raise ValueError(f"default_connection 未注册: {self.default_connection}")
        return self


class RuntimeDependencyHealthConfig(StrictConfigModel):
    enabled: bool = True
    check_interval: str = "1M"
    initial_delay: str = "5S"
    check_timeout: str = "3S"
    success_log_interval: str = "30M"
    failure_log_interval: str = "5M"


class RuntimeInstanceConfig(StrictConfigModel):
    db_log_enabled: bool = False
    heartbeat_interval: str = "30S"
    stale_after: str = "90S"


class RuntimeImportJobItemCleanupConfig(StrictConfigModel):
    enabled: bool = True
    scan_interval: str = "1H"
    finished_item_retention: str = "7D"
    job_batch_limit: int = 50


class RuntimeAnnotationSamplingConfig(StrictConfigModel):
    max_sample_count: int = 10000
    candidate_multiplier: int = 20


class RuntimeUnifiedAuthConfig(StrictConfigModel):
    base_url: str = "https://passport.jc-test.cn"
    timeout: str = "5S"
    client_id_env: str = ""
    client_secret_env: str = ""


class RuntimeAuthConfig(StrictConfigModel):
    provider: str
    unified: RuntimeUnifiedAuthConfig = Field(default_factory=RuntimeUnifiedAuthConfig)


class RuntimeSessionConfig(StrictConfigModel):
    cookie_ttl: str = "10H"


class RuntimeConfig(StrictConfigModel):
    app: RuntimeAppConfig
    database: RuntimeDatabaseConfig
    file_storage: RuntimeFileStorageConfig
    file_asset_cleanup: RuntimeFileAssetCleanupConfig = Field(
        default_factory=RuntimeFileAssetCleanupConfig
    )
    datasource: RuntimeDatasourceConfig
    dependency_health: RuntimeDependencyHealthConfig = Field(
        default_factory=RuntimeDependencyHealthConfig
    )
    runtime_instance: RuntimeInstanceConfig = Field(default_factory=RuntimeInstanceConfig)
    import_job_item_cleanup: RuntimeImportJobItemCleanupConfig = Field(
        default_factory=RuntimeImportJobItemCleanupConfig
    )
    annotation_sampling: RuntimeAnnotationSamplingConfig = Field(
        default_factory=RuntimeAnnotationSamplingConfig
    )
    auth: RuntimeAuthConfig
    session: RuntimeSessionConfig = Field(default_factory=RuntimeSessionConfig)


class TestAuthAccountConfig(StrictConfigModel):
    username_env: str
    password_env: str


class TestUnifiedAuthConfig(StrictConfigModel):
    enabled: bool = False
    accounts: dict[str, TestAuthAccountConfig] = Field(default_factory=dict)


class TestAuthConfig(StrictConfigModel):
    unified: TestUnifiedAuthConfig = Field(default_factory=TestUnifiedAuthConfig)


class TestConfig(StrictConfigModel):
    auth: TestAuthConfig = Field(default_factory=TestAuthConfig)


class OuterConfig(FlexibleConfigModel):
    meta: MetaConfig = Field(default_factory=MetaConfig)
    secrets: SecretsConfig = Field(default_factory=SecretsConfig)
    manager: ManagerConfig = Field(default_factory=ManagerConfig)
    startup: StartupConfig = Field(default_factory=StartupConfig)
    runtime: RuntimeConfig
    test: TestConfig = Field(default_factory=TestConfig)
    local: dict[str, Any] = Field(default_factory=dict)
    config: dict[str, Any] = Field(default_factory=dict)
