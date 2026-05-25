from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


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


def is_port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.2)
        return sock.connect_ex((host, port)) == 0


def is_pid_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_pid(pid_path: Path) -> int | None:
    if not pid_path.exists():
        return None
    raw = pid_path.read_text(encoding="utf-8").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _runtime_path(runtime_dir: Path) -> Path:
    return runtime_dir / "runtime.json"


def _legacy_metadata_path(runtime_dir: Path, name: str) -> Path:
    return runtime_dir / f"{name}.json"


def read_runtime(runtime_dir: Path) -> dict:
    path = _runtime_path(runtime_dir)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _write_runtime(runtime_dir: Path, data: dict) -> None:
    runtime_dir.mkdir(parents=True, exist_ok=True)
    path = _runtime_path(runtime_dir)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_process_metadata(runtime_dir: Path, name: str) -> dict:
    runtime = read_runtime(runtime_dir)
    processes = runtime.get("processes")
    if isinstance(processes, dict):
        metadata = processes.get(name)
        if isinstance(metadata, dict):
            return metadata
    legacy_path = _legacy_metadata_path(runtime_dir, name)
    if legacy_path.exists():
        try:
            data = json.loads(legacy_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}
    legacy_runtime = read_runtime(runtime_dir / "dev")
    legacy_processes = legacy_runtime.get("processes")
    if isinstance(legacy_processes, dict):
        metadata = legacy_processes.get(name)
        if isinstance(metadata, dict):
            return metadata
    return {}


def _update_process_metadata(runtime_dir: Path, name: str, metadata: dict) -> None:
    runtime = read_runtime(runtime_dir)
    processes = runtime.get("processes")
    if not isinstance(processes, dict):
        processes = {}
    processes[name] = metadata
    root = runtime_dir.parent
    runtime.pop("updated_at_epoch", None)
    runtime.pop("log_dir", None)
    runtime.pop("env_path", None)
    runtime.update(
        {
            "mode": runtime.get("mode", "dev"),
            "run_kind": runtime.get("run_kind", "local"),
            "backend_env_path": str(root / "backend" / ".generated" / "bootstrap.env"),
            "backend_config_path": runtime.get(
                "backend_config_path",
                str(root / "backend" / ".generated" / "backend.toml"),
            ),
            "frontend_env_path": str(root / "frontend" / ".generated" / "env"),
            "docker_env_path": str(root / "docker" / ".generated" / "env"),
            "runtime_path": str(_runtime_path(runtime_dir)),
            "run_id": metadata.get("run_id") or runtime.get("run_id"),
            "processes": processes,
            "runtime_updated_at_epoch": time.time(),
        }
    )
    _write_runtime(runtime_dir, runtime)


def _remove_process_metadata(runtime_dir: Path, name: str) -> None:
    runtime = read_runtime(runtime_dir)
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
        _write_runtime(runtime_dir, runtime)
    legacy_path = _legacy_metadata_path(runtime_dir, name)
    if legacy_path.exists():
        legacy_path.unlink()
    legacy_pid_path = runtime_dir / "dev" / f"{name}.pid"
    if legacy_pid_path.exists():
        legacy_pid_path.unlink()
    legacy_runtime_dir = runtime_dir / "dev"
    legacy_runtime = read_runtime(legacy_runtime_dir)
    legacy_processes = legacy_runtime.get("processes")
    if isinstance(legacy_processes, dict) and name in legacy_processes:
        legacy_processes.pop(name, None)
        legacy_runtime["processes"] = legacy_processes
        legacy_runtime["runtime_updated_at_epoch"] = time.time()
        _write_runtime(legacy_runtime_dir, legacy_runtime)


def _read_process_pid(runtime_dir: Path, name: str) -> int | None:
    metadata = _read_process_metadata(runtime_dir, name)
    pid = metadata.get("pid")
    if isinstance(pid, int):
        return pid
    pid = read_pid(runtime_dir / f"{name}.pid")
    if pid is not None:
        return pid
    return read_pid(runtime_dir / "dev" / f"{name}.pid")


