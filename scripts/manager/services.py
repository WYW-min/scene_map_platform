from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import monotonic
from urllib.parse import urlparse

from . import config
from .command import info, run
from .docker import compose
from .env_schema import check_env_contract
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
RETIRED_MODES = {"test", "prod"}
CONFIG_MODE = config.CONFIG_MODE
RUN_KINDS = {"local", "docker"}

CLEAR_PATHS = (
    GENERATED_DIR,
    ROOT / "backend" / ".generated",
    ROOT / "frontend" / ".generated",
    ROOT / "docker" / ".generated",
    LOG_DIR,
    ROOT / "playwright-report",
    ROOT / "test-results",
    ROOT / "frontend" / "test-results",
    ROOT / "frontend" / "dist",
    ROOT / "frontend" / ".vite",
    ROOT / ".pytest_cache",
    ROOT / ".mypy_cache",
    ROOT / ".ruff_cache",
    ROOT / "backend" / ".pytest_cache",
    ROOT / "backend" / ".mypy_cache",
    ROOT / "backend" / ".ruff_cache",
    ROOT / "frontend" / ".pytest_cache",
    ROOT / "frontend" / ".mypy_cache",
    ROOT / "frontend" / ".ruff_cache",
)

SKIP_CLEAR_DIRS = {
    ROOT / ".git",
    ROOT / ".venv",
    ROOT / "backend" / ".venv",
    ROOT / "frontend" / "node_modules",
}


@dataclass(frozen=True)
class TestCategoryResult:
    name: str
    status: str
    duration_seconds: float = 0.0
    exit_code: int | None = None
    detail: str = ""
    passed_items: int | None = None
    total_items: int | None = None
    skipped_items: int = 0
    failed_items: int = 0


@dataclass(frozen=True)
class TestItemCounts:
    passed: int
    total: int
    skipped: int = 0
    failed: int = 0


@dataclass(frozen=True)
class ManagedApp:
    backend_process: subprocess.Popen[str] | None
    frontend_process: subprocess.Popen[str] | None
    base_url: str
    backend_url: str


def _targets(target: str) -> tuple[str, ...]:
    if target == "all":
        return SERVICE_TARGETS
    if target in SERVICE_TARGETS:
        return (target,)
    raise SystemExit(f"Unknown target: {target}")


def _runtime_dir() -> Path:
    return GENERATED_DIR


def _log_dir() -> Path:
    return LOG_DIR


def _new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def _backend_spec(cfg: dict) -> ManagedProcess:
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
    command.extend(["--reload", "--reload-dir", "app"])
    return ManagedProcess(
        name="backend",
        command=command,
        cwd=ROOT / "backend",
        port=port,
        env=config.merged_env(CONFIG_MODE, run_kind="local"),
    )


def _frontend_spec(cfg: dict) -> ManagedProcess:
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
        env=config.merged_env(CONFIG_MODE, target="frontend", run_kind="local"),
    )


def _spec_for(cfg: dict, target: str) -> ManagedProcess:
    if target == "backend":
        return _backend_spec(cfg)
    if target == "frontend":
        return _frontend_spec(cfg)
    raise SystemExit(f"Target is not a managed process: {target}")


def _gateway_container_name(cfg: dict) -> str:
    nginx = cfg.get("nginx", {})
    if "container_name" in nginx:
        return str(nginx["container_name"])
    return "scene-map-platform-gateway-dev"


def _backend_container_name(cfg: dict) -> str:
    backend = cfg.get("backend", {})
    return str(backend.get("container_name", "scene-map-platform-backend-dev"))


def _frontend_container_name(cfg: dict) -> str:
    frontend = cfg.get("frontend", {})
    return str(frontend.get("container_name", "scene-map-platform-frontend-dev"))


def _gateway_service_name() -> str:
    return "gateway"


def _docker_container_running(container_name: str) -> bool:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Running}}", container_name],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"


def _docker_container_inspect(container_name: str) -> dict | None:
    result = subprocess.run(
        ["docker", "inspect", container_name],
        cwd=ROOT,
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


def _compose_project_name() -> str:
    return "scene-map-platform-dev"


def _docker_container_compose_project(container_name: str) -> str | None:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return None
    labels = inspect.get("Config", {}).get("Labels") or {}
    return labels.get("com.docker.compose.project")


def _docker_container_env(container_name: str) -> dict[str, str]:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return {}
    values: dict[str, str] = {}
    for item in inspect.get("Config", {}).get("Env") or []:
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key] = value
    return values


def _docker_container_host_ports(container_name: str) -> set[int]:
    inspect = _docker_container_inspect(container_name)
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


def _stop_container_by_name(container_name: str, label: str) -> None:
    if not _docker_container_running(container_name):
        return
    info(f"{label} still running after compose stop; stopping container by name: {container_name}")
    run(["docker", "stop", container_name], cwd=ROOT, check=False)


