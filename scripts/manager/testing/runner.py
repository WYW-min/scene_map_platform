from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import monotonic
from typing import TextIO
from urllib.parse import urlparse

import yaml

from .. import config
from ..command import info
from ..http_utils import check_url
from ..processes import is_port_open
from .summary import (
    TestCategoryResult,
    TestItemCounts,
    format_test_summary_lines,
    parse_test_item_counts,
    print_test_summary,
)

ROOT = Path(__file__).resolve().parents[3]
TEST_LOG_DIR = ROOT / "logs" / "test"
RETIRED_MODES = {"test", "prod"}
ANSI_ESCAPE_PATTERN = re.compile(r"\x1B(?:\][^\x07]*(?:\x07|\x1B\\)|[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
PLAYWRIGHT_RUNNING_PATTERN = re.compile(r"Running\s+(\d+)\s+tests?\s+using")
PLAYWRIGHT_RESULT_PATTERN = re.compile(r"^\s*(?:✓|✘|×|-)\s+\d+\s+\[")
PYTEST_COLLECTED_PATTERN = re.compile(r"collected\s+(\d+)\s+items")
PYTEST_PROGRESS_PATTERN = re.compile(r"([.FEfsxX]+)\s+\[\s*\d+%\]")
PYTEST_VERBOSE_RESULT_PATTERN = re.compile(
    r"\b(?:PASSED|FAILED|ERROR|SKIPPED|XFAILED|XPASSED)\s+\[\s*\d+%\]"
)
VITEST_FILE_PATTERN = re.compile(r"^\s*(?:✓|×|✘)\s+\S+.*\((\d+)\s+tests?\)")
EXTERNAL_DEPENDENCY_PATTERN = re.compile(r"^\[external\]\s+([A-Za-z0-9_-]+):\s+([A-Za-z]+)")
EXTERNAL_SUMMARY_NAMES = {"service", "dependencies", "overall"}


@dataclass(frozen=True)
class ManagedApp:
    backend_process: subprocess.Popen[str] | None
    frontend_process: subprocess.Popen[str] | None
    base_url: str
    backend_url: str
    log_file: TextIO | None = None


@dataclass(frozen=True)
class TestRunLog:
    run_id: str
    path: Path


class TestProgress:
    def __init__(
        self,
        total: int,
        *,
        desc: str = "测试进度",
        unit: str = "项",
        position: int = 0,
        leave: bool = True,
    ) -> None:
        self._total = total
        self._done = 0
        self._desc = desc
        self._unit = unit
        self._bar = self._create_bar(total, desc=desc, unit=unit, position=position, leave=leave)

    @staticmethod
    def _create_bar(total: int, *, desc: str, unit: str, position: int, leave: bool):
        try:
            from tqdm import tqdm
        except Exception:
            return None
        if not sys.stderr.isatty():
            return None
        return tqdm(
            total=total,
            desc=desc,
            unit=unit,
            dynamic_ncols=True,
            position=position,
            leave=leave,
            mininterval=0.5,
        )

    def reset(self, total: int, *, desc: str | None = None, unit: str | None = None) -> None:
        self._total = total
        self._done = 0
        if desc is not None:
            self._desc = desc
        if unit is not None:
            self._unit = unit
        if self._bar is not None:
            if desc is not None:
                self._bar.set_description_str(desc)
            if unit is not None:
                self._bar.unit = unit
            self._bar.reset(total=total)

    def set_label(self, label: str) -> None:
        if self._bar is not None:
            self._bar.set_postfix_str(label, refresh=False)

    def set_total(self, total: int) -> None:
        total = max(total, self._done)
        self._total = total
        if self._bar is not None:
            self._bar.total = total

    def update(self, label: str, count: int = 1) -> None:
        count = max(count, 0)
        self._done += count
        if self._bar is not None:
            self._bar.set_postfix_str(label, refresh=False)
            if count:
                self._bar.update(count)
            return

    @property
    def remaining(self) -> int:
        return max(self._total - self._done, 0)

    @property
    def total(self) -> int:
        return self._total

    def close(self) -> None:
        if self._bar is not None:
            self._bar.close()


@dataclass
class CommandProgressState:
    mode: str = "steps"
    playwright_seen: int = 0
    pytest_seen: int = 0
    vitest_seen: int = 0
    external_seen: int = 0


@dataclass(frozen=True)
class RegressionCommand:
    target: str
    suite: str = ""
    selector: str = ""
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class RegressionCase:
    case_id: str
    title: str
    row: int | None
    commands: tuple[RegressionCommand, ...]


@dataclass(frozen=True)
class RegressionPlan:
    name: str
    mode: str
    source: str
    cases: tuple[RegressionCase, ...]


def _new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _start_test_run_log() -> TestRunLog:
    TEST_LOG_DIR.mkdir(parents=True, exist_ok=True)
    run_id = _new_run_id()
    path = TEST_LOG_DIR / f"{run_id}.log"
    path.write_text(f"[scene-map] 测试运行开始：run_id={run_id}\n", encoding="utf-8")
    info(f"测试日志：{_display_path(path)}")
    return TestRunLog(run_id=run_id, path=path)


def _append_log(run_log: TestRunLog, text: str) -> None:
    with run_log.path.open("a", encoding="utf-8") as file:
        file.write(_strip_log_control_chars(text))


def _strip_log_control_chars(text: str) -> str:
    return ANSI_ESCAPE_PATTERN.sub("", text)


def _log_section_start(run_log: TestRunLog, name: str) -> None:
    line = "=" * 96
    _append_log(run_log, f"\n{line}\n>>> {name} 开始\n{line}\n")


def _log_section_end(run_log: TestRunLog, result: TestCategoryResult) -> None:
    line = "=" * 96
    exit_code = "-" if result.exit_code is None else str(result.exit_code)
    item_summary = ""
    if result.passed_items is not None and result.total_items is not None:
        item_summary = (
            f", 用例={result.passed_items}/{result.total_items} 通过"
            f", 失败={result.failed_items}, 跳过={result.skipped_items}"
        )
    status_label = "通过" if result.status == "passed" else "失败"
    _append_log(
        run_log,
        f"{line}\n"
        f"<<< {result.name} {status_label} "
        f"耗时={result.duration_seconds:.1f}s, 退出码={exit_code}{item_summary}\n"
        f"{line}\n",
    )


def _write_test_summary(run_log: TestRunLog, results: list[TestCategoryResult]) -> None:
    line = "=" * 96
    summary = "\n".join(f"[scene-map] {item}" for item in format_test_summary_lines(results))
    _append_log(run_log, f"\n{line}\n测试总结\n{line}\n{summary}\n{line}\n")


def _backend_test_args(
    suite: str,
    selector: str,
    target: str,
    extra_args: list[str] | None = None,
) -> list[str]:
    args = ["uv", "run", "pytest", "-v"]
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


def _lint_steps(target: str) -> list[tuple[list[str], Path, dict[str, str] | None]]:
    target = target.strip() or "all"
    if target not in {"all", "backend", "manager"}:
        raise SystemExit(f"Unknown lint target: {target}. Available: all/backend/manager")
    steps: list[tuple[list[str], Path, dict[str, str] | None]] = []
    if target in {"all", "backend"}:
        steps.append((["uv", "run", "ruff", "check", "."], ROOT / "backend", None))
    if target in {"all", "manager"}:
        steps.append((["uv", "run", "ruff", "check", "scripts"], ROOT, None))
    return steps


def _lint_target(suite: str, selector: str, passthrough_args: list[str]) -> str:
    if selector or passthrough_args:
        raise SystemExit("Usage: just test lint [all|backend|manager]")
    return suite.strip() or "all"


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
        raise SystemExit(f"Unknown test mode: {mode}. Available modes: {_available_config_modes()}")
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
        raise SystemExit(f"Unknown test mode: {mode}. Available modes: {_available_config_modes()}")
    return mode


def _playwright_env(mode: str) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env.pop("NO_COLOR", None)
    env.pop("FORCE_COLOR", None)
    env["SCENE_MAP_TEST_MODE"] = mode
    env["PW_TEST_MODE"] = mode
    return env


def _external_test_config_notice(mode: str, target: str) -> str:
    return (
        f"[scene-map] {target}测试配置：mode={mode}，"
        "后端强制使用本地生成运行配置（SCENE_MAP_CONFIG_PROVIDER=local，跳过 Nacos），"
        f"runtime_overrides={config.EXTERNAL_TEST_RUNTIME_OVERRIDE_LABEL}\n"
    )


def _with_local_auth_test_accounts(mode: str, env: dict[str, str]) -> dict[str, str]:
    next_env = dict(env)
    cfg = config.load_config(mode)
    for key, value in config.local_test_auth_account_env(cfg).items():
        if value and not next_env.get(key):
            next_env[key] = value
    return next_env


def _external_base_url(mode: str) -> str:
    if os.environ.get("PW_BASE_URL"):
        return os.environ["PW_BASE_URL"].rstrip("/")
    return os.environ.get("SCENE_MAP_CONNECTIVITY_BASE_URL", "http://127.0.0.1:18080").rstrip("/")


def _start_managed_test_app(mode: str, run_log: TestRunLog) -> ManagedApp:
    backend_url = _external_base_url(mode)
    base_url = backend_url
    backend_port = _url_port(backend_url)
    if is_port_open(backend_port):
        raise SystemExit(f"Cannot run managed connectivity check: port {backend_port} is in use")
    _append_log(run_log, _external_test_config_notice(mode, "外部连通性"))
    config.render_external_test_env(
        mode,
        run_kind="local",
    )
    backend_command = (
        "cd backend && set -a && source .generated/bootstrap.env && set +a && "
        f"SCENE_MAP_TEST_MODE={mode} "
        f"uv run uvicorn app.main:app --host 127.0.0.1 --port {backend_port}"
    )
    log_file = run_log.path.open("a", encoding="utf-8")
    log_file.write("\n[managed-app] 启动测试托管后端\n")
    log_file.flush()
    backend_process = subprocess.Popen(
        ["bash", "-lc", backend_command],
        cwd=ROOT,
        env=_playwright_env(mode),
        text=True,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    try:
        _wait_for_url(f"{backend_url}/api/health", timeout_seconds=120)
    except Exception:
        _stop_managed_test_app(ManagedApp(backend_process, None, base_url, backend_url, log_file))
        raise
    return ManagedApp(backend_process, None, base_url, backend_url, log_file)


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
    if app.log_file is not None and not app.log_file.closed:
        app.log_file.write("[managed-app] 测试托管服务已停止\n")
        app.log_file.close()


def _wait_for_url(url: str, timeout_seconds: float) -> None:
    started_at = monotonic()
    while monotonic() - started_at < timeout_seconds:
        if check_url(url, timeout=2):
            return
    raise RuntimeError(f"Timed out waiting for {url}")


def _external_connectivity_steps(
    mode: str, base_url: str
) -> list[tuple[list[str], Path, dict[str, str] | None]]:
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
    run_log: TestRunLog,
    sub_progress: TestProgress | None,
    category_name: str,
) -> tuple[int, str]:
    command_env = os.environ.copy() if env is None else dict(env)
    command_env.pop("NO_COLOR", None)
    command_env.pop("FORCE_COLOR", None)
    progress_state = CommandProgressState()
    command_label = _test_command_label(cmd)
    if sub_progress is not None:
        sub_progress.set_label(command_label)
    _append_log(
        run_log,
        f"\n$ {' '.join(cmd)}\n[工作目录] {_display_path(cwd)}\n",
    )
    process = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=command_env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=1,
    )
    output_parts: list[str] = []
    if process.stdout is not None:
        for line in process.stdout:
            _append_log(run_log, line)
            _update_command_sub_progress(line, sub_progress, progress_state, category_name)
            output_parts.append(line)
    returncode = process.wait()
    if sub_progress is not None:
        status = "PASS" if returncode == 0 else "FAIL"
        if progress_state.mode == "playwright":
            if sub_progress.remaining:
                sub_progress.update(f"{category_name} {status}", sub_progress.remaining)
            else:
                sub_progress.update(f"{category_name} {status}", 0)
        elif progress_state.mode in {"pytest", "vitest", "external"}:
            sub_progress.update(f"{category_name} {status}", sub_progress.remaining)
        else:
            sub_progress.update(f"{command_label} {status}")
    return returncode, "".join(output_parts)


