from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from urllib.parse import urlparse

from .. import config
from ..command import info, run
from ..http_utils import check_url
from ..processes import is_port_open
from .summary import TestCategoryResult, TestItemCounts, parse_test_item_counts, print_test_summary

ROOT = Path(__file__).resolve().parents[3]
RETIRED_MODES = {"test", "prod"}


@dataclass(frozen=True)
class ManagedApp:
    backend_process: subprocess.Popen[str] | None
    frontend_process: subprocess.Popen[str] | None
    base_url: str
    backend_url: str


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
    config.render_env(
        mode,
        run_kind="local",
        runtime_overrides=config.EXTERNAL_TEST_RUNTIME_OVERRIDES,
    )
    backend_command = (
        "cd backend && set -a && source .generated/bootstrap.env && set +a && "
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
    args = ["npx", "playwright", "test", "--config", "playwright.config.ts"]
    filters = _playwright_filter_args(target, filters or [])
    passthrough_args = passthrough_args or []
    args.extend(filters)
    args.extend(passthrough_args)
    return args


def _playwright_filter_args(target: str, filters: list[str]) -> list[str]:
    base_dir = f"../tests/{target}"
    if not filters:
        return [base_dir]

    resolved: list[str] = []
    grep_values: list[str] = []
    for raw_filter in filters:
        value = raw_filter.strip()
        if not value:
            continue
        if value.endswith(".spec.ts") and "/" not in value:
            resolved.append(f"{base_dir}/{value}")
        elif value.startswith("tests/"):
            resolved.append(f"../{value}")
        elif value.startswith("../") or "/" in value:
            resolved.append(value)
        else:
            grep_values.append(value)

    if grep_values:
        resolved.insert(0, base_dir)
        for value in grep_values:
            resolved.extend(["--grep", value])
    return resolved or [base_dir]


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
        counts = parse_test_item_counts(cmd, output)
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
    config.render_env(mode, run_kind="local")
    print_test_summary(results)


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
        config.render_env(mode, run_kind="local")
    print_test_summary([result])


def _normalize_test_passthrough(selector: str, extra_args: list[str] | None) -> tuple[str, list[str]]:
    passthrough_args = _clean_passthrough_args(extra_args)
    if selector == "--":
        return "", passthrough_args
    if selector.startswith("-"):
        return "", [selector, *passthrough_args]
    return selector, passthrough_args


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
            f"running {target} tests: mode={mode}, runtime_overrides="
            "auth.provider=unified,datasource.provider=clickhouse"
        )
        try:
            run(args, cwd=ROOT / "frontend", env=env)
        finally:
            config.render_env(mode, run_kind="local")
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