def _remove_legacy_compose_container(container_name: str, label: str) -> bool:
    inspect = _docker_container_inspect(container_name)
    if inspect is None:
        return False
    expected_project = _compose_project_name()
    actual_project = _docker_container_compose_project(container_name)
    if actual_project == expected_project:
        return False
    project_text = actual_project or "-"
    info(
        f"{label} found existing container outside current compose project: "
        f"{container_name} (compose_project={project_text}); recreating"
    )
    _stop_container_by_name(container_name, label)
    run(["docker", "rm", container_name], cwd=ROOT, check=False)
    return True


def _remove_legacy_gateway_names(mode: str, current_name: str) -> None:
    legacy_names = (
        "scene-map-platform-nginx-dev",
        "scene-map-platform-web-test",
        "scene-map-platform-nginx-test",
        "scene-map-platform-web",
        "scene-map-platform-nginx-prod",
        "scene-map-platform-gateway-test",
        "scene-map-platform-gateway",
    )
    for name in legacy_names:
        if name == current_name or _docker_container_state(name) == "missing":
            continue
        info(f"gateway found legacy container: {name}; recreating with {current_name}")
        _stop_container_by_name(name, "gateway")
        run(["docker", "rm", name], cwd=ROOT, check=False)


def _env_file_values(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        key, value = raw.split("=", 1)
        values[key] = value
    return values


def _gateway_config_mismatch_keys(container_name: str) -> list[str]:
    expected = _env_file_values(config.docker_env_path())
    current = _docker_container_env(container_name)
    return sorted(key for key, value in expected.items() if current.get(key) != value)


def _mismatch_text(keys: list[str]) -> str:
    if not keys:
        return "runtime env changed"
    preview = ", ".join(keys[:5])
    suffix = "" if len(keys) <= 5 else f", +{len(keys) - 5} more"
    return f"runtime env changed ({preview}{suffix})"


def _expected_port_available(container_name: str, port: int, label: str) -> bool:
    if not is_port_open(port):
        return True
    if port in _docker_container_host_ports(container_name):
        return True
    info(
        f"{label} skipped: port {port} is already in use by another service. "
        "Stop the conflicting service before restarting this target."
    )
    return False


def _docker_container_state(container_name: str) -> str:
    result = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.Status}}", container_name],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        return "missing"
    return result.stdout.strip() or "unknown"


def _start_gateway(cfg: dict) -> None:
    port = int(cfg["nginx"]["port"])
    container_name = _gateway_container_name(cfg)
    _remove_legacy_gateway_names(CONFIG_MODE, container_name)
    legacy_removed = _remove_legacy_compose_container(container_name, "gateway")
    if not legacy_removed and _docker_container_running(container_name):
        mismatch_keys = _gateway_config_mismatch_keys(container_name)
        if not mismatch_keys:
            info(f"gateway already running: {container_name} (port={port})")
            return
        info(f"gateway config changed: {container_name}; reconciling {_mismatch_text(mismatch_keys)}")
    if not _expected_port_available(container_name, port, "gateway"):
        return
    try:
        compose(ROOT, ["up", "-d", "--build", _gateway_service_name()])
    except subprocess.CalledProcessError as exc:
        info(f"gateway failed to start via docker compose: exit={exc.returncode}")


def _stop_gateway(cfg: dict) -> None:
    container_name = _gateway_container_name(cfg)
    if not _docker_container_running(container_name):
        info(f"gateway already stopped: {container_name}")
        return
    try:
        compose(ROOT, ["stop", _gateway_service_name()])
        _stop_container_by_name(container_name, "gateway")
        info(f"gateway stopped: {container_name}")
    except subprocess.CalledProcessError as exc:
        info(f"gateway failed to stop via docker compose: exit={exc.returncode}")


def _start_docker_stack(cfg: dict) -> None:
    for label, container_name in (
        ("backend", _backend_container_name(cfg)),
        ("frontend", _frontend_container_name(cfg)),
        ("gateway", _gateway_container_name(cfg)),
    ):
        _remove_legacy_compose_container(container_name, label)
    gateway_port = int(cfg["nginx"]["port"])
    if not _expected_port_available(_gateway_container_name(cfg), gateway_port, "gateway"):
        return
    try:
        compose(ROOT, ["up", "-d", "--build", "backend", "frontend", "gateway"])
    except subprocess.CalledProcessError as exc:
        info(f"docker stack failed to start via docker compose: exit={exc.returncode}")


def _stop_docker_stack(cfg: dict) -> None:
    try:
        compose(ROOT, ["stop", "gateway", "frontend", "backend"])
    except subprocess.CalledProcessError as exc:
        info(f"docker stack failed to stop via docker compose: exit={exc.returncode}")
    for label, container_name in (
        ("gateway", _gateway_container_name(cfg)),
        ("frontend", _frontend_container_name(cfg)),
        ("backend", _backend_container_name(cfg)),
    ):
        _stop_container_by_name(container_name, label)


