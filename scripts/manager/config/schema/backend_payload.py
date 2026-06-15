from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator


class StrictPayloadModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FlexiblePayloadModel(BaseModel):
    model_config = ConfigDict(extra="allow")


class BackendAppPayload(StrictPayloadModel):
    public_base_url: str
    log_level: str = "INFO"


class BackendMysqlPayload(StrictPayloadModel):
    host: str
    port: int
    database: str
    user: str = ""
    password: str = ""


class BackendSqlitePayload(StrictPayloadModel):
    path: str


class BackendDatabasePayload(StrictPayloadModel):
    provider: str
    mysql: BackendMysqlPayload
    sqlite: BackendSqlitePayload


class BackendFileStorageLocalPayload(StrictPayloadModel):
    root: str


class BackendFileStorageOssPayload(StrictPayloadModel):
    root: str = ""
    endpoint: str = ""
    access_key_id: str = ""
    access_key_secret: str = ""
    connect_timeout: str = "5S"


class BackendFileStoragePayload(StrictPayloadModel):
    provider: str
    upload_max_size: str = "10M"
    local: BackendFileStorageLocalPayload
    oss: BackendFileStorageOssPayload


class BackendFileAssetCleanupPayload(StrictPayloadModel):
    enabled: bool
    scan_interval: str
    unreferenced_retention: str
    batch_limit: int


class BackendDatasourceConnectionPayload(FlexiblePayloadModel):
    provider: str
    root: str = ""
    user: str = ""
    password: str = ""


class BackendDatasourcePayload(StrictPayloadModel):
    default_connection: str
    connections: dict[str, BackendDatasourceConnectionPayload]

    @model_validator(mode="after")
    def validate_default_connection(self) -> BackendDatasourcePayload:
        if not self.connections:
            raise ValueError("connections 不能为空")
        if self.default_connection not in self.connections:
            raise ValueError(f"default_connection 未注册: {self.default_connection}")
        return self


class BackendDependencyHealthPayload(StrictPayloadModel):
    enabled: bool
    check_interval: str
    initial_delay: str
    check_timeout: str
    success_log_interval: str
    failure_log_interval: str


class BackendRuntimeInstancePayload(StrictPayloadModel):
    db_log_enabled: bool
    heartbeat_interval: str
    stale_after: str


class BackendImportJobItemCleanupPayload(StrictPayloadModel):
    enabled: bool
    scan_interval: str
    finished_item_retention: str
    job_batch_limit: int


class BackendAnnotationSamplingPayload(StrictPayloadModel):
    max_sample_count: int
    candidate_multiplier: int


class BackendUnifiedAuthPayload(StrictPayloadModel):
    base_url: str
    timeout: str
    client_id: str = ""
    client_secret: str = ""


class BackendAuthPayload(StrictPayloadModel):
    provider: str
    unified: BackendUnifiedAuthPayload


class BackendSessionPayload(StrictPayloadModel):
    cookie_ttl: str


class BackendConfigPayload(StrictPayloadModel):
    app: BackendAppPayload
    database: BackendDatabasePayload
    file_storage: BackendFileStoragePayload
    file_asset_cleanup: BackendFileAssetCleanupPayload
    datasource: BackendDatasourcePayload
    dependency_health: BackendDependencyHealthPayload
    runtime_instance: BackendRuntimeInstancePayload
    import_job_item_cleanup: BackendImportJobItemCleanupPayload
    annotation_sampling: BackendAnnotationSamplingPayload
    auth: BackendAuthPayload
    session: BackendSessionPayload

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="python")

    def __getitem__(self, key: str) -> Any:
        return self.as_dict()[key]
