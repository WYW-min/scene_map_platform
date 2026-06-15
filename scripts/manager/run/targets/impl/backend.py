from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from manager import config
from manager.common.constants import RunMode, SERVICE_BACKEND
from manager.run.targets import RunTargetSpec


@dataclass(frozen=True)
class BackendProcessTarget:
    cfg: dict
    root: Path
    generate: bool
    config_path: Path

    service: str = SERVICE_BACKEND

    def build_spec(self) -> RunTargetSpec:
        port = _hot_reload_port(self.cfg, SERVICE_BACKEND)
        return RunTargetSpec(
            service=self.service,
            cwd=self.root / "backend",
            env_target=SERVICE_BACKEND,
            log_target=SERVICE_BACKEND,
            command=[
                "uv",
                "run",
                "uvicorn",
                "app.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                str(port),
                "--reload",
                "--reload-dir",
                "app",
            ],
            port=port,
            env=config.merged_env(
                config.CONFIG_MODE,
                run_kind=RunMode.LOCAL.value,
                generate=self.generate,
                config_path=self.config_path,
            ),
        )


@dataclass(frozen=True)
class BackendComposeTarget:
    cfg: dict
    root: Path

    service: str = SERVICE_BACKEND

    def build_spec(self) -> RunTargetSpec:
        return RunTargetSpec(
            service=self.service,
            cwd=self.root,
            env_target=RunMode.DOCKER.value,
            log_target=SERVICE_BACKEND,
            compose_service=SERVICE_BACKEND,
            container_name=config.local_container_name(self.cfg, SERVICE_BACKEND),
            internal_port=config.BACKEND_CONTAINER_PORT,
        )


def _hot_reload_port(cfg: dict, target: str) -> int:
    key = f"{target}_port"
    return int(config.local_config(cfg)["hot_reload"][key])