def _docker_status_line(cfg: dict, target: str) -> None:
    if target == "backend":
        container_name = _backend_container_name(cfg)
        port = int(cfg["backend"]["port"])
        env_port = _docker_container_env(container_name).get("BACKEND_LISTEN_PORT")
        state = _docker_container_state(container_name)
        detail = ""
        if state == "running" and env_port != str(port):
            detail = f", env BACKEND_LISTEN_PORT={env_port or '-'}"
            state = "running(config-mismatch)"
        info(f"backend: {state}, container={container_name}, port={port}{detail}")
        return
    if target == "frontend":
        container_name = _frontend_container_name(cfg)
        port = int(cfg.get("frontend", {}).get("container_port", 8080))
        env_port = _docker_container_env(container_name).get("FRONTEND_STATIC_SERVER_PORT")
        state = _docker_container_state(container_name)
        detail = ""
        if state == "running" and env_port != str(port):
            detail = f", env FRONTEND_STATIC_SERVER_PORT={env_port or '-'}"
            state = "running(config-mismatch)"
        info(f"frontend: {state}, container={container_name}, port={port}{detail}")
        return
    if target == "nginx":
        port = int(cfg["nginx"]["port"])
        container_name = _gateway_container_name(cfg)
        running = _docker_container_running(container_name)
        detail = ""
        if running:
            state = "running"
            published_ports = _docker_container_host_ports(container_name)
            env_port = _docker_container_env(container_name).get("NGINX_PORT")
            mismatches: list[str] = []
            if env_port != str(port):
                mismatches.append(f"env NGINX_PORT={env_port or '-'}")
            if port not in published_ports:
                ports_text = ",".join(str(item) for item in sorted(published_ports)) or "-"
                mismatches.append(f"published={ports_text}")
            if mismatches:
                state = "running(config-mismatch)"
                detail = f", {'; '.join(mismatches)}"
        elif is_port_open(port):
            state = "unmanaged-listening"
        else:
            state = "stopped"
        info(f"nginx: {state}, container={container_name}, port={port}{detail}")


def _local_status_line(cfg: dict, target: str) -> None:
    if target in PROCESS_TARGETS:
        port = int(cfg[target]["port"])
        current = process_status(target, _runtime_dir(), _log_dir(), port)
        pid_text = f", pid={current.pid}" if current.pid is not None else ""
        run_text = f", run_id={current.run_id}" if current.run_id else ""
        info(
            f"{target}: {current.state}{pid_text}{run_text}, port={current.port}, "
            f"log={current.log_path.relative_to(ROOT)}"
        )
        return
    if target == "nginx":
        port = int(cfg["nginx"]["port"])
        container_name = _gateway_container_name(cfg)
        running = _docker_container_running(container_name)
        detail = ""
        if running:
            state = "running"
            published_ports = _docker_container_host_ports(container_name)
            env_port = _docker_container_env(container_name).get("NGINX_PORT")
            mismatches: list[str] = []
            if env_port != str(port):
                mismatches.append(f"env NGINX_PORT={env_port or '-'}")
            if port not in published_ports:
                ports_text = ",".join(str(item) for item in sorted(published_ports)) or "-"
                mismatches.append(f"published={ports_text}")
            if mismatches:
                state = "running(config-mismatch)"
                detail = f", {'; '.join(mismatches)}"
        elif is_port_open(port):
            state = "unmanaged-listening"
        else:
            state = "stopped"
        info(f"nginx: {state}, container={container_name}, port={port}{detail}")


def _backend_test_args(
    suite: str,
    selector: str,
    target: str,
    extra_args: list[str] | None = None,
) -> list[str]:
    args = ["uv", "run", "pytest"]
    extra_args = list(extra_args or [])
    if suite == "--":
        suite = ""
    elif suite.startswith("-"):
        extra_args = [suite, *([selector] if selector else []), *extra_args]
        suite = ""
        selector = ""
    if target == "backend" and not suite:
        args.append("--ignore=tests/external")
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
    args.extend(extra_args)
    return args


def _backend_mode_and_args(
    suite: str,
    selector: str,
    passthrough_args: list[str],
) -> tuple[str, str, str, list[str]]:
    mode = os.environ.get("SCENE_MAP_TEST_MODE") or os.environ.get("PW_TEST_MODE") or "dev"
    args = list(passthrough_args)

    if suite and _config_mode_exists(suite):
        mode = suite
        suite = selector
        selector = ""
        if args:
            selector = args[0]
            args = args[1:]
    elif suite in RETIRED_MODES:
        raise SystemExit(
            "Local automated tests only support dev. "
            "Formal test/prod deployments are validated outside this manager."
        )

    if not _config_mode_exists(mode):
        raise SystemExit(
            f"Unknown backend test mode: {mode}. Available modes: {_available_config_modes()}"
        )
    return mode, suite, selector, args


