from __future__ import annotations

from manager.common.constants.enums import BackendConfigFormat, ConfigExportTarget, RunMode

SERVICE_BACKEND = "backend"
SERVICE_FRONTEND = "frontend"
SERVICE_GATEWAY = "gateway"
SERVICE_NGINX = "nginx"

PROCESS_TARGETS = (SERVICE_BACKEND, SERVICE_FRONTEND)
SERVICE_TARGETS = (SERVICE_BACKEND, SERVICE_FRONTEND, SERVICE_NGINX)
LOG_TARGETS = (SERVICE_BACKEND, SERVICE_FRONTEND, SERVICE_GATEWAY)

RUN_MODES = tuple(item.value for item in RunMode)
BACKEND_CONFIG_FORMATS = tuple(item.value for item in BackendConfigFormat)
CONFIG_EXPORT_TARGETS = tuple(item.value for item in ConfigExportTarget)