def _test_command_label(cmd: list[str]) -> str:
    command_text = " ".join(cmd)
    if "playwright" in command_text:
        return "Playwright"
    if "ruff" in cmd:
        return "ruff"
    if "pytest" in cmd:
        return "pytest"
    if cmd[:3] == ["npm", "run", "typecheck"]:
        return "typecheck"
    if cmd[:3] == ["npm", "run", "test"]:
        return "vitest"
    if "external_connectivity.py" in command_text:
        return "connectivity"
    return cmd[0] if cmd else "command"


def _update_command_sub_progress(
    line: str,
    sub_progress: TestProgress | None,
    progress_state: CommandProgressState,
    category_name: str,
) -> None:
    if sub_progress is None:
        return
    clean_line = _strip_log_control_chars(line)
    if progress_state.mode == "steps":
        collected_match = PYTEST_COLLECTED_PATTERN.search(clean_line)
        if collected_match:
            total = max(int(collected_match.group(1)), 1)
            progress_state.mode = "pytest"
            progress_state.pytest_seen = 0
            sub_progress.reset(total, desc=f"{category_name}用例", unit="例")
            return
        running_match = PLAYWRIGHT_RUNNING_PATTERN.search(clean_line)
        if running_match:
            total = max(int(running_match.group(1)), 1)
            progress_state.mode = "playwright"
            progress_state.playwright_seen = 0
            sub_progress.reset(total, desc=f"{category_name}用例", unit="例")
            return
        vitest_match = VITEST_FILE_PATTERN.match(clean_line)
        if vitest_match:
            progress_state.mode = "vitest"
            progress_state.vitest_seen = 0
            sub_progress.reset(int(vitest_match.group(1)), desc=f"{category_name}用例", unit="例")
            _update_vitest_progress(vitest_match, sub_progress, progress_state)
            return
        external_match = EXTERNAL_DEPENDENCY_PATTERN.match(clean_line)
        if external_match and external_match.group(1) not in EXTERNAL_SUMMARY_NAMES:
            progress_state.mode = "external"
            progress_state.external_seen = 0
            sub_progress.reset(1, desc=f"{category_name}检查", unit="项")
            _update_external_progress(external_match, sub_progress, progress_state)
            return
    if progress_state.mode == "pytest":
        if PYTEST_VERBOSE_RESULT_PATTERN.search(clean_line):
            progress_state.pytest_seen += 1
            sub_progress.update(f"{progress_state.pytest_seen}/{sub_progress.total} 用例")
            return
        progress_match = PYTEST_PROGRESS_PATTERN.match(clean_line)
        if progress_match:
            count = len(progress_match.group(1))
            progress_state.pytest_seen += count
            sub_progress.update(f"{progress_state.pytest_seen}/{sub_progress.total} 用例", count)
        return
    if progress_state.mode == "playwright" and PLAYWRIGHT_RESULT_PATTERN.match(clean_line):
        progress_state.playwright_seen += 1
        sub_progress.update(f"{progress_state.playwright_seen}/{sub_progress.total} 用例")
        return
    if progress_state.mode == "vitest":
        vitest_match = VITEST_FILE_PATTERN.match(clean_line)
        if vitest_match:
            _update_vitest_progress(vitest_match, sub_progress, progress_state)
        return
    if progress_state.mode == "external":
        external_match = EXTERNAL_DEPENDENCY_PATTERN.match(clean_line)
        if external_match and external_match.group(1) not in EXTERNAL_SUMMARY_NAMES:
            _update_external_progress(external_match, sub_progress, progress_state)


