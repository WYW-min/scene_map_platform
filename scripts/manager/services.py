from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

from . import config
from .command import info, run
from .docker import compose
from .http_utils import check_url
from .processes import (
    ManagedProcess,
    is_port_open,
    process_status,
    start_process,
    stop_process,
)

ROOT = Path(__file__).resolve().parents[2]
GENERATED_DIR = ROOT / ".generated"
LOG_DIR = ROOT / "logs"

PROCESS_TARGETS = ("backend", "frontend")
SERVICE_TARGETS = ("backend", "frontend", "nginx")


def _targets(target: str) -> tuple[str, ...]:
    if target == "all":
        return SERVICE_TARGETS
    if target in SERVICE_TARGETS:
        return (target,)
    raise SystemExit(f"Unknown target: {target}")


def _runtime_dir(mode: str) -> Path:
    return GENERATED_DIR / mode


def _log_dir(mode: str) -> Path:
    return LOG_DIR / mode


def _new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def _backend_spec(mode: str, cfg: dict) -> ManagedProcess:
    port = int(cfg["backend"]["port"])
    command = [
        "uv",
        "run",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        str(port),
    ]
    if mode == "dev":
        command.extend(["--reload", "--reload-dir", "app"])
    return ManagedProcess(
        name="backend",
        command=command,
        cwd=ROOT / "backend",
        port=port,
        env=config.merged_env(mode),
    )


def _frontend_spec(mode: str, cfg: dict) -> ManagedProcess:
    port = int(cfg["frontend"]["port"])
    return ManagedProcess(
        name="frontend",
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
        cwd=ROOT / "frontend",
        port=port,
        env=config.merged_env(mode),
    )


def _spec_for(mode: str, cfg: dict, target: str) -> ManagedProcess:
    if target == "backend":
        return _backend_spec(mode, cfg)
    if target == "frontend":
        return _frontend_spec(mode, cfg)
    raise SystemExit(f"Target is not a managed process: {target}")


def _nginx_container_name(cfg: dict, mode: str) -> str:
    nginx = cfg.get("nginx", {})
    if "container_name" in nginx:
        return str(nginx["container_name"])
    if mode == "prod":
        return "scene-map-platform-web"
    return f"scene-map-platform-nginx-{mode}"


def _nginx_service_name(mode: str) -> str:
    if mode == "prod":
        return "web"
    return "nginx"


def _docker_container_running(container_name: str) -> bool:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def _start_nginx(mode: str, cfg: dict) -> None:
    port = int(cfg["nginx"]["port"])
    container_name = _nginx_container_name(cfg, mode)
    if _docker_container_running(container_name):
        info(f"nginx already running: {container_name} (port={port})")
        return
    if is_port_open(port):
        info(
            f"nginx skipped: port {port} is already in use by an unmanaged service. "
            "Stop that service or change config/dev.toml before starting nginx."
        )
        return
    try:
        compose(ROOT, mode, ["up", "-d", _nginx_service_name(mode)])
    except subprocess.CalledProcessError as exc:
        info(f"nginx failed to start via docker compose: exit={exc.returncode}")


def _stop_nginx(mode: str, cfg: dict) -> None:
    container_name = _nginx_container_name(cfg, mode)
    if not _docker_container_running(container_name):
        info(f"nginx already stopped: {container_name}")
        return
    try:
        compose(ROOT, mode, ["stop", _nginx_service_name(mode)])
    except subprocess.CalledProcessError as exc:
        info(f"nginx failed to stop via docker compose: exit={exc.returncode}")


def _build_prod_frontend(cfg: dict) -> None:
    port = int(cfg["frontend"]["port"])
    stop_process("frontend", _runtime_dir("prod"), _log_dir("prod"), port)
    run(["npm", "run", "build"], cwd=ROOT / "frontend")
    info("frontend static assets built: frontend/dist")


def _status_line(mode: str, cfg: dict, target: str) -> None:
    if mode == "prod" and target == "frontend":
        dist_index = ROOT / "frontend" / "dist" / "index.html"
        state = "static-built" if dist_index.exists() else "static-missing"
        info(f"frontend: {state}, path={dist_index.relative_to(ROOT)}")
        return
    if target in PROCESS_TARGETS:
        port = int(cfg[target]["port"])
        current = process_status(target, _runtime_dir(mode), _log_dir(mode), port)
        pid_text = f", pid={current.pid}" if current.pid is not None else ""
        run_text = f", run_id={current.run_id}" if current.run_id else ""
        info(
            f"{target}: {current.state}{pid_text}{run_text}, port={current.port}, "
            f"log={current.log_path.relative_to(ROOT)}"
        )
        return
    if target == "nginx":
        port = int(cfg["nginx"]["port"])
        container_name = _nginx_container_name(cfg, mode)
        running = _docker_container_running(container_name)
        if running:
            state = "running"
        elif is_port_open(port):
            state = "unmanaged-listening"
        else:
            state = "stopped"
        info(f"nginx: {state}, container={container_name}, port={port}")


