from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from manager import config
from manager.common.constants import RunMode, SERVICE_FRONTEND
from manager.run.targets import RunTargetSpec


@dataclass(frozen=True)
class FrontendProcessTarget:
    cfg: dict
    root: Path
    generate: bool
    config_path: Path

    service: str = SERVICE_FRONTEND

    def build_spec(self) -> RunTargetSpec:
        port = _hot_reload_port(self.cfg, SERVICE_FRONTEND)
        return RunTargetSpec(
            service=self.service,
            cwd=self.root / "frontend",
            env_target=SERVICE_FRONTEND,
            log_target=SERVICE_FRONTEND,
            command=[
                "npm",
                "run",
                "dev",
                "--",
                "--host",
                "0.0.0.0",
                "--port",
                str(port),
            ],
            port=port,
            env=config.merged_env(
                config.CONFIG_MODE,
                target=SERVICE_FRONTEND,
                run_kind=RunMode.LOCAL.value,
                generate=self.generate,
                config_path=self.config_path,
            ),
        )


@dataclass(frozen=True)
class FrontendComposeTarget:
    cfg: dict
    root: Path

    service: str = SERVICE_FRONTEND

    def build_spec(self) -> RunTargetSpec:
        return RunTargetSpec(
            service=self.service,
            cwd=self.root,
            env_target=RunMode.DOCKER.value,
            log_target=SERVICE_FRONTEND,
            compose_service=SERVICE_FRONTEND,
            container_name=config.local_container_name(self.cfg, SERVICE_FRONTEND),
            internal_port=config.FRONTEND_CONTAINER_PORT,
        )


def _hot_reload_port(cfg: dict, target: str) -> int:
    key = f"{target}_port"
    return int(config.local_config(cfg)["hot_reload"][key])
