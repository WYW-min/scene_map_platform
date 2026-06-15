from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from manager import config
from manager.common.constants import RunMode
from manager.common.constants import SERVICE_GATEWAY, SERVICE_NGINX
from manager.run.targets import RunTargetSpec


@dataclass(frozen=True)
class GatewayComposeTarget:
    cfg: dict
    root: Path

    service: str = SERVICE_NGINX

    def build_spec(self) -> RunTargetSpec:
        gateway = config.local_config(self.cfg).get("gateway", {})
        port = int(gateway.get("port", 8080))
        return RunTargetSpec(
            service=self.service,
            cwd=self.root,
            env_target=RunMode.DOCKER.value,
            log_target=SERVICE_GATEWAY,
            compose_service=SERVICE_GATEWAY,
            container_name=str(gateway.get("container_name", "scene-map-platform-gateway-dev")),
            port=port,
        )
