from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from manager.common import is_port_open
from manager.common.constants import RunMode, RuntimeKind
from manager.run.runtime.base import RuntimeStatusProbe


@dataclass(frozen=True)
class ManagedProcess:
    name: str
    command: Sequence[str]
    cwd: Path
    port: int
    env: dict[str, str]


@dataclass(frozen=True)
class ProcessStatus:
    name: str
    state: str
    pid: int | None
    port: int
    port_open: bool
    log_path: Path
    run_id: str | None


@dataclass(frozen=True)
class ProcessIdentifier:
    service: str
    port: int
    runtime_dir: Path
    log_dir: Path


class ProcessRuntimeProbe(RuntimeStatusProbe[ProcessIdentifier]):
    kind = RuntimeKind.PROCESS

    def is_running(self, identifier: ProcessIdentifier) -> bool:
        return self.status(identifier).state == "running"

    def state(self, identifier: ProcessIdentifier) -> str:
        return self.status(identifier).state

    def status(self, identifier: ProcessIdentifier) -> ProcessStatus:
        return ProcessSupervisor(
            runtime_dir=identifier.runtime_dir,
            log_dir=identifier.log_dir,
        ).status(identifier.service, identifier.port)


class ProcessSupervisor:
    def __init__(
        self,
        *,
        runtime_dir: Path,
        log_dir: Path,
        run_id: str = "",
    ) -> None:
        self.runtime_dir = runtime_dir
        self.log_dir = log_dir
        self.run_id = run_id

    def status(self, name: str, port: int) -> ProcessStatus:
        pid = self._read_process_pid(name)
        log_path = self._status_log_path(name)
        run_id = self._status_run_id(name)
        running = pid is not None and self._is_pid_running(pid)
        port_open = is_port_open(port)
        if running:
            state = "running"
        elif port_open:
            state = "unmanaged-listening"
        else:
            state = "stopped"
        return ProcessStatus(
            name=name,
            state=state,
            pid=pid if running else None,
            port=port,
            port_open=port_open,
            log_path=log_path,
            run_id=run_id if running else None,
        )

    def start(self, spec: ManagedProcess) -> ProcessStatus:
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        run_log_dir = self.log_dir / self.run_id
        run_log_dir.mkdir(parents=True, exist_ok=True)
        status = self.status(spec.name, spec.port)
        if status.state == "running":
            self._sync_log_alias(spec.name, status.log_path)
            return status
        if status.state == "unmanaged-listening":
            return status
        log_path = run_log_dir / f"{self.run_id}-{spec.name}.log"
        log_pattern = run_log_dir / f"{self.run_id}-{spec.name}*.log"
        log_file = log_path.open("ab")
        env = {
            **spec.env,
            "SCENE_MAP_PROCESS_LOG": str(log_path),
            "SCENE_MAP_PROCESS_LOG_DIR": str(run_log_dir),
            "SCENE_MAP_PROCESS_LOG_PATTERN": str(log_pattern),
        }
        process = subprocess.Popen(
            list(spec.command),
            cwd=spec.cwd,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self._sync_log_alias(spec.name, log_path)
        self._update_process_metadata(
            spec.name,
            {
                "name": spec.name,
                "pid": process.pid,
                "port": spec.port,
                "run_id": self.run_id,
                "log_pattern": str(log_pattern),
                "started_at_epoch": time.time(),
            },
        )
        time.sleep(0.6)
        return self.status(spec.name, spec.port)

    def stop(self, name: str, port: int) -> ProcessStatus:
        current = self.status(name, port)
        pid = current.pid
        if pid is None or not self._is_pid_running(pid):
            self._remove_process_metadata(name)
            return self.status(name, port)
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(20):
            if not self._is_pid_running(pid):
                break
            time.sleep(0.1)
        if self._is_pid_running(pid):
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self._remove_process_metadata(name)
        return ProcessStatus(
            name=name,
            state="stopped",
            pid=None,
            port=port,
            port_open=is_port_open(port),
            log_path=current.log_path,
            run_id=current.run_id,
        )

    def _runtime_path(self) -> Path:
        return self.runtime_dir / "runtime.json"

    def read_runtime(self, runtime_dir: Path | None = None) -> dict:
        path = (runtime_dir or self.runtime_dir) / "runtime.json"
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _write_runtime(self, runtime_dir: Path, data: dict) -> None:
        runtime_dir.mkdir(parents=True, exist_ok=True)
        path = runtime_dir / "runtime.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _read_process_metadata(self, name: str) -> dict:
        runtime = self.read_runtime()
        processes = runtime.get("processes")
        if isinstance(processes, dict):
            metadata = processes.get(name)
            if isinstance(metadata, dict):
                return metadata
        return {}

    def _update_process_metadata(self, name: str, metadata: dict) -> None:
        runtime = self.read_runtime()
        processes = runtime.get("processes")
        if not isinstance(processes, dict):
            processes = {}
        processes[name] = metadata
        root = self.runtime_dir.parent
        runtime.pop("updated_at_epoch", None)
        runtime.pop("log_dir", None)
        runtime.pop("env_path", None)
        runtime.update(
            {
                "mode": runtime.get("mode", "dev"),
                "run_kind": runtime.get("run_kind", RunMode.LOCAL.value),
                "backend_env_path": str(root / "backend" / ".generated" / "bootstrap.env"),
                "backend_config_path": runtime.get(
                    "backend_config_path",
                    str(root / "backend" / ".generated" / "backend.toml"),
                ),
                "frontend_env_path": str(root / "frontend" / ".generated" / "env"),
                "docker_env_path": str(root / "docker" / ".generated" / "env"),
                "runtime_path": str(self._runtime_path()),
                "run_id": metadata.get("run_id") or runtime.get("run_id"),
                "processes": processes,
                "runtime_updated_at_epoch": time.time(),
            }
        )
        self._write_runtime(self.runtime_dir, runtime)

    def _remove_process_metadata(self, name: str) -> None:
        runtime = self.read_runtime()
        processes = runtime.get("processes")
        if isinstance(processes, dict):
            processes.pop(name, None)
            runtime["processes"] = processes
            runtime.pop("updated_at_epoch", None)
            runtime.pop("log_dir", None)
            runtime["runtime_updated_at_epoch"] = time.time()
            if processes:
                run_ids = {
                    item.get("run_id")
                    for item in processes.values()
                    if isinstance(item, dict) and item.get("run_id")
                }
                if len(run_ids) == 1:
                    runtime["run_id"] = next(iter(run_ids))
            self._write_runtime(self.runtime_dir, runtime)

    def _read_process_pid(self, name: str) -> int | None:
        metadata = self._read_process_metadata(name)
        pid = metadata.get("pid")
        if isinstance(pid, int):
            return pid
        return None

    def _status_log_path(self, name: str) -> Path:
        metadata = self._read_process_metadata(name)
        raw_log_pattern = metadata.get("log_pattern")
        if isinstance(raw_log_pattern, str) and raw_log_pattern:
            return Path(raw_log_pattern.replace("*", "", 1))
        raw_log_path = metadata.get("current_log_path") or metadata.get("log_path")
        if isinstance(raw_log_path, str) and raw_log_path:
            return Path(raw_log_path)
        return self.log_dir / f"{name}.log"

    def _status_run_id(self, name: str) -> str | None:
        metadata = self._read_process_metadata(name)
        run_id = metadata.get("run_id")
        return run_id if isinstance(run_id, str) and run_id else None

    def _sync_log_alias(self, name: str, log_path: Path) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)
        alias_path = self.log_dir / f"{name}.log"
        if alias_path == log_path:
            return
        if alias_path.exists() or alias_path.is_symlink():
            alias_path.unlink()
        target = os.path.relpath(log_path, alias_path.parent)
        alias_path.symlink_to(target)

    def _is_pid_running(self, pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True


def process_status(name: str, runtime_dir: Path, log_root: Path, port: int) -> ProcessStatus:
    return ProcessRuntimeProbe().status(
        ProcessIdentifier(
            service=name,
            port=port,
            runtime_dir=runtime_dir,
            log_dir=log_root,
        )
    )