def _backend_test_args(suite: str, selector: str, target: str) -> list[str]:
    args = ["uv", "run", "pytest"]
    suite_path = f"tests/{suite}" if suite and target != "all" else ""
    if selector:
        if selector.endswith(".py") and suite_path and "/" not in selector:
            args.append(f"{suite_path}/{selector}")
        elif "/" in selector or selector.endswith(".py"):
            args.append(selector)
        else:
            if suite_path:
                args.append(suite_path)
            args.extend(["-k", selector])
    elif suite_path:
        args.append(suite_path)
    return args


def install(target: str) -> None:
    if target in ("all", "backend"):
        run(["uv", "sync"], cwd=ROOT / "backend")
    if target in ("all", "frontend"):
        run(["npm", "install"], cwd=ROOT / "frontend")
    if target not in ("all", "backend", "frontend"):
        raise SystemExit(f"Unknown install target: {target}")


def start(mode: str, target: str) -> None:
    env_path = config.render_env(mode)
    cfg = config.load_config(mode)
    targets = _targets(target)
    run_id = _new_run_id()
    has_managed_process = any(
        item in PROCESS_TARGETS and not (mode == "prod" and item == "frontend")
        for item in targets
    )
    info(f"Generated runtime env: {env_path.relative_to(ROOT)}")
    if has_managed_process:
        info(f"Generated run_id: {run_id}")
    for item in targets:
        if mode == "prod" and item == "frontend":
            _build_prod_frontend(cfg)
        elif item in PROCESS_TARGETS:
            spec = _spec_for(mode, cfg, item)
            current = start_process(spec, _runtime_dir(mode), _log_dir(mode), run_id)
            if current.state == "running":
                info(
                    f"{item} running: pid={current.pid}, run_id={current.run_id}, port={current.port}, "
                    f"log={current.log_path.relative_to(ROOT)}"
                )
            elif current.state == "unmanaged-listening":
                info(
                    f"{item} skipped: port {current.port} is already in use by an unmanaged process."
                )
            else:
                info(f"{item} did not reach running state; check {current.log_path.relative_to(ROOT)}")
        elif item == "nginx":
            _start_nginx(mode, cfg)
    status(mode, target)


def stop(mode: str, target: str) -> None:
    config.render_env(mode)
    cfg = config.load_config(mode)
    for item in reversed(_targets(target)):
        if item in PROCESS_TARGETS:
            port = int(cfg[item]["port"])
            current = stop_process(item, _runtime_dir(mode), _log_dir(mode), port)
            run_text = f", run_id={current.run_id}" if current.run_id else ""
            info(
                f"{item}: {current.state}{run_text}, port={current.port}, "
                f"log={current.log_path.relative_to(ROOT)}"
            )
        elif item == "nginx":
            _stop_nginx(mode, cfg)


def status(mode: str, target: str) -> None:
    cfg = config.load_config(mode)
    info(f"mode={mode}, target={target}")
    info(f"public_base_url={config.public_base_url(cfg)}")
    for item in _targets(target):
        _status_line(mode, cfg, item)


def test(target: str, suite: str, selector: str) -> None:
    if target in ("all", "backend"):
        args = _backend_test_args(suite, selector, target)
        env = os.environ.copy()
        if suite == "external" and target != "all":
            env["SCENE_MAP_RUN_EXTERNAL_TESTS"] = "1"
        run(args, cwd=ROOT / "backend", env=env)
    if target in ("all", "frontend"):
        run(["npm", "run", "typecheck"], cwd=ROOT / "frontend")
        args = ["npm", "run", "test"]
        filters: list[str] = []
        if suite and target != "all":
            filters.append(f"tests/{suite}")
        if selector:
            filters.append(selector)
        if filters:
            args.append("--")
            args.extend(filters)
        run(args, cwd=ROOT / "frontend")
    if target == "smoke":
        info("Smoke tests are reserved for the first runnable vertical slice.")


def health(mode: str) -> None:
    cfg = config.load_config(mode)
    url = f"{config.public_base_url(cfg)}/api/health"
    ok = check_url(url)
    info(f"{url} -> {'ok' if ok else 'unreachable'}")


def db_revision(message: str) -> None:
    run(["uv", "run", "alembic", "revision", "--autogenerate", "-m", message], cwd=ROOT / "backend")


def db_upgrade() -> None:
    run(["uv", "run", "alembic", "upgrade", "head"], cwd=ROOT / "backend")


def db_downgrade(revision: str) -> None:
    run(["uv", "run", "alembic", "downgrade", revision], cwd=ROOT / "backend")