def _clean_passthrough_args(extra_args: list[str] | None) -> list[str]:
    if not extra_args:
        return []
    if extra_args[0] == "--":
        return extra_args[1:]
    return extra_args


def _config_mode_exists(mode: str) -> bool:
    return (ROOT / "config" / f"{mode}.toml").exists()


def _available_config_modes() -> str:
    preferred = ["dev"]
    existing = {item.stem for item in (ROOT / "config").glob("*.toml")}
    modes = [item for item in preferred if item in existing]
    modes.extend(sorted(existing - set(modes)))
    return ", ".join(modes)


def _playwright_mode_and_filters(
    suite: str,
    selector: str,
    passthrough_args: list[str],
) -> tuple[str, list[str], list[str]]:
    mode = os.environ.get("SCENE_MAP_TEST_MODE") or os.environ.get("PW_TEST_MODE") or "dev"
    filters: list[str] = []
    args = list(passthrough_args)

    if suite:
        if _config_mode_exists(suite):
            mode = suite
            if selector:
                filters.append(selector)
        elif suite in RETIRED_MODES:
            raise SystemExit(
                "Playwright tests only support local dev. "
                "Formal test/prod deployments are not test targets for this manager."
            )
        elif suite == "--":
            pass
        elif suite.startswith("-"):
            args = [suite, *([selector] if selector else []), *args]
        else:
            filters.append(suite)
            if selector:
                filters.append(selector)
    elif selector:
        filters.append(selector)

    if not _config_mode_exists(mode):
        raise SystemExit(
            f"Unknown test mode: {mode}. Available modes: {_available_config_modes()}"
        )
    return mode, filters, args


def _test_all_mode(suite: str, selector: str) -> str:
    mode = os.environ.get("SCENE_MAP_TEST_MODE") or os.environ.get("PW_TEST_MODE") or "dev"
    if suite:
        if _config_mode_exists(suite):
            mode = suite
        elif suite in RETIRED_MODES:
            raise SystemExit(
                "Local automated tests only support dev. "
                "Formal test/prod deployments are not test targets for this manager."
            )
        elif suite == "--" or suite.startswith("-"):
            pass
        else:
            raise SystemExit(
                f"Unknown test mode for `test all`: {suite}. "
                f"Available modes: {_available_config_modes()}"
            )
    if selector and not selector.startswith("-"):
        raise SystemExit("`test all` only accepts optional passthrough args after `--`.")
    if not _config_mode_exists(mode):
        raise SystemExit(
            f"Unknown test mode: {mode}. Available modes: {_available_config_modes()}"
        )
    return mode


def _playwright_env(mode: str) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env.pop("NO_COLOR", None)
    env["SCENE_MAP_TEST_MODE"] = mode
    env["PW_TEST_MODE"] = mode
    env["SCENE_MAP_AUTH_PROVIDER"] = "unified"
    env["SCENE_MAP_DATASOURCE_PROVIDER"] = "clickhouse"
    return env


def _external_base_url(mode: str) -> str:
    if os.environ.get("PW_BASE_URL"):
        return os.environ["PW_BASE_URL"].rstrip("/")
    return os.environ.get("SCENE_MAP_CONNECTIVITY_BASE_URL", "http://127.0.0.1:18080").rstrip("/")


def _start_managed_test_app(mode: str) -> ManagedApp:
    backend_url = _external_base_url(mode)
    base_url = backend_url
    backend_port = _url_port(backend_url)
    if is_port_open(backend_port):
        raise SystemExit(
            f"Cannot run managed connectivity check: port {backend_port} is in use"
        )
    config.render_env(mode, run_kind="local")
    backend_command = (
        "cd backend && set -a && source .generated/env && set +a && "
        "SCENE_MAP_AUTH_PROVIDER=unified "
        "SCENE_MAP_DATASOURCE_PROVIDER=clickhouse "
        f"SCENE_MAP_TEST_MODE={mode} "
        f"uv run uvicorn app.main:app --host 127.0.0.1 --port {backend_port}"
    )
    backend_process = subprocess.Popen(
        ["bash", "-lc", backend_command],
        cwd=ROOT,
        env=_playwright_env(mode),
        text=True,
    )
    try:
        _wait_for_url(f"{backend_url}/api/health", timeout_seconds=120)
    except Exception:
        _stop_managed_test_app(ManagedApp(backend_process, None, base_url, backend_url))
        raise
    return ManagedApp(backend_process, None, base_url, backend_url)