def _update_vitest_progress(
    match: re.Match[str],
    sub_progress: TestProgress,
    progress_state: CommandProgressState,
) -> None:
    count = int(match.group(1))
    next_seen = progress_state.vitest_seen + count
    if next_seen >= sub_progress.total:
        sub_progress.set_total(next_seen + 1)
    progress_state.vitest_seen = next_seen
    sub_progress.update(f"{progress_state.vitest_seen}/{sub_progress.total} 用例", count)


def _update_external_progress(
    match: re.Match[str],
    sub_progress: TestProgress,
    progress_state: CommandProgressState,
) -> None:
    name = match.group(1)
    status = match.group(2)
    progress_state.external_seen += 1
    if progress_state.external_seen > sub_progress.total:
        sub_progress.set_total(progress_state.external_seen)
    sub_progress.update(f"{name} {status}", 1)


def _run_test_steps(
    name: str,
    steps: list[tuple[list[str], Path, dict[str, str] | None]],
    run_log: TestRunLog,
    progress: TestProgress | None = None,
) -> TestCategoryResult:
    _log_section_start(run_log, name)
    started_at = monotonic()
    exit_code = 0
    passed_items = 0
    total_items = 0
    skipped_items = 0
    failed_items = 0
    sub_progress = TestProgress(
        total=max(len(steps), 1),
        desc=f"{name}步骤",
        unit="步",
        position=1,
        leave=False,
    )
    try:
        for cmd, cwd, env in steps:
            returncode, output = _run_test_command(cmd, cwd, env, run_log, sub_progress, name)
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
    finally:
        sub_progress.close()
    duration = monotonic() - started_at
    status = "passed" if exit_code == 0 else "failed"
    result = TestCategoryResult(
        name=name,
        status=status,
        duration_seconds=duration,
        exit_code=exit_code,
        passed_items=passed_items,
        total_items=total_items,
        skipped_items=skipped_items,
        failed_items=failed_items,
    )
    _log_section_end(run_log, result)
    if progress is not None:
        progress.update(f"{name} {'PASS' if status == 'passed' else 'FAIL'}")
    return result


