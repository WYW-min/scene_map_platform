from __future__ import annotations

import os
import subprocess
from pathlib import Path
from time import monotonic
from typing import TextIO
from urllib.parse import urlparse

from manager import config
from manager.common import check_url, is_port_open
from manager.common.constants import RunMode
from manager.logs.test import TestRunLogger

ROOT = Path(__file__).resolve().parents[3]


def playwright_env(mode: str) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env.pop("NO_COLOR", None)
    env.pop("FORCE_COLOR", None)
    env["SCENE_MAP_TEST_MODE"] = mode
    env["PW_TEST_MODE"] = mode
    return env


def external_test_config_notice(mode: str, target: str) -> str:
    return (
        f"[scene-map] {target}测试配置：mode={mode}，"
        "后端强制使用本地生成运行配置（SCENE_MAP_CONFIG_PROVIDER=local，跳过 Nacos），"
        f"runtime_overrides={config.EXTERNAL_TEST_RUNTIME_OVERRIDE_LABEL}\n"
    )


def external_base_url(mode: str) -> str:
    if os.environ.get("PW_BASE_URL"):
        return os.environ["PW_BASE_URL"].rstrip("/")
    return os.environ.get("SCENE_MAP_CONNECTIVITY_BASE_URL", "http://127.0.0.1:18080").rstrip("/")


class ManagedTestApp:
    def __init__(
        self,
        *,
        backend_process: subprocess.Popen[str] | None,
        frontend_process: subprocess.Popen[str] | None,
        base_url: str,
        backend_url: str,
        log_file: TextIO | None = None,
    ) -> None:
        self.backend_process = backend_process
        self.frontend_process = frontend_process
        self.base_url = base_url
        self.backend_url = backend_url
        self.log_file = log_file

    @classmethod
    def start(cls, mode: str, run_log: TestRunLogger) -> ManagedTestApp:
        backend_url = external_base_url(mode)
        base_url = backend_url
        backend_port = _url_port(backend_url)
        if is_port_open(backend_port):
            raise SystemExit(f"Cannot run managed connectivity check: port {backend_port} is in use")
        run_log.append(external_test_config_notice(mode, "外部连通性"))
        config.render_external_test_env(
            mode,
            run_kind=RunMode.LOCAL.value,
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
            env=playwright_env(mode),
            text=True,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        app = cls(
            backend_process=backend_process,
            frontend_process=None,
            base_url=base_url,
            backend_url=backend_url,
            log_file=log_file,
        )
        try:
            _wait_for_url(f"{backend_url}/api/health", timeout_seconds=120)
        except Exception:
            app.stop()
            raise
        return app

    def stop(self) -> None:
        for process in (self.frontend_process, self.backend_process):
            if process is None or process.poll() is not None:
                continue
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        if self.log_file is not None and not self.log_file.closed:
            self.log_file.write("[managed-app] 测试托管服务已停止\n")
            self.log_file.close()

    def __enter__(self) -> ManagedTestApp:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.stop()


def _url_port(url: str) -> int:
    parsed = urlparse(url)
    if parsed.port is not None:
        return parsed.port
    if parsed.scheme == "http":
        return 80
    if parsed.scheme == "https":
        return 443
    raise SystemExit(f"Cannot infer port from URL: {url}")


def _wait_for_url(url: str, timeout_seconds: float) -> None:
    started_at = monotonic()
    while monotonic() - started_at < timeout_seconds:
        if check_url(url, timeout=2):
            return
    raise RuntimeError(f"Timed out waiting for {url}")