def _url_port(url: str) -> int:
    parsed = urlparse(url)
    if parsed.port is not None:
        return parsed.port
    if parsed.scheme == "http":
        return 80
    if parsed.scheme == "https":
        return 443
    raise SystemExit(f"Cannot infer port from URL: {url}")


def _stop_managed_test_app(app: ManagedApp | None) -> None:
    if app is None:
        return
    for process in (app.frontend_process, app.backend_process):
        if process is None or process.poll() is not None:
            continue
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def _wait_for_url(url: str, timeout_seconds: float) -> None:
    started_at = monotonic()
    while monotonic() - started_at < timeout_seconds:
        if check_url(url, timeout=2):
            return
    raise RuntimeError(f"Timed out waiting for {url}")


def _external_connectivity_steps(mode: str, base_url: str) -> list[tuple[list[str], Path, dict[str, str] | None]]:
    env = _playwright_env(mode)
    env["APP_PUBLIC_BASE_URL"] = base_url
    env["PW_BASE_URL"] = base_url
    return [
        (
            [
                "uv",
                "run",
                "python",
                "tests/external_connectivity.py",
                "--base-url",
                base_url,
                "--dependencies-only",
            ],
            ROOT,
            env,
        )
    ]


def _playwright_test_args(
    target: str,
    filters: list[str] | None = None,
    passthrough_args: list[str] | None = None,
) -> list[str]:
    args = ["npm", "run", f"test:{target}"]
    filters = filters or []
    passthrough_args = passthrough_args or []
    if filters or passthrough_args:
        args.append("--")
        args.extend(filters)
        args.extend(passthrough_args)
    return args


def _strip_ansi(value: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", value)


def _counts_from_line(line: str, kinds: set[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for match in re.finditer(r"(\d+)\s+([A-Za-z]+)", line):
        kind = match.group(2).lower()
        if kind in kinds:
            counts[kind] = counts.get(kind, 0) + int(match.group(1))
    return counts


def _counts_from_named_counts(counts: dict[str, int]) -> TestItemCounts | None:
    passed = counts.get("passed", 0)
    skipped = counts.get("skipped", 0)
    failed = counts.get("failed", 0) + counts.get("error", 0) + counts.get("errors", 0)
    total = passed + skipped + failed
    if total == 0:
        return None
    return TestItemCounts(passed=passed, total=total, skipped=skipped, failed=failed)


def _parse_pytest_counts(output: str) -> TestItemCounts | None:
    parsed: TestItemCounts | None = None
    kinds = {"passed", "failed", "skipped", "error", "errors"}
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line)
        if " in " not in line:
            continue
        if not any(f" {kind}" in line for kind in kinds):
            continue
        counts = _counts_from_line(line, kinds)
        parsed = _counts_from_named_counts(counts) or parsed
    return parsed


def _parse_vitest_counts(output: str) -> TestItemCounts | None:
    parsed: TestItemCounts | None = None
    kinds = {"passed", "failed", "skipped"}
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line)
        if not re.search(r"\bTests\b", line) or "Test Files" in line:
            continue
        counts = _counts_from_line(line, kinds)
        total_match = re.search(r"\((\d+)\)", line)
        if total_match and "passed" in counts:
            total = int(total_match.group(1))
            skipped = counts.get("skipped", 0)
            failed = counts.get("failed", 0)
            parsed = TestItemCounts(
                passed=counts.get("passed", 0),
                total=total,
                skipped=skipped,
                failed=failed,
            )
        else:
            parsed = _counts_from_named_counts(counts) or parsed
    return parsed


def _parse_playwright_counts(output: str) -> TestItemCounts | None:
    counts = {"passed": 0, "failed": 0, "skipped": 0}
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line).strip()
        match = re.match(r"^(\d+)\s+(passed|failed|skipped)\b", line)
        if match:
            counts[match.group(2)] += int(match.group(1))
    return _counts_from_named_counts(counts)


def _parse_external_counts(output: str) -> TestItemCounts | None:
    dependency_total = 0
    dependency_passed = 0
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line).strip()
        match = re.match(r"^\[external\]\s+([A-Za-z0-9_-]+):\s+([A-Za-z]+)", line)
        if match and match.group(1) not in {"service", "dependencies", "overall"}:
            dependency_total += 1
            if match.group(2).lower() in {"healthy", "pass", "ok"}:
                dependency_passed += 1
    if dependency_total:
        failed = dependency_total - dependency_passed
        return TestItemCounts(
            passed=dependency_passed,
            total=dependency_total,
            failed=failed,
        )

    check_total = 0
    check_passed = 0
    for raw_line in output.splitlines():
        line = _strip_ansi(raw_line).strip()
        match = re.match(r"^\[external\]\s+(service|dependencies):\s+(PASS|FAIL)", line)
        if not match:
            continue
        check_total += 1
        if match.group(2) == "PASS":
            check_passed += 1
    if check_total:
        return TestItemCounts(
            passed=check_passed,
            total=check_total,
            failed=check_total - check_passed,
        )
    return None