def _run_all_tests(mode: str, run_log: TestRunLog) -> None:
    _append_log(run_log, f"[scene-map] 开始运行全部测试：mode={mode}\n")
    results: list[TestCategoryResult] = []
    progress = TestProgress(total=6)
    results.append(_run_test_steps("Lint 检查", _lint_steps("all"), run_log, progress))
    if results[-1].status != "passed":
        progress.close()
        _write_test_summary(run_log, results)
        print_test_summary(results)
        return
    managed_app: ManagedApp | None = None
    external_base_url = _external_base_url(mode)
    if not os.environ.get("PW_BASE_URL"):
        managed_app = _start_managed_test_app(mode, run_log)
        external_base_url = managed_app.base_url
    try:
        results.append(
            _run_test_steps(
                "外部连通性测试",
                _external_connectivity_steps(mode, external_base_url),
                run_log,
                progress,
            )
        )
        results.append(
            _run_test_steps(
                "后端测试",
                [
                    (
                        ["uv", "run", "pytest", "-v", "--ignore=tests/external"],
                        ROOT / "backend",
                        config.merged_env(mode),
                    )
                ],
                run_log,
                progress,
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
            run_log,
            progress,
        )
    )
    _append_log(run_log, _external_test_config_notice(mode, "Smoke"))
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
            run_log,
            progress,
        )
    )
    _append_log(run_log, _external_test_config_notice(mode, "E2E"))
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
            run_log,
            progress,
        )
    )
    config.render_env(mode, run_kind="local")
    progress.close()
    _write_test_summary(run_log, results)
    print_test_summary(results)


