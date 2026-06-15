from __future__ import annotations

from enum import StrEnum


class RunMode(StrEnum):
    LOCAL = "local"
    DOCKER = "docker"


class RuntimeKind(StrEnum):
    PROCESS = "process"
    DOCKER = "docker"


class ConfigProvider(StrEnum):
    LOCAL = "local"
    NACOS = "nacos"


class BackendConfigFormat(StrEnum):
    TOML = "toml"
    JSON = "json"
    YAML = "yaml"


class ConfigExportTarget(StrEnum):
    NACOS = "nacos"


class LogScope(StrEnum):
    SERVER = "server"
    TEST = "test"


class DeliveryKind(StrEnum):
    NACOS_CONFIG = "nacos-config"
    DB_DDL = "db-ddl"


class TestTarget(StrEnum):
    ALL = "all"
    LINT = "lint"
    MANAGER = "manager"
    BACKEND = "backend"
    FRONTEND = "frontend"
    CONNECTIVITY = "connectivity"
    SMOKE = "smoke"
    E2E = "e2e"
    REGRESSION = "regression"