def _parse_test_item_counts(cmd: list[str], output: str) -> TestItemCounts | None:
    command_text = " ".join(cmd)
    if "external_connectivity.py" in command_text:
        return _parse_external_counts(output)
    if "pytest" in cmd:
        return _parse_pytest_counts(output)
    if "test:smoke" in command_text or "test:e2e" in command_text:
        return _parse_playwright_counts(output)
    if "npm" in cmd and "test" in cmd:
        return _parse_vitest_counts(output)
    return None


def _run_test_command(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str] | None,
) -> tuple[int, str]:
    print(f"$ {' '.join(cmd)}", flush=True)
    process = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=1,
    )
    output_parts: list[str] = []
    if process.stdout is not None:
        for line in process.stdout:
            print(line, end="", flush=True)
            output_parts.append(line)
    return process.wait(), "".join(output_parts)


def _run_test_steps(
    name: str,
    steps: list[tuple[list[str], Path, dict[str, str] | None]],
) -> TestCategoryResult:
    started_at = monotonic()
    exit_code = 0
    passed_items = 0
    total_items = 0
    skipped_items = 0
    failed_items = 0
    for cmd, cwd, env in steps:
        returncode, output = _run_test_command(cmd, cwd, env)
        if returncode != 0 and exit_code == 0:
            exit_code = returncode
        counts = _parse_test_item_counts(cmd, output)
        if counts is None:
            counts = TestItemCounts(
                passed=1 if returncode == 0 else 0,
                total=1,
                failed=0 if returncode == 0 else 1,
            )
        passed_items += counts.passed
        total_items += counts.total
        skipped_items += counts.skipped
        failed_items += counts.failed
    duration = monotonic() - started_at
    status = "passed" if exit_code == 0 else "failed"
    return TestCategoryResult(
        name=name,
        status=status,
        duration_seconds=duration,
        exit_code=exit_code,
        passed_items=passed_items,
        total_items=total_items,
        skipped_items=skipped_items,
        failed_items=failed_items,
    )


def _print_test_summary(results: list[TestCategoryResult]) -> None:
    labels = {
        "passed": "PASS",
        "failed": "FAIL",
        "skipped": "SKIP",
    }
    passed_count = sum(1 for item in results if item.status == "passed")
    skipped_count = sum(1 for item in results if item.status == "skipped")
    skipped_text = f", {skipped_count} skipped" if skipped_count else ""
    info(f"test summary: {passed_count}/{len(results)} categories passed{skipped_text}")
    for result in results:
        duration = f"{result.duration_seconds:.1f}s" if result.duration_seconds else "-"
        exit_code = f", exit={result.exit_code}" if result.exit_code not in (None, 0) else ""
        detail = f", {result.detail}" if result.detail else ""
        item_summary = ""
        if result.passed_items is not None and result.total_items is not None:
            skipped = f", {result.skipped_items} skipped" if result.skipped_items else ""
            failed = f", {result.failed_items} failed" if result.failed_items else ""
            item_summary = f" {result.passed_items}/{result.total_items} passed{failed}{skipped}"
        info(
            f"  {result.name}: {labels.get(result.status, result.status)}"
            f"{item_summary} ({duration}{exit_code}{detail})"
        )
    failed = [item for item in results if item.status == "failed"]
    if failed:
        info("overall: FAIL")
        raise SystemExit(1)
    info("overall: PASS")


def _run_all_tests(mode: str) -> None:
    info(f"running all tests: mode={mode}")
    results: list[TestCategoryResult] = []
    managed_app: ManagedApp | None = None
    external_base_url = _external_base_url(mode)
    if not os.environ.get("PW_BASE_URL"):
        managed_app = _start_managed_test_app(mode)
        external_base_url = managed_app.base_url
    try:
        results.append(
            _run_test_steps(
                "外部连通性测试",
                _external_connectivity_steps(mode, external_base_url),
            )
        )
        results.append(
            _run_test_steps(
                "后端测试",
                [
                    (
                        ["uv", "run", "pytest", "-q", "--ignore=tests/external"],
                        ROOT / "backend",
                        config.merged_env(mode),
                    )
                ],
            )
        )
    finally:
        _stop_managed_test_app(managed_app)
    results.append(
        _run_test_steps(
            "前端测试",
            [
                (["npm", "run", "typecheck"], ROOT / "frontend", None),
                (["npm", "run", "test"], ROOT / "frontend", None),
            ],
        )
    )
    results.append(
        _run_test_steps(
            "Smoke 测试",
            [
                (
                    _playwright_test_args("smoke"),
                    ROOT / "frontend",
                    _playwright_env(mode),
                )
            ],
        )
    )
    results.append(
        _run_test_steps(
            "E2E 测试",
            [
                (
                    _playwright_test_args("e2e"),
                    ROOT / "frontend",
                    _playwright_env(mode),
                )
            ],
        )
    )
    _print_test_summary(results)