def _run_connectivity_tests(mode: str, run_log: TestRunLog) -> None:
    _append_log(run_log, f"[scene-map] 开始运行外部连通性测试：mode={mode}\n")
    progress = TestProgress(total=1)
    managed_app: ManagedApp | None = None
    external_base_url = _external_base_url(mode)
    if not os.environ.get("PW_BASE_URL"):
        managed_app = _start_managed_test_app(mode, run_log)
        external_base_url = managed_app.base_url
    try:
        result = _run_test_steps(
            "外部连通性测试",
            _external_connectivity_steps(mode, external_base_url),
            run_log,
            progress,
        )
    finally:
        _stop_managed_test_app(managed_app)
        config.render_env(mode, run_kind="local")
        progress.close()
    _write_test_summary(run_log, [result])
    print_test_summary([result])


def _run_single_test_category(
    name: str,
    steps: list[tuple[list[str], Path, dict[str, str] | None]],
    run_log: TestRunLog,
) -> None:
    progress = TestProgress(total=1)
    try:
        result = _run_test_steps(name, steps, run_log, progress)
    finally:
        progress.close()
    _write_test_summary(run_log, [result])
    print_test_summary([result])


def _resolve_regression_path(path_text: str) -> Path:
    path = Path(path_text)
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


def _load_regression_plan(path_text: str) -> RegressionPlan:
    path = _resolve_regression_path(path_text)
    if not path.exists():
        raise SystemExit(f"Regression file not found: {_display_path(path)}")
    with path.open("r", encoding="utf-8") as file:
        raw = yaml.safe_load(file) or {}
    if not isinstance(raw, dict):
        raise SystemExit("Regression file must be a YAML mapping.")

    mode = str(raw.get("mode") or os.environ.get("SCENE_MAP_TEST_MODE") or "dev").strip()
    if not _config_mode_exists(mode):
        raise SystemExit(
            f"Unknown regression mode: {mode}. Available modes: {_available_config_modes()}"
        )

    raw_cases = raw.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise SystemExit("Regression file must contain non-empty `cases` list.")

    cases: list[RegressionCase] = []
    for index, raw_case in enumerate(raw_cases, start=1):
        if not isinstance(raw_case, dict):
            raise SystemExit(f"Regression case #{index} must be a mapping.")
        raw_commands = raw_case.get("commands")
        if not isinstance(raw_commands, list) or not raw_commands:
            raise SystemExit(f"Regression case #{index} must contain non-empty `commands` list.")
        commands = tuple(_parse_regression_command(item, case_index=index) for item in raw_commands)
        case_id = str(raw_case.get("id") or f"CASE-{index:03d}").strip()
        title = str(raw_case.get("title") or "").strip()
        row = raw_case.get("row")
        cases.append(
            RegressionCase(
                case_id=case_id,
                title=title,
                row=int(row)
                if isinstance(row, int) or (isinstance(row, str) and row.isdigit())
                else None,
                commands=commands,
            )
        )
    return RegressionPlan(
        name=str(raw.get("name") or path.stem).strip(),
        mode=mode,
        source=str(raw.get("source") or "").strip(),
        cases=tuple(cases),
    )