def _status_log_path(name: str, runtime_dir: Path, log_root: Path) -> Path:
    metadata = _read_process_metadata(runtime_dir, name)
    raw_log_pattern = metadata.get("log_pattern")
    if isinstance(raw_log_pattern, str) and raw_log_pattern:
        return Path(raw_log_pattern.replace("*", "", 1))
    raw_log_path = metadata.get("current_log_path") or metadata.get("log_path")
    if isinstance(raw_log_path, str) and raw_log_path:
        return Path(raw_log_path)
    return log_root / f"{name}.log"


def _status_run_id(name: str, runtime_dir: Path) -> str | None:
    metadata = _read_process_metadata(runtime_dir, name)
    run_id = metadata.get("run_id")
    return run_id if isinstance(run_id, str) and run_id else None


def _sync_log_alias(log_root: Path, name: str, log_path: Path) -> None:
    log_root.mkdir(parents=True, exist_ok=True)
    alias_path = log_root / f"{name}.log"
    if alias_path == log_path:
        return
    if alias_path.exists() or alias_path.is_symlink():
        alias_path.unlink()
    target = os.path.relpath(log_path, alias_path.parent)
    alias_path.symlink_to(target)


def process_status(name: str, runtime_dir: Path, log_root: Path, port: int) -> ProcessStatus:
    pid = _read_process_pid(runtime_dir, name)
    log_path = _status_log_path(name, runtime_dir, log_root)
    run_id = _status_run_id(name, runtime_dir)
    running = pid is not None and is_pid_running(pid)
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


def start_process(
    spec: ManagedProcess,
    runtime_dir: Path,
    log_root: Path,
    run_id: str,
) -> ProcessStatus:
    runtime_dir.mkdir(parents=True, exist_ok=True)
    run_log_dir = log_root / run_id
    run_log_dir.mkdir(parents=True, exist_ok=True)
    pid_path = runtime_dir / f"{spec.name}.pid"
    legacy_metadata_path = _legacy_metadata_path(runtime_dir, spec.name)
    status = process_status(spec.name, runtime_dir, log_root, spec.port)
    if status.state == "running":
        _sync_log_alias(log_root, spec.name, status.log_path)
        return status
    if status.state == "unmanaged-listening":
        return status
    if pid_path.exists():
        pid_path.unlink()
    if legacy_metadata_path.exists():
        legacy_metadata_path.unlink()
    log_path = run_log_dir / f"{run_id}-{spec.name}.log"
    log_pattern = run_log_dir / f"{run_id}-{spec.name}*.log"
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
    _sync_log_alias(log_root, spec.name, log_path)
    _update_process_metadata(
        runtime_dir,
        spec.name,
        {
            "name": spec.name,
            "pid": process.pid,
            "port": spec.port,
            "run_id": run_id,
            "log_pattern": str(log_pattern),
            "started_at_epoch": time.time(),
        },
    )
    time.sleep(0.6)
    return process_status(spec.name, runtime_dir, log_root, spec.port)


def stop_process(name: str, runtime_dir: Path, log_root: Path, port: int) -> ProcessStatus:
    pid_path = runtime_dir / f"{name}.pid"
    current = process_status(name, runtime_dir, log_root, port)
    pid = current.pid
    if pid is None or not is_pid_running(pid):
        if pid_path.exists():
            pid_path.unlink()
        _remove_process_metadata(runtime_dir, name)
        return process_status(name, runtime_dir, log_root, port)
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    for _ in range(20):
        if not is_pid_running(pid):
            break
        time.sleep(0.1)
    if is_pid_running(pid):
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if pid_path.exists():
        pid_path.unlink()
    _remove_process_metadata(runtime_dir, name)
    return ProcessStatus(
        name=name,
        state="stopped",
        pid=None,
        port=port,
        port_open=is_port_open(port),
        log_path=current.log_path,
        run_id=current.run_id,
    )