def _run_connectivity_tests(mode: str) -> None:
    info(f"running connectivity tests: mode={mode}")
    managed_app: ManagedApp | None = None
    external_base_url = _external_base_url(mode)
    if not os.environ.get("PW_BASE_URL"):
        managed_app = _start_managed_test_app(mode)
        external_base_url = managed_app.base_url
    try:
        result = _run_test_steps(
            "外部连通性测试",
            _external_connectivity_steps(mode, external_base_url),
        )
    finally:
        _stop_managed_test_app(managed_app)
    _print_test_summary([result])


def _normalize_test_passthrough(selector: str, extra_args: list[str] | None) -> tuple[str, list[str]]:
    passthrough_args = _clean_passthrough_args(extra_args)
    if selector == "--":
        return "", passthrough_args
    if selector.startswith("-"):
        return "", [selector, *passthrough_args]
    return selector, passthrough_args


def _current_run_kind(default: str = "local") -> str:
    runtime = config.read_runtime()
    runtime_kind = runtime.get("run_kind")
    runtime_kind = runtime_kind if isinstance(runtime_kind, str) and runtime_kind in RUN_KINDS else ""
    cfg = config.load_config(CONFIG_MODE)

    docker_app_running = _docker_app_container_running(cfg)
    local_app_running = _local_managed_process_running(cfg)
    if docker_app_running and not local_app_running:
        return "docker"
    if local_app_running and not docker_app_running:
        return "local"
    if runtime_kind:
        return runtime_kind
    return default


def _docker_app_container_running(cfg: dict) -> bool:
    return _docker_container_running(_backend_container_name(cfg)) or _docker_container_running(
        _frontend_container_name(cfg)
    )


def _local_managed_process_running(cfg: dict) -> bool:
    for target in PROCESS_TARGETS:
        port = int(cfg[target]["port"])
        current = process_status(target, _runtime_dir(), _log_dir(), port)
        if current.state == "running":
            return True
    return False


def _record_run(kind: str, run_id: str | None = None) -> None:
    values: dict[str, str] = {
        "mode": CONFIG_MODE,
        "run_kind": kind,
    }
    if run_id:
        values["run_id"] = run_id
    config.update_runtime(values)


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


def _should_skip_clear_path(path: Path) -> bool:
    resolved = path.resolve()
    return any(resolved == item.resolve() or _is_relative_to(resolved, item) for item in SKIP_CLEAR_DIRS)