def _parse_regression_command(raw: object, *, case_index: int) -> RegressionCommand:
    if not isinstance(raw, dict):
        raise SystemExit(f"Regression case #{case_index} command must be a mapping.")
    target = str(raw.get("target") or "").strip()
    if target not in {"backend", "frontend", "smoke", "e2e", "connectivity"}:
        raise SystemExit(
            f"Regression case #{case_index} command target must be one of "
            "backend/frontend/smoke/e2e/connectivity."
        )
    args_raw = raw.get("args") or []
    if not isinstance(args_raw, list) or not all(isinstance(item, str) for item in args_raw):
        raise SystemExit(f"Regression case #{case_index} command `args` must be a string list.")
    return RegressionCommand(
        target=target,
        suite=str(raw.get("suite") or "").strip(),
        selector=str(raw.get("selector") or "").strip(),
        args=tuple(args_raw),
    )


def _regression_case_name(case: RegressionCase) -> str:
    row_text = f" row={case.row}" if case.row is not None else ""
    title_text = f" {case.title}" if case.title else ""
    return f"{case.case_id}{row_text}{title_text}".strip()


def _regression_command_steps(
    command: RegressionCommand,
    mode: str,
) -> list[tuple[list[str], Path, dict[str, str] | None]]:
    if command.target == "backend":
        args = _backend_test_args(command.suite, command.selector, "backend", list(command.args))
        env = config.merged_env(mode)
        if command.suite == "external":
            env["SCENE_MAP_RUN_EXTERNAL_TESTS"] = "1"
            env = _with_local_auth_test_accounts(mode, env)
        return [(args, ROOT / "backend", env)]
    if command.target == "frontend":
        args = ["npm", "run", "test"]
        filters = [item for item in (command.suite, command.selector) if item]
        if filters or command.args:
            args.append("--")
            args.extend(filters)
            args.extend(command.args)
        return [(args, ROOT / "frontend", None)]
    if command.target in {"smoke", "e2e"}:
        filters = [item for item in (command.suite, command.selector) if item]
        return [
            (
                _playwright_test_args(command.target, filters, list(command.args)),
                ROOT / "frontend",
                _playwright_env(mode),
            )
        ]
    if command.target == "connectivity":
        return _external_connectivity_steps(mode, _external_base_url(mode))
    raise AssertionError(f"Unhandled regression target: {command.target}")


