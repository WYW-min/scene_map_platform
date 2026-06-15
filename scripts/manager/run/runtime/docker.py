from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from manager import config
from manager.common import run
from manager.common.constants import RuntimeKind, SERVICE_BACKEND, SERVICE_FRONTEND
from manager.run.runtime.base import RuntimeStatusProbe


@dataclass(frozen=True)
class DockerIdentifier:
    root: Path
    container_name: str


class DockerRuntimeProbe(RuntimeStatusProbe[DockerIdentifier]):
    kind = RuntimeKind.DOCKER

    def is_running(self, identifier: DockerIdentifier) -> bool:
        return docker_container_running(identifier.root, identifier.container_name)

    def state(self, identifier: DockerIdentifier) -> str:
        return docker_container_state(identifier.root, identifier.container_name)


def docker_container_running(root: Path, container_name: str) -> bool:
    return _docker_container_running(DockerIdentifier(root=root, container_name=container_name))


def _docker_container_running(identifier: DockerIdentifier) -> bool:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", identifier.container_name],
        cwd=identifier.root,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def docker_container_state(root: Path, container_name: str) -> str:
    return _docker_container_state(DockerIdentifier(root=root, container_name=container_name))


def _docker_container_state(identifier: DockerIdentifier) -> str:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Status}}", identifier.container_name],
        cwd=identifier.root,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return "missing"
    return result.stdout.strip() or "unknown"


def docker_container_env(root: Path, container_name: str) -> dict[str, str]:
    inspect = docker_container_inspect(root, container_name)
    if inspect is None:
        return {}
    values: dict[str, str] = {}
    for item in inspect.get("Config", {}).get("Env") or []:
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key] = value
    return values


def docker_container_host_ports(root: Path, container_name: str) -> set[int]:
    inspect = docker_container_inspect(root, container_name)
    if inspect is None:
        return set()
    ports: set[int] = set()
    bindings = inspect.get("HostConfig", {}).get("PortBindings") or {}
    for entries in bindings.values():
        for entry in entries or []:
            host_port = entry.get("HostPort")
            if not host_port:
                continue
            try:
                ports.add(int(host_port))
            except ValueError:
                continue
    return ports


def docker_stop_container(root: Path, container_name: str) -> None:
    run(["docker", "stop", container_name], cwd=root, check=False)


def docker_remove_container(root: Path, container_name: str) -> None:
    run(["docker", "rm", container_name], cwd=root, check=False)


def expected_docker_upstreams() -> dict[str, str]:
    return {
        "BACKEND_UPSTREAM": f"{SERVICE_BACKEND}:{config.BACKEND_CONTAINER_PORT}",
        "FRONTEND_UPSTREAM": f"{SERVICE_FRONTEND}:{config.FRONTEND_CONTAINER_PORT}",
    }


def ensure_docker_generated_upstreams() -> None:
    values = env_file_values(config.docker_env_path())
    mismatches = [
        f"{key}={values.get(key) or '-'}，期望 {expected}"
        for key, expected in expected_docker_upstreams().items()
        if values.get(key) != expected
    ]
    if not mismatches:
        return
    details = "；".join(mismatches)
    raise SystemExit(
        "--no-generate docker 不能复用本地热更新模式的 gateway upstream。"
        f"当前 docker/.generated/env 不匹配：{details}。"
        "请执行 `just start docker` 重新生成配置，或先执行 `just check-config` 后不要带 --no-generate 启动 docker。"
    )


def env_file_values(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        values[key] = value
    return values


def docker_container_inspect(root: Path, container_name: str) -> dict | None:
    result = subprocess.run(
        ["docker", "inspect", container_name],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    if not payload:
        return None
    return payload[0]