def _remove_path(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    if _should_skip_clear_path(path):
        info(f"clear skipped protected path: {path.relative_to(ROOT)}")
        return
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()
    info(f"clear removed: {path.relative_to(ROOT)}")


def _remove_python_caches() -> None:
    for dirpath, dirnames, filenames in os.walk(ROOT):
        current = Path(dirpath)
        if _should_skip_clear_path(current):
            dirnames[:] = []
            continue
        for dirname in list(dirnames):
            path = current / dirname
            if _should_skip_clear_path(path):
                dirnames.remove(dirname)
                continue
            if dirname == "__pycache__":
                _remove_path(path)
                dirnames.remove(dirname)
        for filename in filenames:
            if filename.endswith((".pyc", ".pyo")):
                _remove_path(current / filename)
    for path in sorted((ROOT / "frontend").glob("*.tsbuildinfo")):
        _remove_path(path)


def install(target: str) -> None:
    if target in ("all", "backend"):
        run(["uv", "sync"], cwd=ROOT / "backend")
    if target in ("all", "frontend"):
        run(["npm", "install"], cwd=ROOT / "frontend")
    if target not in ("all", "backend", "frontend"):
        raise SystemExit(f"Unknown install target: {target}")


def env_check() -> None:
    result = check_env_contract()
    for path in result.rendered_paths:
        info(f"rendered {path.relative_to(ROOT)}")
    info(f"env-check passed ({result.checked_items} items)")


def clear() -> None:
    info("clear stopping current local run before removing generated files")
    stop()
    for path in CLEAR_PATHS:
        _remove_path(path)
    _remove_python_caches()
    info("clear completed")


def start(kind: str = "local") -> None:
    if kind not in RUN_KINDS:
        raise SystemExit(f"Unknown start kind: {kind}. Available: local, docker")
    current_kind = _current_run_kind()
    if current_kind != kind:
        info(f"switching run kind: {current_kind} -> {kind}")
        stop()
    env_paths = config.render_env(CONFIG_MODE, run_kind=kind)
    cfg = config.load_config(CONFIG_MODE)
    run_id = _new_run_id()
    _log_dir().mkdir(parents=True, exist_ok=True)
    info(
        "Generated env: "
        f"backend={env_paths.backend.relative_to(ROOT)}, "
        f"frontend={env_paths.frontend.relative_to(ROOT)}, "
        f"docker={env_paths.docker.relative_to(ROOT)}, "
        f"runtime={env_paths.runtime.relative_to(ROOT)}"
    )
    _record_run(kind, run_id)
    if kind == "docker":
        info(f"Generated run_id: {run_id}")
        _start_docker_stack(cfg)
        status()
        return
    targets = SERVICE_TARGETS
    if any(item in PROCESS_TARGETS for item in targets):
        info(f"Generated run_id: {run_id}")
    for item in targets:
        if item in PROCESS_TARGETS:
            spec = _spec_for(cfg, item)
            current = start_process(spec, _runtime_dir(), _log_dir(), run_id)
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
            _start_gateway(cfg)
    status()


def stop() -> None:
    kind = _current_run_kind()
    config.render_env(CONFIG_MODE, run_kind=kind)
    cfg = config.load_config(CONFIG_MODE)
    _log_dir().mkdir(parents=True, exist_ok=True)
    if kind == "docker":
        _stop_docker_stack(cfg)
        return
    for item in reversed(SERVICE_TARGETS):
        if item in PROCESS_TARGETS:
            port = int(cfg[item]["port"])
            current = stop_process(item, _runtime_dir(), _log_dir(), port)
            run_text = f", run_id={current.run_id}" if current.run_id else ""
            info(
                f"{item}: {current.state}{run_text}, port={current.port}, "
                f"log={current.log_path.relative_to(ROOT)}"
            )
        elif item == "nginx":
            _stop_gateway(cfg)


def status() -> None:
    kind = _current_run_kind()
    config.render_env(CONFIG_MODE, run_kind=kind)
    cfg = config.load_config(CONFIG_MODE)
    _log_dir().mkdir(parents=True, exist_ok=True)
    info(f"mode={CONFIG_MODE}, run_kind={kind}, target=all")
    info(f"public_base_url={config.public_base_url(cfg)}")
    for item in SERVICE_TARGETS:
        if kind == "docker":
            _docker_status_line(cfg, item)
        else:
            _local_status_line(cfg, item)


def restart() -> None:
    kind = _current_run_kind()
    stop()
    start(kind)


def test(target: str, suite: str, selector: str, extra_args: list[str] | None = None) -> None:
    selector, passthrough_args = _normalize_test_passthrough(selector, extra_args)
    if target == "all":
        _run_all_tests(_test_all_mode(suite, selector))
        return
    if target in ("connectivity", "external-connectivity", "external_connectivity"):
        _run_connectivity_tests(_test_all_mode(suite, selector))
        return
    if target in ("smoke", "e2e"):
        mode, filters, passthrough_args = _playwright_mode_and_filters(
            suite, selector, passthrough_args
        )
        args = _playwright_test_args(target, filters, passthrough_args)
        env = _playwright_env(mode)
        info(
            f"running {target} tests: mode={mode}, auth_provider=unified, "
            "datasource_provider=clickhouse"
        )
        run(args, cwd=ROOT / "frontend", env=env)
        return
    if target in ("all", "backend"):
        mode, backend_suite, backend_selector, backend_passthrough = _backend_mode_and_args(
            suite, selector, passthrough_args
        )
        args = _backend_test_args(backend_suite, backend_selector, target, backend_passthrough)
        env = config.merged_env(mode)
        info(f"running backend tests: mode={mode}")
        if backend_suite == "external" and target != "all":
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
        if filters or passthrough_args:
            args.append("--")
            args.extend(filters)
            args.extend(passthrough_args)
        run(args, cwd=ROOT / "frontend")


def health() -> None:
    cfg = config.load_config(CONFIG_MODE)
    url = f"{config.public_base_url(cfg)}/api/health"
    ok = check_url(url)
    info(f"{url} -> {'ok' if ok else 'unreachable'}")


def db_revision(message: str) -> None:
    env = config.merged_env(CONFIG_MODE)
    info(f"Using config/{CONFIG_MODE}.toml for alembic revision")
    run(
        ["uv", "run", "alembic", "revision", "--autogenerate", "-m", message],
        cwd=ROOT / "backend",
        env=env,
    )


def db_upgrade() -> None:
    env = config.merged_env(CONFIG_MODE)
    info(f"Using config/{CONFIG_MODE}.toml for alembic upgrade")
    run(["uv", "run", "alembic", "upgrade", "head"], cwd=ROOT / "backend", env=env)


def db_downgrade(revision: str) -> None:
    env = config.merged_env(CONFIG_MODE)
    info(f"Using config/{CONFIG_MODE}.toml for alembic downgrade")
    run(["uv", "run", "alembic", "downgrade", revision], cwd=ROOT / "backend", env=env)