def _run_regression_tests(path_text: str, run_log: TestRunLog) -> None:
    plan = _load_regression_plan(path_text)
    _append_log(
        run_log,
        f"[scene-map] 开始运行回测计划：name={plan.name}, mode={plan.mode}, "
        f"source={plan.source or '-'}\n",
    )
    results: list[TestCategoryResult] = []
    progress = TestProgress(total=len(plan.cases), desc="回测进度")
    try:
        for case in plan.cases:
            steps: list[tuple[list[str], Path, dict[str, str] | None]] = []
            for command in case.commands:
                steps.extend(_regression_command_steps(command, plan.mode))
            results.append(_run_test_steps(_regression_case_name(case), steps, run_log, progress))
    finally:
        progress.close()
    _write_test_summary(run_log, results)
    print_test_summary(results)


def _normalize_test_passthrough(
    selector: str, extra_args: list[str] | None
) -> tuple[str, list[str]]:
    passthrough_args = _clean_passthrough_args(extra_args)
    if selector == "--":
        return "", passthrough_args
    if selector.startswith("-"):
        return "", [selector, *passthrough_args]
    return selector, passthrough_args


def test(target: str, suite: str, selector: str, extra_args: list[str] | None = None) -> None:
    selector, passthrough_args = _normalize_test_passthrough(selector, extra_args)
    run_log = _start_test_run_log()
    if target == "lint":
        lint_target = _lint_target(suite, selector, passthrough_args)
        _append_log(run_log, f"[scene-map] running lint: target={lint_target}\n")
        _run_single_test_category("Lint 检查", _lint_steps(lint_target), run_log)
        return
    if target == "regression":
        regression_path = suite or selector
        if not regression_path:
            raise SystemExit("Usage: just test regression config/test-regression/<file>.yml")
        _run_regression_tests(regression_path, run_log)
        return
    if target == "all":
        _run_all_tests(_test_all_mode(suite, selector), run_log)
        return
    if target in ("connectivity", "external-connectivity", "external_connectivity"):
        _run_connectivity_tests(_test_all_mode(suite, selector), run_log)
        return
    if target in ("smoke", "e2e"):
        mode, filters, passthrough_args = _playwright_mode_and_filters(
            suite, selector, passthrough_args
        )
        args = _playwright_test_args(target, filters, passthrough_args)
        env = _playwright_env(mode)
        _append_log(
            run_log,
            _external_test_config_notice(mode, "Smoke" if target == "smoke" else "E2E"),
        )
        try:
            _run_single_test_category(
                "Smoke 测试" if target == "smoke" else "E2E 测试",
                [(args, ROOT / "frontend", env)],
                run_log,
            )
        finally:
            config.render_env(mode, run_kind="local")
        return
    if target in ("all", "backend"):
        mode, backend_suite, backend_selector, backend_passthrough = _backend_mode_and_args(
            suite, selector, passthrough_args
        )
        args = _backend_test_args(backend_suite, backend_selector, target, backend_passthrough)
        env = config.merged_env(mode)
        _append_log(run_log, f"[scene-map] running backend tests: mode={mode}\n")
        if backend_suite == "external" and target != "all":
            env["SCENE_MAP_RUN_EXTERNAL_TESTS"] = "1"
            env = _with_local_auth_test_accounts(mode, env)
        _run_single_test_category("后端测试", [(args, ROOT / "backend", env)], run_log)
    if target in ("all", "frontend"):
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
        _run_single_test_category(
            "前端测试",
            [
                (["npm", "run", "typecheck"], ROOT / "frontend", None),
                (args, ROOT / "frontend", None),
            ],
            run_log,
        )
