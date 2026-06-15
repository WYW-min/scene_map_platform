from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from manager import config
from manager.common import info, is_port_open, run
from manager.common.constants import RuntimeKind, SERVICE_GATEWAY
from manager.run.executors import ExecutionAdapter
from manager.run.runtime.docker import (
    docker_container_env,
    docker_container_host_ports,
    docker_container_running,
    docker_container_state,
    docker_remove_container,
    docker_stop_container,
    env_file_values,
)
from manager.run.targets import RunTargetSpec


@dataclass(frozen=True)
class ComposeStatus:
    service: str
    state: str
    container_name: str
    port: int | None = None
    internal_port: int | None = None
    detail: str = ""


class DockerComposeExecutionAdapter(ExecutionAdapter):
    kind = RuntimeKind.DOCKER

    def __init__(self, *, root: Path, cfg: dict) -> None:
        self.root = root
        self.cfg = cfg

    def start(self, spec: RunTargetSpec) -> None:
        if spec.compose_service == SERVICE_GATEWAY:
            self._start_gateway(spec)
            return
        self._compose(["up", "-d", "--build", spec.compose_service])

    def start_many(self, specs: Sequence[RunTargetSpec]) -> list[tuple[RunTargetSpec, object]]:
        specs = list(specs)
        gateway = self._find_gateway(specs)
        if gateway is not None and docker_container_running(self.root, gateway.container_name):
            mismatch_keys = self._gateway_config_mismatch_keys(gateway.container_name)
            if mismatch_keys:
                info(
                    f"gateway config changed: {gateway.container_name}; "
                    f"recreating {self._mismatch_text(mismatch_keys)}"
                )
                self._remove_container_by_name(gateway.container_name, SERVICE_GATEWAY)
        if gateway is not None and gateway.port is not None:
            if not self._expected_port_available(
                gateway.container_name, gateway.port, SERVICE_GATEWAY
            ):
                return [(spec, None) for spec in specs]
        compose_services = [spec.compose_service for spec in specs if spec.compose_service]
        try:
            self._compose(["up", "-d", "--build", *compose_services])
        except subprocess.CalledProcessError as exc:
            info(f"docker stack failed to start via docker compose: exit={exc.returncode}")
        return [(spec, None) for spec in specs]

    def stop(self, spec: RunTargetSpec) -> None:
        if spec.compose_service == SERVICE_GATEWAY:
            self._stop_gateway(spec)
            return
        try:
            self._compose(["stop", spec.compose_service])
        except subprocess.CalledProcessError as exc:
            info(f"{spec.service} failed to stop via docker compose: exit={exc.returncode}")
        self._stop_container_by_name(spec.container_name, spec.service)

    def stop_many(self, specs: Sequence[RunTargetSpec]) -> list[tuple[RunTargetSpec, object]]:
        specs = list(specs)
        compose_services = [spec.compose_service for spec in reversed(specs) if spec.compose_service]
        try:
            self._compose(["stop", *compose_services])
        except subprocess.CalledProcessError as exc:
            info(f"docker stack failed to stop via docker compose: exit={exc.returncode}")
        for spec in reversed(specs):
            self._stop_container_by_name(spec.container_name, spec.service)
        return [(spec, None) for spec in reversed(specs)]

    def status(self, spec: RunTargetSpec) -> ComposeStatus:
        return ComposeStatus(
            service=spec.service,
            state=docker_container_state(self.root, spec.container_name),
            container_name=spec.container_name,
            port=spec.port,
            internal_port=spec.internal_port,
        )

    def _start_gateway(self, spec: RunTargetSpec) -> None:
        if spec.port is None:
            raise RuntimeError("gateway compose target missing port")
        if docker_container_running(self.root, spec.container_name):
            mismatch_keys = self._gateway_config_mismatch_keys(spec.container_name)
            if not mismatch_keys:
                info(f"gateway already running: {spec.container_name} (port={spec.port})")
                return
            info(
                f"gateway config changed: {spec.container_name}; "
                f"reconciling {self._mismatch_text(mismatch_keys)}"
            )
        if not self._expected_port_available(spec.container_name, spec.port, SERVICE_GATEWAY):
            return
        try:
            self._compose(["up", "-d", "--build", spec.compose_service])
        except subprocess.CalledProcessError as exc:
            info(f"gateway failed to start via docker compose: exit={exc.returncode}")

    def _stop_gateway(self, spec: RunTargetSpec) -> None:
        if not docker_container_running(self.root, spec.container_name):
            info(f"gateway already stopped: {spec.container_name}")
            return
        try:
            self._compose(["stop", spec.compose_service])
            self._stop_container_by_name(spec.container_name, SERVICE_GATEWAY)
            info(f"gateway stopped: {spec.container_name}")
        except subprocess.CalledProcessError as exc:
            info(f"gateway failed to stop via docker compose: exit={exc.returncode}")

    def _stop_container_by_name(self, container_name: str, label: str) -> None:
        if not docker_container_running(self.root, container_name):
            return
        info(f"{label} still running after compose stop; stopping container by name: {container_name}")
        docker_stop_container(self.root, container_name)

    def _remove_container_by_name(self, container_name: str, label: str) -> None:
        if docker_container_state(self.root, container_name) == "missing":
            return
        self._stop_container_by_name(container_name, label)
        docker_remove_container(self.root, container_name)

    def _gateway_config_mismatch_keys(self, container_name: str) -> list[str]:
        expected = env_file_values(config.docker_env_path())
        current = docker_container_env(self.root, container_name)
        return sorted(key for key, value in expected.items() if current.get(key) != value)

    def _expected_port_available(self, container_name: str, port: int, label: str) -> bool:
        if not is_port_open(port):
            return True
        if port in docker_container_host_ports(self.root, container_name):
            return True
        info(
            f"{label} skipped: port {port} is already in use by another service. "
            "Stop the conflicting service before restarting this target."
        )
        return False

    def _compose(self, args: list[str]) -> None:
        compose_file = self.root / "docker" / "docker-compose.dev.yml"
        env_file = self.root / "docker" / ".generated" / "env"
        run(
            [
                "docker",
                "compose",
                "--project-name",
                "scene-map-platform-dev",
                "--env-file",
                str(env_file),
                "-f",
                str(compose_file),
                *args,
            ],
            cwd=self.root,
        )

    def _mismatch_text(self, keys: list[str]) -> str:
        if not keys:
            return "runtime env changed"
        preview = ", ".join(keys[:5])
        suffix = "" if len(keys) <= 5 else f", +{len(keys) - 5} more"
        return f"runtime env changed ({preview}{suffix})"

    def _find_gateway(self, specs: Sequence[RunTargetSpec]) -> RunTargetSpec | None:
        return next((spec for spec in specs if spec.compose_service == SERVICE_GATEWAY), None)
